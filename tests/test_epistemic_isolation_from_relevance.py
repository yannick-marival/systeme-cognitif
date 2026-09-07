"""La pertinence lexicale ne doit jamais devenir une mesure de force epistemique.

    PERTINENCE          ce contenu semble concerner le probleme
    PREUVE              ce contenu apporte une information exploitable
    FORCE EPISTEMIQUE   a quel point cette information peut etre tenue pour etablie

L'audit de la Phase 21 a montre qu'aucune contamination n'existe : la
magnitude de `relevance_score` n'a aucun effet sur EPISTEMIC_STRENGTH. Mais
il a aussi montre qu'une reintroduction passerait inapercue -- ponderer
EVIDENCE par la pertinence moyenne survivait aux 417 tests existants.

Ces tests ferment cette porte. Ils passent par le chemin REEL
(evidence_quality_gate.evaluate), pas par une reconstruction.

Ce qui reste legitime et n'est donc PAS interdit ici : la pertinence
DECIDE QUELS elements sont examines (porte binaire ligne 83). Compter une
preuve hors sujet dans la corroboration serait le vrai defaut. Ce que ces
tests interdisent, c'est que le DEGRE de pertinence pondere quoi que ce
soit une fois la porte franchie.
"""
import copy

import pytest

from agents.evidence_engine import MIN_RELEVANCE, MIN_SHARED_CONTENT_WORDS, relevance
from agents.evidence_quality_gate import (
    EPISTEMIC_COMPONENTS,
    RELEVANCE_FLOOR,
    evaluate,
)


def item(article_id, *, relevance_score, source_type="independent", family=None,
         platform="reddit", evidence_type="DOULEUR", date="2026-09-01", quality=0.9):
    return {
        "evidence_id": "ev_" + article_id,
        "source_article_id": article_id,
        "candidate_article_id": "cluster_test",
        "platform": platform,
        "evidence_type": evidence_type,
        "family_id": family or article_id,
        "date": date,
        "source_quality": quality,
        "source_type": source_type,
        "relevance_score": relevance_score,
        "shared_terms": ["report", "export"],
        "title": "t", "url": "https://x.example/" + article_id, "excerpt": "e",
    }


def evidence_set(score):
    """Un jeu qui franchit toutes les regles dures du Quality Gate, afin que
    les scores epistemiques soient reellement calcules et non court-circuites."""
    return [
        item("a1", relevance_score=score, family="f1", platform="reddit", evidence_type="DOULEUR"),
        item("a2", relevance_score=score, family="f2", platform="github", evidence_type="BESOIN"),
        item("a3", relevance_score=score, family="f3", platform="forum", evidence_type="COMMERCIALE"),
        item("a4", relevance_score=score, family="f4", platform="hackernews", evidence_type="DOULEUR"),
    ]


ABOVE_FLOOR = [RELEVANCE_FLOOR, 0.2, 0.35, 0.5, 0.75, 0.99, 1.0]


# --- L'invariant central ----------------------------------------------------

@pytest.mark.parametrize("score", ABOVE_FLOOR)
def test_relevance_magnitude_never_changes_the_epistemic_strength(score):
    """Au-dessus du seuil, le DEGRE de pertinence ne pondere rien."""
    reference = evaluate("cluster_test", evidence_set(RELEVANCE_FLOOR))
    measured = evaluate("cluster_test", evidence_set(score))

    assert measured.scores["EPISTEMIC_STRENGTH"] == reference.scores["EPISTEMIC_STRENGTH"]


@pytest.mark.parametrize("score", ABOVE_FLOOR)
def test_relevance_magnitude_never_changes_any_epistemic_component(score):
    """Le test precedent seul laisserait passer deux composantes qui se
    compensent. On verifie chacune des quatre."""
    reference = evaluate("cluster_test", evidence_set(RELEVANCE_FLOOR)).scores
    measured = evaluate("cluster_test", evidence_set(score)).scores

    for component in EPISTEMIC_COMPONENTS:
        assert measured[component] == reference[component], component


@pytest.mark.parametrize("score", ABOVE_FLOOR)
def test_relevance_magnitude_never_changes_the_gate_status(score):
    """Ni le statut, ni donc la retention en aval."""
    reference = evaluate("cluster_test", evidence_set(RELEVANCE_FLOOR))
    measured = evaluate("cluster_test", evidence_set(score))

    assert measured.status == reference.status
    assert measured.relevant_evidence_count == reference.relevant_evidence_count
    assert measured.independent_evidence_count == reference.independent_evidence_count


