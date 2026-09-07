import json
from pathlib import Path

from agents.business_qualification import (
    FORBIDDEN_INPUTS,
    UNKNOWN,
    BusinessQualification,
    qualify,
    render,
)

ROOT = Path(__file__).parent.parent


def opportunity(pain=80.0, demand=80.0, commercial=80.0, evidence=50.0, independence=50.0,
                source_quality=50.0, freshness=50.0, audience_confidence="medium",
                monetization_hypotheses=2, existing_solutions=2, opp_id="opp_test"):
    return {
        "id": opp_id,
        "problem": {"statement": "un probleme"},
        "scores": {
            "PAIN": pain, "DEMAND": demand, "COMMERCIAL": commercial,
            "EVIDENCE": evidence, "INDEPENDENCE": independence,
            "SOURCE_QUALITY": source_quality, "FRESHNESS": freshness,
            "OPPORTUNITY": 99.0,   # legacy, doit etre ignore
        },
        "business_analysis": {
            "audience": {
                "identified": [{"audience": "PME", "sources": ["a01"]}],
                "confidence": audience_confidence,
            },
            "monetization": {
                "hypotheses": [{"model": "m{}".format(i)} for i in range(monetization_hypotheses)],
                "confidence": "low",
            },
            "existing_solutions": [{"solution": "s{}".format(i), "type": "FACT"}
                                    for i in range(existing_solutions)],
        },
    }


# --- TESTS 1-4 : aucune contamination epistemique ---------------------------

def test_1_more_evidence_does_not_raise_business_value():
    """L'invariant central du chapitre. Le 10.5 avait mesure 64.1 -> 75.1
    sur l'ancien score par simple ajout de sources."""
    few = qualify(opportunity(evidence=30.0))
    many = qualify(opportunity(evidence=100.0))

    assert few.business_value == many.business_value


def test_2_more_independence_does_not_raise_business_value():
    assert qualify(opportunity(independence=20.0)).business_value == \
           qualify(opportunity(independence=100.0)).business_value


def test_3_better_source_quality_does_not_raise_business_value():
    assert qualify(opportunity(source_quality=10.0)).business_value == \
           qualify(opportunity(source_quality=100.0)).business_value


def test_4_better_freshness_does_not_raise_business_value():
    assert qualify(opportunity(source_quality=10.0, freshness=5.0)).business_value == \
           qualify(opportunity(source_quality=10.0, freshness=100.0)).business_value


def test_the_legacy_opportunity_score_is_never_an_input():
    low_legacy = opportunity()
    low_legacy["scores"]["OPPORTUNITY"] = 5.0
    high_legacy = opportunity()
    high_legacy["scores"]["OPPORTUNITY"] = 100.0

    assert qualify(low_legacy).business_value == qualify(high_legacy).business_value


def test_no_epistemic_dimension_is_used_as_a_business_component():
    from agents import business_qualification

    source = Path(business_qualification.__file__).read_text(encoding="utf-8")
    computation = source.split("def _business_dimensions")[1].split("def ")[0]
    for forbidden in FORBIDDEN_INPUTS:
        assert forbidden not in computation, \
            "{} ne doit pas participer au calcul business".format(forbidden)


# --- TESTS 6-8 : les variables business ont un effet reel -------------------

def test_6_stronger_pain_raises_business_value():
    assert qualify(opportunity(pain=90.0)).business_value > \
           qualify(opportunity(pain=40.0)).business_value


def test_7_stronger_demand_raises_business_value():
    assert qualify(opportunity(demand=95.0)).business_value > \
           qualify(opportunity(demand=30.0)).business_value


def test_8_stronger_commercial_signal_raises_business_value():
    assert qualify(opportunity(commercial=95.0)).business_value > \
           qualify(opportunity(commercial=10.0)).business_value


# --- TEST 5 : UNKNOWN n'est pas ZERO ----------------------------------------

