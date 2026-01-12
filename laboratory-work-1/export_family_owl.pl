    :- use_module(library(lists)).
:- use_module(library(apply)).
:- use_module(library(ordsets)).

:- consult('family-tree.pl').

iri_person(person(Name, Fam, _), IRI) :-
    atomic_list_concat([Name, Fam], '_', IRI).

iri_event(prefix(Prefix), Suffix, IRI) :-
    atomic_list_concat([Prefix, Suffix], '_', IRI).

month_to_num(january, 1).
month_to_num(february, 2).
month_to_num(march, 3).
month_to_num(april, 4).
month_to_num(may, 5).
month_to_num(june, 6).
month_to_num(july, 7).
month_to_num(august, 8).
month_to_num(september, 9).
month_to_num(october, 10).
month_to_num(november, 11).
month_to_num(december, 12).

ttl_header :-
    format('@prefix : <http://example.org/family#> .~n', []),
    format('@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .~n', []),
    format('@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .~n', []),
    format('@prefix owl: <http://www.w3.org/2002/07/owl#> .~n', []),
    format('@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .~n~n', []).

ttl_schema :-
    format(':Person a owl:Class .~n', []),
    format(':Male a owl:Class ; rdfs:subClassOf :Person .~n', []),
    format(':Female a owl:Class ; rdfs:subClassOf :Person .~n', []),
    format(':Event a owl:Class .~n', []),
    format(':BirthEvent a owl:Class ; rdfs:subClassOf :Event .~n', []),
    format(':DeathEvent a owl:Class ; rdfs:subClassOf :Event .~n', []),
    format(':MarriageEvent a owl:Class ; rdfs:subClassOf :Event .~n', []),
    format(':DivorceEvent a owl:Class ; rdfs:subClassOf :Event .~n~n', []),

    format(':givenName a owl:DatatypeProperty ; rdfs:domain :Person ; rdfs:range xsd:string .~n', []),
    format(':familyName a owl:DatatypeProperty ; rdfs:domain :Person ; rdfs:range xsd:string .~n', []),
    format(':birthYear a owl:DatatypeProperty ; rdfs:domain :Person ; rdfs:range xsd:integer .~n', []),
    format(':deathYear a owl:DatatypeProperty ; rdfs:domain :Person ; rdfs:range xsd:integer .~n', []),
    format(':eventYear a owl:DatatypeProperty ; rdfs:domain :Event ; rdfs:range xsd:integer .~n', []),
    format(':eventMonth a owl:DatatypeProperty ; rdfs:domain :Event ; rdfs:range xsd:integer .~n', []),
    format(':eventDay a owl:DatatypeProperty ; rdfs:domain :Event ; rdfs:range xsd:integer .~n~n', []),

    format(':hasParent a owl:ObjectProperty ; rdfs:domain :Person ; rdfs:range :Person .~n', []),
    format(':hasChild a owl:ObjectProperty ; rdfs:domain :Person ; rdfs:range :Person ; owl:inverseOf :hasParent .~n', []),

    % father/mother as special parent links (range restricted)
    format(':hasFather a owl:ObjectProperty ; rdfs:subPropertyOf :hasParent ; rdfs:domain :Person ; rdfs:range :Male .~n', []),
    format(':hasMother a owl:ObjectProperty ; rdfs:subPropertyOf :hasParent ; rdfs:domain :Person ; rdfs:range :Female .~n', []),

    % spouse is symmetric
    format(':hasSpouse a owl:ObjectProperty ; rdfs:domain :Person ; rdfs:range :Person ; a owl:SymmetricProperty .~n', []),

    % ancestor is transitive, parent is its subproperty
    format(':hasAncestor a owl:ObjectProperty ; rdfs:domain :Person ; rdfs:range :Person ; a owl:TransitiveProperty .~n', []),
    format(':hasParent rdfs:subPropertyOf :hasAncestor .~n', []),

    % sibling/brother/sister (просто свойства; “настоящую” логику лучше SWRL)
    format(':hasSibling a owl:ObjectProperty ; rdfs:domain :Person ; rdfs:range :Person ; a owl:SymmetricProperty .~n', []),
    format(':hasBrother a owl:ObjectProperty ; rdfs:subPropertyOf :hasSibling ; rdfs:domain :Person ; rdfs:range :Male .~n', []),
    format(':hasSister a owl:ObjectProperty ; rdfs:subPropertyOf :hasSibling ; rdfs:domain :Person ; rdfs:range :Female .~n~n', []),

    % event links
    format(':hasSubject a owl:ObjectProperty ; rdfs:domain :Event ; rdfs:range :Person .~n', []),
    format(':hasParticipant a owl:ObjectProperty ; rdfs:domain :Event ; rdfs:range :Person .~n~n', []),

    format(':hasGrandparent a owl:ObjectProperty ; rdfs:domain :Person ; rdfs:range :Person ; owl:propertyChainAxiom ( :hasParent :hasParent ) .~n', []),
    format(':hasGreatGrandparent a owl:ObjectProperty ; rdfs:domain :Person ; rdfs:range :Person ; owl:propertyChainAxiom ( :hasParent :hasParent :hasParent ) .~n~n', []).

