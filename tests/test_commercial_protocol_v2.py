from __future__ import annotations

import copy
import json
import socket
from pathlib import Path

import pytest

from opportunity_engine.business_readiness import assess_candidate_readiness
from opportunity_engine.commercial_protocol import (
    DEFAULT_PROTOCOL_ID,
    load_protocol,
    validate_experiment_spec,
    validate_protocol_definition,
)
from opportunity_engine.commercial_test import commercial_test_gate
from run_final_commercial_gate import run as run_real_final_gate

ROOT = Path(__file__).resolve().parents[1]


def valid_spec():
    return {
        "protocol_id": DEFAULT_PROTOCOL_ID,
        "candidate_id": "gap_synthetic_test_ready",
        "hypothesis": "At least 5 qualified visitors request launch notification among at least 100 eligible sessions within 7 days.",
        "behavioral_metric": "WAITLIST_SIGNUP",
        "duration_days": 7,
        "max_cost": 50.0,
        "currency": "EUR",
        "channel": "LANDING_PAGE",
        "asset": "Truthful interest-only landing page; no stock, delivery, scarcity, certification, or performance claim.",
        "stop_condition": {"max_cost": 50.0, "max_duration_days": 7, "on_safety_issue": True},
        "success_condition": {"metric": "WAITLIST_SIGNUP", "operator": ">=", "value": 5, "minimum_eligible_sessions": 100},
        "observation_plan": {"metrics": ["ELIGIBLE_SESSIONS", "WAITLIST_SIGNUP"], "data_classification": "LIVE", "result_enters_kernel_as": "OBSERVATION"},
        "risks": ["traffic quality", "self-selection"],
        "truthfulness": {
            "no_false_stock": True,
            "no_false_scarcity": True,
            "no_unverified_delivery_promise": True,
            "no_unverified_certification": True,
            "no_unverified_performance_claim": True,
        },
        "privacy": {
            "contact_collection": "OPTIONAL_EMAIL_ONLY",
            "privacy_notice_present": True,
            "retention_days": 30,
            "collects_payment_data": False,
            "collects_unnecessary_sensitive_data": False,
        },
        "payment_collection": False,
        "preorder_collection": False,
        "automatic_publication": False,
        "automatic_spend": False,
    }


def test_protocol_definition_is_self_consistent():
    protocol = load_protocol(project_root=ROOT)
    assert validate_protocol_definition(protocol) == []
    assert protocol["execution_authority"] == "EXTERNAL_EXPLICIT_ONLY"
    assert protocol["purpose"] == "BEHAVIORAL_INTEREST_ONLY"


def test_valid_v2_spec_is_accepted_but_never_executes():
    result = validate_experiment_spec(valid_spec())
    assert result["status"] == "VALID"
    assert result["execution_authorized"] is False
    assert result["execution_performed"] is False


@pytest.mark.parametrize(
    "mutator,expected",
    [
        (lambda s: s.update(duration_days=31), "duration_days exceeds protocol cap"),
        (lambda s: s.update(max_cost=101), "max_cost exceeds protocol cap"),
        (lambda s: s.update(currency="USD"), "currency is not allowed"),
        (lambda s: s.update(channel="SOCIAL_AUTO_POST"), "channel is not allowed"),
        (lambda s: s.update(behavioral_metric="PURCHASE"), "behavioral_metric is not allowed"),
        (lambda s: s.update(payment_collection=True), "payment_collection must be false"),
        (lambda s: s.update(preorder_collection=True), "preorder_collection must be false"),
        (lambda s: s.update(automatic_publication=True), "automatic_publication must be false"),
        (lambda s: s.update(automatic_spend=True), "automatic_spend must be false"),
    ],
)
def test_protocol_rejects_boundary_violations(mutator, expected):
    spec = valid_spec()
    mutator(spec)
    result = validate_experiment_spec(spec)
    assert result["status"] == "INVALID"
    assert any(expected in error for error in result["errors"])


def test_stop_rule_must_enforce_cost_duration_and_safety():
    spec = valid_spec()
    spec["stop_condition"] = {"max_cost": 60.0, "max_duration_days": 8, "on_safety_issue": False}
    result = validate_experiment_spec(spec)
    assert result["status"] == "INVALID"
    joined = "\n".join(result["errors"])
    assert "may not exceed experiment max_cost" in joined
    assert "may not exceed duration_days" in joined
    assert "on_safety_issue must be true" in joined


