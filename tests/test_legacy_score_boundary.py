"""Chapter 11.5 -- legacy score migration and status boundary.

These tests do not build ranking. They lock the boundary so that the
legacy hybrid score cannot leak back into any of the three axes:

    OPPORTUNITY (legacy, hybrid)  -> read-only compatibility, no more
    EPISTEMIC_STRENGTH            -> what the Quality Gate now tiers on
    BUSINESS_VALUE                -> what Business Qualification produces
"""
import inspect
import json
from pathlib import Path

from agents.business_qualification import qualify
from agents.evidence_quality_gate import (
    EPISTEMIC_COMPONENTS,
    EPISTEMIC_CORROBORATED,
    EPISTEMIC_STRONG,
    evaluate,
)

ROOT = Path(__file__).parent.parent


def evidence(count, families=None, platforms=None, evidence_type="DOULEUR", quality=0.85):
    families = families or ["f{}".format(i) for i in range(count)]
    platforms = platforms or ["reddit", "forum", "github", "stackoverflow",
                              "customer_review", "blog", "article", "newsletter"][:count]
    return [{
        "source_article_id": "x{}".format(i), "platform": platforms[i],
        "family_id": families[i], "date": "2026-08-25", "source_quality": quality,
        "source_type": "direct", "relevance_score": 1.0, "evidence_type": evidence_type,
    } for i in range(count)]


def opportunity(legacy=50.0, pain=80.0, demand=80.0, commercial=80.0):
    return {
        "id": "opp_test",
        "scores": {
            "PAIN": pain, "DEMAND": demand, "COMMERCIAL": commercial,
            "EVIDENCE": 60.0, "INDEPENDENCE": 60.0, "SOURCE_QUALITY": 60.0,
            "FRESHNESS": 60.0, "OPPORTUNITY": legacy, "EPISTEMIC_STRENGTH": 60.0,
        },
        "business_analysis": {
            "audience": {"identified": [{"audience": "PME", "sources": ["a01"]}],
                          "confidence": "medium"},
            "monetization": {"hypotheses": [{"model": "SaaS"}], "confidence": "low"},
            "existing_solutions": [],
        },
    }


# --- Test 1 : le legacy ne nourrit plus la qualification business -----------

def test_1_legacy_opportunity_does_not_feed_business_value():
    assert qualify(opportunity(legacy=5.0)).business_value == \
           qualify(opportunity(legacy=100.0)).business_value


def test_1b_legacy_opportunity_does_not_feed_epistemic_confidence():
    assert qualify(opportunity(legacy=5.0)).epistemic_confidence == \
           qualify(opportunity(legacy=100.0)).epistemic_confidence


# --- Test 2 : la valeur business ne nourrit pas le Quality Gate -------------

def test_2_the_quality_gate_never_imports_business_qualification():
    """Verification structurelle : le gate ne connait meme pas le module
    business. Une preuve est admissible ou non pour des raisons de preuve."""
    source = Path(inspect.getfile(evaluate)).read_text(encoding="utf-8")
    assert "business_qualification" not in source
    assert "business_value" not in source.lower()


def test_2b_business_variables_do_not_change_evidence_admissibility():
    """Les memes preuves, avec un type qui change la lecture business,
    restent admissibles ou inadmissibles selon les MEMES regles dures."""
    painful = evaluate("t", evidence(5, evidence_type="DOULEUR"))
    commercial = evaluate("t", evidence(5, evidence_type="COMMERCIALE"))

    # les compteurs epistemiques sont identiques : les preuves sont les memes
    assert painful.relevant_evidence_count == commercial.relevant_evidence_count
    assert painful.independent_evidence_count == commercial.independent_evidence_count
    assert painful.platform_count == commercial.platform_count
    assert painful.scores["EPISTEMIC_STRENGTH"] == commercial.scores["EPISTEMIC_STRENGTH"]


# --- Test 3 : l'ancien seuil 75 n'a plus de sens -----------------------------

def test_3_the_legacy_threshold_75_no_longer_governs_anything():
    """75 sur le score hybride etait le seuil d'OPPORTUNITE_FORTE. Le gate
    n'y fait plus reference, et 75 n'est pas non plus un seuil business."""
    source = Path(inspect.getfile(evaluate)).read_text(encoding="utf-8")
    tiering = source.split("# --- Gate logic")[1]
    assert '"OPPORTUNITY"' not in tiering, "le gate ne tier plus sur le score hybride"

    from agents.business_qualification import QUALIFICATION_BANDS
    assert 75 not in [t for t, _ in QUALIFICATION_BANDS]


