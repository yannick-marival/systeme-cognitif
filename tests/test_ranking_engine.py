"""Chapter 12 -- Ranking engine tests.

The engine is tested in isolation: it is not yet wired into the API or
the pipeline, on purpose.
"""
import inspect
import json
from pathlib import Path

from agents import ranking_engine
from agents.ranking_engine import (
    A_EXPLOITER,
    A_INVESTIGUER,
    A_SURVEILLER,
    BAND_ORDER,
    ECARTEE,
    REASON_NEVER_RESEARCHED,
    REASON_REFUTED,
    REASON_RESEARCH_INCONCLUSIVE,
    REASON_SUPPORTED_STRONG,
    REASON_SUPPORTED_WEAK,
    REASON_UNKNOWN_STRONG,
    TROP_INCERTAIN,
    rank_opportunities,
    rank_opportunity,
)

ROOT = Path(__file__).parent.parent


def opportunity(opp_id="opp", state="UNKNOWN", value=90.0, qualification="EXCEPTIONAL",
                confidence=60.0, diagnostics=None, legacy=50.0):
    return {
        "id": opp_id,
        "scores": {"OPPORTUNITY": legacy, "EPISTEMIC_STRENGTH": 80.0},
        "epistemic": {
            "state": state,
            "diagnostics": diagnostics if diagnostics is not None else [],
            "knowledge_summary": {"UNKNOWN": 1, "SUPPORTED": 0, "REFUTED": 0},
        },
        "business": {
            "business_value": value, "qualification": qualification,
            "epistemic_confidence": confidence, "business_dimensions": {"PAIN": value},
        },
    }


# --- CASES A a F ------------------------------------------------------------

def test_case_A_supported_and_strong_business_is_exploitable():
    result = rank_opportunity(opportunity(state="SUPPORTED", value=90.0, qualification="EXCEPTIONAL"))
    assert result.priority_band == A_EXPLOITER
    assert REASON_SUPPORTED_STRONG in result.ranking_reasons


def test_case_B_unknown_with_strong_business_must_be_investigated():
    result = rank_opportunity(opportunity(state="UNKNOWN", value=90.0, qualification="STRONG"))
    assert result.priority_band == A_INVESTIGUER
    assert REASON_UNKNOWN_STRONG in result.ranking_reasons


def test_case_C_supported_with_weak_business_is_watched_never_too_uncertain():
    result = rank_opportunity(opportunity(state="SUPPORTED", value=20.0, qualification="LOW"))
    assert result.priority_band == A_SURVEILLER
    assert result.priority_band != TROP_INCERTAIN, "un etabli n'est jamais 'trop incertain'"
    assert REASON_SUPPORTED_WEAK in result.ranking_reasons


def test_case_D_refuted_is_set_aside_whatever_the_business_value():
    result = rank_opportunity(opportunity(state="REFUTED", value=100.0, qualification="EXCEPTIONAL"))
    assert result.priority_band == ECARTEE
    assert result.ranking_reasons == [REASON_REFUTED]


def test_case_E_never_researched_carries_its_own_reason():
    result = rank_opportunity(opportunity(
        state="UNKNOWN", value=90.0, qualification="EXCEPTIONAL",
        diagnostics=["NO_RESEARCH_PERFORMED"]))
    assert result.priority_band == A_INVESTIGUER
    assert REASON_NEVER_RESEARCHED in result.ranking_reasons


def test_case_F_inconclusive_research_carries_a_different_reason():
    result = rank_opportunity(opportunity(
        state="UNKNOWN", value=90.0, qualification="EXCEPTIONAL",
        diagnostics=["INSUFFICIENT_EVIDENCE"]))
    assert result.priority_band == A_INVESTIGUER
    assert REASON_RESEARCH_INCONCLUSIVE in result.ranking_reasons
    assert REASON_NEVER_RESEARCHED not in result.ranking_reasons


def test_E_and_F_share_a_band_but_never_the_same_explanation():
    never = rank_opportunity(opportunity(diagnostics=["NO_RESEARCH_PERFORMED"]))
    inconclusive = rank_opportunity(opportunity(diagnostics=["INSUFFICIENT_EVIDENCE"]))

    assert never.priority_band == inconclusive.priority_band
    assert never.ranking_reasons != inconclusive.ranking_reasons


def test_unknown_is_never_treated_as_refuted():
    result = rank_opportunity(opportunity(state="UNKNOWN", value=90.0))
    assert result.priority_band != ECARTEE


def test_a_refuted_opportunity_is_kept_not_deleted():
    ranked = rank_opportunities([opportunity("a", state="REFUTED"), opportunity("b")])
    assert len(ranked) == 2
    assert any(r.priority_band == ECARTEE for r in ranked)


# --- Isolation critique : le legacy n'influence rien ------------------------

def test_legacy_score_has_zero_influence_on_the_ranking():
    low = rank_opportunity(opportunity(legacy=5.0))
    high = rank_opportunity(opportunity(legacy=100.0))

    assert low.priority_band == high.priority_band
    assert low.ranking_reasons == high.ranking_reasons


def test_the_module_never_reads_the_legacy_score():
    code = "\n".join(line.split("#")[0]
                     for line in inspect.getsource(ranking_engine).splitlines())
    assert "OPPORTUNITY_LEGACY" not in code
    assert '"OPPORTUNITY"' not in code
    assert "scores" not in code


# --- Aucun recalcul ----------------------------------------------------------

