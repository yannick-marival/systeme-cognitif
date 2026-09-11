import json

import pytest

from agents.evidence_update import (
    CONFLICTING_EVIDENCE,
    HIGH,
    INSUFFICIENT_INDEPENDENCE,
    LOW,
    NO_ADMISSIBLE_EVIDENCE,
    NO_EVIDENCE,
    NO_UPDATE,
    REFUTED,
    REJECT_NOT_INFORMATIVE,
    REJECT_NOT_RELEVANT,
    SUPPORTED,
    UNKNOWN,
    UPDATE,
    EvidenceUpdate,
    apply_update,
    load_knowledge_state,
    render,
    save_knowledge_state,
    update_knowledge_state,
)
from agents.research_engine import (
    CLAIM_NOT_SUPPORTED,
    CLAIM_SUPPORTED,
    EVIDENCE_EXTRACTED,
    SOURCE_FOUND,
    SOURCE_RELEVANT,
)

# Texte de reference = le SUJET, dans la langue des sources -- tel que la
# vraie chaine le produit (enonce du probleme extrait verbatim d'articles
# reels), et non un libelle descriptif francais d'un module.
CLAIM = "companies compile financial reports manually in spreadsheets"


def finding(url, excerpt=None, status=CLAIM_SUPPORTED, stance=None, title="", source_type="blog"):
    item = {
        "question_id": "Q001", "query": "financial report manual spreadsheet",
        "evidence_type": "USER_BEHAVIOR", "source": source_type, "url": url,
        "title": title, "publication_date": "2026-08-01",
        "retrieved_at": "2026-09-05T10:00:00+00:00", "source_type": source_type,
        "status": status, "excerpt": excerpt, "claim": "un claim", "confidence": 0.5,
        "matched_markers": ["manually"],
    }
    if stance:
        item["stance"] = stance
    return item


GOOD_EXCERPT_A = "Our finance team compiles financial reports manually in spreadsheets every month."
GOOD_EXCERPT_B = "Accountants still assemble these financial reports by hand in spreadsheet files."


# --- Tests 1 a 5 : rien de moins que CLAIM_SUPPORTED ne fait bouger l'etat ----

def test_1_no_finding_stays_unknown():
    update = update_knowledge_state("Q001", [], CLAIM)
    assert update.new_state == UNKNOWN
    assert update.decision == NO_UPDATE
    assert update.reason == NO_EVIDENCE


@pytest.mark.parametrize("status", [SOURCE_FOUND, SOURCE_RELEVANT, EVIDENCE_EXTRACTED, CLAIM_NOT_SUPPORTED])
def test_2_to_5_local_research_statuses_never_move_the_knowledge_state(status):
    """SOURCE_FOUND / SOURCE_RELEVANT / EVIDENCE_EXTRACTED / CLAIM_NOT_SUPPORTED
    sont des observations locales, jamais un etat de connaissance."""
    findings = [finding("https://a.example/1", GOOD_EXCERPT_A, status=status),
                finding("https://b.example/2", GOOD_EXCERPT_B, status=status)]
    update = update_knowledge_state("Q001", findings, CLAIM)

    assert update.new_state == UNKNOWN
    assert update.decision == NO_UPDATE
    assert update.reason == NO_ADMISSIBLE_EVIDENCE


# --- Test 6 : LE test anti-hallucination central -----------------------------

def test_6_shared_word_without_context_is_not_relevance():
    """Reproduction exacte du faux positif du chapitre 8 : une source
    Kubernetes acceptee comme preuve parce qu'elle contient "pricing"."""
    kubernetes_claim = "financial reporting software has problematic pricing"
    findings = [
        finding("https://k8s.example/1",
                "Kubernetes pricing tiers are configured directly in the manifests.",
                title="Kubernetes pricing tiers"),
        finding("https://k8s2.example/2",
                "Pricing tiers for the cluster autoscaler are documented here.",
                title="Cluster pricing"),
    ]
    update = update_knowledge_state("Q001", findings, kubernetes_claim)

    assert update.new_state != SUPPORTED
    assert update.new_state == UNKNOWN
    assert any(r.reason == REJECT_NOT_RELEVANT for r in update.rejected_findings)


# --- Test 7 : extrait techniquement verbatim mais vide d'information ---------

