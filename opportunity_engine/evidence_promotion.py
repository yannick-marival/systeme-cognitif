"""Explicit, hash-guarded promotion of a controlled community recollection.

This module is deliberately outside the Kernel authority path. A promotion may
replace only the canonical second-market community import after a previously
PASSed controlled recollection exit-control and an explicit review packet. It
never creates Evidence, Decision, OpportunityCandidate, or performs network I/O.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
from typing import Any, Mapping

from opportunity_engine.evidence_recollection import assess_candidate_records
from opportunity_engine.market_pilot import load_pilot
from opportunity_engine.real_data_validation import validate_real_imports

PROMOTION_REVIEW_SCHEMA_VERSION = 1
PROMOTION_MANIFEST_SCHEMA_VERSION = 1
PASS_EXIT_STATUS = "PASS_ADMISSIBLE_FOR_EXPLICIT_PROMOTION_REVIEW"
REVIEW_READY = "READY_FOR_EXPLICIT_PROMOTION"
PROMOTION_COMPLETE = "PROMOTED_CANONICAL_COMMUNITY_IMPORT"


class EvidencePromotionError(RuntimeError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_file(path: Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvidencePromotionError(f"unable to read JSON: {path}") from exc


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _safe_rel(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path.resolve())


def _resolve_stored_path(value: str, root: Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def _authority_guard_hashes(project_root: Path) -> dict[str, str | None]:
    paths: list[Path] = []
    kernel = project_root / "opportunity_data" / "kernel-journal.json"
    if kernel.exists():
        paths.append(kernel)
    registry = project_root / "experiment_registry"
    if registry.exists():
        paths.extend(sorted(path for path in registry.rglob("*") if path.is_file()))
    return {str(path.relative_to(project_root)): _sha256_file(path) for path in paths}


@dataclass(frozen=True)
class PromotionInputs:
    market_id: str
    collection_run: Path
    candidate_path: Path
    exit_control_path: Path
    canonical_community: Path
    candidate_sha256: str
    canonical_sha256: str
    candidate_rows: int
    distinct_authors: int
    distinct_containers: int


def _validated_inputs(project_root: Path, collection_run: Path) -> PromotionInputs:
    collection_run = collection_run.resolve()
    candidate_path = collection_run / "community_candidate.json"
    collection_manifest_path = collection_run / "collection_manifest.json"
    exit_control_path = collection_run / "exit_control" / "exit_control.json"
    for path in (candidate_path, collection_manifest_path, exit_control_path):
        if not path.exists():
            raise EvidencePromotionError(f"required promotion input missing: {path}")

    collection_manifest = _load_json(collection_manifest_path)
    exit_control = _load_json(exit_control_path)
    if not isinstance(collection_manifest, Mapping) or not isinstance(exit_control, Mapping):
        raise EvidencePromotionError("promotion manifests must be JSON objects")
    if exit_control.get("status") != PASS_EXIT_STATUS:
        raise EvidencePromotionError("exit control is not admissible for promotion review")
    checks = exit_control.get("checks")
    if not isinstance(checks, Mapping) or not checks or not all(value is True for value in checks.values()):
        raise EvidencePromotionError("exit-control checks are not all true")
    if exit_control.get("promotion_performed") is not False or exit_control.get("automatic_promotion") is not False:
        raise EvidencePromotionError("unexpected prior/automatic promotion marker")
    authority = exit_control.get("authority_counts")
    if authority != {"evidences": 0, "decisions": 0, "opportunity_candidates": 0}:
        raise EvidencePromotionError("exit control authority counts are not zero")

    pilot = load_pilot(project_root / "pilot_dog_car_travel_5_seeds.json")
    market_id = str(collection_manifest.get("market_id") or "")
    if market_id != pilot.market_id or exit_control.get("market_id") != pilot.market_id:
        raise EvidencePromotionError("promotion market mismatch")

    candidate_sha = _sha256_file(candidate_path)
    if not candidate_sha or candidate_sha != collection_manifest.get("candidate_sha256") or candidate_sha != exit_control.get("candidate_sha256"):
        raise EvidencePromotionError("candidate hash mismatch")

    records = _load_json(candidate_path)
    if not isinstance(records, list):
        raise EvidencePromotionError("candidate must be a JSON list")
    assessment = assess_candidate_records(records)
    if not assessment.acceptable:
        raise EvidencePromotionError("candidate assessment is no longer acceptable")

    canonical = project_root / "second_market_pilot" / pilot.market_id / "opportunity_imports" / "community.json"
    canonical_sha = _sha256_file(canonical)
    expected_canonical = exit_control.get("canonical_community_sha256")
    if not canonical_sha or canonical_sha != expected_canonical:
        raise EvidencePromotionError("canonical community hash changed after exit control")

    return PromotionInputs(
        market_id=pilot.market_id,
        collection_run=collection_run,
        candidate_path=candidate_path,
        exit_control_path=exit_control_path,
        canonical_community=canonical,
        candidate_sha256=candidate_sha,
        canonical_sha256=canonical_sha,
        candidate_rows=assessment.rows,
        distinct_authors=assessment.distinct_authors,
        distinct_containers=assessment.distinct_containers,
    )


def prepare_promotion_review(
    *,
    project_root: str | Path,
    collection_run: str | Path,
    review_id: str | None = None,
    output_root: str | Path | None = None,
) -> dict[str, Any]:
    """Create a non-mutating review packet for an admissible candidate."""
    project_root = Path(project_root).resolve()
    inputs = _validated_inputs(project_root, Path(collection_run))
    root = Path(output_root).resolve() if output_root is not None else project_root / "controlled_promotion_runs"
    review_id = review_id or datetime.now(timezone.utc).strftime("review_%Y%m%dT%H%M%SZ")
    output_dir = root / inputs.market_id / review_id
    if output_dir.exists():
        raise EvidencePromotionError("promotion review output directory already exists")
    output_dir.mkdir(parents=True, exist_ok=False)

    guards = _authority_guard_hashes(project_root)
    packet = {
        "schema_version": PROMOTION_REVIEW_SCHEMA_VERSION,
        "layer": "EVIDENCE_CONTROLLED_PROMOTION_REVIEW",
        "status": REVIEW_READY,
        "market_id": inputs.market_id,
        "review_id": review_id,
        "created_at": _utc_now(),
        "collection_run": _safe_rel(inputs.collection_run, project_root),
        "exit_control": _safe_rel(inputs.exit_control_path, project_root),
        "candidate": _safe_rel(inputs.candidate_path, project_root),
        "canonical_community": _safe_rel(inputs.canonical_community, project_root),
        "candidate_sha256": inputs.candidate_sha256,
        "canonical_sha256_before": inputs.canonical_sha256,
        "candidate_rows": inputs.candidate_rows,
        "distinct_authors": inputs.distinct_authors,
        "distinct_containers": inputs.distinct_containers,
        "authority_guard_hashes": guards,
        "network_access": "NONE",
        "credential_access": False,
        "automatic_promotion": False,
        "promotion_performed": False,
        "kernel_mutation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
        "required_human_action": "EXPLICIT_CONFIRM_PROMOTION",
        "semantics": "CANONICAL_IMPORT_REPLACEMENT_REVIEW_ONLY_NOT_EVIDENCE_NOT_INVESTIGATION_READY",
    }
    packet_path = output_dir / "promotion_review.json"
    _write_json(packet_path, packet)
    return {"output_dir": str(output_dir), "review_packet": str(packet_path), "review": packet}


def perform_explicit_promotion(
    *,
    project_root: str | Path,
    review_packet: str | Path,
    confirm_promotion: bool = False,
    promotion_id: str | None = None,
) -> dict[str, Any]:
    """Atomically promote one reviewed candidate, with backup and rollback-on-failure."""
    if not confirm_promotion:
        raise EvidencePromotionError("EXPLICIT_PROMOTION_CONFIRMATION_REQUIRED")
    project_root = Path(project_root).resolve()
    review_path = Path(review_packet).resolve()
    review = _load_json(review_path)
    if not isinstance(review, Mapping) or review.get("schema_version") != PROMOTION_REVIEW_SCHEMA_VERSION:
        raise EvidencePromotionError("invalid promotion review packet")
    if review.get("status") != REVIEW_READY or review.get("promotion_performed") is not False:
        raise EvidencePromotionError("review packet is not ready for promotion")

    collection_run = _resolve_stored_path(str(review.get("collection_run") or ""), project_root)
    inputs = _validated_inputs(project_root, collection_run)
    if review.get("market_id") != inputs.market_id:
        raise EvidencePromotionError("review market mismatch")
    if review.get("candidate_sha256") != inputs.candidate_sha256:
        raise EvidencePromotionError("candidate changed after review")
    if review.get("canonical_sha256_before") != inputs.canonical_sha256:
        raise EvidencePromotionError("canonical community changed after review")
    if _authority_guard_hashes(project_root) != review.get("authority_guard_hashes"):
        raise EvidencePromotionError("authority guard changed after review")

    promotion_id = promotion_id or datetime.now(timezone.utc).strftime("promotion_%Y%m%dT%H%M%SZ")
    output_dir = review_path.parent / promotion_id
    if output_dir.exists():
        raise EvidencePromotionError("promotion output directory already exists")
    output_dir.mkdir(parents=True, exist_ok=False)
    backup_path = output_dir / "community_before.json"
    shutil.copy2(inputs.canonical_community, backup_path)

    temp_path = inputs.canonical_community.with_name(inputs.canonical_community.name + ".promotion.tmp")
    if temp_path.exists():
        temp_path.unlink()
    shutil.copy2(inputs.candidate_path, temp_path)
    if _sha256_file(temp_path) != inputs.candidate_sha256:
        temp_path.unlink(missing_ok=True)
        raise EvidencePromotionError("temporary promotion copy hash mismatch")

    before_guards = _authority_guard_hashes(project_root)
    promoted = False
    validation = None
    try:
        os.replace(temp_path, inputs.canonical_community)
        promoted = True
        pilot = load_pilot(project_root / "pilot_dog_car_travel_5_seeds.json")
        base = project_root / "second_market_pilot" / pilot.market_id / "opportunity_imports"
        validation = validate_real_imports(
            search_path=base / "search.json",
            marketplace_path=base / "marketplace.json",
            community_path=base / "community.json",
            pilot=pilot,
            credentials={"EBAY_CLIENT_ID": False, "EBAY_CLIENT_SECRET": False, "YOUTUBE_API_KEY": False},
        )
        after_hash = _sha256_file(inputs.canonical_community)
        after_guards = _authority_guard_hashes(project_root)
        if after_hash != inputs.candidate_sha256 or not validation.ready or after_guards != before_guards:
            raise EvidencePromotionError("post-promotion validation failed")
    except Exception:
        if promoted:
            rollback_tmp = inputs.canonical_community.with_name(inputs.canonical_community.name + ".rollback.tmp")
            shutil.copy2(backup_path, rollback_tmp)
            os.replace(rollback_tmp, inputs.canonical_community)
        temp_path.unlink(missing_ok=True)
        raise

    manifest = {
        "schema_version": PROMOTION_MANIFEST_SCHEMA_VERSION,
        "layer": "EVIDENCE_CONTROLLED_PROMOTION",
        "status": PROMOTION_COMPLETE,
        "market_id": inputs.market_id,
        "promotion_id": promotion_id,
        "created_at": _utc_now(),
        "review_packet": _safe_rel(review_path, project_root),
        "collection_run": _safe_rel(inputs.collection_run, project_root),
        "candidate_sha256": inputs.candidate_sha256,
        "canonical_sha256_before": inputs.canonical_sha256,
        "canonical_sha256_after": _sha256_file(inputs.canonical_community),
        "backup_file": _safe_rel(backup_path, project_root),
        "backup_sha256": _sha256_file(backup_path),
        "real_import_contract_ready_after": bool(validation and validation.ready),
        "authority_guard_hashes_before": before_guards,
        "authority_guard_hashes_after": _authority_guard_hashes(project_root),
        "network_access": "NONE",
        "credential_access": False,
        "automatic_promotion": False,
        "explicit_confirmation": True,
        "promotion_performed": True,
        "kernel_mutation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
        "semantics": "CANONICAL_COMMUNITY_IMPORT_PROMOTION_ONLY_NOT_EVIDENCE_NOT_INVESTIGATION_READY",
    }
    manifest_path = output_dir / "promotion_manifest.json"
    _write_json(manifest_path, manifest)
    return {"output_dir": str(output_dir), "promotion_manifest": str(manifest_path), "promotion": manifest}
