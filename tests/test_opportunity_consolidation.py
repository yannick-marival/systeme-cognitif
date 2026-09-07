import json
from pathlib import Path

from agents.evidence_update import (
    CONFLICTING_EVIDENCE,
    REFUTED,
    SUPPORTED,
    UNKNOWN,
    update_knowledge_state,
)
from agents.experiment_validation import REFUTED as QUESTION_REFUTED
from agents.experiment_validation import UNVERIFIED, VERIFIED
from agents.opportunity_consolidation import (
    A_INVESTIGUER,
    INSUFFICIENT_EVIDENCE,
    KNOWLEDGE_TO_QUESTION_STATUS,
    NO_RESEARCH_PERFORMED,
    SOURCE_DUPLICATION,
    consolidate,
    render,
)

ROOT = Path(__file__).parent.parent
CLAIM = "companies compile financial reports manually in spreadsheets"

GOOD_A = "Our finance team compiles financial reports manually in spreadsheets every month."
GOOD_B = "Accountants still compile these financial reports manually in spreadsheets."
REFUTING = "These financial reports are generated automatically, nobody compiles spreadsheets manually."


def finding(url, excerpt, stance=None):
    item = {
        "url": url, "title": "t", "excerpt": excerpt, "status": "CLAIM_SUPPORTED",
        "source_type": "blog", "publication_date": "2026-08-01",
    }
    if stance:
        item["stance"] = stance
    return item


def opportunity_with(questions):
    return {
        "id": "opp_test",
        "problem": {"statement": "companies compile financial reports manually"},
        "investigation_plan": {"questions": questions},
    }


QUESTION = {"id": "Q001", "question": "Est-ce que le probleme existe ?",
            "related_unknown": "frequence reelle du probleme"}


# --- TEST 1 : une seule source faible ---------------------------------------

def test_1_a_single_weak_source_does_not_consolidate_into_a_strong_opportunity():
    update = update_knowledge_state("Q001", [finding("https://a.example/1", GOOD_A)], CLAIM)
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    assert result.claims[0].knowledge_state == UNKNOWN
    assert result.epistemic_state == UNKNOWN
    assert result.knowledge_summary[SUPPORTED] == 0


# --- TEST 2 : deux sources independantes ------------------------------------

def test_2_two_independent_relevant_sources_consolidate_correctly():
    update = update_knowledge_state(
        "Q001", [finding("https://a.example/1", GOOD_A), finding("https://b.example/2", GOOD_B)], CLAIM)
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    claim = result.claims[0]
    assert claim.knowledge_state == SUPPORTED
    assert claim.independent_supporting == 2
    assert len(claim.supporting_sources) == 2
    assert result.epistemic_state == SUPPORTED


# --- TEST 3 : meme famille ---------------------------------------------------

def test_3_two_urls_from_one_family_are_not_two_independent_proofs():
    update = update_knowledge_state(
        "Q001", [finding("https://a.example/1", GOOD_A), finding("https://a.example/2", GOOD_A)], CLAIM)
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    assert result.claims[0].independent_supporting == 1
    assert result.claims[0].knowledge_state == UNKNOWN


# --- TEST 4 : CLAIM_NOT_SUPPORTED -> UNKNOWN, jamais REFUTED ----------------

def test_4_claim_not_supported_consolidates_to_unknown_never_refuted():
    update = update_knowledge_state(
        "Q001", [finding("https://a.example/1", GOOD_A, )], "sujet totalement different sans rapport")
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    claim = result.claims[0]
    assert claim.knowledge_state == UNKNOWN
    assert claim.knowledge_state != REFUTED
    assert claim.question_status == UNVERIFIED, "ne pas trouver n'est pas refuter"
    assert INSUFFICIENT_EVIDENCE in claim.diagnostics


