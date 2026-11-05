"""Phase 4.3.1 offline revalidation of an existing live semantic dry-run.

Replays previously captured provider results through the current deterministic
canonicalization/validation logic without performing network I/O or provider
requests. Original run artifacts are never overwritten.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Mapping

from .market_profile import load_market_profile
from .semantic_live_dry_run import _count_primary, _gate_eval, _replay_metrics
from .semantic_live_shadow import (
    SemanticLiveShadowError,
    _authority_guard_hashes,
    _canonicalize_mapping_against_context,
    _context_from_import,
    _load_import_index,
    _validate_mapping_against_context,
)
from .semantic_provider import (
    PROVIDER_STATUS_ERROR,
    PROVIDER_STATUS_NO_PROPOSAL,
    PROVIDER_STATUS_PROPOSAL,
)
from .semantic_shadow import ProviderOutputError, sha256_file

REVALIDATION_PROTOCOL_VERSION = "SEMANTIC_PROVIDER_REVALIDATION_V1"


class SemanticRevalidationError(RuntimeError):
    pass


def _utc_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _revalidate_record(
    record: Mapping[str, Any], *, import_index: Mapping[tuple[str, str], Mapping[str, Any]],
    market_id: str, profile: Any, profile_sha: str,
) -> dict[str, Any]:
    out = dict(record)
    family = out.get("source_family")
    record_id = out.get("source_record_id")
    if not isinstance(family, str) or not isinstance(record_id, str):
        raise SemanticRevalidationError("record missing source identity")
    row = import_index.get((family, record_id))
    if row is None:
        raise SemanticRevalidationError(f"record missing from imports: {family}/{record_id}")
    context = _context_from_import(
        row=row, family=family, market_id=market_id,
        profile=profile, profile_sha256=profile_sha,
    )

    provider_result = out.get("provider_result")
    if not isinstance(provider_result, Mapping):
        raise SemanticRevalidationError("record missing provider_result")
    status = provider_result.get("status")

    mapping = None
    validation_status = "NOT_APPLICABLE"
    validation_failures: list[str] = []
    normalizations: list[str] = []
    if status == PROVIDER_STATUS_PROPOSAL:
        raw = provider_result.get("proposal")
        if not isinstance(raw, Mapping):
            validation_status = "INVALID_SCHEMA"
            validation_failures = ["provider proposal missing mapping"]
        else:
            try:
                mapping, normalizations = _canonicalize_mapping_against_context(raw, context)
                validation_status, validation_failures = _validate_mapping_against_context(mapping, context)
            except (ProviderOutputError, ValueError) as exc:
                validation_status = "INVALID_SCHEMA"
                validation_failures = [str(exc)]
    elif status == PROVIDER_STATUS_NO_PROPOSAL:
        validation_status = "NO_PROPOSAL"
    elif status == PROVIDER_STATUS_ERROR:
        validation_status = "PROVIDER_ERROR"

    out["validated_proposal"] = dict(mapping) if isinstance(mapping, Mapping) else None
    out["validation_status"] = validation_status
    out["validation_failures"] = validation_failures
    out["normalizations"] = normalizations
    return out


def revalidate_live_dry_run(
    *, project_root: str | Path, market_id: str, source_run_dir: str | Path,
    imports_root: str | Path, profile_path: str | Path,
    output_root: str | Path = "semantic_provider_revalidations",
    revalidation_id: str | None = None,
) -> dict[str, Any]:
    project_root = Path(project_root).resolve()
    source_run_dir = Path(source_run_dir).resolve()
    imports_root = Path(imports_root).resolve()
    profile_path = Path(profile_path).resolve()

    records_path = source_run_dir / "records.json"
    manifest_path = source_run_dir / "manifest.json"
    if not records_path.exists() or not manifest_path.exists():
        raise SemanticRevalidationError("source run must contain records.json and manifest.json")
    records = _load_json(records_path)
    original_manifest = _load_json(manifest_path)
    if not isinstance(records, list) or not isinstance(original_manifest, Mapping):
        raise SemanticRevalidationError("invalid source run artifacts")
    if original_manifest.get("market_id") != market_id:
        raise SemanticRevalidationError("source run market mismatch")

    profile = load_market_profile(profile_path)
    if profile.market_id != market_id:
        raise SemanticRevalidationError("profile market mismatch")
    profile_sha = sha256_file(profile_path)
    import_index = _load_import_index(imports_root, market_id)

    before = _authority_guard_hashes(project_root)
    revalidated = [
        _revalidate_record(
            r, import_index=import_index, market_id=market_id,
            profile=profile, profile_sha=profile_sha,
        )
        for r in records
    ]
    after = _authority_guard_hashes(project_root)
    if before != after:
        raise SemanticRevalidationError("authority guard hashes changed during offline revalidation")

    primary = [r for r in revalidated if r.get("pass_kind") == "PRIMARY"]
    replay = [r for r in revalidated if r.get("pass_kind") == "REPLAY"]
    metrics = _count_primary(primary)
    replay_stability, replay_pairs = _replay_metrics(primary, replay)
    gate = _gate_eval(metrics, replay_stability, True)

    source_run_id = str(original_manifest.get("run_id") or source_run_dir.name)
    revalidation_id = revalidation_id or _utc_run_id()
    out = Path(output_root) / market_id / source_run_id / revalidation_id
    out.mkdir(parents=True, exist_ok=False)

    normalization_counts: dict[str, int] = {}
    for record in revalidated:
        for note in record.get("normalizations") or []:
            normalization_counts[note] = normalization_counts.get(note, 0) + 1

    manifest = {
        "protocol_version": REVALIDATION_PROTOCOL_VERSION,
        "status": gate["verdict"],
        "source_run_id": source_run_id,
        "source_protocol_version": original_manifest.get("protocol_version"),
        "market_id": market_id,
        "provider_requests": 0,
        "network_access": "NONE",
        "credential_access": False,
        "metrics": metrics,
        "replay_stability": replay_stability,
        "gate": gate,
        "normalization_counts": normalization_counts,
        "authority_guard_hashes_unchanged": True,
        "authority": {
            "shadow_only": True,
            "kernel_mutation": False,
            "evidence_creation": False,
            "decision_creation": False,
            "opportunity_creation": False,
            "automatic_promotion": False,
        },
        "mandatory_stop": "HUMAN_REVIEW_BEFORE_ANY_BATCH_100_OR_FULL_CORPUS_RUN",
        "records_file": "records_revalidated.json",
        "replay_pairs_file": "replay_pairs.json",
    }
    (out / "records_revalidated.json").write_text(
        json.dumps(revalidated, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out / "replay_pairs.json").write_text(
        json.dumps(replay_pairs, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {"output_dir": str(out), "manifest": manifest, "records": revalidated}
