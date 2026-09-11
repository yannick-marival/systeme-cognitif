import json
from pathlib import Path

from agents.business_analysis import FACT, HYPOTHESIS, UNKNOWN, analyse, render
from agents.evidence_engine import classify_evidence_type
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
            "source_article_id": aid,
            "platform": article["platform"],
            "evidence_type": classify_evidence_type(match_keywords(blob)),
            "family_id": aid,
            "date": article["date"],
            "source_quality": 0.8,
            "source_type": "direct",
            "relevance_score": 1.0,
        })
    return items


def analyse_case(article_ids):
    lookup = load_articles()
    evidence = build_evidence(article_ids, lookup)
    validation = validate("c", evidence, lookup)
    return analyse("opp_test", validation, evidence, lookup), lookup


# --- Cas 1 : opportunite coherente ------------------------------------------

def test_coherent_opportunity_produces_a_complete_dossier():
    dossier, _ = analyse_case(COHERENT)

    assert dossier.status == "ANALYSABLE"
    assert dossier.problem["statement"]
    assert dossier.problem["origin"] == "opportunity_validation"
    assert dossier.facts, "des faits observables doivent etre extraits"
    assert dossier.hypotheses, "des hypotheses doivent etre formulees"
    assert dossier.unknowns, "le systeme doit declarer ce qu'il ignore"
    assert dossier.sources, "les sources doivent etre conservees"


def test_problem_statement_is_reused_from_validation_not_reinvented():
    lookup = load_articles()
    evidence = build_evidence(COHERENT, lookup)
    validation = validate("c", evidence, lookup)
    dossier = analyse("opp_test", validation, evidence, lookup)

    assert dossier.problem["statement"] == validation.problem_statement
    assert dossier.problem["source"] == validation.problem_statement_source_id


# --- Cas 2 : consultant = workaround, jamais audience ------------------------

def test_consultant_is_a_workaround_never_an_audience():
    """a15 dit : "Our team pays a reporting consultant right now".
    Le consultant est la solution actuelle, pas celui qui souffre."""
    dossier, _ = analyse_case(COHERENT)

    audiences = " ".join(a["audience"].lower() for a in dossier.audience["identified"])
    assert "consultant" not in audiences and "prestataire" not in audiences

    workarounds = " ".join(w["workaround"].lower() for w in dossier.current_workarounds)
    assert "prestataire externe paye" in workarounds


def test_audience_and_workaround_are_disjoint():
    dossier, _ = analyse_case(COHERENT)
    audiences = {a["audience"] for a in dossier.audience["identified"]}
    workarounds = {w["workaround"] for w in dossier.current_workarounds}
    assert audiences.isdisjoint(workarounds)


# --- Cas 3 : aucun signal commercial ----------------------------------------

def test_no_commercial_signal_yields_unknown_not_an_invented_model():
    lookup = {"z1": {
        "id": "z1", "platform": "forum", "date": "2026-08-01",
        "title": "Rebuilding the same report by hand each week",
        "text": "Our finance team compiles it manually in Excel and it is error prone.",
    }, "z2": {
        "id": "z2", "platform": "reddit", "date": "2026-08-02",
        "title": "Manual report building is tedious",
        "text": "Our finance team rebuilds this report by hand, it is manual and error prone work.",
    }, "z3": {
        "id": "z3", "platform": "github", "date": "2026-08-03",
        "title": "Report generation is manual",
        "text": "The finance team assembles the report manually in a spreadsheet, errors happen.",
    }}
    evidence = build_evidence(["z1", "z2", "z3"], lookup)
    validation = validate("c", evidence, lookup)
    dossier = analyse("opp_test", validation, evidence, lookup)

    assert dossier.monetization["confidence"] == UNKNOWN
    assert dossier.monetization["hypotheses"] == []
    assert "modele economique" in dossier.unknowns


# --- Cas 4 : concurrence inconnue -------------------------------------------

