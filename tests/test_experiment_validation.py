import json
from pathlib import Path

from agents.business_analysis import analyse
from agents.evidence_engine import classify_evidence_type
from agents.experiment_validation import (
    BLOCKED,
    HIGH,
    INSUFFICIENT_DATA,
    MORE_EVIDENCE_REQUIRED,
    NO_CRITICAL_UNKNOWNS,
    NOT_ESTABLISHED,
    PARTIAL,
    UNVERIFIED,
    plan,
    render,
)
from agents.opportunity_engine import match_keywords
from agents.opportunity_validation import validate

ROOT = Path(__file__).parent.parent
COHERENT = ["a01", "a02", "a03", "a04", "a05", "a06", "a15", "a16"]
INCOHERENT = ["a07", "a08", "a09", "a10", "a11"]


def load_articles():
    return {a["id"]: a for a in json.loads((ROOT / "memory" / "articles.json").read_text(encoding="utf-8"))}


def build_evidence(article_ids, lookup):
    items = []
    for aid in article_ids:
        article = lookup[aid]
        blob = "{} {}".format(article["title"], article["text"])
        items.append({
            "source_article_id": aid, "platform": article["platform"],
            "evidence_type": classify_evidence_type(match_keywords(blob)),
            "family_id": aid, "date": article["date"], "source_quality": 0.8,
            "source_type": "direct", "relevance_score": 1.0,
        })
    return items


def build_plan(article_ids):
    lookup = load_articles()
    evidence = build_evidence(article_ids, lookup)
    validation = validate("c", evidence, lookup)
    dossier = analyse("opp_test", validation, evidence, lookup)
    return plan(dossier, validation), dossier, validation


# --- TEST 1 : UNKNOWN -> QUESTION -------------------------------------------

def test_unknowns_produce_traceable_questions():
    investigation, _, _ = build_plan(COHERENT)

    assert investigation.questions
    for question in investigation.questions:
        assert question.related_unknown or question.related_hypothesis, \
            "toute question doit pointer vers son origine"


# --- TEST 2 : HYPOTHESIS -> QUESTION ----------------------------------------

def test_hypotheses_produce_validation_questions():
    investigation, dossier, _ = build_plan(COHERENT)

    hypothesis_questions = [q for q in investigation.questions if q.related_hypothesis]
    assert hypothesis_questions, "les hypotheses du dossier doivent generer des questions"

    known_hypotheses = {h["model"] for h in dossier.monetization["hypotheses"]}
    known_hypotheses |= {h["claim"] for h in dossier.value["hypotheses"]}
    for question in hypothesis_questions:
        assert question.related_hypothesis in known_hypotheses


# --- TEST 3 : PRIORITY ------------------------------------------------------

def test_a_critical_unestablished_unknown_is_high_priority():
    investigation, _, _ = build_plan(COHERENT)

    market_size = [u for u in investigation.critical_unknowns if u.criterion_id == "MARKET_SIZE"]
    assert market_size, "la taille du marche doit etre suivie comme inconnue critique"
    assert market_size[0].coverage == NOT_ESTABLISHED
    assert market_size[0].priority == HIGH


def test_anecdotal_partial_evidence_does_not_defuse_a_critical_question():
    """Regression : deux temoignages de paiement (a15, a16) rétrogradaient
    la disposition a payer en MEDIUM, alors que le dossier declare lui-meme
    ignorer la disposition a payer "au-dela des cas anecdotiques".
    Sous le seuil de corroboration, la question reste HIGH."""
    investigation, _, _ = build_plan(COHERENT)

    wtp = [u for u in investigation.critical_unknowns if u.criterion_id == "WILLINGNESS_TO_PAY"]
    assert wtp and wtp[0].coverage == PARTIAL
    assert wtp[0].priority == HIGH
    assert wtp[0].partial_evidence, "l'element partiel doit rester cite"


def test_well_corroborated_partial_evidence_does_lower_the_priority():
    """A l'inverse, 8 temoignages independants sur la recurrence du probleme
    reduisent reellement l'incertitude : la question passe en MEDIUM."""
    investigation, _, _ = build_plan(COHERENT)

    frequency = [u for u in investigation.critical_unknowns if u.criterion_id == "PROBLEM_FREQUENCY"]
    assert frequency and frequency[0].coverage == PARTIAL
    assert frequency[0].priority == "MEDIUM"


def test_partial_coverage_never_becomes_established():
    """Aucun critere ne peut etre declare etabli : quelques temoignages web
    n'etablissent ni une taille de marche ni une frequence."""
    investigation, _, _ = build_plan(COHERENT)
    for unknown in investigation.critical_unknowns:
        assert unknown.coverage in (NOT_ESTABLISHED, PARTIAL)