def test_epistemic_strength_is_monotone_in_nothing_related_to_relevance():
    """Comportemental : on balaie toute la plage utile d'un coup et on exige
    une valeur unique. Une ponderation, meme faible, produirait un ensemble
    de valeurs distinctes."""
    values = {evaluate("cluster_test", evidence_set(s)).scores["EPISTEMIC_STRENGTH"]
              for s in ABOVE_FLOOR}

    assert len(values) == 1, (
        "EPISTEMIC_STRENGTH varie avec la pertinence : {}".format(sorted(values)))


# --- La porte binaire reste legitime, et reste binaire ---------------------

def test_below_the_floor_evidence_is_excluded_not_downweighted():
    """La pertinence a le droit de decider CE QUI est examine. Elle n'a pas
    le droit de doser. On verifie que la transition est franche."""
    just_below = evaluate("cluster_test", evidence_set(RELEVANCE_FLOOR - 0.001))
    at_floor = evaluate("cluster_test", evidence_set(RELEVANCE_FLOOR))

    assert just_below.relevant_evidence_count == 0
    assert at_floor.relevant_evidence_count == 4
    assert just_below.scores["EPISTEMIC_STRENGTH"] == 0.0
    assert at_floor.scores["EPISTEMIC_STRENGTH"] > 0.0


def test_direct_evidence_bypasses_the_floor_by_contract():
    """Un membre du cluster est examine quel que soit son score : il EST le
    sujet. C'est pourquoi relevance_score=1.0 lui est attribue en dur dans
    evidence_engine -- un marqueur d'identite, jamais une mesure."""
    zeroed = [dict(e, source_type="direct", relevance_score=0.0) for e in evidence_set(0.5)]
    assert evaluate("cluster_test", zeroed).relevant_evidence_count == 4


def test_the_epistemic_components_are_the_only_ones_averaged():
    """Aucune composante business ne doit rejoindre la force epistemique --
    invariant du chapitre 11.5, reverifie ici parce que cette phase touche
    au meme calcul."""
    assessment = evaluate("cluster_test", evidence_set(0.5))
    expected = round(sum(assessment.scores[k] for k in EPISTEMIC_COMPONENTS)
                     / len(EPISTEMIC_COMPONENTS), 1)

    assert assessment.scores["EPISTEMIC_STRENGTH"] == expected
    assert set(EPISTEMIC_COMPONENTS) == {"EVIDENCE", "INDEPENDENCE",
                                         "SOURCE_QUALITY", "FRESHNESS"}


# --- La pertinence elle-meme est inchangee (etape 11) ----------------------

def test_relevance_thresholds_are_unchanged():
    assert MIN_RELEVANCE == 0.12
    assert MIN_SHARED_CONTENT_WORDS == 2
    assert RELEVANCE_FLOOR == 0.12


@pytest.mark.parametrize("a,b,expected_score,expected_shared", [
    # cas pertinent
    ({"title": "automated financial report exports", "text": ""},
     {"title": "automated financial report exports", "text": ""}, 1.0, 4),
    # cas non pertinent
    ({"title": "automated financial report exports", "text": ""},
     {"title": "ten facts about cats", "text": ""}, 0.0, 0),
])
def test_relevance_produces_exactly_the_same_results_as_before(a, b, expected_score, expected_shared):
    score, shared = relevance(a, b)
    assert score == expected_score
    assert len(shared) == expected_shared


def test_relevance_is_symmetric_and_bounded():
    a = {"title": "manually compiling financial reports in spreadsheets", "text": ""}
    b = {"title": "automated financial report export tool", "text": ""}

    score, shared = relevance(a, b)
    assert relevance(b, a) == (score, shared)
    assert 0.0 <= score <= 1.0
    assert len(shared) >= MIN_SHARED_CONTENT_WORDS


def test_two_shared_words_at_the_boundary_behave_as_documented():
    """Cas adversarial deja couvert par les phases precedentes : une source
    courte hors sujet passe le seuil lexical. Comportement INCHANGE par
    cette phase -- ce test le fige plutot que de le masquer."""
    problem = {"title": ("Users keep asking for automated financial report exports because "
                         "manually compiling reports in spreadsheets is too time-consuming."),
               "text": ""}
    misleading = {"title": "Financial reports matter",
                  "text": "Financial reports are important for firms."}

    score, shared = relevance(problem, misleading)
    assert len(shared) == 2
    assert score >= MIN_RELEVANCE