def test_7_uninformative_excerpt_is_not_evidence():
    findings = [
        finding("https://a.example/1", "FinReport pricing.", title="FinReport pricing"),
        finding("https://b.example/2", "FinReport pricing.", title="FinReport pricing"),
    ]
    update = update_knowledge_state("Q001", findings, CLAIM)

    assert update.new_state == UNKNOWN
    assert all(r.reason in (REJECT_NOT_RELEVANT, REJECT_NOT_INFORMATIVE)
               for r in update.rejected_findings)


# --- Test 8 : une seule preuve ne suffit pas ---------------------------------

def test_8_a_single_admissible_source_is_not_enough():
    update = update_knowledge_state("Q001", [finding("https://a.example/1", GOOD_EXCERPT_A)], CLAIM)

    assert update.new_state == UNKNOWN
    assert update.reason == INSUFFICIENT_INDEPENDENCE
    assert update.independent_supporting_sources == 1
    assert update.confidence == LOW


# --- Test 9 : deux preuves pertinentes et independantes ----------------------

def test_9_two_relevant_independent_sources_support_the_claim():
    findings = [finding("https://a.example/1", GOOD_EXCERPT_A),
                finding("https://b.example/2", GOOD_EXCERPT_B)]
    update = update_knowledge_state("Q001", findings, CLAIM)

    assert update.new_state == SUPPORTED
    assert update.decision == UPDATE
    assert update.independent_supporting_sources == 2


# --- Test 10 : copies d'une meme information ---------------------------------

def test_10_copies_of_the_same_information_are_not_independent():
    findings = [
        finding("https://a.example/1", GOOD_EXCERPT_A),
        finding("https://a.example/2", GOOD_EXCERPT_A),  # meme domaine
        finding("https://a.example/3", GOOD_EXCERPT_A),
    ]
    update = update_knowledge_state("Q001", findings, CLAIM)

    assert update.independent_supporting_sources == 1
    assert update.new_state == UNKNOWN


def test_10c_a_verbatim_copy_across_two_sites_is_one_family():
    """Le meme texte republie ailleurs reste une seule information."""
    findings = [finding("https://a.example/1", GOOD_EXCERPT_A),
                finding("https://b.example/2", GOOD_EXCERPT_A)]
    update = update_knowledge_state("Q001", findings, CLAIM)

    assert update.independent_supporting_sources == 1
    assert update.new_state == UNKNOWN


def test_regression_paraphrases_from_distinct_sites_do_corroborate():
    """Defaut trouve en testant : la regle de similarite de texte (concue
    pour des articles entiers) fusionnait des extraits d'une phrase
    provenant de sites differents. Plus la corroboration etait franche,
    plus elle etait annulee."""
    findings = [
        finding("https://a.example/1",
                "Our finance team compiles financial reports manually in spreadsheets every month."),
        finding("https://b.example/2",
                "Accountants still compile these financial reports manually in spreadsheets."),
    ]
    update = update_knowledge_state("Q001", findings, CLAIM)

    assert update.independent_supporting_sources == 2
    assert update.new_state == SUPPORTED


def test_10b_same_url_producing_several_excerpts_counts_once():
    findings = [finding("https://a.example/1", GOOD_EXCERPT_A),
                finding("https://a.example/1", GOOD_EXCERPT_B)]
    update = update_knowledge_state("Q001", findings, CLAIM)

    assert update.independent_supporting_sources == 1
    assert any(r.reason == "duplicate_of_an_already_counted_url" for r in update.rejected_findings)


# --- Test 11 : conflit -------------------------------------------------------

def test_11_conflicting_evidence_yields_unknown_never_a_silent_winner():
    findings = [
        finding("https://a.example/1", GOOD_EXCERPT_A),
        finding("https://b.example/2", GOOD_EXCERPT_B),
        finding("https://c.example/3",
                "These financial reports are generated automatically, nobody compiles spreadsheets manually.",
                stance="refutes"),
        finding("https://d.example/4",
                "Financial reports here are produced automatically without manual spreadsheet work.",
                stance="refutes"),
    ]
    update = update_knowledge_state("Q001", findings, CLAIM)

    assert update.new_state == UNKNOWN
    assert update.reason == CONFLICTING_EVIDENCE
    assert update.independent_supporting_sources >= 1
    assert update.independent_refuting_sources >= 1
    assert update.confidence == LOW