# --- TEST 4 : TRACEABILITY --------------------------------------------------

def test_every_question_is_traceable_to_its_origin():
    investigation, dossier, _ = build_plan(COHERENT)

    for question in investigation.questions:
        assert question.source_type in (
            "DECISION_CRITERION", "BUSINESS_ANALYSIS_UNKNOWN", "BUSINESS_ANALYSIS_HYPOTHESIS",
        )
        assert question.reason, "chaque question doit expliquer pourquoi elle est posee"
        for article_id in question.source_articles:
            assert any(s["article_id"] == article_id for s in dossier.sources)


# --- TEST 5 : NO INVENTION --------------------------------------------------

def test_nothing_absent_from_the_dossier_appears_in_the_plan():
    investigation, dossier, _ = build_plan(COHERENT)

    known_hypotheses = {h["model"] for h in dossier.monetization["hypotheses"]}
    known_hypotheses |= {h["claim"] for h in dossier.value["hypotheses"]}
    for question in investigation.questions:
        if question.related_hypothesis:
            assert question.related_hypothesis in known_hypotheses

    # "ce que nous savons" ne doit contenir que des constats du dossier :
    # chaque ligne cite des sources qui existent reellement dans le dossier
    assert dossier.facts
    dossier_sources = {s["article_id"] for s in dossier.sources}
    assert investigation.what_we_know
    for known in investigation.what_we_know:
        assert known["type"] == "FACT"
        for article_id in known["source"].split(", "):
            assert article_id in dossier_sources

    # les faits du dossier restent tous presents, sans reecriture
    claims = {k["claim"] for k in investigation.what_we_know}
    for fact in dossier.facts:
        assert fact.claim in claims

    # aucun chiffre de marche fabrique
    text = render(investigation)
    import re
    assert not re.search(r"\b\d[\d\s.,]*\s*(?:millions?|milliards?|%|EUR|USD)\b", text)


def test_regression_a_declared_unknown_never_vanishes_silently():
    """Regression : "cout d'acquisition client" (question marketing) etait
    avale par le critere "cout de resolution" (question d'ingenierie) via un
    rapprochement sur les premiers mots, et disparaissait sans question."""
    investigation, dossier, _ = build_plan(COHERENT)

    assert "cout d'acquisition client" in dossier.unknowns
    covered = " ".join(
        (q.related_unknown or "") + " " + q.question for q in investigation.questions
    ).lower()
    assert "acquisition" in covered, "l'inconnue declaree doit produire sa propre question"


def test_regression_what_we_know_states_facts_about_the_world():
    """Regression : la section ne contenait que des meta-affirmations
    ("les preuves decrivent ce type de penibilite"), inutilisables."""
    investigation, _, _ = build_plan(COHERENT)

    claims = " ".join(k["claim"] for k in investigation.what_we_know).lower()
    assert "actuellement traite avec" in claims, "les contournements reels doivent apparaitre"
    assert "audience confrontee" in claims, "l'audience reelle doit apparaitre"


def test_no_verdict_vocabulary_is_ever_produced():
    investigation, _, _ = build_plan(COHERENT)
    text = render(investigation).lower()
    for banned in ("good idea", "bad idea", "profitable", "not profitable",
                   "build it", "do not build", "bonne idee"):
        assert banned not in text


# --- TEST 6 / 7 : BLOCAGES --------------------------------------------------

def test_incoherent_opportunity_is_blocked():
    investigation, _, validation = build_plan(INCOHERENT)

    assert validation.verdict == "INCOHERENT"
    assert investigation.status == BLOCKED
    assert investigation.questions == []
    assert investigation.critical_unknowns == []
    assert "not coherent" in investigation.reasons[0].lower()


def test_non_exploitable_dossier_is_blocked():
    lookup = load_articles()
    evidence = build_evidence(INCOHERENT, lookup)
    validation = validate("c", evidence, lookup)
    dossier = analyse("opp_test", validation, evidence, lookup)
    assert dossier.status == "NON_EXPLOITABLE"

    # meme sans passer la validation en argument, le dossier suffit a bloquer
    investigation = plan(dossier)
    assert investigation.status == BLOCKED
    assert investigation.questions == []


def test_blocked_plan_renders_plainly_without_business_conclusion():
    investigation, _, _ = build_plan(INCOHERENT)
    text = render(investigation)
    assert "BLOCKED" in text
    assert "CRITICAL UNKNOWNS" not in text


