from __future__ import annotations

import json
from pathlib import Path

from opportunity_engine.semantic_phase442_regression import (
    EXPECTED_CASES,
    EXPECTED_FIXTURE_SHA256,
    HISTORICAL_FALSE_POSITIVE_ID,
    HISTORICAL_POSITIVE_IDS,
    build_regression_request,
    gate_from_metrics,
    load_frozen_suite,
    preflight,
    score_records,
    source_type_for_case,
)
from opportunity_engine.semantic_provider import ProviderBudget


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "semantic_provider" / "phase442_explicit_demand_boundary.json"


def test_phase442_live_regression_fixture_and_case_counts():
    suite, digest = load_frozen_suite(FIXTURE)
    assert digest == EXPECTED_FIXTURE_SHA256
    assert len(suite["cases"]) == EXPECTED_CASES


def test_phase442_request_never_contains_expected_answer_in_provider_visible_contract():
    suite, _ = load_frozen_suite(FIXTURE)
    case = next(c for c in suite["cases"] if c["case_id"] == "PAIR_CAGE_01_NEG")
    request = build_regression_request(suite=suite, case=case)

    prompt = json.dumps(request.prompt_contract, ensure_ascii=False, sort_keys=True)
    assert "NO_PROPOSAL" not in prompt
    assert "expected_decision" not in prompt
    assert "RECOMMENDATION_NOT_DEMAND" not in prompt
    assert request.observation_text == case["text"]


def test_phase442_control_source_types_are_frozen():
    suite, _ = load_frozen_suite(FIXTURE)
    by_id = {c["case_id"]: c for c in suite["cases"]}
    assert source_type_for_case(by_id["CONTROL_METRIC_NEG"]) == "SEARCH_TREND"
    assert source_type_for_case(by_id["CONTROL_LISTING_NEG"]) == "MARKETPLACE_COMMERCE"
    assert source_type_for_case(by_id["CONTROL_PROMOTIONAL_NEG"]) == "COMMUNITY_CONVERSATION"


def test_phase442_gate_requires_every_registered_acceptance_condition():
    records = []
    suite, _ = load_frozen_suite(FIXTURE)
    for case in suite["cases"]:
        expected = case["expected_decision"]
        actual_signal_type = None
        signal_match = None
        source_bound = None
        actual_reason = None
        reason_match = None

        if expected == "PROPOSAL":
            actual_signal_type = case["acceptable_signal_types"][0]
            signal_match = True
            source_bound = True
        else:
            actual_reason = case.get("expected_abstention_reason")
            reason_match = True if actual_reason is not None else None

        records.append(
            {
                "case_id": case["case_id"],
                "expected_decision": expected,
                "actual_decision": expected,
                "decision_match": True,
                "acceptable_signal_types": case.get("acceptable_signal_types", []),
                "actual_signal_type": actual_signal_type,
                "signal_type_match": signal_match,
                "proposal_source_bound_match": source_bound,
                "expected_abstention_reason": case.get("expected_abstention_reason"),
                "actual_abstention_reason": actual_reason,
                "abstention_reason_match": reason_match,
            }
        )

    metrics = score_records(records)
    gate = gate_from_metrics(metrics, authority_unchanged=True, fixture_sha_ok=True)

    assert metrics["decision_match_count"] == 22
    assert metrics["positive_signal_type_match_count"] == 10
    assert metrics["positive_source_bound_match_count"] == 10
    assert metrics["historical_true_positives_preserved"] is True
    assert metrics["historical_false_positive_corrected"] is True
    assert metrics["control_reason_match_count"] == 3
    assert gate["all_checks_pass"] is True
    assert gate["verdict"] == "REGRESSION_PASS_HOLDOUT_REQUIRED"
    assert gate["automatic_full_corpus_progression"] is False


def test_phase442_preflight_is_offline_and_exactly_22_requests():
    budget = ProviderBudget(
        max_requests=22,
        max_input_characters=100_000,
        max_output_characters=50_000,
        max_total_tokens=40_000,
        max_estimated_cost=0.015,
        currency="USD",
    )
    report = preflight(
        fixture_path=FIXTURE,
        model="gpt-5.6-luna",
        max_output_tokens=900,
        reasoning_effort="none",
        budget=budget,
    )
    assert report["status"] == "PHASE_4_4_2_REGRESSION_PREFLIGHT_PASS"
    assert report["cases"] == 22
    assert report["provider_calls"] == 0
    assert report["network_used"] is False
    assert report["mandatory_stop"] == "HOLDOUT_BEFORE_ANY_CORPUS_EXPANSION"