def test_4b_the_two_refuted_vocabularies_are_mapped_never_compared():
    """P2 de l'audit 9.5 : experiment_validation.REFUTED (statut de question)
    et evidence_update.REFUTED (etat de connaissance) partagent la chaine
    mais pas le sens."""
    assert KNOWLEDGE_TO_QUESTION_STATUS[UNKNOWN] == UNVERIFIED
    assert KNOWLEDGE_TO_QUESTION_STATUS[SUPPORTED] == VERIFIED
    assert KNOWLEDGE_TO_QUESTION_STATUS[REFUTED] == QUESTION_REFUTED
    assert UNKNOWN not in KNOWLEDGE_TO_QUESTION_STATUS.get(REFUTED, "")


# --- TEST 5 : refutation reelle ---------------------------------------------

def test_5_a_genuine_refutation_consolidates_to_refuted():
    update = update_knowledge_state("Q001", [
        finding("https://c.example/3", REFUTING, stance="refutes"),
        finding("https://d.example/4",
                "Financial reports here are produced automatically without manual spreadsheet work.",
                stance="refutes"),
    ], CLAIM)
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    assert result.claims[0].knowledge_state == REFUTED
    assert result.claims[0].question_status == QUESTION_REFUTED
    assert len(result.claims[0].refuting_sources) == 2


# --- TEST 6 : conflit --------------------------------------------------------

def test_6_support_plus_refutation_consolidates_to_unknown_not_majority_rule():
    update = update_knowledge_state("Q001", [
        finding("https://a.example/1", GOOD_A),
        finding("https://b.example/2", GOOD_B),
        finding("https://c.example/3", REFUTING, stance="refutes"),
    ], CLAIM)
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    assert result.claims[0].knowledge_state == UNKNOWN
    assert CONFLICTING_EVIDENCE in result.claims[0].diagnostics
    assert result.epistemic_state == UNKNOWN
    assert result.operational_status == A_INVESTIGUER
    # les deux ensembles de preuves sont conserves
    assert result.claims[0].supporting_sources and result.claims[0].refuting_sources


# --- TEST 7 : textes similaires, sources differentes -------------------------

def test_7_similar_text_from_different_sites_is_not_assumed_to_be_one_source():
    update = update_knowledge_state("Q001", [
        finding("https://a.example/1", GOOD_A),
        finding("https://b.example/2", GOOD_B),
    ], CLAIM)
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    assert result.independent_family_count == 2


# --- TEST 8 : meme contenu republie -----------------------------------------

def test_8_the_same_content_on_several_urls_collapses_into_one_family():
    update = update_knowledge_state("Q001", [
        finding("https://a.example/1", GOOD_A),
        finding("https://b.example/2", GOOD_A),  # copie verbatim
    ], CLAIM)
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    assert result.claims[0].independent_supporting == 1


# --- TEST 9 : mismatch linguistique -----------------------------------------

def test_9_a_language_mismatch_is_diagnosed_and_never_becomes_refuted():
    update = update_knowledge_state(
        "Q001", [finding("https://a.example/1", GOOD_A), finding("https://b.example/2", GOOD_B)],
        "une source affiche un prix ou un abonnement pour ce type de solution")
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    claim = result.claims[0]
    assert claim.knowledge_state == UNKNOWN
    assert claim.knowledge_state != REFUTED
    assert "UNASSESSABLE_COMPARISON" in claim.diagnostics


# --- TEST 10 : conservation des sources -------------------------------------

def test_10_consolidation_keeps_every_source_with_its_provenance():
    update = update_knowledge_state("Q001", [
        finding("https://a.example/1", GOOD_A), finding("https://b.example/2", GOOD_B)], CLAIM)
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    assert len(result.sources) == 2
    for source in result.sources:
        assert source["url"] and source["excerpt"] and source["source_type"]
        assert source["role"] in ("supports", "refutes")


# --- TEST 11 / 12 : absence de recherche, pas de force artificielle ---------

def test_11_a_question_never_researched_is_reported_as_such():
    result = consolidate(opportunity_with([QUESTION]), {})

    claim = result.claims[0]
    assert claim.knowledge_state == UNKNOWN
    assert NO_RESEARCH_PERFORMED in claim.diagnostics
    assert claim.supporting_sources == []