def test_3b_the_gate_tiers_only_on_epistemic_components():
    source = Path(inspect.getfile(evaluate)).read_text(encoding="utf-8")
    tiering = source.split("# --- Gate logic")[1]
    for business in ("PAIN", "DEMAND", "COMMERCIAL"):
        assert '"{}"'.format(business) not in tiering, \
            "{} ne doit pas participer au palier de preuve".format(business)


def test_3c_epistemic_strength_uses_only_epistemic_components():
    assert set(EPISTEMIC_COMPONENTS) == {"EVIDENCE", "INDEPENDENCE", "SOURCE_QUALITY", "FRESHNESS"}
    assert EPISTEMIC_STRONG > EPISTEMIC_CORROBORATED


# --- Test 4 / 5 : les invariants du Chapitre 11 tiennent toujours ----------

def test_4_evidence_dimensions_still_do_not_move_business_value():
    base = opportunity()
    strong = opportunity()
    for key in ("EVIDENCE", "INDEPENDENCE", "SOURCE_QUALITY", "FRESHNESS"):
        strong["scores"][key] = 100.0
        base["scores"][key] = 10.0

    assert qualify(base).business_value == qualify(strong).business_value


def test_5_business_variables_still_do_not_move_epistemic_confidence():
    weak = opportunity(pain=10.0, demand=10.0, commercial=10.0)
    strong = opportunity(pain=95.0, demand=95.0, commercial=95.0)

    assert qualify(weak).epistemic_confidence == qualify(strong).epistemic_confidence


# --- Test 6 : aucun ranking introduit ---------------------------------------

def test_6_no_ranking_behaviour_was_introduced():
    """Comportemental : aucune fonction publique de ces modules n'accepte
    une collection d'opportunites ni ne renvoie un ordre."""
    from agents import business_qualification, evidence_quality_gate

    for module in (business_qualification, evidence_quality_gate):
        for name in dir(module):
            if name.startswith("_"):
                continue
            attribute = getattr(module, name)
            if not callable(attribute) or not inspect.isfunction(attribute):
                continue
            parameters = inspect.signature(attribute).parameters
            assert not any(p in parameters for p in ("opportunities", "candidates", "portfolio")), \
                "{}.{} accepte une collection : ranking interdit ici".format(module.__name__, name)


# --- Statuts : pas de conversion implicite entre axes -----------------------

def test_a_high_business_value_never_implies_a_knowledge_state():
    result = qualify(opportunity(pain=100.0, demand=100.0, commercial=100.0),
                     {"epistemic_state": "UNKNOWN"})

    assert result.business_value >= 85
    assert result.knowledge_state == "UNKNOWN", "un score business eleve ne prouve rien"


def test_a_supported_knowledge_state_never_implies_business_value():
    result = qualify(opportunity(pain=10.0, demand=10.0, commercial=10.0),
                     {"epistemic_state": "SUPPORTED"})

    assert result.knowledge_state == "SUPPORTED"
    assert result.business_value <= 45, "une connaissance solide ne cree pas de valeur business"


# --- Flux reel ---------------------------------------------------------------

def test_the_real_pipeline_exposes_all_axes_separately():
    opportunities = json.loads((ROOT / "memory" / "opportunities.json").read_text(encoding="utf-8"))
    real = [o for o in opportunities if o.get("business_analysis")][0]
    scores = real["scores"]

    assert "OPPORTUNITY" in scores, "le champ legacy reste lisible (compatibilite)"
    assert "EPISTEMIC_STRENGTH" in scores, "l'axe epistemique du gate est expose"

    qualification = qualify(real, {"epistemic_state": "UNKNOWN"})
    # les trois nombres sont distincts : aucun n'est derive d'un autre
    assert qualification.business_value != scores["OPPORTUNITY"]
    assert qualification.business_value != scores["EPISTEMIC_STRENGTH"]


def test_legacy_field_is_documented_as_legacy_in_the_code():
    source = Path(inspect.getfile(evaluate)).read_text(encoding="utf-8")
    assert "LEGACY" in source, "le champ hybride doit etre explicitement marque"
