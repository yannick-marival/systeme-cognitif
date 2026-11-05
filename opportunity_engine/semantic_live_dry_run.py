"""Phase 4.3 live 30+5 semantic-provider SHADOW dry-run.

Consumes the frozen Phase 4.1 sample exactly as planned, executes 30 primary
provider requests plus the 5 pre-selected replay requests, computes predefined
quality/replay metrics, and stops at a mandatory human-review gate.

No Evidence, Decision, Opportunity, Kernel mutation, or automatic promotion is
permitted by this module.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Mapping

from .market_profile import load_market_profile
from .semantic_abstention_audit import assess_content_quality, abstention_audit_flag
from .semantic_proposal_audit import assess_proposal_grounding
from .semantic_live_shadow import (
    SemanticLiveShadowError,
    _authority_guard_hashes,
    _canonicalize_mapping_against_context,
    _context_from_import,
    _load_import_index,
    _load_plan,
    _validate_mapping_against_context,
)
from .semantic_provider import (
    PROVIDER_STATUS_ERROR,
    PROVIDER_STATUS_NO_PROPOSAL,
    PROVIDER_STATUS_PROPOSAL,
    ProviderBudget,
    ProviderBudgetLedger,
    SemanticProviderClient,
    build_semantic_request,
    result_to_proposal_mapping,
)
from .semantic_shadow import ProviderOutputError, sha256_file, sha256_text

LIVE_DRY_RUN_SCHEMA_VERSION = 1
LIVE_DRY_RUN_PROTOCOL_VERSION = "SEMANTIC_PROVIDER_LIVE_DRY_RUN_V1"
PRIMARY_SAMPLE_SIZE = 30
REPLAY_SAMPLE_SIZE = 5

# Frozen before live 30-observation execution.
DEFAULT_GATES = {
    "max_provider_error_rate": 0.05,
    "min_schema_valid_rate": 0.95,
    "min_validator_acceptance_rate": 0.95,
    "max_missing_support_rate": 0.05,
    "max_unsupported_assertion_rate": 0.05,
    "min_replay_status_match_rate": 0.80,
    "min_replay_semantic_match_rate": 0.80,
}


class SemanticLiveDryRunError(RuntimeError):
    pass


def _utc_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _planned_items(plan: Mapping[str, Any], section: str, expected: int) -> list[dict[str, Any]]:
    raw = plan.get(section)
    items = raw.get("items") if isinstance(raw, Mapping) else None
    selected = raw.get("selected") if isinstance(raw, Mapping) else None
    if selected != expected or not isinstance(items, list) or len(items) != expected:
        raise SemanticLiveDryRunError(f"{section} must contain exactly {expected} frozen items")
    result: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, Mapping):
            raise SemanticLiveDryRunError(f"{section} contains invalid item")
        family = item.get("source_family")
        record_id = item.get("source_record_id")
        content_sha = item.get("content_sha256")
        if not all(isinstance(v, str) and v for v in (family, record_id, content_sha)):
            raise SemanticLiveDryRunError(f"{section} item missing frozen identity")
        result.append(dict(item))
    return result


def _semantic_signature(record: Mapping[str, Any]) -> str | None:
    """Stable semantic signature excluding rationale/confidence prose."""
    if record.get("validation_status") == "NO_PROPOSAL":
        return "NO_PROPOSAL"
    if record.get("validation_status") != "VALID_SHADOW_PROPOSAL":
        return None
    mapping = record.get("validated_proposal")
    if not isinstance(mapping, Mapping):
        return None
    payload = {
        "decision": "PROPOSAL",
        "exact_source_span": mapping.get("exact_source_span"),
        "exact_source_span_start": mapping.get("exact_source_span_start"),
        "exact_source_span_end": mapping.get("exact_source_span_end"),
        "proposed_signal_type": mapping.get("proposed_signal_type"),
        "proposed_components": sorted(mapping.get("proposed_components") or []),
        "proposed_relations": sorted(mapping.get("proposed_relations") or []),
        "language": mapping.get("language"),
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _execute_one(
    *, item: Mapping[str, Any], import_index: Mapping[tuple[str, str], Mapping[str, Any]],
    market_id: str, profile: Any, profile_sha: str, provider: SemanticProviderClient,
    ledger: ProviderBudgetLedger, pass_kind: str,
) -> dict[str, Any]:
    family = str(item["source_family"])
    record_id = str(item["source_record_id"])
    row = import_index.get((family, record_id))
    if row is None:
        raise SemanticLiveDryRunError(f"planned record missing from imports: {family}/{record_id}")
    content = row.get("content")
    if not isinstance(content, str) or sha256_text(content) != item.get("content_sha256"):
        raise SemanticLiveDryRunError(f"planned content hash mismatch: {family}/{record_id}")

    context = _context_from_import(
        row=row, family=family, market_id=market_id,
        profile=profile, profile_sha256=profile_sha,
    )
    request = build_semantic_request(context)
    ledger.reserve_request(request)
    result = provider.execute(request)
    ledger.record_result(result)

    validation_status = "NOT_APPLICABLE"
    validation_failures: list[str] = []
    normalizations: list[str] = []
    mapping = None
    if result.status == PROVIDER_STATUS_PROPOSAL:
        try:
            mapping = result_to_proposal_mapping(result)
            if mapping is not None:
                mapping, normalizations = _canonicalize_mapping_against_context(mapping, context)
                validation_status, validation_failures = _validate_mapping_against_context(mapping, context)
        except (ProviderOutputError, ValueError) as exc:
            validation_status = "INVALID_SCHEMA"
            validation_failures = [str(exc)]
    elif result.status == PROVIDER_STATUS_NO_PROPOSAL:
        validation_status = "NO_PROPOSAL"
    elif result.status == PROVIDER_STATUS_ERROR:
        validation_status = "PROVIDER_ERROR"

    return {
        "pass_kind": pass_kind,
        "source_family": family,
        "source_record_id": record_id,
        "content_sha256": str(item["content_sha256"]),
        "request_id": request.request_id,
        "provider_result": result.as_dict(),
        "validated_proposal": dict(mapping) if isinstance(mapping, Mapping) else None,
        "validation_status": validation_status,
        "validation_failures": validation_failures,
        "normalizations": normalizations,
    }


def _rate(numerator: int, denominator: int) -> float | None:
    return None if denominator == 0 else numerator / denominator



def _attach_abstention_audit(
    records: list[dict[str, Any]],
    import_index: Mapping[tuple[str, str], Mapping[str, Any]],
) -> list[dict[str, Any]]:
    # Attach deterministic Phase 4.2.1 audit metadata without changing authority.
    enriched: list[dict[str, Any]] = []
    for record in records:
        family = str(record["source_family"])
        record_id = str(record["source_record_id"])
        row = import_index.get((family, record_id))
        if row is None:
            raise SemanticLiveDryRunError(
                f"audit source missing from imports: {family}/{record_id}"
            )
        content = row.get("content")
        if not isinstance(content, str):
            raise SemanticLiveDryRunError(
                f"audit source content missing: {family}/{record_id}"
            )
        quality = assess_content_quality(family, content)
        provider_status = str(record["provider_result"]["status"])
        item = dict(record)
        item["content_quality"] = quality.as_dict()
        item["abstention_audit_flag"] = abstention_audit_flag(
            provider_status=provider_status,
            content_classification=quality.classification,
        )
        audit_proposal = item.get("validated_proposal") or item["provider_result"].get("proposal")
        item["proposal_grounding_audit"] = assess_proposal_grounding(
            content,
            audit_proposal,
        ).as_dict()
        enriched.append(item)
    return enriched


def _count_primary(records: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(records)
    provider_errors = sum(r["provider_result"]["status"] == PROVIDER_STATUS_ERROR for r in records)
    proposals = sum(r["provider_result"]["status"] == PROVIDER_STATUS_PROPOSAL for r in records)
    no_proposals = sum(r["provider_result"]["status"] == PROVIDER_STATUS_NO_PROPOSAL for r in records)
    invalid_schema = sum(r["validation_status"] == "INVALID_SCHEMA" for r in records)
    valid_proposals = sum(r["validation_status"] == "VALID_SHADOW_PROPOSAL" for r in records)
    missing_support = sum("INVALID_EXACT_SOURCE_SPAN" in r["validation_failures"] for r in records)
    unsupported = sum(
        any(x in r["validation_failures"] for x in ("INVALID_SIGNAL_TYPE", "INVALID_COMPONENT", "INVALID_RELATION"))
        for r in records
    )
    schema_valid = total - provider_errors - invalid_schema

    by_family: dict[str, dict[str, int]] = {}
    for r in records:
        fam = r["source_family"]
        bucket = by_family.setdefault(fam, {"total": 0, "PROPOSAL": 0, "NO_PROPOSAL": 0, "ERROR": 0, "VALID_SHADOW_PROPOSAL": 0})
        bucket["total"] += 1
        bucket[r["provider_result"]["status"]] += 1
        if r["validation_status"] == "VALID_SHADOW_PROPOSAL":
            bucket["VALID_SHADOW_PROPOSAL"] += 1


    content_quality_counts: dict[str, int] = {}
    abstention_reason_counts: dict[str, int] = {}
    abstention_audit_flag_counts: dict[str, int] = {}
    proposal_grounding_audit_counts: dict[str, int] = {}
    for record in records:
        audit_class = str(record["content_quality"]["classification"])
        content_quality_counts[audit_class] = content_quality_counts.get(audit_class, 0) + 1
        audit_reason = record["provider_result"].get("abstention_reason")
        if isinstance(audit_reason, str) and audit_reason:
            abstention_reason_counts[audit_reason] = abstention_reason_counts.get(audit_reason, 0) + 1
        audit_flag = str(record["abstention_audit_flag"])
        abstention_audit_flag_counts[audit_flag] = abstention_audit_flag_counts.get(audit_flag, 0) + 1
        grounding_status = str(record["proposal_grounding_audit"]["status"])
        proposal_grounding_audit_counts[grounding_status] = proposal_grounding_audit_counts.get(grounding_status, 0) + 1

    return {
        "total_primary_requests": total,
        "provider_error_count": provider_errors,
        "proposal_count": proposals,
        "no_proposal_count": no_proposals,
        "schema_valid_count": schema_valid,
        "valid_shadow_proposal_count": valid_proposals,
        "invalid_schema_count": invalid_schema,
        "missing_support_count": missing_support,
        "unsupported_assertion_count": unsupported,
        "provider_error_rate": _rate(provider_errors, total),
        "proposal_rate": _rate(proposals, total),
        "no_proposal_rate": _rate(no_proposals, total),
        "schema_valid_rate": _rate(schema_valid, total),
        "validator_acceptance_rate": _rate(valid_proposals, proposals),
        "missing_support_rate": _rate(missing_support, proposals),
        "unsupported_assertion_rate": _rate(unsupported, proposals),
        "content_quality_counts": content_quality_counts,
        "abstention_reason_counts": abstention_reason_counts,
        "abstention_audit_flag_counts": abstention_audit_flag_counts,
        "proposal_grounding_audit_counts": proposal_grounding_audit_counts,
        "by_source_family": by_family,
    }


def _replay_metrics(primary: list[dict[str, Any]], replay: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    primary_index = {(r["source_family"], r["source_record_id"]): r for r in primary}
    pairs: list[dict[str, Any]] = []
    status_matches = 0
    semantic_matches = 0
    for rr in replay:
        key = (rr["source_family"], rr["source_record_id"])
        pr = primary_index.get(key)
        if pr is None:
            raise SemanticLiveDryRunError(f"replay item not found in primary sample: {key}")
        p_status = pr["provider_result"]["status"]
        r_status = rr["provider_result"]["status"]
        status_match = p_status == r_status
        if status_match:
            status_matches += 1
        p_sig = _semantic_signature(pr)
        r_sig = _semantic_signature(rr)
        semantic_match = p_sig is not None and r_sig is not None and p_sig == r_sig
        if semantic_match:
            semantic_matches += 1
        pairs.append({
            "source_family": key[0],
            "source_record_id": key[1],
            "primary_status": p_status,
            "replay_status": r_status,
            "status_match": status_match,
            "semantic_match": semantic_match,
            "primary_validation_status": pr["validation_status"],
            "replay_validation_status": rr["validation_status"],
        })
    total = len(pairs)
    return ({
        "total_replay_requests": total,
        "status_match_count": status_matches,
        "semantic_match_count": semantic_matches,
        "replay_status_match_rate": _rate(status_matches, total),
        "replay_semantic_match_rate": _rate(semantic_matches, total),
    }, pairs)


def _gate_eval(metrics: Mapping[str, Any], replay: Mapping[str, Any], authority_unchanged: bool) -> dict[str, Any]:
    gates = dict(DEFAULT_GATES)
    checks: dict[str, dict[str, Any]] = {}

    def add(name: str, value: float | None, op: str, threshold: float, *, na_pass: bool = False) -> None:
        if value is None:
            passed = na_pass
            status = "NOT_APPLICABLE" if na_pass else "FAIL"
        elif op == "<=":
            passed = value <= threshold
            status = "PASS" if passed else "FAIL"
        else:
            passed = value >= threshold
            status = "PASS" if passed else "FAIL"
        checks[name] = {"value": value, "operator": op, "threshold": threshold, "status": status, "passed": passed}

    add("provider_error_rate", metrics.get("provider_error_rate"), "<=", gates["max_provider_error_rate"])
    add("schema_valid_rate", metrics.get("schema_valid_rate"), ">=", gates["min_schema_valid_rate"])
    add("validator_acceptance_rate", metrics.get("validator_acceptance_rate"), ">=", gates["min_validator_acceptance_rate"], na_pass=True)
    add("missing_support_rate", metrics.get("missing_support_rate"), "<=", gates["max_missing_support_rate"], na_pass=True)
    add("unsupported_assertion_rate", metrics.get("unsupported_assertion_rate"), "<=", gates["max_unsupported_assertion_rate"], na_pass=True)
    add("replay_status_match_rate", replay.get("replay_status_match_rate"), ">=", gates["min_replay_status_match_rate"])
    add("replay_semantic_match_rate", replay.get("replay_semantic_match_rate"), ">=", gates["min_replay_semantic_match_rate"])
    checks["authority_guard_hashes_unchanged"] = {
        "value": authority_unchanged, "operator": "==", "threshold": True,
        "status": "PASS" if authority_unchanged else "FAIL", "passed": authority_unchanged,
    }
    passed = all(c["passed"] for c in checks.values())
    return {
        "predefined_gates": gates,
        "checks": checks,
        "all_checks_pass": passed,
        "verdict": "DRY_RUN_PASS_REVIEW_REQUIRED" if passed else "DRY_RUN_FAIL_REVIEW_REQUIRED",
        "human_review_required": True,
        "automatic_batch_100_progression": False,
        "automatic_full_corpus_progression": False,
    }


def execute_live_shadow_dry_run(
    *, project_root: str | Path, market_id: str, plan_path: str | Path,
    imports_root: str | Path, profile_path: str | Path,
    provider: SemanticProviderClient, budget: ProviderBudget,
    output_root: str | Path = "semantic_provider_dry_runs", run_id: str | None = None,
) -> dict[str, Any]:
    project_root = Path(project_root).resolve()
    plan, plan_hash = _load_plan(Path(plan_path).resolve())
    if plan.get("market_id") != market_id:
        raise SemanticLiveDryRunError("plan market does not match requested market")
    primary_items = _planned_items(plan, "sample", PRIMARY_SAMPLE_SIZE)
    replay_items = _planned_items(plan, "replay_stability_sample", REPLAY_SAMPLE_SIZE)
    primary_keys = {(i["source_family"], i["source_record_id"]) for i in primary_items}
    if any((i["source_family"], i["source_record_id"]) not in primary_keys for i in replay_items):
        raise SemanticLiveDryRunError("replay sample must be a subset of primary sample")

    profile_path = Path(profile_path).resolve()
    profile = load_market_profile(profile_path)
    if profile.market_id != market_id:
        raise SemanticLiveDryRunError("profile market does not match requested market")
    profile_sha = sha256_file(profile_path)
    import_index = _load_import_index(Path(imports_root).resolve(), market_id)

    if budget.max_requests < PRIMARY_SAMPLE_SIZE + REPLAY_SAMPLE_SIZE:
        raise SemanticLiveDryRunError("budget max_requests must allow exactly 35 planned requests")

    before = _authority_guard_hashes(project_root)
    ledger = ProviderBudgetLedger(budget)
    primary_records = [
        _execute_one(
            item=item, import_index=import_index, market_id=market_id, profile=profile,
            profile_sha=profile_sha, provider=provider, ledger=ledger, pass_kind="PRIMARY",
        )
        for item in primary_items
    ]
    replay_records = [
        _execute_one(
            item=item, import_index=import_index, market_id=market_id, profile=profile,
            profile_sha=profile_sha, provider=provider, ledger=ledger, pass_kind="REPLAY",
        )
        for item in replay_items
    ]
    primary_records = _attach_abstention_audit(primary_records, import_index)
    replay_records = _attach_abstention_audit(replay_records, import_index)
    after = _authority_guard_hashes(project_root)
    authority_unchanged = before == after
    if not authority_unchanged:
        raise SemanticLiveDryRunError("authority guard hashes changed during SHADOW_ONLY dry-run")

    primary_metrics = _count_primary(primary_records)
    replay_metrics, replay_pairs = _replay_metrics(primary_records, replay_records)
    gate = _gate_eval(primary_metrics, replay_metrics, authority_unchanged)

    run_id = run_id or _utc_run_id()
    out = Path(output_root) / market_id / run_id
    out.mkdir(parents=True, exist_ok=False)
    all_records = primary_records + replay_records
    manifest = {
        "schema_version": LIVE_DRY_RUN_SCHEMA_VERSION,
        "protocol_version": LIVE_DRY_RUN_PROTOCOL_VERSION,
        "status": gate["verdict"],
        "run_id": run_id,
        "market_id": market_id,
        "plan_sha256": plan_hash,
        "profile_sha256": profile_sha,
        "provider_name": provider.provider_name,
        "model_name": provider.model_name,
        "model_version": provider.model_version,
        "network_access": "EXPLICIT_PROVIDER_ONLY",
        "credential_access": "PROCESS_ENVIRONMENT_ONLY",
        "primary_requests": len(primary_records),
        "replay_requests": len(replay_records),
        "provider_requests": len(all_records),
        "metrics": primary_metrics,
        "replay_stability": replay_metrics,
        "gate": gate,
        "budget_ledger": ledger.as_dict(),
        "authority": {
            "shadow_only": True,
            "kernel_mutation": False,
            "evidence_creation": False,
            "decision_creation": False,
            "opportunity_creation": False,
            "automatic_promotion": False,
        },
        "authority_guard_hashes_unchanged": True,
        "records_file": "records.json",
        "replay_pairs_file": "replay_pairs.json",
        "mandatory_stop": "HUMAN_REVIEW_BEFORE_ANY_BATCH_100_OR_FULL_CORPUS_RUN",
    }
    (out / "records.json").write_text(json.dumps(all_records, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "replay_pairs.json").write_text(json.dumps(replay_pairs, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"output_dir": str(out), "manifest": manifest, "records": all_records, "replay_pairs": replay_pairs}
