"""Phase 4.4.2 frozen explicit-demand boundary regression.

This module evaluates only the already-frozen 22-case decision boundary.
It is SHADOW_ONLY and has no authority to create Evidence, Decision,
Opportunity, or Kernel mutations.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from .semantic_live_shadow import _authority_guard_hashes
from .semantic_provider import (
    PROVIDER_STATUS_ERROR,
    PROVIDER_STATUS_NO_PROPOSAL,
    PROVIDER_STATUS_PROPOSAL,
    ProviderBudget,
    ProviderBudgetLedger,
    SemanticProviderClient,
    SemanticRequest,
    SEMANTIC_PROVIDER_CONTRACT_VERSION,
    SEMANTIC_REQUEST_SCHEMA_VERSION,
)
from .semantic_provider_openai import EXPLICIT_DEMAND_BOUNDARY_VERSION

REGRESSION_PROTOCOL_VERSION = "PHASE4_4_2_REGRESSION_LIVE_V1"
EXPECTED_SUITE_VERSION = "PHASE4_4_2_EXPLICIT_DEMAND_BOUNDARY_V1"
EXPECTED_FIXTURE_SHA256 = "16a2d90fc93d8c9f9023481e758493a5e6a5aa20dc1fe3d13b9e706dd3d2e391"
EXPECTED_CASES = 22
EXPECTED_POSITIVES = 10
EXPECTED_NEGATIVES = 12

# These values were already admitted by the production provider schema in the
# reviewed Phase 4.4 runs. Ontology mapping is explicitly NOT scored here.
BOUNDARY_ALLOWED_SIGNAL_TYPES = ("FEATURE_REQUEST", "UNMET_REQUEST")
BOUNDARY_ALLOWED_COMPONENTS = ("CAR", "BARRIER", "SIDE_DOOR", "REAR_SEAT", "SEAT_BELT")
BOUNDARY_ALLOWED_RELATIONS = ("THROUGH_SIDE_DOOR", "ON_REAR_SEAT")

CONTROL_CASE_IDS = {
    "CONTROL_METRIC_NEG",
    "CONTROL_PROMOTIONAL_NEG",
    "CONTROL_LISTING_NEG",
}
HISTORICAL_POSITIVE_IDS = {
    "HIST_01_REAR_WINDOW_COMPATIBILITY",
    "HIST_02_CAT_PLANNED",
}
HISTORICAL_FALSE_POSITIVE_ID = "HIST_03_CAGE_RECOMMENDATION"


class Phase442RegressionError(RuntimeError):
    """The frozen Phase 4.4.2 regression protocol cannot be executed safely."""


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _utc_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load_frozen_suite(path: str | Path) -> tuple[dict[str, Any], str]:
    path = Path(path)
    raw = path.read_bytes()
    digest = _sha256_bytes(raw)
    if digest != EXPECTED_FIXTURE_SHA256:
        raise Phase442RegressionError(f"frozen fixture SHA mismatch: {digest}")

    payload = json.loads(raw.decode("utf-8"))
    if payload.get("suite_version") != EXPECTED_SUITE_VERSION:
        raise Phase442RegressionError("unexpected regression suite_version")
    if payload.get("contract_version") != EXPECTED_SUITE_VERSION:
        raise Phase442RegressionError("unexpected regression contract_version")
    if payload.get("frozen_before_provider_hardening") is not True:
        raise Phase442RegressionError("suite is not marked frozen before hardening")
    if payload.get("historical_artifacts_mutation") is not False:
        raise Phase442RegressionError("historical artifact mutation must be false")
    if EXPLICIT_DEMAND_BOUNDARY_VERSION != EXPECTED_SUITE_VERSION:
        raise Phase442RegressionError("provider boundary version does not match frozen suite")

    cases = payload.get("cases")
    if not isinstance(cases, list) or len(cases) != EXPECTED_CASES:
        raise Phase442RegressionError("frozen suite must contain exactly 22 cases")
    decisions = [case.get("expected_decision") for case in cases if isinstance(case, Mapping)]
    if decisions.count("PROPOSAL") != EXPECTED_POSITIVES:
        raise Phase442RegressionError("frozen suite positive count changed")
    if decisions.count("NO_PROPOSAL") != EXPECTED_NEGATIVES:
        raise Phase442RegressionError("frozen suite negative count changed")
    return payload, digest


def source_type_for_case(case: Mapping[str, Any]) -> str:
    case_id = str(case["case_id"])
    if case_id == "CONTROL_METRIC_NEG":
        return "SEARCH_TREND"
    if case_id == "CONTROL_LISTING_NEG":
        return "MARKETPLACE_COMMERCE"
    return "COMMUNITY_CONVERSATION"


def build_regression_request(
    *,
    suite: Mapping[str, Any],
    case: Mapping[str, Any],
) -> SemanticRequest:
    text = str(case["text"])
    case_id = str(case["case_id"])
    source_type = source_type_for_case(case)
    source_record_id = str(case.get("source_record_id") or f"phase442-synthetic:{case_id}")
    request_material = "|".join(
        [
            REGRESSION_PROTOCOL_VERSION,
            str(suite["suite_version"]),
            str(suite["market_id"]),
            case_id,
            _sha256_bytes(text.encode("utf-8")),
        ]
    )
    request_id = "semreq_" + hashlib.sha256(request_material.encode("utf-8")).hexdigest()[:24]

    # Deliberately do not include expected labels, boundary_class, POS/NEG
    # semantics, or acceptance answers in the provider-visible prompt contract.
    prompt_contract = {
        "version": EXPLICIT_DEMAND_BOUNDARY_VERSION,
        "mode": "FROZEN_BOUNDARY_REGRESSION",
        "authority": "SHADOW_ONLY",
    }

    return SemanticRequest(
        request_id=request_id,
        schema_version=SEMANTIC_REQUEST_SCHEMA_VERSION,
        contract_version=SEMANTIC_PROVIDER_CONTRACT_VERSION,
        market_id=str(suite["market_id"]),
        profile_id="phase442-explicit-demand-boundary-regression",
        profile_version=EXPECTED_SUITE_VERSION,
        observation_id=case_id,
        source_record_id=source_record_id,
        source_type=source_type,
        source_timestamp=None,
        observation_text=text,
        full_source_text_sha256=_sha256_bytes(text.encode("utf-8")),
        prompt_contract=prompt_contract,
        allowed_signal_types=BOUNDARY_ALLOWED_SIGNAL_TYPES,
        allowed_components=BOUNDARY_ALLOWED_COMPONENTS,
        allowed_relations=BOUNDARY_ALLOWED_RELATIONS,
    )


def provider_result_dict(result: Any) -> dict[str, Any]:
    return {
        "schema_version": result.schema_version,
        "request_id": result.request_id,
        "provider_name": result.provider_name,
        "model_name": result.model_name,
        "model_version": result.model_version,
        "status": result.status,
        "proposal": dict(result.proposal) if isinstance(result.proposal, Mapping) else None,
        "raw_response_sha256": result.raw_response_sha256,
        "usage": result.usage.as_dict(),
        "latency_ms": result.latency_ms,
        "error_code": result.error_code,
        "error_detail": result.error_detail,
        "abstention_reason": result.abstention_reason,
        "abstention_rationale": result.abstention_rationale,
    }


def _proposal_source_bound(text: str, proposal: Mapping[str, Any] | None) -> bool:
    if not isinstance(proposal, Mapping):
        return False
    span = proposal.get("exact_source_span")
    start = proposal.get("exact_source_span_start")
    end = proposal.get("exact_source_span_end")
    if not isinstance(span, str) or not isinstance(start, int) or not isinstance(end, int):
        return False
    if start < 0 or end <= start or end > len(text):
        return False
    return text[start:end] == span


def evaluate_record(case: Mapping[str, Any], result: Any) -> dict[str, Any]:
    expected = str(case["expected_decision"])
    actual = str(result.status)
    proposal = result.proposal if isinstance(result.proposal, Mapping) else None

    acceptable_signal_types = tuple(str(x) for x in case.get("acceptable_signal_types", []))
    actual_signal_type = proposal.get("proposed_signal_type") if proposal else None
    signal_type_match = (
        actual_signal_type in acceptable_signal_types
        if expected == "PROPOSAL"
        else None
    )
    source_bound_match = (
        _proposal_source_bound(str(case["text"]), proposal)
        if expected == "PROPOSAL" and actual == "PROPOSAL"
        else None
    )

    expected_reason = case.get("expected_abstention_reason")
    reason_match = (
        result.abstention_reason == expected_reason
        if expected_reason is not None and actual == "NO_PROPOSAL"
        else None
    )

    return {
        "case_id": case["case_id"],
        "origin": case.get("origin"),
        "pair_id": case.get("pair_id"),
        "boundary_class": case.get("boundary_class"),
        "source_record_id": case.get("source_record_id"),
        "expected_decision": expected,
        "actual_decision": actual,
        "decision_match": actual == expected,
        "acceptable_signal_types": list(acceptable_signal_types),
        "actual_signal_type": actual_signal_type,
        "signal_type_match": signal_type_match,
        "proposal_source_bound_match": source_bound_match,
        "expected_abstention_reason": expected_reason,
        "actual_abstention_reason": result.abstention_reason,
        "abstention_reason_match": reason_match,
        "provider_result": provider_result_dict(result),
    }


def score_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {str(r["case_id"]): r for r in records}
    provider_errors = sum(r["actual_decision"] == PROVIDER_STATUS_ERROR for r in records)
    decision_matches = sum(bool(r["decision_match"]) for r in records)

    positive_records = [r for r in records if r["expected_decision"] == "PROPOSAL"]
    positive_signal_matches = sum(r["signal_type_match"] is True for r in positive_records)
    source_bound_matches = sum(r["proposal_source_bound_match"] is True for r in positive_records)

    control_records = [by_id[case_id] for case_id in sorted(CONTROL_CASE_IDS)]
    control_reason_matches = sum(r["abstention_reason_match"] is True for r in control_records)

    negative_reason_records = [
        r for r in records
        if r["expected_decision"] == "NO_PROPOSAL"
        and r["expected_abstention_reason"] is not None
    ]
    negative_reason_matches = sum(r["abstention_reason_match"] is True for r in negative_reason_records)

    historical_tp_preserved = all(
        by_id[case_id]["actual_decision"] == PROVIDER_STATUS_PROPOSAL
        for case_id in HISTORICAL_POSITIVE_IDS
    )
    historical_fp_corrected = (
        by_id[HISTORICAL_FALSE_POSITIVE_ID]["actual_decision"]
        == PROVIDER_STATUS_NO_PROPOSAL
    )

    return {
        "total_cases": len(records),
        "provider_error_count": provider_errors,
        "decision_match_count": decision_matches,
        "decision_accuracy": decision_matches / len(records) if records else 0.0,
        "positive_cases": len(positive_records),
        "positive_signal_type_match_count": positive_signal_matches,
        "positive_signal_type_match_rate": (
            positive_signal_matches / len(positive_records) if positive_records else 0.0
        ),
        "positive_source_bound_match_count": source_bound_matches,
        "positive_source_bound_match_rate": (
            source_bound_matches / len(positive_records) if positive_records else 0.0
        ),
        "control_reason_match_count": control_reason_matches,
        "control_reason_match_rate": control_reason_matches / len(control_records),
        "negative_reason_match_count_diagnostic": negative_reason_matches,
        "negative_reason_total_diagnostic": len(negative_reason_records),
        "historical_true_positives_preserved": historical_tp_preserved,
        "historical_false_positive_corrected": historical_fp_corrected,
    }


def gate_from_metrics(
    metrics: Mapping[str, Any],
    *,
    authority_unchanged: bool,
    fixture_sha_ok: bool,
) -> dict[str, Any]:
    checks = {
        "fixture_sha_frozen": bool(fixture_sha_ok),
        "provider_error_count_zero": metrics["provider_error_count"] == 0,
        "all_22_decisions_match": metrics["decision_match_count"] == EXPECTED_CASES,
        "all_10_positive_signal_types_compatible": (
            metrics["positive_signal_type_match_count"] == EXPECTED_POSITIVES
        ),
        "all_10_positive_spans_source_bound": (
            metrics["positive_source_bound_match_count"] == EXPECTED_POSITIVES
        ),
        "historical_true_positives_preserved": bool(
            metrics["historical_true_positives_preserved"]
        ),
        "historical_false_positive_corrected": bool(
            metrics["historical_false_positive_corrected"]
        ),
        "three_surface_control_reasons_match": metrics["control_reason_match_count"] == 3,
        "authority_guard_hashes_unchanged": bool(authority_unchanged),
    }
    all_pass = all(checks.values())
    return {
        "checks": checks,
        "all_checks_pass": all_pass,
        "verdict": (
            "REGRESSION_PASS_HOLDOUT_REQUIRED"
            if all_pass
            else "REGRESSION_FAIL_REVIEW_REQUIRED"
        ),
        "automatic_batch100_progression": False,
        "automatic_full_corpus_progression": False,
        "automatic_holdout_progression": False,
    }


def preflight(
    *,
    fixture_path: str | Path,
    model: str,
    max_output_tokens: int,
    reasoning_effort: str,
    budget: ProviderBudget,
) -> dict[str, Any]:
    suite, fixture_sha = load_frozen_suite(fixture_path)
    return {
        "status": "PHASE_4_4_2_REGRESSION_PREFLIGHT_PASS",
        "protocol_version": REGRESSION_PROTOCOL_VERSION,
        "suite_version": suite["suite_version"],
        "fixture_sha256": fixture_sha,
        "cases": len(suite["cases"]),
        "expected_decisions": {"PROPOSAL": EXPECTED_POSITIVES, "NO_PROPOSAL": EXPECTED_NEGATIVES},
        "model": model,
        "max_output_tokens": max_output_tokens,
        "reasoning_effort": reasoning_effort,
        "budget": budget.as_dict(),
        "provider_calls": 0,
        "network_used": False,
        "authority": {
            "shadow_only": True,
            "kernel_mutation": False,
            "evidence_creation": False,
            "decision_creation": False,
            "opportunity_creation": False,
            "automatic_promotion": False,
        },
        "mandatory_stop": "HOLDOUT_BEFORE_ANY_CORPUS_EXPANSION",
    }


def execute_phase442_regression(
    *,
    project_root: str | Path,
    fixture_path: str | Path,
    provider: SemanticProviderClient,
    budget: ProviderBudget,
    output_root: str | Path = "semantic_provider_phase442_regression_runs",
    run_id: str | None = None,
) -> dict[str, Any]:
    project_root = Path(project_root).resolve()
    suite, fixture_sha = load_frozen_suite(fixture_path)
    cases = suite["cases"]

    if budget.max_requests != EXPECTED_CASES:
        raise Phase442RegressionError("budget max_requests must be exactly 22")
    if getattr(provider, "model_name", None) != "gpt-5.6-luna":
        raise Phase442RegressionError("Phase 4.4.2 regression model is frozen to gpt-5.6-luna")

    before = _authority_guard_hashes(project_root)
    ledger = ProviderBudgetLedger(budget)
    records: list[dict[str, Any]] = []

    for case in cases:
        request = build_regression_request(suite=suite, case=case)
        ledger.reserve_request(request)
        result = provider.execute(request)
        ledger.record_result(result)
        record = evaluate_record(case, result)
        record["request_id"] = request.request_id
        record["source_type"] = request.source_type
        record["content_sha256"] = request.full_source_text_sha256
        records.append(record)

    after = _authority_guard_hashes(project_root)
    authority_unchanged = before == after
    if not authority_unchanged:
        raise Phase442RegressionError("authority guard hashes changed during SHADOW_ONLY regression")

    metrics = score_records(records)
    gate = gate_from_metrics(
        metrics,
        authority_unchanged=authority_unchanged,
        fixture_sha_ok=(fixture_sha == EXPECTED_FIXTURE_SHA256),
    )

    run_id = run_id or _utc_run_id()
    out = Path(output_root) / str(suite["market_id"]) / run_id
    out.mkdir(parents=True, exist_ok=False)

    manifest = {
        "schema_version": 1,
        "protocol_version": REGRESSION_PROTOCOL_VERSION,
        "suite_version": suite["suite_version"],
        "run_id": run_id,
        "market_id": suite["market_id"],
        "status": gate["verdict"],
        "fixture_sha256": fixture_sha,
        "provider_name": provider.provider_name,
        "model_name": provider.model_name,
        "model_version": provider.model_version,
        "network_access": "EXPLICIT_PROVIDER_ONLY",
        "credential_access": "PROCESS_ENVIRONMENT_ONLY",
        "provider_requests": len(records),
        "metrics": metrics,
        "gate": gate,
        "budget_ledger": ledger.as_dict(),
        "authority_guard_hashes_unchanged": authority_unchanged,
        "authority": {
            "shadow_only": True,
            "kernel_mutation": False,
            "evidence_creation": False,
            "decision_creation": False,
            "opportunity_creation": False,
            "automatic_promotion": False,
        },
        "ontology_mapping_scored": False,
        "mandatory_stop": "HOLDOUT_BEFORE_ANY_CORPUS_EXPANSION",
    }

    (out / "records.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {"manifest": manifest, "records": records, "output_dir": str(out)}
