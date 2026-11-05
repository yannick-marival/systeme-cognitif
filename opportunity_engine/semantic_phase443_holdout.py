"""Phase 4.4.3 unseen cross-domain holdout for explicit-demand generalization."""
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

HOLDOUT_PROTOCOL_VERSION = "PHASE4_4_3_UNSEEN_HOLDOUT_LIVE_V1"
HOLDOUT_SUITE_VERSION = "PHASE4_4_3_UNSEEN_HOLDOUT_V1"
EXPECTED_CASES = 36
EXPECTED_POSITIVES = 18
EXPECTED_NEGATIVES = 18
CONTROL_CASE_IDS = {
    "H443_PHONE_04_NEG",
    "H443_SHIP_03_NEG",
    "H443_SHIP_04_NEG",
}
BOUNDARY_ALLOWED_SIGNAL_TYPES = ("FEATURE_REQUEST", "UNMET_REQUEST")
# Ontology mapping is not scored in this holdout.
BOUNDARY_ALLOWED_COMPONENTS = ("CAR", "BARRIER", "SIDE_DOOR", "REAR_SEAT", "SEAT_BELT")
BOUNDARY_ALLOWED_RELATIONS = ("THROUGH_SIDE_DOOR", "ON_REAR_SEAT")
NORMALIZATION = "CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS"


class Phase443HoldoutError(RuntimeError):
    pass


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _sha_file(path: Path) -> str:
    return _sha(path.read_bytes())


def _utc_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load_freeze(freeze_path: str | Path) -> dict[str, Any]:
    p = Path(freeze_path)
    payload = json.loads(p.read_text(encoding="utf-8"))
    if payload.get("freeze_version") != "PHASE4_4_3_HOLDOUT_FREEZE_V1":
        raise Phase443HoldoutError("unexpected freeze version")
    if payload.get("provider_execution_occurred") is not False:
        raise Phase443HoldoutError("freeze must precede provider execution")
    return payload


def load_fixture(fixture_path: str | Path, expected_sha: str) -> dict[str, Any]:
    p = Path(fixture_path)
    actual = _sha_file(p)
    if actual != expected_sha:
        raise Phase443HoldoutError(f"holdout fixture SHA mismatch: {actual}")
    payload = json.loads(p.read_text(encoding="utf-8"))
    if payload.get("suite_version") != HOLDOUT_SUITE_VERSION:
        raise Phase443HoldoutError("unexpected holdout suite version")
    cases = payload.get("cases")
    if not isinstance(cases, list) or len(cases) != EXPECTED_CASES:
        raise Phase443HoldoutError("holdout must contain exactly 36 cases")
    if sum(c.get("expected_decision") == "PROPOSAL" for c in cases) != EXPECTED_POSITIVES:
        raise Phase443HoldoutError("holdout positive count changed")
    if sum(c.get("expected_decision") == "NO_PROPOSAL" for c in cases) != EXPECTED_NEGATIVES:
        raise Phase443HoldoutError("holdout negative count changed")
    return payload


def source_type_for_case(case: Mapping[str, Any]) -> str:
    return str(case.get("source_type") or "COMMUNITY_CONVERSATION")


def build_request(suite: Mapping[str, Any], case: Mapping[str, Any]) -> SemanticRequest:
    text = str(case["text"])
    case_id = str(case["case_id"])
    material = "|".join(
        (
            HOLDOUT_PROTOCOL_VERSION,
            str(suite["suite_version"]),
            case_id,
            _sha(text.encode("utf-8")),
        )
    )
    request_id = "semreq_" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:24]
    return SemanticRequest(
        request_id=request_id,
        schema_version=SEMANTIC_REQUEST_SCHEMA_VERSION,
        contract_version=SEMANTIC_PROVIDER_CONTRACT_VERSION,
        market_id="PHASE443_CROSS_DOMAIN_HOLDOUT",
        profile_id="phase443-unseen-cross-domain",
        profile_version=HOLDOUT_SUITE_VERSION,
        observation_id=case_id,
        source_record_id=f"phase443-holdout:{case_id}",
        source_type=source_type_for_case(case),
        source_timestamp=None,
        observation_text=text,
        full_source_text_sha256=_sha(text.encode("utf-8")),
        prompt_contract={
            "version": EXPLICIT_DEMAND_BOUNDARY_VERSION,
            "mode": "UNSEEN_HOLDOUT",
            "authority": "SHADOW_ONLY",
        },
        allowed_signal_types=BOUNDARY_ALLOWED_SIGNAL_TYPES,
        allowed_components=BOUNDARY_ALLOWED_COMPONENTS,
        allowed_relations=BOUNDARY_ALLOWED_RELATIONS,
    )


def _find_occurrences(text: str, span: str) -> list[int]:
    out: list[int] = []
    pos = 0
    while True:
        idx = text.find(span, pos)
        if idx < 0:
            return out
        out.append(idx)
        pos = idx + 1


