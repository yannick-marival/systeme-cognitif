"""Chapter 10.5 -- transition audit.

These tests do not add business scoring. They LOCK the boundary between
what the system knows and what an opportunity might be worth, so that
Chapter 11 cannot quietly inherit a confusion.

The central invariant:

    a well-documented opportunity is not necessarily attractive
    an attractive-looking opportunity is not necessarily proven

Two demonstrated findings are pinned here so they cannot be forgotten:
one confusion that IS present in the aggregate score, and the protections
that genuinely hold.
"""
import json
from pathlib import Path

from agents.evidence_quality_gate import evaluate
from agents.evidence_update import (
    REFUTED,
    SUPPORTED,
    UNKNOWN,
    independent_families,
    update_knowledge_state,
)
from agents.opportunity_consolidation import A_INVESTIGUER, consolidate

ROOT = Path(__file__).parent.parent

EPISTEMIC_SCORES = {"EVIDENCE", "INDEPENDENCE", "SOURCE_QUALITY", "FRESHNESS"}
BUSINESS_SCORES = {"PAIN", "DEMAND", "COMMERCIAL"}


def evidence(count, families=None, platforms=None, evidence_type="DOULEUR", quality=0.85):
    families = families or ["f{}".format(i) for i in range(count)]
    platforms = platforms or ["reddit", "forum", "github", "stackoverflow",
                              "customer_review", "blog", "article", "newsletter"][:count]
    return [{
        "source_article_id": "x{}".format(i), "platform": platforms[i],
        "family_id": families[i], "date": "2026-08-25", "source_quality": quality,
        "source_type": "direct", "relevance_score": 1.0, "evidence_type": evidence_type,
    } for i in range(count)]


# --- Test 1 : preuve forte != business fort ---------------------------------

def test_1_epistemic_and_business_components_are_separately_readable():
    """Les deux familles de scores existent separement et restent lisibles
    independamment : c'est ce qui permettra au Chapitre 11 de ne consommer
    que la dimension business."""
    result = evaluate("t", evidence(5))

    assert EPISTEMIC_SCORES.issubset(result.scores)
    assert BUSINESS_SCORES.issubset(result.scores)
    assert EPISTEMIC_SCORES.isdisjoint(BUSINESS_SCORES)


def test_1b_KNOWN_COUPLING_more_evidence_alone_raises_the_aggregate_score():
    """P0 documente, PAS corrige ici : le score agrege `OPPORTUNITY` melange
    les deux familles (50% epistemique). Ajouter des sources sans aucune
    information business nouvelle fait monter le score -- mesure 64.1 -> 75.1,
    et 75 est le seuil d'OPPORTUNITE_FORTE.

    Ce test fige le comportement actuel pour que le Chapitre 11 ne
    l'herite pas sans le voir. Il devra etre mis a jour le jour ou la
    separation sera faite.
    """
    low = evaluate("t", evidence(3))
    high = evaluate("t", evidence(8))

    # aucune information business nouvelle
    for score in BUSINESS_SCORES:
        assert low.scores[score] == high.scores[score]

    # et pourtant l'agregat monte
    assert high.scores["OPPORTUNITY"] > low.scores["OPPORTUNITY"]


# --- Test 2 : absence de preuve != business faible --------------------------

def test_2_absence_of_evidence_does_not_erase_the_observed_pain():
    """Une seule source : la connaissance est insuffisante, mais la douleur
    OBSERVEE n'est pas ramenee a zero. Le Chapitre 11 doit pouvoir lire
    PAIN sans que l'ignorance l'ait ecrase."""
    result = evaluate("t", evidence(1, ["f1"], ["reddit"]))

    assert result.scores["PAIN"] == 100.0
    assert result.status == "A_SURVEILLER"


def test_2b_unknown_knowledge_is_not_a_business_verdict():
    """UNKNOWN cote connaissance ne doit jamais signifier "sans valeur"."""
    opportunity = {"id": "opp_x", "problem": {"statement": "un probleme"},
                   "investigation_plan": {"questions": [{"id": "Q001", "question": "q?"}]}}
    result = consolidate(opportunity, {})

    assert result.epistemic_state == UNKNOWN
    assert result.operational_status == A_INVESTIGUER, "l'ignorance appelle l'investigation"
    assert not hasattr(result, "business_score"), "aucun score business n'existe encore"


# --- Test 3 : conflit != rejet ----------------------------------------------