def test_5_an_unresearched_dimension_is_unknown_never_zero():
    without = opportunity(monetization_hypotheses=0)
    result = qualify(without)

    assert result.business_dimensions["MONETIZATION_CLARITY"] == UNKNOWN
    assert "MONETIZATION_CLARITY" in result.unknown_dimensions
    assert "MONETIZATION_CLARITY" not in result.weights_used


def test_5b_an_unknown_dimension_does_not_drag_the_score_down():
    """Une dimension non mesuree est exclue et les poids sont renormalises :
    l'opportunite n'est pas punie pour l'ignorance du systeme."""
    complete = qualify(opportunity(pain=80.0, demand=80.0, commercial=80.0))
    partial = qualify(opportunity(pain=80.0, demand=80.0, commercial=80.0,
                                   monetization_hypotheses=0))

    assert partial.business_value >= complete.business_value - 5
    assert sum(partial.weights_used.values()) == round(sum(partial.weights_used.values()), 4)
    assert abs(sum(partial.weights_used.values()) - 1.0) < 0.01, "poids renormalises"


def test_5c_too_few_known_dimensions_yields_unknown_not_a_number():
    bare = {"id": "opp_bare", "scores": {}, "business_analysis": {}}
    result = qualify(bare)

    assert result.business_value == UNKNOWN
    assert result.qualification == UNKNOWN
    assert any("n'est pas zero" in n for n in result.notes)


# --- TESTS 9-10 : les quatre quadrants restent representables ---------------

def test_9_high_business_value_with_low_knowledge_is_representable():
    consolidated = {"epistemic_state": "UNKNOWN"}
    result = qualify(opportunity(pain=95.0, demand=95.0, commercial=90.0,
                                 evidence=20.0, independence=20.0,
                                 source_quality=20.0, freshness=20.0), consolidated)

    assert result.business_value >= 70
    assert result.epistemic_confidence <= 40
    assert result.knowledge_state == "UNKNOWN"
    assert result.qualification in ("STRONG", "EXCEPTIONAL")


def test_10_low_business_value_with_high_knowledge_is_representable():
    consolidated = {"epistemic_state": "SUPPORTED"}
    result = qualify(opportunity(pain=20.0, demand=15.0, commercial=10.0,
                                 evidence=95.0, independence=95.0,
                                 source_quality=90.0, freshness=95.0,
                                 audience_confidence="low", monetization_hypotheses=0),
                     consolidated)

    assert result.business_value <= 40
    assert result.epistemic_confidence >= 80
    assert result.qualification in ("LOW", "WEAK")


# --- TEST 18 : isolation, dans les deux directions --------------------------

def test_18_same_business_data_different_evidence_gives_identical_business_value():
    """INVARIANT ARCHITECTURAL. Version A peu de preuves, version B beaucoup :
    valeur business identique, confiance epistemique differente."""
    version_a = qualify(opportunity(evidence=25.0, independence=25.0,
                                     source_quality=30.0, freshness=30.0))
    version_b = qualify(opportunity(evidence=95.0, independence=95.0,
                                     source_quality=90.0, freshness=95.0))

    assert version_a.business_value == version_b.business_value
    assert version_a.epistemic_confidence < version_b.epistemic_confidence


def test_19_same_evidence_different_business_data_gives_identical_confidence():
    """L'isolation dans l'autre sens."""
    weak = qualify(opportunity(pain=20.0, demand=20.0, commercial=20.0,
                                evidence=70.0, independence=70.0,
                                source_quality=70.0, freshness=70.0))
    strong = qualify(opportunity(pain=95.0, demand=95.0, commercial=95.0,
                                  evidence=70.0, independence=70.0,
                                  source_quality=70.0, freshness=70.0))

    assert weak.epistemic_confidence == strong.epistemic_confidence
    assert weak.business_value < strong.business_value


# --- TESTS 11-13 : duplication, conflit, provenance -------------------------