def canonicalize_unique_verbatim(text: str, proposal: Mapping[str, Any] | None) -> tuple[dict | None, list[str], bool]:
    if not isinstance(proposal, Mapping):
        return None, [], False
    p = dict(proposal)
    span = p.get("exact_source_span")
    start = p.get("exact_source_span_start")
    end = p.get("exact_source_span_end")
    if not isinstance(span, str) or not span:
        return p, [], False

    if isinstance(start, int) and isinstance(end, int):
        if 0 <= start < end <= len(text) and text[start:end] == span:
            return p, [], True

    occ = _find_occurrences(text, span)
    if len(occ) != 1:
        return p, [], False

    start2 = occ[0]
    p["exact_source_span_start"] = start2
    p["exact_source_span_end"] = start2 + len(span)
    return p, [NORMALIZATION], True


def result_dict(result: Any) -> dict[str, Any]:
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


def evaluate(case: Mapping[str, Any], result: Any) -> dict[str, Any]:
    expected = str(case["expected_decision"])
    actual = str(result.status)
    proposal_raw = result.proposal if isinstance(result.proposal, Mapping) else None
    proposal_canonical, normalizations, source_bound = canonicalize_unique_verbatim(
        str(case["text"]), proposal_raw
    ) if expected == "PROPOSAL" and actual == "PROPOSAL" else (None, [], None)

    expected_reason = case.get("expected_abstention_reason")
    reason_match = (
        result.abstention_reason == expected_reason
        if expected_reason is not None and actual == "NO_PROPOSAL"
        else None
    )

    actual_signal = proposal_raw.get("proposed_signal_type") if proposal_raw else None

    return {
        "case_id": case["case_id"],
        "domain": case["domain"],
        "source_type": source_type_for_case(case),
        "expected_decision": expected,
        "actual_decision": actual,
        "decision_match": expected == actual,
        "expected_abstention_reason": expected_reason,
        "actual_abstention_reason": result.abstention_reason,
        "abstention_reason_match": reason_match,
        "actual_signal_type_diagnostic": actual_signal,
        "proposal_source_bound_after_canonicalization": source_bound,
        "normalizations": normalizations,
        "canonical_proposal": proposal_canonical,
        "provider_result": result_dict(result),
    }


def score(records: list[dict[str, Any]]) -> dict[str, Any]:
    positives = [r for r in records if r["expected_decision"] == "PROPOSAL"]
    controls = [r for r in records if r["case_id"] in CONTROL_CASE_IDS]
    domains = sorted({r["domain"] for r in records})

    by_domain: dict[str, dict[str, int]] = {}
    for domain in domains:
        subset = [r for r in records if r["domain"] == domain]
        by_domain[domain] = {
            "total": len(subset),
            "decision_matches": sum(bool(r["decision_match"]) for r in subset),
            "provider_errors": sum(r["actual_decision"] == PROVIDER_STATUS_ERROR for r in subset),
        }

    return {
        "total_cases": len(records),
        "provider_error_count": sum(r["actual_decision"] == PROVIDER_STATUS_ERROR for r in records),
        "decision_match_count": sum(bool(r["decision_match"]) for r in records),
        "decision_accuracy": sum(bool(r["decision_match"]) for r in records) / len(records),
        "positive_cases": len(positives),
        "positive_source_bound_count": sum(r["proposal_source_bound_after_canonicalization"] is True for r in positives),
        "positive_source_bound_rate": sum(r["proposal_source_bound_after_canonicalization"] is True for r in positives) / len(positives),
        "normalization_count": sum(len(r["normalizations"]) for r in positives),
        "control_reason_match_count": sum(r["abstention_reason_match"] is True for r in controls),
        "control_reason_match_rate": sum(r["abstention_reason_match"] is True for r in controls) / len(controls),
        "signal_type_counts_diagnostic": {
            "FEATURE_REQUEST": sum(r["actual_signal_type_diagnostic"] == "FEATURE_REQUEST" for r in positives),
            "UNMET_REQUEST": sum(r["actual_signal_type_diagnostic"] == "UNMET_REQUEST" for r in positives),
        },
        "by_domain": by_domain,
    }


def make_gate(metrics: Mapping[str, Any], *, authority_unchanged: bool, provider_sha_ok: bool, fixture_sha_ok: bool) -> dict[str, Any]:
    checks = {
        "provider_sha_frozen": provider_sha_ok,
        "fixture_sha_frozen": fixture_sha_ok,
        "provider_error_count_zero": metrics["provider_error_count"] == 0,
        "all_36_decisions_match": metrics["decision_match_count"] == EXPECTED_CASES,
        "all_18_positive_spans_source_bound": metrics["positive_source_bound_count"] == EXPECTED_POSITIVES,
        "three_surface_control_reasons_match": metrics["control_reason_match_count"] == 3,
        "authority_guard_hashes_unchanged": authority_unchanged,
    }
    all_pass = all(checks.values())
    return {
        "checks": checks,
        "all_checks_pass": all_pass,
        "verdict": (
            "HOLDOUT_PASS_HUMAN_REVIEW_REQUIRED"
            if all_pass
            else "HOLDOUT_FAIL_REVIEW_REQUIRED"
        ),
        "signal_subtype_scored": False,
        "automatic_community_expansion": False,
        "automatic_batch100_progression": False,
        "automatic_full_corpus_progression": False,
    }


