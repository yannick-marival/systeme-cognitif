from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import pytest

from reliability.baseline import load_baseline_manifest, verify_source_integrity
from reliability.contracts import (
    ContractViolation,
    validate_compositional_contract,
    validate_discovery_contract,
    validate_investigation_semantics,
    validate_kernel_contract,
    validate_triage_contract,
)
from reliability.fingerprint import diff_values, semantic_fingerprints, semantic_normalize, semantic_views
from reliability.guards import CredentialAccessForbidden, NetworkAccessForbidden, credential_access_guard, network_kill_switch
from reliability.replay import load_run_artifacts, replay_once

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "first_real_discovery_runs" / "20260911T172216Z"
BASELINE = "20260911T172216Z"


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_baseline_manifest_and_source_integrity_are_valid():
    manifest = load_baseline_manifest(ROOT, BASELINE)
    result = verify_source_integrity(ROOT, manifest)
    assert result["status"] == "PASS"
    assert result["mismatches"] == []


def test_baseline_semantic_fingerprints_match_manifest():
    artifacts = load_run_artifacts(RUN)
    triage = _json(RUN / "candidate_triage" / "candidate_triage.json")
    actual = semantic_fingerprints(**artifacts, triage=triage)
    expected = _json(ROOT / "reliability" / "baselines" / BASELINE / "semantic_fingerprints.json")
    assert actual == expected


def test_kernel_discovery_compositional_and_triage_contracts_pass_baseline():
    artifacts = load_run_artifacts(RUN)
    triage = _json(RUN / "candidate_triage" / "candidate_triage.json")
    assert validate_kernel_contract(artifacts["kernel_journal"])["status"] == "PASS"
    assert validate_discovery_contract(artifacts["analysis"])["status"] == "PASS"
    assert validate_compositional_contract(artifacts["analysis"])["status"] == "PASS"
    assert validate_triage_contract(artifacts["analysis"], triage)["status"] == "PASS"


def test_network_kill_switch_blocks_socket_access():
    import socket
    with network_kill_switch() as guard:
        with pytest.raises(NetworkAccessForbidden):
            socket.create_connection(("example.invalid", 443), timeout=0.01)
    assert guard["attempts"]


def test_credential_guard_blocks_sensitive_env_read_without_exposing_value():
    import os
    with credential_access_guard() as guard:
        with pytest.raises(CredentialAccessForbidden):
            os.environ.get("EBAY_CLIENT_SECRET")
    assert guard["attempts"] == ["EBAY_CLIENT_SECRET"]


def test_offline_replay_matches_baseline_semantics_and_uses_no_network_or_credentials():
    baseline_artifacts = load_run_artifacts(RUN)
    baseline_views = semantic_views(**baseline_artifacts)
    replay = replay_once(ROOT)
    for component in ("discovery", "compositional", "kernel", "opportunity_engine"):
        assert diff_values(baseline_views[component], replay["views"][component]) == []
    assert replay["network_attempts"] == []
    assert replay["credential_attempts"] == []


def test_semantic_diff_tolerates_bounded_cross_platform_float_noise():
    value = 13.43663685140531
    one_ulp = math.nextafter(value, math.inf)
    two_ulp = math.nextafter(one_ulp, math.inf)
    assert diff_values({"value": value}, {"value": one_ulp}) == []
    assert diff_values({"value": value}, {"value": two_ulp}) == []


def test_semantic_diff_rejects_float_change_beyond_ulp_budget():
    value = 13.43663685140531
    changed = value
    for _ in range(3):
        changed = math.nextafter(changed, math.inf)
    diffs = diff_values({"value": value}, {"value": changed})
    assert diffs == [{"path": "$.value", "baseline": value, "replay": changed}]


def test_semantic_normalizer_is_deterministic_and_opaque_id_insensitive():
    left = {"id": "clm_aabbccddeeff0011", "created_at": "a", "proposition": "cfg dcfg_aabbccddeeff0011", "stable": 3}
    right = {"id": "clm_ffeeddccbbaa0011", "created_at": "b", "proposition": "cfg dcfg_ffeeddccbbaa0011", "stable": 3}
    assert semantic_normalize(left) == semantic_normalize(right)