def test_3_a_conflict_is_never_turned_into_a_rejection():
    findings = [
        {"url": "https://a.example/1", "excerpt": "Our finance team compiles financial reports manually in spreadsheets every month.",
         "status": "CLAIM_SUPPORTED", "source_type": "blog", "title": "a"},
        {"url": "https://c.example/3", "excerpt": "These financial reports are generated automatically, nobody compiles spreadsheets manually.",
         "status": "CLAIM_SUPPORTED", "stance": "refutes", "source_type": "blog", "title": "c"},
    ]
    update = update_knowledge_state(
        "Q001", findings, "companies compile financial reports manually in spreadsheets")
    result = consolidate(
        {"id": "opp_x", "problem": {}, "investigation_plan": {"questions": [{"id": "Q001", "question": "q?"}]}},
        {"Q001": update})

    assert result.epistemic_state == UNKNOWN
    assert result.operational_status == A_INVESTIGUER
    assert result.operational_status != "REJETEE"
    # les deux camps sont conserves
    claim = result.claims[0]
    assert claim.supporting_sources and claim.refuting_sources


# --- Test 4 / 5 : quantite != valeur, independance conservee ----------------

def test_4_multiplying_copies_does_not_improve_qualification():
    unique = evaluate("t", evidence(6))
    copies = evaluate("t", evidence(6, families=["f1"] * 6))

    assert copies.scores["OPPORTUNITY"] < unique.scores["OPPORTUNITY"]
    assert copies.independent_evidence_count == 1
    assert copies.status == "A_SURVEILLER"


def test_5_one_source_republished_stays_one_independent_proof():
    same_text = "Our finance team compiles financial reports manually in spreadsheets."
    families = independent_families([
        {"url": "https://a.example/1", "excerpt": same_text},
        {"url": "https://b.example/2", "excerpt": same_text},
    ])
    assert len(set(families.values())) == 1


def test_5b_independence_granularity_did_not_regress():
    """Deux sites differents avec des formulations differentes restent deux
    preuves independantes : le piege de granularite du Chapitre 9 ne doit
    pas revenir."""
    families = independent_families([
        {"url": "https://a.example/1",
         "excerpt": "Our finance team compiles financial reports manually in spreadsheets every month."},
        {"url": "https://b.example/2",
         "excerpt": "Accountants still compile these financial reports manually in spreadsheets."},
    ])
    assert len(set(families.values())) == 2


# --- Test 6 : provenance intacte apres consolidation ------------------------

def test_6_provenance_survives_consolidation():
    findings = [
        {"url": "https://a.example/1", "title": "Titre A", "source_type": "forum",
         "publication_date": "2026-08-01", "status": "CLAIM_SUPPORTED",
         "excerpt": "Our finance team compiles financial reports manually in spreadsheets every month."},
        {"url": "https://b.example/2", "title": "Titre B", "source_type": "reddit",
         "publication_date": "2026-08-02", "status": "CLAIM_SUPPORTED",
         "excerpt": "Accountants still compile these financial reports manually in spreadsheets."},
    ]
    update = update_knowledge_state(
        "Q001", findings, "companies compile financial reports manually in spreadsheets")
    result = consolidate(
        {"id": "opp_x", "problem": {}, "investigation_plan": {"questions": [{"id": "Q001", "question": "q?"}]}},
        {"Q001": update})

    assert result.claims[0].knowledge_state == SUPPORTED
    for source in result.sources:
        assert source["url"] and source["title"] and source["excerpt"]
        assert source["source_type"], "le type de source doit survivre a la consolidation"
        assert source["date"], "la date doit survivre a la consolidation"
        assert source["role"] in ("supports", "refutes")


# --- Invariants epistemiques -------------------------------------------------

def test_claim_not_supported_never_becomes_refuted_anywhere_in_the_chain():
    update = update_knowledge_state(
        "Q001",
        [{"url": "https://a.example/1", "excerpt": "totally unrelated content about gardening tools",
          "status": "CLAIM_SUPPORTED", "source_type": "blog", "title": "x"}],
        "companies compile financial reports manually in spreadsheets")
    result = consolidate(
        {"id": "opp_x", "problem": {}, "investigation_plan": {"questions": [{"id": "Q001", "question": "q?"}]}},
        {"Q001": update})

    assert update.new_state == UNKNOWN
    assert result.claims[0].knowledge_state != REFUTED
    assert result.epistemic_state != REFUTED


def test_no_business_score_exists_yet_anywhere():
    """Garde-fou : le Chapitre 11 n'a pas encore commence."""
    forbidden = ("business_score", "BusinessScore", "OpportunityRanker", "attractiveness")
    for path in (ROOT / "agents").glob("*.py"):
        code = path.read_text(encoding="utf-8")
        for token in forbidden:
            assert token not in code, "{} apparait dans {}".format(token, path.name)
