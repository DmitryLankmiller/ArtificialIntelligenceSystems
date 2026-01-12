import re
import sys
from typing import Any, Dict, List, Tuple, Optional

from swiplserver import PrologMQI, create_posix_path

KB_PATH = "./family_knowledge_base.pl"
INCORRECT = "Неправильный запрос. Напишите 'помощь' для примеров."


def norm_atom(s: str):
    s = s.strip().lower()
    s = s.replace("-", "_").replace(" ", "_")
    s = re.sub(r"[^a-z0-9_]", "", s)
    return s


def person_term(name: str, family: str, gender: str):
    return f"person({norm_atom(name)},{norm_atom(family)},{norm_atom(gender)})"


def prolog_list(atoms: List[str]):
    return "[" + ",".join(atoms) + "]"


def q(prolog, query: str) -> List[Dict[str, Any]]:
    res = prolog.query(query)

    if isinstance(res, bool):
        return [{}] if res else []

    if res is None:
        return []

    if isinstance(res, list):
        return res

    return [res]


def one_or_none(prolog, query: str):
    res = q(prolog, query)
    return res[0] if res else None


def all_values(res: List[Dict[str, Any]], var: str):
    return [r[var] for r in res if var in r]


def uniq(seq: List[Any]):
    seen = set()
    out = []
    for x in seq:
        key = repr(x)
        if key not in seen:
            seen.add(key)
            out.append(x)
    return out


def parse_term(term: Any):
    return term["functor"] + "(" + ",".join(term["args"]) + ")"


def pretty_person(term: Any):
    s = parse_term(term)
    # person(name,fam,gender)
    m = re.match(r"person\(([^,]+),([^,]+),([^)]+)\)", s)
    if not m:
        return s
    name, fam, gender = m.group(1), m.group(2), m.group(3)
    return f"{name} {fam} ({gender})"


def act_age(prolog, pterm: str, year: int):
    res = one_or_none(prolog, f"age_in_year({pterm},{year},Age).")
    if not res:
        return (
            "Не удалось вычислить возраст (возможно, нет birth/4 для этого человека)."
        )
    return f"Возраст в {year}: {res['Age']} лет."


def act_alive(prolog, pterm: str, year: int):
    if q(prolog, f"alive_in_year({pterm},{year})."):
        return f"В {year} человек был(а) жив(а)."
    if q(prolog, f"dead_in_year({pterm},{year})."):
        return f"В {year} человек уже был(а) мёртв(а)."
    return "Не удалось определить."


def act_spouse(prolog, pterm: str, year: int):
    res = q(prolog, f"spouse_in_year({pterm},{year},Sp).")
    sps = uniq(all_values(res, "Sp"))
    if not sps:
        if q(prolog, f"widowed_in_year({pterm},{year})."):
            return "Супруг(а) в этот год не найден(а), но есть признак вдовства — проверь смерти супруга/супруги."
        return "Супруг(а) в этот год не найден(а) (вероятно, не в браке в этот период)."
    lines = "\n".join(f" - {pretty_person(sp)}" for sp in sps)
    return "Супруг(а) в этот год:\n" + lines


def act_parents(prolog, pterm: str):
    fs = uniq(all_values(q(prolog, f"father(F,{pterm})."), "F"))
    ms = uniq(all_values(q(prolog, f"mother(M,{pterm})."), "M"))
    parts = []
    if fs:
        parts.append("Отец:\n" + "\n".join(f" - {pretty_person(x)}" for x in fs))
    else:
        parts.append("Отец не найден.")
    if ms:
        parts.append("Мать:\n" + "\n".join(f" - {pretty_person(x)}" for x in ms))
    else:
        parts.append("Мать не найдена.")
    return "\n".join(parts)


def act_children(prolog, pterm: str):
    cs = uniq(all_values(q(prolog, f"child(C,{pterm})."), "C"))
    if not cs:
        return "Дети не найдены."
    return "Дети:\n" + "\n".join(f" - {pretty_person(c)}" for c in cs)


def act_siblings(prolog, pterm: str):
    bs = uniq(all_values(q(prolog, f"brother(B,{pterm})."), "B"))
    ss = uniq(all_values(q(prolog, f"sister(S,{pterm})."), "S"))
    if not bs and not ss:
        return "Братья/сёстры не найдены."
    out = []
    if bs:
        out.append("Братья:\n" + "\n".join(f" - {pretty_person(b)}" for b in bs))
    if ss:
        out.append("Сёстры:\n" + "\n".join(f" - {pretty_person(s)}" for s in ss))
    return "\n".join(out)


def act_cousins(prolog, pterm: str):
    cs = uniq(all_values(q(prolog, f"cousin({pterm},C)."), "C"))
    if not cs:
        return "Кузены/кузины не найдены."
    return "Кузены/кузины:\n" + "\n".join(f" - {pretty_person(c)}" for c in cs)


def act_grandparents(prolog, pterm: str):
    gs = uniq(all_values(q(prolog, f"grandparent(G,{pterm})."), "G"))
    if not gs:
        return "Бабушки/дедушки не найдены."
    return "Бабушки/дедушки:\n" + "\n".join(f" - {pretty_person(g)}" for g in gs)