def test_success_rule_is_preregistered_against_primary_metric():
    spec = valid_spec()
    spec["success_condition"]["metric"] = "QUALIFIED_CONTACT"
    spec["success_condition"]["minimum_eligible_sessions"] = 0
    result = validate_experiment_spec(spec)
    assert result["status"] == "INVALID"
    assert any("must equal behavioral_metric" in e for e in result["errors"])
    assert any("minimum_eligible_sessions" in e for e in result["errors"])


def test_observation_plan_keeps_test_result_as_observation_not_truth():
    spec = valid_spec()
    spec["observation_plan"]["result_enters_kernel_as"] = "EVIDENCE"
    result = validate_experiment_spec(spec)
    assert result["status"] == "INVALID"
    assert any("OBSERVATION first" in e for e in result["errors"])


def test_truthfulness_guards_are_mandatory():
    spec = valid_spec()
    spec["truthfulness"]["no_false_scarcity"] = False
    result = validate_experiment_spec(spec)
    assert result["status"] == "INVALID"
    assert any("truthfulness.no_false_scarcity" in e for e in result["errors"])


def test_privacy_notice_required_for_optional_email():
    spec = valid_spec()
    spec["privacy"]["privacy_notice_present"] = False
    result = validate_experiment_spec(spec)
    assert result["status"] == "INVALID"
    assert any("privacy notice" in e for e in result["errors"])


def _test_ready_readiness():
    return assess_candidate_readiness(
        investigation_record={"candidate_id": "gap_synthetic_test_ready", "operational_status": "READY_FOR_FURTHER_RESEARCH"},
        claim_states={"demand_signal": "SUPPORTED", "gap_hypothesis": "SUPPORTED"},
        feasibility_status="FEASIBLE",
        economics_status="CALCULATED",
        low_cost_test_defined=True,
    )


def test_synthetic_full_qualification_path_can_reach_go_without_execution():
    readiness = _test_ready_readiness()
    assert readiness["status"] == "TEST_READY"
    gate = commercial_test_gate(readiness, experiment_spec=valid_spec(), external_execution_authorized=True)
    assert gate["status"] == "GO"
    assert gate["protocol_validation"]["status"] == "VALID"
    assert gate["execution_authorized"] is True
    assert gate["execution_performed"] is False
    assert gate["spend"] == 0
    assert gate["publication"] == "NONE"
    assert gate["orders"] == "NOT_OBSERVED"


def test_valid_protocol_without_external_authorization_remains_no_go():
    gate = commercial_test_gate(_test_ready_readiness(), experiment_spec=valid_spec(), external_execution_authorized=False)
    assert gate["status"] == "NO_GO"
    assert "external commercial execution is not authorized in this run" in gate["blocking_reasons"]
    assert gate["execution_performed"] is False


def test_invalid_protocol_cannot_reach_go_even_when_execution_authorized():
    spec = valid_spec()
    spec["payment_collection"] = True
    gate = commercial_test_gate(_test_ready_readiness(), experiment_spec=spec, external_execution_authorized=True)
    assert gate["status"] == "NO_GO"
    assert any("experiment protocol invalid" in blocker for blocker in gate["blocking_reasons"])
    assert gate["execution_performed"] is False


def test_current_real_candidates_still_refuse_commercial_execution(tmp_path):
    result = run_real_final_gate(project_root=ROOT, source_run="20260911T172216Z", output_dir=tmp_path / "final")
    assert result["candidates_evaluated"] == 11
    assert result["test_ready_count"] == 0
    assert result["commercial_go_count"] == 0
    assert result["commercial_no_go_count"] == 11
    assert result["execution"] == {
        "performed": False, "network_used": False, "spend": 0,
        "publication": "NONE", "orders": "NOT_OBSERVED",
    }


def test_protocol_validation_uses_no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("NETWORK_ACCESS_FORBIDDEN")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden)
    assert validate_experiment_spec(valid_spec())["status"] == "VALID"


def test_protocol_validation_does_not_mutate_input():
    spec = valid_spec()
    before = json.dumps(spec, sort_keys=True)
    validate_experiment_spec(spec)
    assert json.dumps(spec, sort_keys=True) == before
