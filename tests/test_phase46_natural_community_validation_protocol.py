from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "tests/fixtures/semantic_provider/phase46_natural_community_validation_protocol.json"
EXPECTED_SHA = "7839ac73386ceabf220ace6bb5dee45eb81771961abafd649bfb995a5ca1ef5e"


def _load():
    raw = PROTOCOL.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHA
    return json.loads(raw.decode("utf-8"))


def test_protocol_identity_and_scope():
    d = _load()
    assert d["protocol_version"] == "PHASE4_6_NATURAL_COMMUNITY_VALIDATION_V1"
    assert d["scientific_role"] == "PROSPECTIVE_NATURAL_DATA_VALIDATION"
    assert d["scope"] == "STAGE_A_EXPLICIT_DEMAND_BOUNDARY_ONLY"
    assert d["stage_b_ontology_mapping_in_scope"] is False
    assert d["prompt_change_after_protocol_freeze_allowed"] is False
    assert d["provider_execution_before_gold_freeze_allowed"] is False
    assert d["full_corpus_execution_allowed"] is False


def test_primary_sampling_is_prevalence_preserving_and_model_independent():
    d = _load()
    req = d["data_requirements"]
    assert req["primary_sample_size"] == 120
    assert req["minimum_independent_platforms"] == 3
    assert req["maximum_fraction_from_single_platform"] == 0.50
    assert req["primary_sample_is_prevalence_preserving"] is True
    assert "no model score" in req["primary_sampling"]
    assert req["collection_plan_must_be_frozen_before_collection"] is True
    assert req["query_plan_must_be_frozen_before_collection"] is True
    assert req["exact_platform_set_must_be_frozen_before_collection"] is True


def test_gold_is_blinded_and_frozen_before_provider():
    d = _load()
    g = d["gold_protocol"]
    assert g["gold_must_be_frozen_before_provider_execution"] is True
    assert g["provider_output_hidden_during_annotation"] is True
    assert g["signal_subtype_is_not_gold_scored"] is True
    assert g["abstention_reason_is_not_gold_scored"] is True
    assert g["low_confidence_cases_must_be_adjudicated_before_gold_freeze"] is True


def test_verdict_thresholds_are_preregistered():
    d = _load()
    p = d["preregistered_verdict"]["pass_requires"]
    assert p == {
        "provider_error_count": 0,
        "source_binding_rate": 1.0,
        "precision_min": 0.90,
        "recall_min": 0.85,
        "specificity_min": 0.90,
        "accuracy_min": 0.90,
        "critical_third_party_attribution_false_positives_max": 1,
    }
    assert d["preregistered_verdict"]["primary_recall_is_inconclusive_if_gold_positive_count_below"] == 20
    assert d["preregistered_verdict"]["fail_does_not_authorize_retuning_on_same_evaluation_set"] is True


def test_phase_sequence_prevents_provider_before_gold_freeze():
    d = _load()
    assert d["phase_sequence"] == [
        "4.6-A_PROTOCOL_FREEZE",
        "4.6-B_COLLECTION_CAPABILITY_AND_QUERY_PLAN_FREEZE",
        "4.6-C_NATURAL_CORPUS_COLLECTION_AND_HASH_FREEZE",
        "4.6-D_BLINDED_HUMAN_GOLD_AND_GOLD_FREEZE",
        "4.6-E_LIVE_PROVIDER_EVALUATION",
        "4.6-F_POST_VERDICT_HUMAN_ERROR_ANALYSIS",
    ]