def preflight(*, freeze_path: str | Path, fixture_path: str | Path, provider_path: str | Path, model: str, budget: ProviderBudget) -> dict[str, Any]:
    freeze = load_freeze(freeze_path)
    fixture_sha = str(freeze["fixture_sha256"])
    suite = load_fixture(fixture_path, fixture_sha)
    provider_sha = _sha_file(Path(provider_path))
    if provider_sha != freeze["provider_sha256"]:
        raise Phase443HoldoutError("provider SHA changed after holdout freeze")
    return {
        "status": "PHASE_4_4_3_HOLDOUT_PREFLIGHT_PASS",
        "protocol_version": HOLDOUT_PROTOCOL_VERSION,
        "suite_version": suite["suite_version"],
        "cases": EXPECTED_CASES,
        "expected_decisions": {"PROPOSAL": EXPECTED_POSITIVES, "NO_PROPOSAL": EXPECTED_NEGATIVES},
        "fixture_sha256": fixture_sha,
        "provider_sha256": provider_sha,
        "model": model,
        "budget": budget.as_dict(),
        "provider_calls": 0,
        "network_used": False,
        "mandatory_stop": "HUMAN_REVIEW_HOLDOUT_BEFORE_COMMUNITY_EXPANSION",
    }


def execute_holdout(
    *,
    project_root: str | Path,
    freeze_path: str | Path,
    fixture_path: str | Path,
    provider_path: str | Path,
    provider: SemanticProviderClient,
    budget: ProviderBudget,
    output_root: str | Path = "semantic_provider_phase443_holdout_runs",
    run_id: str | None = None,
) -> dict[str, Any]:
    project_root = Path(project_root).resolve()
    freeze = load_freeze(freeze_path)
    fixture_sha = str(freeze["fixture_sha256"])
    suite = load_fixture(fixture_path, fixture_sha)
    provider_sha = _sha_file(Path(provider_path))

    if provider_sha != freeze["provider_sha256"]:
        raise Phase443HoldoutError("provider SHA changed after holdout freeze")
    if budget.max_requests != EXPECTED_CASES:
        raise Phase443HoldoutError("budget max_requests must be exactly 36")
    if getattr(provider, "model_name", None) != "gpt-5.6-luna":
        raise Phase443HoldoutError("holdout model is frozen to gpt-5.6-luna")

    before = _authority_guard_hashes(project_root)
    ledger = ProviderBudgetLedger(budget)
    records: list[dict[str, Any]] = []

    for case in suite["cases"]:
        request = build_request(suite, case)
        ledger.reserve_request(request)
        result = provider.execute(request)
        ledger.record_result(result)
        record = evaluate(case, result)
        record["request_id"] = request.request_id
        record["content_sha256"] = request.full_source_text_sha256
        records.append(record)

    after = _authority_guard_hashes(project_root)
    authority_unchanged = before == after
    if not authority_unchanged:
        raise Phase443HoldoutError("authority guard hashes changed during holdout")

    metrics = score(records)
    gate = make_gate(
        metrics,
        authority_unchanged=authority_unchanged,
        provider_sha_ok=True,
        fixture_sha_ok=True,
    )

    run_id = run_id or _utc_id()
    out = Path(output_root) / "PHASE443_CROSS_DOMAIN_HOLDOUT" / run_id
    out.mkdir(parents=True, exist_ok=False)

    manifest = {
        "schema_version": 1,
        "protocol_version": HOLDOUT_PROTOCOL_VERSION,
        "suite_version": suite["suite_version"],
        "run_id": run_id,
        "status": gate["verdict"],
        "scientific_interpretation": "UNSEEN_HOLDOUT_GENERALIZATION_TEST",
        "fixture_sha256": fixture_sha,
        "provider_sha256_at_freeze": freeze["provider_sha256"],
        "provider_sha256_at_execution": provider_sha,
        "provider_requests": len(records),
        "provider_name": provider.provider_name,
        "model_name": provider.model_name,
        "model_version": provider.model_version,
        "network_access": "EXPLICIT_PROVIDER_ONLY",
        "credential_access": "PROCESS_ENVIRONMENT_ONLY",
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
        "mandatory_stop": "HUMAN_REVIEW_HOLDOUT_BEFORE_COMMUNITY_EXPANSION",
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