# --- TEST 8 : ABSENCE D'INCONNUES / DE DONNEES ------------------------------

def test_a_dossier_without_facts_yields_insufficient_data_not_invented_questions():
    empty_dossier = {
        "opportunity_id": "opp_empty", "status": "ANALYSABLE",
        "problem": {"statement": "un probleme", "source": "a01", "confidence": "low"},
        "audience": {"identified": [], "unknown": [], "confidence": "unknown"},
        "current_workarounds": [], "value": {"facts": [], "hypotheses": [], "quantified_value": "unknown"},
        "commercial_signals": [], "existing_solutions": [],
        "monetization": {"hypotheses": [], "evidence": [], "confidence": "unknown"},
        "facts": [], "hypotheses": [], "unknowns": [], "limitations": [],
        "sources": [], "confidence": "unknown", "reasons": [],
    }
    investigation = plan(empty_dossier)

    assert investigation.status == INSUFFICIENT_DATA
    assert investigation.questions == []


def test_no_critical_unknown_is_reported_explicitly():
    """Si aucun critere critique n'est suivi, le systeme le dit au lieu de
    fabriquer des questions."""
    from agents import experiment_validation

    original = experiment_validation.DECISION_CRITERIA
    try:
        experiment_validation.DECISION_CRITERIA = tuple(
            c for c in original if not c.critical
        )
        investigation, _, _ = build_plan(COHERENT)
        assert NO_CRITICAL_UNKNOWNS in investigation.notes
        assert investigation.critical_unknowns == []
    finally:
        experiment_validation.DECISION_CRITERIA = original


# --- TEST 9 : SERIALISATION -------------------------------------------------

def test_plan_is_json_serializable():
    investigation, _, _ = build_plan(COHERENT)
    payload = json.dumps(investigation.to_dict(), ensure_ascii=False)
    reloaded = json.loads(payload)

    assert reloaded["opportunity_id"] == "opp_test"
    assert reloaded["questions"]
    assert set(reloaded["questions"][0]) >= {
        "id", "question", "source_type", "related_unknown", "related_hypothesis",
        "priority", "evidence_required", "reason", "status",
    }


def test_all_questions_start_unverified_and_status_reflects_them():
    investigation, _, _ = build_plan(COHERENT)

    assert all(q.status == UNVERIFIED for q in investigation.questions)
    assert investigation.status == MORE_EVIDENCE_REQUIRED


def test_investigation_steps_are_ordered_by_priority():
    investigation, _, _ = build_plan(COHERENT)
    priorities = [q.priority for q in investigation.investigation_steps()]
    rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    assert priorities == sorted(priorities, key=lambda p: rank[p])


# --- TEST 10 : BOUT EN BOUT -------------------------------------------------

def test_end_to_end_chain_preserves_information_without_transformation():
    """articles -> Evidence -> Quality Gate -> Validation -> Business Analysis
    -> Experiment Validation."""
    from agents.evidence_quality_gate import evaluate

    lookup = load_articles()
    evidence = build_evidence(COHERENT, lookup)

    gate = evaluate("real", evidence)
    validation = validate("real", evidence, lookup)
    dossier = analyse("opp_real", validation, evidence, lookup)
    investigation = plan(dossier, validation)

    assert gate.status not in ("BRUIT", "REJETEE")
    assert validation.verdict == "COHERENT"
    assert dossier.status == "ANALYSABLE"
    assert investigation.status == MORE_EVIDENCE_REQUIRED

    # l'enonce du probleme traverse la chaine sans etre reecrit
    assert investigation.problem_statement == dossier.problem["statement"]
    assert dossier.problem["statement"] == validation.problem_statement

    # les inconnues du dossier sont conservees telles quelles
    assert investigation.what_we_dont_know == dossier.unknowns


def test_end_to_end_an_incoherent_cluster_never_reaches_an_investigation_plan():
    from agents.evidence_quality_gate import evaluate

    lookup = load_articles()
    evidence = build_evidence(INCOHERENT, lookup)
    for item, platform in zip(evidence, ["reddit", "forum", "github", "stackoverflow", "customer_review"]):
        item["platform"] = platform

    gate = evaluate("fake", evidence)
    assert gate.status not in ("A_SURVEILLER", "BRUIT", "REJETEE"), \
        "precondition : le Quality Gate seul laisse passer ce faux cluster"

    validation = validate("fake", evidence, lookup)
    dossier = analyse("opp_fake", validation, evidence, lookup)
    investigation = plan(dossier, validation)

    assert investigation.status == BLOCKED