# --- Test 12 : absence de preuve n'est JAMAIS une refutation -----------------

def test_12_absence_of_evidence_is_never_refutation():
    for findings in ([], [finding("https://a.example/1", GOOD_EXCERPT_A, status=CLAIM_NOT_SUPPORTED)]):
        update = update_knowledge_state("Q001", findings, CLAIM)
        assert update.new_state != REFUTED
        assert update.new_state == UNKNOWN


# --- Test 13 : refutation reelle ---------------------------------------------

def test_13_genuine_independent_refutation_refutes():
    findings = [
        finding("https://c.example/3",
                "These financial reports are generated automatically, nobody compiles spreadsheets manually.",
                stance="refutes"),
        finding("https://d.example/4",
                "Financial reports here are produced automatically without manual spreadsheet work.",
                stance="refutes"),
    ]
    update = update_knowledge_state("Q001", findings, CLAIM)

    assert update.new_state == REFUTED
    assert update.independent_refuting_sources == 2


# --- Tests 14 / 15 : transitions conservatrices ------------------------------

def test_14_supported_survives_an_insufficient_contradiction():
    findings = [finding("https://c.example/3",
                        "These financial reports are generated automatically, nobody compiles spreadsheets manually.",
                        stance="refutes")]
    update = update_knowledge_state("Q001", findings, CLAIM, previous_state=SUPPORTED)

    assert update.new_state == SUPPORTED
    assert update.decision == NO_UPDATE
    assert update.reason == INSUFFICIENT_INDEPENDENCE


def test_15_supported_falls_back_to_unknown_on_a_serious_conflict():
    findings = [
        finding("https://a.example/1", GOOD_EXCERPT_A),
        finding("https://c.example/3",
                "These financial reports are generated automatically, nobody compiles spreadsheets manually.",
                stance="refutes"),
    ]
    update = update_knowledge_state("Q001", findings, CLAIM, previous_state=SUPPORTED)

    assert update.new_state == UNKNOWN
    assert update.reason == CONFLICTING_EVIDENCE
    assert update.decision == UPDATE


# --- Confiance ---------------------------------------------------------------

def test_confidence_grows_only_with_independent_corroboration():
    two = update_knowledge_state("Q001", [
        finding("https://a.example/1", GOOD_EXCERPT_A),
        finding("https://b.example/2", GOOD_EXCERPT_B),
    ], CLAIM)
    three = update_knowledge_state("Q001", [
        finding("https://a.example/1", GOOD_EXCERPT_A, source_type="reddit"),
        finding("https://b.example/2", GOOD_EXCERPT_B, source_type="github"),
        finding("https://c.example/3",
                "Finance staff compile these financial reports manually in spreadsheets each quarter.",
                source_type="stackoverflow"),
    ], CLAIM)

    assert two.confidence in (LOW, "MEDIUM")
    assert three.confidence == HIGH


# --- Tracabilite et persistance ---------------------------------------------

def test_every_decision_explains_itself():
    update = update_knowledge_state("Q001", [
        finding("https://a.example/1", GOOD_EXCERPT_A),
        finding("https://b.example/2", GOOD_EXCERPT_B),
    ], CLAIM)

    assert update.reason
    assert update.notes
    assert update.updated_at
    for admitted in update.admitted_findings:
        assert admitted["url"] and admitted["excerpt"]


def test_history_is_appended_never_overwritten(tmp_path):
    path = tmp_path / "knowledge_state.json"
    state = {}

    first = update_knowledge_state("Q001", [finding("https://a.example/1", GOOD_EXCERPT_A)], CLAIM)
    state = apply_update(state, first)
    second = update_knowledge_state("Q001", [
        finding("https://a.example/1", GOOD_EXCERPT_A),
        finding("https://b.example/2", GOOD_EXCERPT_B),
    ], CLAIM, previous_state=state["Q001"]["state"])
    state = apply_update(state, second)

    save_knowledge_state(state, path)
    reloaded = load_knowledge_state(path)

    assert reloaded["Q001"]["state"] == SUPPORTED
    assert len(reloaded["Q001"]["history"]) == 2, "l'historique doit conserver les deux etapes"
    assert reloaded["Q001"]["history"][0]["new_state"] == UNKNOWN