ttl_people :-
    forall(person(Name, Fam, Gender),
      (
        P = person(Name, Fam, Gender),
        iri_person(P, IRI),
        ( Gender == male -> GClass = ':Male' ; GClass = ':Female' ),
        format(':~w a :Person, ~w ; :givenName "~w" ; :familyName "~w" .~n',
               [IRI, GClass, Name, Fam])
      )),
    nl.

ttl_births :-
    forall(birth(P, D, M, Y),
      (
        iri_person(P, PIRI),
        month_to_num(M, MN),
        iri_person(P, PID),
        atomic_list_concat([PID, Y, MN, D], '_', Suf),
        iri_event(prefix(birth), Suf, EIRI),
        format(':~w a :BirthEvent ; :hasSubject :~w ; :eventYear ~w ; :eventMonth ~w ; :eventDay ~w .~n',
               [EIRI, PIRI, Y, MN, D]),
        format(':~w :birthYear ~w .~n', [PIRI, Y])
      )),
    nl.

ttl_deaths :-
    forall(death(P, D, M, Y),
      (
        iri_person(P, PIRI),
        month_to_num(M, MN),
        iri_person(P, PID),
        atomic_list_concat([PID, Y, MN, D], '_', Suf),
        iri_event(prefix(death), Suf, EIRI),
        format(':~w a :DeathEvent ; :hasSubject :~w ; :eventYear ~w ; :eventMonth ~w ; :eventDay ~w .~n',
               [EIRI, PIRI, Y, MN, D]),
        format(':~w :deathYear ~w .~n', [PIRI, Y])
      )),
    nl.

ttl_parents :-
    forall(parent(Par, Child),
      (
        iri_person(Child, CIRI),
        iri_person(Par,  PIRI),
        format(':~w :hasParent :~w .~n', [CIRI, PIRI])
      )),
    nl.

ttl_marriages :-
    forall(marriage(A, B, D, M, Y),
      (
        iri_person(A, AIRI),
        iri_person(B, BIRI),
        month_to_num(M, MN),
        iri_person(A, AID),
        iri_person(B, BID),
        atomic_list_concat([AID, BID, Y, MN, D], '_', Suf),
        iri_event(prefix(marriage), Suf, EIRI),
        format(':~w a :MarriageEvent ; :hasParticipant :~w, :~w ; :eventYear ~w ; :eventMonth ~w ; :eventDay ~w .~n',
               [EIRI, AIRI, BIRI, Y, MN, D]),
        format(':~w :hasSpouse :~w .~n', [AIRI, BIRI])
      )),
    nl.

ttl_divorces :-
    forall(divorce(A, B, D, M, Y),
      (
        iri_person(A, AIRI),
        iri_person(B, BIRI),
        month_to_num(M, MN),
        iri_person(A, AID),
        iri_person(B, BID),
        atomic_list_concat([AID, BID, Y, MN, D], '_', Suf),
        iri_event(prefix(divorce), Suf, EIRI),
        format(':~w a :DivorceEvent ; :hasParticipant :~w, :~w ; :eventYear ~w ; :eventMonth ~w ; :eventDay ~w .~n',
               [EIRI, AIRI, BIRI, Y, MN, D])
      )),
    nl.


export_owl_ttl(File) :-
    tell(File),
    ttl_header,
    ttl_schema,
    ttl_people,
    ttl_births,
    ttl_deaths,
    ttl_parents,
    ttl_marriages,
    ttl_divorces,
    told.