def test_12_an_opportunity_without_admissible_evidence_never_becomes_strong():
    result = consolidate(opportunity_with([QUESTION]), {})

    assert result.epistemic_state == UNKNOWN
    assert result.operational_status == A_INVESTIGUER
    assert any("n'invente pas" in note for note in result.notes)


def test_ignorance_is_a_reason_to_investigate_not_to_drop():
    """Etat epistemique et statut operationnel sont distincts."""
    result = consolidate(opportunity_with([QUESTION]), {})
    assert result.epistemic_state == UNKNOWN
    assert result.operational_status == A_INVESTIGUER


# --- TEST 13 : Apify traite comme n'importe quelle source -------------------

def test_13_an_apify_sourced_finding_consolidates_like_any_other():
    from agents.collectors.apify_collector import collect
    from tests.test_apify_collector import FORUM_ITEM, MockApifyClient

    article = collect(client=MockApifyClient([FORUM_ITEM]), actor_input={})[0]
    apify_finding = {
        "url": article["url"], "title": article["title"],
        "excerpt": "Our finance team compiles financial reports manually in spreadsheets every month.",
        "status": "CLAIM_SUPPORTED", "source_type": article["platform"],
        "publication_date": article["date"],
    }
    update = update_knowledge_state("Q001", [apify_finding, finding("https://b.example/2", GOOD_B)], CLAIM)
    result = consolidate(opportunity_with([QUESTION]), {"Q001": update})

    assert result.claims[0].knowledge_state == SUPPORTED
    assert any("example-forum.com" in s["url"] for s in result.claims[0].supporting_sources)


def test_13b_no_special_cognitive_branch_for_apify():
    from agents import opportunity_consolidation

    with open(opportunity_consolidation.__file__, encoding="utf-8") as handle:
        code = handle.read().lower()
    assert "apify" not in code, "aucune branche cognitive specifique a une source"


# --- TEST 14 : non-regression / contrat --------------------------------------

def test_14_consolidation_does_not_mutate_the_input_opportunity():
    opportunity = opportunity_with([QUESTION])
    before = json.dumps(opportunity, sort_keys=True)
    consolidate(opportunity, {})
    assert json.dumps(opportunity, sort_keys=True) == before


def test_consolidated_object_is_json_serializable():
    update = update_knowledge_state("Q001", [finding("https://a.example/1", GOOD_A)], CLAIM)
    payload = json.loads(json.dumps(consolidate(opportunity_with([QUESTION]),
                                                 {"Q001": update}).to_dict(), ensure_ascii=False))
    assert payload["opportunity_id"] == "opp_test"
    assert "claims" in payload and "source_families" in payload


def test_render_shows_sources_and_never_claims_more_than_known():
    update = update_knowledge_state("Q001", [finding("https://a.example/1", GOOD_A)], CLAIM)
    text = render(consolidate(opportunity_with([QUESTION]), {"Q001": update}))

    assert "ETAT EPISTEMIQUE" in text and "STATUT OPERATIONNEL" in text
    for banned in ("rentable", "forte demande", "opportunite certaine"):
        assert banned not in text.lower()


# --- Donnees reelles du repository ------------------------------------------

def test_real_repository_opportunity_can_be_consolidated():
    """Consolidation d'une opportunite reellement produite par le pipeline."""
    opportunities = json.loads((ROOT / "memory" / "opportunities.json").read_text(encoding="utf-8"))
    retained = [o for o in opportunities if o.get("investigation_plan")]
    assert retained, "le pipeline doit avoir produit au moins un plan"

    result = consolidate(retained[0], {})
    assert result.claims, "les questions du plan reel doivent devenir des claims"
    assert result.epistemic_state == UNKNOWN
    assert all(NO_RESEARCH_PERFORMED in c.diagnostics for c in result.claims)
