"""Phase 4.2 explicit live semantic-provider smoke runner.

This runner consumes a frozen Phase 4.1 plan and executes a deliberately small
number of provider requests.  It writes only run-scoped shadow artifacts and
verifies authority-guard hashes before and after execution.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from .market_profile import load_market_profile
from .semantic_abstention_audit import assess_content_quality, abstention_audit_flag
from .semantic_proposal_audit import assess_proposal_grounding
from .semantic_dry_run import IMPORT_FILENAMES, SOURCE_FAMILIES, dry_run_plan_sha256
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
from .semantic_shadow import (
    PromptContract,
    ProviderOutputError,
    SemanticProposalContext,
    SemanticProposalDraft,
    allowed_components,
    allowed_relations,
    allowed_signal_types,
    sha256_file,
    sha256_text,
)

LIVE_SHADOW_SCHEMA_VERSION = 1
LIVE_SHADOW_PROTOCOL_VERSION = "SEMANTIC_PROVIDER_LIVE_SHADOW_V1"
LIVE_SHADOW_STATUS = "LIVE_SHADOW_SMOKE_COMPLETE"


class SemanticLiveShadowError(RuntimeError):
    pass


def _utc_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _deterministic_id(prefix: str, *parts: str) -> str:
    raw = "\x1f".join(parts)
    return prefix + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _load_plan(path: Path) -> tuple[dict[str, Any], str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping) or payload.get("status") != "DRY_RUN_PLAN_READY":
        raise SemanticLiveShadowError("invalid Phase 4.1 plan envelope")
    plan = payload.get("plan")
    claimed = payload.get("plan_sha256")
    if not isinstance(plan, Mapping) or not isinstance(claimed, str):
        raise SemanticLiveShadowError("plan envelope missing plan or hash")
    actual = dry_run_plan_sha256(plan)
    if actual != claimed:
        raise SemanticLiveShadowError("Phase 4.1 plan hash mismatch")
    return dict(plan), actual


def _load_import_index(imports_root: Path, market_id: str) -> dict[tuple[str, str], dict[str, Any]]:
    index: dict[tuple[str, str], dict[str, Any]] = {}
    for family in SOURCE_FAMILIES:
        path = imports_root / IMPORT_FILENAMES[family]
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise SemanticLiveShadowError(f"{path.name} must be a list")
        for row in rows:
            if not isinstance(row, Mapping):
                raise SemanticLiveShadowError(f"invalid row in {path.name}")
            provenance = row.get("provenance")
            if not isinstance(provenance, Mapping):
                raise SemanticLiveShadowError(f"row without provenance in {path.name}")
            if provenance.get("market_id") not in {None, market_id}:
                raise SemanticLiveShadowError("cross-market import row")
            record_id = provenance.get("source_record_id")
            content = row.get("content")
            if not isinstance(record_id, str) or not record_id or not isinstance(content, str):
                raise SemanticLiveShadowError("import row missing source_record_id/content")
            key = (family, record_id)
            if key in index:
                raise SemanticLiveShadowError(f"duplicate import record: {key}")
            index[key] = dict(row)
    return index


def _authority_guard_hashes(project_root: Path) -> dict[str, str]:
    paths: list[Path] = []
    kernel = project_root / "opportunity_data" / "kernel-journal.json"
    if kernel.exists():
        paths.append(kernel)
    registry = project_root / "experiment_registry"
    if registry.exists():
        paths.extend(sorted(p for p in registry.rglob("*") if p.is_file()))
    return {str(p.relative_to(project_root)): sha256_file(p) for p in paths}


def _round_robin_smoke_items(plan: Mapping[str, Any], max_requests: int) -> list[dict[str, Any]]:
    sample = plan.get("sample")
    items = sample.get("items") if isinstance(sample, Mapping) else None
    if not isinstance(items, list):
        raise SemanticLiveShadowError("plan sample items missing")
    if not isinstance(max_requests, int) or isinstance(max_requests, bool) or max_requests <= 0:
        raise SemanticLiveShadowError("max_requests must be positive")
    by_family: dict[str, list[dict[str, Any]]] = {family: [] for family in SOURCE_FAMILIES}
    for item in items:
        if not isinstance(item, Mapping):
            continue
        family = item.get("source_family")
        if family in by_family:
            by_family[str(family)].append(dict(item))
    selected: list[dict[str, Any]] = []
    offset = 0
    while len(selected) < max_requests:
        progressed = False
        for family in SOURCE_FAMILIES:
            bucket = by_family[family]
            if offset < len(bucket) and len(selected) < max_requests:
                selected.append(bucket[offset])
                progressed = True
        if not progressed:
            break
        offset += 1
    if len(selected) != max_requests:
        raise SemanticLiveShadowError("plan does not contain enough smoke-test items")
    return selected


def _context_from_import(
    *, row: Mapping[str, Any], family: str, market_id: str,
    profile: Any, profile_sha256: str,
) -> SemanticProposalContext:
    provenance = row.get("provenance")
    if not isinstance(provenance, Mapping):
        raise SemanticLiveShadowError("import row missing provenance")
    record_id = provenance.get("source_record_id")
    content = row.get("content")
    if not isinstance(record_id, str) or not isinstance(content, str):
        raise SemanticLiveShadowError("import row missing source_record_id/content")
    timestamp = row.get("published_at") if isinstance(row.get("published_at"), str) else row.get("captured_at")
    return SemanticProposalContext(
        market_id=market_id,
        profile_id=profile.profile_id,
        profile_version=profile.profile_version,
        profile_sha256=profile_sha256,
        observation_id=_deterministic_id("importobs_", market_id, family, record_id),
        source_id=_deterministic_id("importsrc_", market_id, family, record_id),
        source_record_id=record_id,
        source_type=family,
        source_timestamp=timestamp if isinstance(timestamp, str) else None,
        observation_text=content,
        full_source_text_sha256=sha256_text(content),
        allowed_signal_types=allowed_signal_types(profile),
        allowed_components=allowed_components(profile),
        allowed_relations=allowed_relations(profile),
        prompt_contract=PromptContract(),
    )


def _canonicalize_mapping_against_context(
    mapping: Mapping[str, Any], context: SemanticProposalContext
) -> tuple[dict[str, Any], list[str]]:
    """Canonicalize non-semantic exact-span offsets when recovery is unambiguous.

    The provider remains responsible for copying an exact verbatim span. Character
    offsets are treated as transport metadata rather than semantic authority. If the
    quoted span occurs exactly once in the observation and the supplied offsets do
    not point to it, derive the Python Unicode offsets locally. Ambiguous or missing
    spans are never repaired.
    """
    canonical = dict(mapping)
    normalizations: list[str] = []
    span = canonical.get("exact_source_span")
    if not isinstance(span, str) or not span:
        return canonical, normalizations

    text = context.observation_text
    start = canonical.get("exact_source_span_start")
    end = canonical.get("exact_source_span_end")
    offsets_already_valid = (
        isinstance(start, int)
        and not isinstance(start, bool)
        and isinstance(end, int)
        and not isinstance(end, bool)
        and 0 <= start < end <= len(text)
        and text[start:end] == span
    )
    if offsets_already_valid:
        return canonical, normalizations

    first = text.find(span)
    if first < 0:
        return canonical, normalizations
    second = text.find(span, first + 1)
    if second >= 0:
        return canonical, normalizations

    canonical["exact_source_span_start"] = first
    canonical["exact_source_span_end"] = first + len(span)
    normalizations.append("CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS")
    return canonical, normalizations


def _validate_mapping_against_context(mapping: Mapping[str, Any], context: SemanticProposalContext) -> tuple[str, list[str]]:
    failures: list[str] = []
    try:
        draft = SemanticProposalDraft.from_mapping(mapping)
    except ProviderOutputError as exc:
        return "INVALID_SCHEMA", [str(exc)]
    text = context.observation_text
    start, end = draft.exact_source_span_start, draft.exact_source_span_end
    if start < 0 or end <= start or end > len(text) or text[start:end] != draft.exact_source_span:
        failures.append("INVALID_EXACT_SOURCE_SPAN")
    if draft.proposed_signal_type not in context.allowed_signal_types:
        failures.append("INVALID_SIGNAL_TYPE")
    if any(x not in context.allowed_components for x in draft.proposed_components):
        failures.append("INVALID_COMPONENT")
    if any(x not in context.allowed_relations for x in draft.proposed_relations):
        failures.append("INVALID_RELATION")
    return ("VALID_SHADOW_PROPOSAL", []) if not failures else (failures[0], failures)


def execute_live_shadow_smoke(
    *, project_root: str | Path, market_id: str, plan_path: str | Path,
    imports_root: str | Path, profile_path: str | Path,
    provider: SemanticProviderClient, budget: ProviderBudget,
    max_requests: int = 3, output_root: str | Path = "semantic_provider_live_runs",
    run_id: str | None = None,
) -> dict[str, Any]:
    project_root = Path(project_root).resolve()
    plan_path = Path(plan_path).resolve()
    imports_root = Path(imports_root).resolve()
    profile_path = Path(profile_path).resolve()
    plan, plan_hash = _load_plan(plan_path)
    if plan.get("market_id") != market_id:
        raise SemanticLiveShadowError("plan market does not match requested market")
    profile = load_market_profile(profile_path)
    if profile.market_id != market_id:
        raise SemanticLiveShadowError("profile market does not match requested market")
    profile_sha = sha256_file(profile_path)
    import_index = _load_import_index(imports_root, market_id)
    selected = _round_robin_smoke_items(plan, max_requests)
    before = _authority_guard_hashes(project_root)
    ledger = ProviderBudgetLedger(budget)
    records: list[dict[str, Any]] = []

    for item in selected:
        family = str(item["source_family"])
        record_id = str(item["source_record_id"])
        row = import_index.get((family, record_id))
        if row is None:
            raise SemanticLiveShadowError(f"planned record missing from imports: {family}/{record_id}")
        content = row.get("content")
        if not isinstance(content, str) or sha256_text(content) != item.get("content_sha256"):
            raise SemanticLiveShadowError(f"planned content hash mismatch: {family}/{record_id}")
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
        records.append({
            "source_family": family,
            "source_record_id": record_id,
            "content_sha256": item["content_sha256"],
            "request_id": request.request_id,
            "provider_result": result.as_dict(),
            "validated_proposal": dict(mapping) if isinstance(mapping, Mapping) else None,
            "validation_status": validation_status,
            "validation_failures": validation_failures,
            "normalizations": normalizations,
        })


    # Phase 4.2.1 audit-only enrichment. This does not alter provider or validator authority.
    for record in records:
        audit_family = str(record["source_family"])
        audit_record_id = str(record["source_record_id"])
        audit_row = import_index.get((audit_family, audit_record_id))
        if audit_row is None:
            raise SemanticLiveShadowError(
                f"audit source missing from imports: {audit_family}/{audit_record_id}"
            )
        audit_content = audit_row.get("content")
        if not isinstance(audit_content, str):
            raise SemanticLiveShadowError(
                f"audit source content missing: {audit_family}/{audit_record_id}"
            )
        audit_quality = assess_content_quality(audit_family, audit_content)
        audit_status = str(record["provider_result"]["status"])
        record["content_quality"] = audit_quality.as_dict()
        record["abstention_audit_flag"] = abstention_audit_flag(
            provider_status=audit_status,
            content_classification=audit_quality.classification,
        )
        audit_proposal = record.get("validated_proposal") or record["provider_result"].get("proposal")
        record["proposal_grounding_audit"] = assess_proposal_grounding(
            audit_content,
            audit_proposal,
        ).as_dict()

    after = _authority_guard_hashes(project_root)
    if before != after:
        raise SemanticLiveShadowError("authority guard hashes changed during SHADOW_ONLY provider run")

    run_id = run_id or _utc_run_id()
    out = Path(output_root) / market_id / run_id
    out.mkdir(parents=True, exist_ok=False)
    status_counts: dict[str, int] = {}
    validation_counts: dict[str, int] = {}
    for record in records:
        status = record["provider_result"]["status"]
        status_counts[status] = status_counts.get(status, 0) + 1
        validation = record["validation_status"]
        validation_counts[validation] = validation_counts.get(validation, 0) + 1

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

    manifest = {
        "schema_version": LIVE_SHADOW_SCHEMA_VERSION,
        "protocol_version": LIVE_SHADOW_PROTOCOL_VERSION,
        "status": LIVE_SHADOW_STATUS,
        "run_id": run_id,
        "market_id": market_id,
        "plan_sha256": plan_hash,
        "profile_sha256": profile_sha,
        "provider_name": provider.provider_name,
        "model_name": provider.model_name,
        "model_version": provider.model_version,
        "network_access": "EXPLICIT_PROVIDER_ONLY",
        "credential_access": "PROCESS_ENVIRONMENT_ONLY",
        "provider_requests": len(records),
        "status_counts": status_counts,
        "validation_counts": validation_counts,
        "content_quality_counts": content_quality_counts,
        "abstention_reason_counts": abstention_reason_counts,
        "abstention_audit_flag_counts": abstention_audit_flag_counts,
        "proposal_grounding_audit_counts": proposal_grounding_audit_counts,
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
    }
    (out / "records.json").write_text(json.dumps(records, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"output_dir": str(out), "manifest": manifest, "records": records}