def test_the_module_never_recomputes_the_axes():
    code = "\n".join(line.split("#")[0]
                     for line in inspect.getsource(ranking_engine).splitlines())
    assert "qualify(" not in code
    assert "_epistemic_state" not in code
    assert "consolidate(" not in code


def test_the_module_never_reads_the_question_level_knowledge_file():
    code = inspect.getsource(ranking_engine)
    assert "knowledge_state.json" not in code
    assert "load_knowledge_state" not in code


def test_no_priority_score_is_produced():
    """Comportemental : la sortie ne contient aucun nombre nouveau, et
    surtout aucun qui melangerait les deux axes."""
    result = rank_opportunity(opportunity(value=90.0, confidence=60.0))
    payload = result.to_dict()

    assert not any("score" in key for key in payload)

    # les seules valeurs numeriques sont celles produites en amont, reprises
    # telles quelles, plus le rang (un entier positionnel, pas une note)
    assert payload["business_value"] == 90.0
    assert payload["epistemic_confidence"] == 60.0
    numeric = {k: v for k, v in payload.items() if isinstance(v, (int, float))}
    assert set(numeric) <= {"business_value", "epistemic_confidence", "rank_within_band"}


def test_the_band_cannot_be_bought_by_business_value_alone():
    """Un score composite permettrait a une valeur business elevee de
    compenser un etat epistemique defavorable. Ici, jamais."""
    refuted_but_valuable = rank_opportunity(
        opportunity(state="REFUTED", value=100.0, qualification="EXCEPTIONAL"))
    supported_but_modest = rank_opportunity(
        opportunity(state="SUPPORTED", value=10.0, qualification="LOW"))

    assert refuted_but_valuable.priority_band == ECARTEE
    assert supported_but_modest.priority_band == A_SURVEILLER
    assert BAND_ORDER.index(supported_but_modest.priority_band) < \
        BAND_ORDER.index(refuted_but_valuable.priority_band)


# --- Ordre a l'interieur d'une bande ----------------------------------------

def test_business_value_orders_within_a_band():
    ranked = rank_opportunities([
        opportunity("low", value=72.0, qualification="STRONG"),
        opportunity("high", value=95.0, qualification="EXCEPTIONAL"),
    ])
    investiguer = [r for r in ranked if r.priority_band == A_INVESTIGUER]
    assert [r.opportunity_id for r in investiguer] == ["high", "low"]


def test_confidence_orders_within_a_band_but_never_changes_it():
    low = opportunity("low_conf", confidence=20.0)
    high = opportunity("high_conf", confidence=95.0)

    assert rank_opportunity(low).priority_band == rank_opportunity(high).priority_band

    ranked = rank_opportunities([low, high])
    assert [r.opportunity_id for r in ranked] == ["high_conf", "low_conf"]


# --- Determinisme et independance de l'ordre d'entree ----------------------

def test_ranking_is_deterministic_across_runs():
    items = [opportunity("a", value=90.0), opportunity("b", value=80.0, qualification="STRONG"),
             opportunity("c", state="SUPPORTED", value=95.0)]

    first = [(r.opportunity_id, r.priority_band, r.rank_within_band) for r in rank_opportunities(items)]
    second = [(r.opportunity_id, r.priority_band, r.rank_within_band) for r in rank_opportunities(items)]
    assert first == second


def test_input_order_does_not_change_the_result():
    items = [opportunity("a", value=90.0), opportunity("b", value=80.0, qualification="STRONG"),
             opportunity("c", state="SUPPORTED", value=95.0),
             opportunity("d", state="REFUTED", value=99.0)]

    forward = [(r.opportunity_id, r.priority_band, r.rank_within_band) for r in rank_opportunities(items)]
    backward = [(r.opportunity_id, r.priority_band, r.rank_within_band)
                for r in rank_opportunities(list(reversed(items)))]
    assert forward == backward


def test_equal_axes_are_broken_deterministically_by_id():
    ranked = rank_opportunities([opportunity("zzz"), opportunity("aaa")])
    assert [r.opportunity_id for r in ranked] == ["aaa", "zzz"]


def test_bands_are_returned_in_reading_order():
    ranked = rank_opportunities([
        opportunity("refutee", state="REFUTED"),
        opportunity("investiguer", state="UNKNOWN", value=90.0),
        opportunity("exploiter", state="SUPPORTED", value=90.0),
    ])
    bands = [r.priority_band for r in ranked]
    assert bands == sorted(bands, key=BAND_ORDER.index)
    assert bands[0] == A_EXPLOITER and bands[-1] == ECARTEE


# --- Gating : valeur non mesurable != valeur faible -------------------------

def test_an_unmeasurable_business_value_is_watched_not_discarded():
    result = rank_opportunity(opportunity(value="UNKNOWN", qualification="UNKNOWN"))

    assert result.priority_band == A_SURVEILLER
    assert result.priority_band != TROP_INCERTAIN
    assert any("non mesurable" in note for note in result.notes)


# --- Donnees reelles ---------------------------------------------------------

def test_the_real_opportunities_can_all_be_ranked():
    opportunities = json.loads((ROOT / "memory" / "opportunities.json").read_text(encoding="utf-8"))
    ranked = rank_opportunities(opportunities)

    assert len(ranked) == len(opportunities)
    for item in ranked:
        assert item.priority_band in BAND_ORDER
        assert item.ranking_reasons, "chaque classement doit s'expliquer"
        assert item.rank_within_band >= 1