def test_no_competitor_in_evidence_yields_unknown():
    lookup = {"y1": {
        "id": "y1", "platform": "forum", "date": "2026-08-01",
        "title": "Reconciling invoices by hand takes days",
        "text": "Our accounts payable team does this manually every month.",
    }, "y2": {
        "id": "y2", "platform": "reddit", "date": "2026-08-02",
        "title": "Invoice reconciliation is manual",
        "text": "Our accounts payable team reconciles invoices by hand, it takes days.",
    }, "y3": {
        "id": "y3", "platform": "github", "date": "2026-08-03",
        "title": "Manual invoice reconciliation",
        "text": "Reconciling invoices manually by hand consumes days for the team.",
    }}
    evidence = build_evidence(["y1", "y2", "y3"], lookup)
    validation = validate("c", evidence, lookup)
    dossier = analyse("opp_test", validation, evidence, lookup)

    assert dossier.existing_solutions == []
    assert "concurrence existante" in dossier.unknowns


# --- Cas 5 : valeur potentielle sans montant invente -------------------------

def test_time_saving_is_a_hypothesis_and_no_amount_is_invented():
    dossier, _ = analyse_case(COHERENT)

    kinds = " ".join(h["claim"].lower() for h in dossier.value["hypotheses"])
    assert "gain de temps" in kinds

    for h in dossier.value["hypotheses"]:
        assert h["type"] == HYPOTHESIS

    assert dossier.value["quantified_value"] == UNKNOWN

    # aucun montant fabrique ne doit apparaitre dans une affirmation du dossier
    import re
    for claim in dossier.facts + dossier.hypotheses:
        assert not re.search(r"\b\d+\s*(?:k|K)?\s*(?:eur|EUR|usd|USD)\b", claim.claim)
        assert "$" not in claim.claim


# --- Cas 6 : tracabilite -----------------------------------------------------

def test_every_claim_is_traceable_to_a_real_source():
    dossier, lookup = analyse_case(COHERENT)

    assert dossier.facts
    for claim in dossier.facts + dossier.hypotheses:
        assert claim.source in lookup, "chaque affirmation doit citer un article existant"
        assert claim.evidence, "chaque affirmation doit porter son extrait de preuve"
        source_blob = "{}. {}".format(lookup[claim.source]["title"], lookup[claim.source]["text"])
        assert claim.evidence[:60] in source_blob, "l'extrait doit provenir litteralement de la source"


# --- Cas 7 : faux cluster ----------------------------------------------------

def test_incoherent_opportunity_is_never_analysed_as_a_business_case():
    dossier, _ = analyse_case(INCOHERENT)

    assert dossier.status == "NON_EXPLOITABLE"
    assert dossier.problem["statement"] is None
    assert dossier.monetization["hypotheses"] == []
    assert dossier.commercial_signals == []
    assert dossier.confidence == UNKNOWN


# --- Test de bout en bout ----------------------------------------------------

def test_end_to_end_an_incoherent_cluster_can_never_become_a_business_dossier():
    """articles -> Evidence -> Quality Gate -> Validation -> Business Analysis.

    Le point critique : cinq articles sans rapport, repartis sur cinq
    plateformes, passent le Quality Gate (il compte, il ne lit pas).
    La chaine complete doit malgre tout refuser d'en faire un dossier.
    """
    from agents.evidence_quality_gate import evaluate

    lookup = load_articles()
    evidence = build_evidence(INCOHERENT, lookup)
    for item, platform in zip(evidence, ["reddit", "forum", "github", "stackoverflow", "customer_review"]):
        item["platform"] = platform

    gate = evaluate("fake", evidence)
    assert gate.status not in ("A_SURVEILLER", "BRUIT", "REJETEE"), \
        "precondition : le Quality Gate seul laisse passer ce faux cluster"

    validation = validate("fake", evidence, lookup)
    assert validation.verdict == "INCOHERENT"

    dossier = analyse("opp_fake", validation, evidence, lookup)
    assert dossier.status == "NON_EXPLOITABLE"