def test_failure_injection_source_record_change_is_visible_in_semantic_diff():
    baseline = _json(RUN / "analysis.json")
    changed = copy.deepcopy(baseline)
    changed["demand"]["signals"][0]["source_record_id"] = "youtube-comment:DIFFERENT"
    left = semantic_normalize(baseline)
    right = semantic_normalize(changed)
    diffs = diff_values(left, right)
    assert any("source_record_id" in item["path"] for item in diffs)


def test_failure_injection_cross_listing_full_configuration_is_rejected():
    analysis = _json(RUN / "analysis.json")
    changed = copy.deepcopy(analysis)
    comp = changed["compositional_representation"]
    target = next(item for item in comp["demand_configurations"] if len(item["required_components"]) >= 2)
    comparison = next(item for item in comp["comparisons"] if item["demand_configuration_id"] == target["configuration_id"])
    comparison["comparison_status"] = "FULL_CONFIGURATION_VISIBLE"
    comparison["matched_required_components"] = [
        {"demand_component": target["required_components"][0], "listing_component_evidence": []}
    ]
    comparison["unmatched_required_components"] = target["required_components"][1:]
    with pytest.raises(ContractViolation, match="CROSS_LISTING_COMPONENT_COMPOSITION"):
        validate_compositional_contract(changed)


@pytest.mark.parametrize("record", [
    {"operational_status": "WATCHING", "knowledge_state": "SUPPORTED"},
    {"operational_status": "DOWNRANKED", "knowledge_state": "REFUTED"},
    {"operational_status": "STOPPED", "knowledge_state": "REFUTED"},
])
def test_failure_injection_operational_status_cannot_become_kernel_truth(record):
    with pytest.raises(ContractViolation, match="INVESTIGATION_EPISTEMIC_COLLAPSE"):
        validate_investigation_semantics(record)


def test_failure_injection_ready_for_research_cannot_create_opportunity():
    with pytest.raises(ContractViolation, match="INVESTIGATION_BUSINESS_COLLAPSE"):
        validate_investigation_semantics({
            "operational_status": "READY_FOR_FURTHER_RESEARCH",
            "knowledge_state": "UNKNOWN",
            "opportunity_candidate_created": True,
        })


def test_failure_injection_investigation_observation_is_not_evidence():
    with pytest.raises(ContractViolation, match="INVESTIGATION_OBSERVATION_EVIDENCE_COLLAPSE"):
        validate_investigation_semantics({"investigation_observation_is_evidence": True})


def test_failure_injection_historical_marketplace_mode_is_rejected():
    analysis = _json(RUN / "analysis.json")
    changed = copy.deepcopy(analysis)
    changed["temporal_guards"]["marketplace_temporal_mode"] = "HISTORICAL"
    with pytest.raises(ContractViolation, match="MARKETPLACE_TEMPORAL_MODE"):
        validate_discovery_contract(changed)


def test_failure_injection_candidate_count_change_is_visible():
    analysis = _json(RUN / "analysis.json")
    changed = copy.deepcopy(analysis)
    changed["gap_candidates"]["positioning"].pop()
    changed["counts"]["positioning_gap_candidates"] -= 1
    assert semantic_fingerprints(
        analysis=analysis,
        kernel_journal={"schema_version": 1, "events": []},
        opportunity_journal={"schema_version": 1, "events": []},
    )["discovery"] != semantic_fingerprints(
        analysis=changed,
        kernel_journal={"schema_version": 1, "events": []},
        opportunity_journal={"schema_version": 1, "events": []},
    )["discovery"]


def test_candidate_investigation_artifact_contract_passes():
    import json
    from reliability.contracts import validate_candidate_investigation_artifact
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    payload = json.loads((root / "candidate_investigation_runs/20260911T172216Z/candidate_investigation_records.json").read_text(encoding="utf-8"))
    result = validate_candidate_investigation_artifact(payload)
    assert result["status"] == "PASS"
    assert result["records"] == 11