def test_update_is_json_serializable():
    update = update_knowledge_state("Q001", [finding("https://a.example/1", GOOD_EXCERPT_A)], CLAIM)
    reloaded = json.loads(json.dumps(update.to_dict(), ensure_ascii=False))
    assert set(reloaded) >= {
        "question_id", "previous_state", "new_state", "decision", "reason",
        "confidence", "updated_at",
    }


def test_render_states_the_decision_and_its_reason():
    update = update_knowledge_state("Q001", [], CLAIM)
    text = render(update)
    assert "PREVIOUS STATE: UNKNOWN" in text
    assert "NEW STATE: UNKNOWN" in text
    assert "DECISION: NO_UPDATE" in text


def test_invalid_previous_state_is_rejected():
    with pytest.raises(ValueError):
        update_knowledge_state("Q001", [], CLAIM, previous_state="PROBABLY_TRUE")


# --- Test 16 : aucune modification des modules precedents --------------------

def test_audit_p0_two_opportunities_sharing_a_question_id_do_not_overwrite():
    """P0 demontre pendant l'audit 9.5 : les ids de question repartent a
    Q001 pour chaque opportunite. Sans cle composite, la connaissance de
    l'opportunite A etait ecrasee par celle de B et leurs historiques
    fusionnaient -- le systeme affirmait un etat sur le mauvais sujet."""
    state = {}

    a = update_knowledge_state(
        "Q001",
        [finding("https://a.example/1", GOOD_EXCERPT_A),
         finding("https://b.example/2", GOOD_EXCERPT_B)],
        CLAIM, opportunity_id="opp_A")
    state = apply_update(state, a)

    b = update_knowledge_state("Q001", [], "warehouse robots cold storage picking",
                               opportunity_id="opp_B")
    state = apply_update(state, b)

    assert len(state) == 2, "chaque opportunite doit avoir sa propre entree"
    assert state["opp_A:Q001"]["state"] == SUPPORTED
    assert state["opp_B:Q001"]["state"] == UNKNOWN
    assert len(state["opp_A:Q001"]["history"]) == 1
    assert len(state["opp_B:Q001"]["history"]) == 1


def test_state_key_falls_back_to_question_id_when_no_opportunity_given():
    update = update_knowledge_state("Q001", [], CLAIM)
    assert update.state_key == "Q001"


def test_regression_a_language_mismatch_is_diagnosed_not_disguised():
    """Defaut trouve en ecrivant ces tests : passer un libelle francais de
    module comme texte de reference rejette 100% des sources anglaises pour
    "non-pertinence". Le module doit signaler la panne mecanique plutot que
    de la presenter comme une conclusion epistemique."""
    french_label = "une source affiche un prix ou un abonnement pour ce type de solution"
    findings = [finding("https://a.example/1", GOOD_EXCERPT_A),
                finding("https://b.example/2", GOOD_EXCERPT_B)]
    update = update_knowledge_state("Q001", findings, french_label)

    assert update.new_state == UNKNOWN
    assert any("DIAGNOSTIC" in note for note in update.notes)


def test_16_previous_modules_are_untouched():
    """Chapitre 9 consomme les modules precedents, il ne les modifie pas."""
    import agents.evidence_engine as evidence_engine
    import agents.research_engine as research_engine

    # les fonctions reutilisees existent toujours avec leur semantique
    assert callable(evidence_engine.relevance)
    assert callable(evidence_engine.build_source_families)
    assert research_engine.CLAIM_SUPPORTED == "CLAIM_SUPPORTED"
    assert research_engine.CLAIM_NOT_SUPPORTED == "CLAIM_NOT_SUPPORTED"


def test_chapter_8_output_feeds_chapter_9_without_adaptation():
    """Une ResearchFinding reelle doit etre consommable telle quelle."""
    from agents.research_engine import ResearchFinding

    real = ResearchFinding(
        question_id="Q001", query="q", evidence_type="USER_BEHAVIOR", source="blog",
        url="https://a.example/1", title="t", publication_date="2026-08-01",
        retrieved_at="2026-09-05T10:00:00+00:00", source_type="blog",
        status=CLAIM_SUPPORTED, excerpt=GOOD_EXCERPT_A, claim="c", confidence=0.5,
    )
    update = update_knowledge_state("Q001", [real], CLAIM)
    assert update.findings_considered == 1
    assert update.independent_supporting_sources == 1