def act_status(prolog, pterm: str, year: int):
    if q(prolog, f"married_status_in_year({pterm},{year})."):
        return "Статус: в браке в этот год."
    if q(prolog, f"widowed_in_year({pterm},{year})."):
        return "Статус: вдовец/вдова к этому году."
    if q(prolog, f"single_in_year({pterm},{year})."):
        return "Статус: не в браке в этот год."
    return "Статус: не удалось определить."


HELP = """Примеры запросов (формат фиксированный):
1) Сколько лет был(а) victoria rozhkov female в 2020?
2) Был(а) ли жив(а) ivan rozhkov male в 2005?
3) Кто супруг(а) sergey rozhkov male в 1998?
4) Кто родители dmitriy kurochka male?
5) Какие дети у pavel golubov male?
6) Есть ли братья/сёстры у alexandra rozhkov female?
7) Какой семейный статус vitaly rozhkov male в 2009?
8) Кто кузены у victoria rozhkov female?
9) Кто бабушки/дедушки у olga rozhkov female?

Команды:
- помощь
- exit
"""

PATTERNS: List[Tuple[re.Pattern, str]] = [
    (
        re.compile(
            r"^Сколько лет был\(а\) ([a-zA-Z_]+) ([a-zA-Z_]+) ([a-zA-Z_]+) в (\d{4})\?$",
            re.I,
        ),
        "age",
    ),
    (
        re.compile(
            r"^Был\(а\) ли жив\(а\) ([a-zA-Z_]+) ([a-zA-Z_]+) ([a-zA-Z_]+) в (\d{4})\?$",
            re.I,
        ),
        "alive",
    ),
    (
        re.compile(
            r"^Кто супруг\(а\) ([a-zA-Z_]+) ([a-zA-Z_]+) ([a-zA-Z_]+) в (\d{4})\?$",
            re.I,
        ),
        "spouse",
    ),
    (
        re.compile(r"^Кто родители ([a-zA-Z_]+) ([a-zA-Z_]+) ([a-zA-Z_]+)\?$", re.I),
        "parents",
    ),
    (
        re.compile(r"^Какие дети у ([a-zA-Z_]+) ([a-zA-Z_]+) ([a-zA-Z_]+)\?$", re.I),
        "children",
    ),
    (
        re.compile(
            r"^Есть ли братья/сёстры у ([a-zA-Z_]+) ([a-zA-Z_]+) ([a-zA-Z_]+)\?$", re.I
        ),
        "siblings",
    ),
    (
        re.compile(
            r"^Какой семейный статус ([a-zA-Z_]+) ([a-zA-Z_]+) ([a-zA-Z_]+) в (\d{4})\?$",
            re.I,
        ),
        "status",
    ),
    (
        re.compile(r"^Кто кузены у ([a-zA-Z_]+) ([a-zA-Z_]+) ([a-zA-Z_]+)\?$", re.I),
        "cousins",
    ),
    (
        re.compile(
            r"^Кто бабушки/дедушки у ([a-zA-Z_]+) ([a-zA-Z_]+) ([a-zA-Z_]+)\?$", re.I
        ),
        "grandparents",
    ),
]


def ensure_person_exists(prolog, pterm: str):
    return bool(q(prolog, f"person_matches({pterm})."))


def dispatch(prolog, line: str):
    line = line.strip()
    if not line:
        print(INCORRECT)
        return

    if line.lower() == "помощь":
        print(HELP)
        return

    for pat, action in PATTERNS:
        m = pat.match(line)
        if not m:
            continue

        g = m.groups()
        name, fam, gender = g[0], g[1], g[2]
        pterm = person_term(name, fam, gender)

        if not ensure_person_exists(prolog, pterm):
            print(
                "Человек не найден в БЗ. Проверь: name family gender (всё латиницей как в facts)."
            )
            return

        year = None
        if action in ("age", "alive", "spouse", "status"):
            year = int(g[3])

        if action == "age":
            print(act_age(prolog, pterm, year))
        elif action == "alive":
            print(act_alive(prolog, pterm, year))
        elif action == "spouse":
            print(act_spouse(prolog, pterm, year))
        elif action == "parents":
            print(act_parents(prolog, pterm))
        elif action == "children":
            print(act_children(prolog, pterm))
        elif action == "siblings":
            print(act_siblings(prolog, pterm))
        elif action == "status":
            print(act_status(prolog, pterm, year))
        elif action == "cousins":
            print(act_cousins(prolog, pterm))
        elif action == "grandparents":
            print(act_grandparents(prolog, pterm))
        else:
            print(INCORRECT)
            return
        return

    print(INCORRECT)


def main():
    print("Рекомендательная система по семейному дереву")
    print("Файл БЗ:", KB_PATH)
    print("Введите 'помощь' для примеров. Для выхода: exit\n")

    with PrologMQI() as mqi:
        with mqi.create_thread() as prolog:
            path = create_posix_path(KB_PATH)
            prolog.query(f'consult("{path}")')

            if not q(prolog, "current_predicate(person_matches/1)."):
                prolog.query(
                    "assertz((person_matches(person(N,F,G)) :- person(N,F,G)))."
                )

            while True:
                try:
                    line = input("-> ").strip()
                except (EOFError, KeyboardInterrupt):
                    print("\nВыход.")
                    break

                if line.lower() == "exit":
                    print("Выход.")
                    break

                dispatch(prolog, line)
                print()


if __name__ == "__main__":
    main()