def test_end_to_end_a_coherent_cluster_becomes_an_analysable_dossier():
    from agents.evidence_quality_gate import evaluate

    lookup = load_articles()
    evidence = build_evidence(COHERENT, lookup)

    gate = evaluate("real", evidence)
    validation = validate("real", evidence, lookup)
    dossier = analyse("opp_real", validation, evidence, lookup)

    assert gate.status not in ("BRUIT", "REJETEE")
    assert validation.verdict == "COHERENT"
    assert dossier.status == "ANALYSABLE"


# --- Sortie humaine ----------------------------------------------------------

def test_render_is_factual_and_never_a_pitch():
    dossier, _ = analyse_case(COHERENT)
    text = render(dossier).lower()

    for banned in ("build this", "will make money", "enorme opportunite", "huge opportunity",
                   "game changer", "revolutionn"):
        assert banned not in text

    for required in ("probleme", "qui souffre", "solution actuelle", "valeur potentielle",
                     "signaux commerciaux", "monetisation", "ce que nous ne savons pas",
                     "confiance", "sources"):
        assert required in text


def test_render_of_a_rejected_dossier_states_it_plainly():
    dossier, _ = analyse_case(INCOHERENT)
    assert "NON EXPLOITABLE" in render(dossier)


# --- Regressions trouvees en inspectant la sortie reelle ---------------------
# Les tests ci-dessus etaient tous verts pendant que ces quatre defauts
# etaient presents. Ils ont ete trouves en lisant le dossier produit.

def test_regression_monthly_frequency_is_not_a_subscription():
    """a04 ("monthly financial reports") et a06 ("monthly financial report
    generation") justifiaient a tort une hypothese SaaS par abonnement.
    Une frequence mensuelle n'est pas un abonnement mensuel."""
    dossier, _ = analyse_case(COHERENT)

    saas = [m for m in dossier.monetization["hypotheses"] if "abonnement" in m["model"]]
    assert saas, "l'hypothese SaaS reste justifiee par a03/a16 qui parlent vraiment d'abonnement"
    sources = set(saas[0]["sources"])
    assert "a04" not in sources and "a06" not in sources
    assert {"a03", "a16"} & sources


def test_regression_career_mention_is_not_a_hiring_signal():
    """a03 dit "at my last job" : un parcours professionnel n'est pas un
    signal de recrutement."""
    dossier, _ = analyse_case(COHERENT)

    hiring = [s for s in dossier.commercial_signals if "recrutement" in s["signal"]]
    if hiring:
        assert "a03" not in hiring[0]["sources"]
        assert "a04" in hiring[0]["sources"], "la vraie offre d'emploi reste detectee"


def test_regression_capitalised_noise_is_not_reported_as_a_competitor():
    """a05 ("Issue: Need CSV export...") faisait apparaitre "Need CSV"
    comme solution existante possible."""
    dossier, _ = analyse_case(COHERENT)

    names = {s["solution"].lower() for s in dossier.existing_solutions}
    assert "need csv" not in names
    assert any("finreport" in n for n in names), "le vrai produit reste detecte"


def test_regression_synonyms_are_not_listed_twice():
    """"excel" et "spreadsheet" designent le meme contournement ;
    "small business" et "smb" la meme audience."""
    dossier, _ = analyse_case(COHERENT)

    workarounds = [w["workaround"] for w in dossier.current_workarounds]
    assert len(workarounds) == len(set(workarounds))
    assert "tableur" not in workarounds, "doit etre fusionne dans 'Excel / tableur'"

    audiences = [a["audience"] for a in dossier.audience["identified"]]
    assert len(audiences) == len(set(audiences))


def test_confidence_is_never_high():
    """Rien ici n'est valide par le marche : le module ne doit jamais
    afficher une confiance elevee."""
    dossier, _ = analyse_case(COHERENT)
    assert dossier.confidence in ("low", "medium", UNKNOWN)


def test_limitations_always_warn_against_over_reading_the_signals():
    dossier, _ = analyse_case(COHERENT)
    joined = " ".join(dossier.limitations).lower()
    assert "rentable" in joined