def test_11_duplicated_sources_cannot_inflate_business_value():
    """La duplication n'affecte que l'axe epistemique, jamais le business."""
    unique = qualify(opportunity(evidence=90.0, independence=90.0))
    duplicated = qualify(opportunity(evidence=90.0, independence=15.0))

    assert unique.business_value == duplicated.business_value
    assert unique.epistemic_confidence > duplicated.epistemic_confidence


def test_12_an_evidence_conflict_is_not_a_business_rejection():
    consolidated = {"epistemic_state": "UNKNOWN", "diagnostics": ["CONFLICTING_EVIDENCE"]}
    result = qualify(opportunity(pain=90.0, demand=85.0, commercial=80.0), consolidated)

    assert result.business_value >= 70, "un conflit de preuves ne detruit pas la valeur business"
    assert result.qualification != UNKNOWN
    assert result.knowledge_state == "UNKNOWN"


def test_13_qualification_does_not_touch_the_opportunity_or_its_provenance():
    original = opportunity()
    before = json.dumps(original, sort_keys=True)
    qualify(original)
    assert json.dumps(original, sort_keys=True) == before


# --- Explicabilite et contrat -----------------------------------------------

def test_the_score_is_explainable_dimension_by_dimension():
    result = qualify(opportunity())
    assert result.explanation
    for line in result.explanation:
        assert "poids" in line


def test_thresholds_are_not_inherited_from_the_contaminated_legacy_score():
    from agents.business_qualification import QUALIFICATION_BANDS
    from agents.evidence_quality_gate import evaluate

    bands = dict((label, threshold) for threshold, label in QUALIFICATION_BANDS)
    # le seuil 75 de OPPORTUNITE_FORTE ne doit pas etre repris tel quel
    assert 75 not in bands.values()
    assert 60 not in bands.values()
    assert evaluate  # le gate reste intact


def test_output_is_json_serializable():
    payload = json.loads(json.dumps(qualify(opportunity()).to_dict(), ensure_ascii=False))
    assert set(payload) >= {"business_value", "business_dimensions", "epistemic_confidence",
                            "qualification", "knowledge_state", "unknown_dimensions"}


def test_render_shows_both_axes_without_merging_them():
    text = render(qualify(opportunity(), {"epistemic_state": "UNKNOWN"}))
    assert "BUSINESS VALUE" in text and "EPISTEMIC CONFIDENCE" in text
    assert "independants" in text


def test_no_ranking_is_produced():
    """Verification comportementale, pas textuelle : le module qualifie UNE
    opportunite a la fois et ne sait pas les comparer. Le ranking appartient
    au chapitre 12."""
    import inspect

    from agents import business_qualification

    signature = inspect.signature(business_qualification.qualify)
    assert "opportunity" in signature.parameters
    assert not any(name in signature.parameters
                   for name in ("opportunities", "candidates", "portfolio"))

    public = [name for name in dir(business_qualification)
              if not name.startswith("_") and callable(getattr(business_qualification, name))]
    for name in public:
        assert "rank" not in name.lower() and "sort" not in name.lower()

    result = qualify(opportunity())
    assert not isinstance(result, list), "une qualification, pas un classement"


# --- Donnees reelles ---------------------------------------------------------

def test_a_real_opportunity_from_the_repository_can_be_qualified():
    opportunities = json.loads((ROOT / "memory" / "opportunities.json").read_text(encoding="utf-8"))
    real = [o for o in opportunities if o.get("business_analysis")][0]

    result = qualify(real, {"epistemic_state": "UNKNOWN"})

    assert result.business_value != UNKNOWN
    assert result.epistemic_confidence != UNKNOWN
    assert result.business_dimensions["PAIN"] == real["scores"]["PAIN"]
    # l'axe epistemique ne fuit pas dans l'axe business
    assert result.business_value != real["scores"]["OPPORTUNITY"]
