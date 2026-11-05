"""Controlled community recollection for Evidence Accumulation provenance.

This module is deliberately outside the Kernel authority path.  It can collect
one bounded YouTube candidate export when a caller explicitly enables network
access, then validate that candidate and rebuild the second-market discovery in
an isolated directory.  It never promotes/replaces the canonical community
export automatically.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from opportunity_engine.evidence_readiness import (
    PROVENANCE_CAPABLE,
    run_provenance_readiness_audit,
)
from opportunity_engine.market_pilot import MarketPilot, load_pilot
from opportunity_engine.profiled_discovery import run_profiled_real_discovery
from opportunity_engine.real_data_exports import (
    YouTubeCommentsClient,
    collect_youtube_comment_import_records,
    write_json_export,
)
from opportunity_engine.real_data_validation import validate_real_imports

CONTROLLED_RECOLLECTION_SCHEMA_VERSION = 1
EXIT_CONTROL_SCHEMA_VERSION = 1
MIN_DISTINCT_AUTHORS = 4
MIN_DISTINCT_CONTAINERS = 3
DEFAULT_VIDEOS_PER_QUERY = 5
DEFAULT_COMMENT_PAGES_PER_VIDEO = 1
DEFAULT_INCLUDE_REPLIES = False

# These keys belong to the source API response and must never be persisted in
# the candidate export.  The one-way author_fingerprint_sha256 is the only
# commenter-identity derivative intentionally retained.
FORBIDDEN_RAW_AUTHOR_KEYS = {
    "authorChannelId",
    "authorChannelUrl",
    "authorDisplayName",
    "authorProfileImageUrl",
}


class ControlledRecollectionError(RuntimeError):
    pass


@dataclass(frozen=True)
class CandidateAssessment:
    rows: int
    distinct_authors: int
    rows_with_author_fingerprint: int
    distinct_containers: int
    duplicate_comment_ids: int
    invalid_author_fingerprints: int
    forbidden_raw_author_key_occurrences: int

    @property
    def checks(self) -> dict[str, bool]:
        return {
            "min_distinct_authors": self.distinct_authors >= MIN_DISTINCT_AUTHORS,
            "min_distinct_containers": self.distinct_containers >= MIN_DISTINCT_CONTAINERS,
            "zero_duplicate_comment_ids": self.duplicate_comment_ids == 0,
            "valid_author_fingerprints": self.invalid_author_fingerprints == 0,
            "zero_raw_author_identity_fields": self.forbidden_raw_author_key_occurrences == 0,
            "nonempty_candidate": self.rows > 0,
        }

    @property
    def acceptable(self) -> bool:
        return all(self.checks.values())

    def as_dict(self) -> dict[str, Any]:
        return {
            "rows": self.rows,
            "distinct_authors": self.distinct_authors,
            "rows_with_author_fingerprint": self.rows_with_author_fingerprint,
            "author_fingerprint_coverage": (
                self.rows_with_author_fingerprint / self.rows if self.rows else 0.0
            ),
            "distinct_containers": self.distinct_containers,
            "duplicate_comment_ids": self.duplicate_comment_ids,
            "invalid_author_fingerprints": self.invalid_author_fingerprints,
            "forbidden_raw_author_key_occurrences": self.forbidden_raw_author_key_occurrences,
            "checks": self.checks,
            "acceptable": self.acceptable,
        }


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_file(path: Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha256_json(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _raw_author_key_occurrences(value: Any) -> int:
    if isinstance(value, Mapping):
        return sum(
            (1 if str(key) in FORBIDDEN_RAW_AUTHOR_KEYS else 0) + _raw_author_key_occurrences(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return sum(_raw_author_key_occurrences(item) for item in value)
    return 0


def assess_candidate_records(records: Iterable[Mapping[str, Any]]) -> CandidateAssessment:
    rows = list(records)
    author_ids: set[str] = set()
    containers: set[str] = set()
    comment_ids: set[str] = set()
    duplicate_comment_ids = 0
    invalid_author_fingerprints = 0
    rows_with_author = 0
    raw_author_keys = 0

    for row in rows:
        raw_author_keys += _raw_author_key_occurrences(row)
        provenance = row.get("provenance")
        if not isinstance(provenance, Mapping):
            continue
        fingerprint = provenance.get("author_fingerprint_sha256")
        if fingerprint is not None:
            if isinstance(fingerprint, str) and len(fingerprint) == 64 and all(ch in "0123456789abcdef" for ch in fingerprint):
                author_ids.add(fingerprint)
                rows_with_author += 1
            else:
                invalid_author_fingerprints += 1
        video_id = provenance.get("video_id")
        if isinstance(video_id, str) and video_id.strip():
            containers.add("video_id:" + video_id.strip())
        comment_id = provenance.get("comment_id")
        if isinstance(comment_id, str) and comment_id.strip():
            if comment_id in comment_ids:
                duplicate_comment_ids += 1
            comment_ids.add(comment_id)

    return CandidateAssessment(
        rows=len(rows),
        distinct_authors=len(author_ids),
        rows_with_author_fingerprint=rows_with_author,
        distinct_containers=len(containers),
        duplicate_comment_ids=duplicate_comment_ids,
        invalid_author_fingerprints=invalid_author_fingerprints,
        forbidden_raw_author_key_occurrences=raw_author_keys,
    )


def _authority_counts(run_dir: Path) -> dict[str, int]:
    kernel_path = run_dir / "kernel-journal.json"
    opportunity_path = run_dir / "opportunity-journal.json"
    kernel = json.loads(kernel_path.read_text(encoding="utf-8")) if kernel_path.exists() else {"events": []}
    opportunity = json.loads(opportunity_path.read_text(encoding="utf-8")) if opportunity_path.exists() else {"events": []}
    counts = {"evidences": 0, "decisions": 0, "opportunity_candidates": 0}
    for payload in (kernel, opportunity):
        events = payload.get("events", []) if isinstance(payload, Mapping) else []
        if not isinstance(events, list):
            continue
        for event in events:
            if not isinstance(event, Mapping):
                continue
            kind = str(event.get("kind") or "").lower()
            if kind in {"evidences", "evidence"}:
                counts["evidences"] += 1
            elif kind in {"decisions", "decision"}:
                counts["decisions"] += 1
            elif kind in {"opportunity_candidates", "opportunity_candidate", "opportunities"}:
                counts["opportunity_candidates"] += 1
    return counts


def collect_controlled_community_candidate(
    *,
    project_root: str | Path,
    output_root: str | Path | None = None,
    run_id: str | None = None,
    client: YouTubeCommentsClient | None = None,
    confirm_network: bool = False,
    videos_per_query: int = DEFAULT_VIDEOS_PER_QUERY,
    comment_pages_per_video: int = DEFAULT_COMMENT_PAGES_PER_VIDEO,
    include_replies: bool = DEFAULT_INCLUDE_REPLIES,
    captured_at: str | None = None,
) -> dict[str, Any]:
    """Collect one isolated candidate community export.

    A real client requires ``confirm_network=True``.  Tests can inject a fake
    client with network disabled.  Canonical imports are hashed before/after and
    never written by this function.
    """
    project_root = Path(project_root).resolve()
    pilot_path = project_root / "pilot_dog_car_travel_5_seeds.json"
    pilot = load_pilot(pilot_path)
    canonical_community = project_root / "second_market_pilot" / pilot.market_id / "opportunity_imports" / "community.json"
    canonical_before = _sha256_file(canonical_community)

    if client is None and not confirm_network:
        raise ControlledRecollectionError("CONTROLLED_RECOLLECTION_NETWORK_CONFIRMATION_REQUIRED")

    root = Path(output_root).resolve() if output_root is not None else project_root / "controlled_recollection_runs"
    run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = root / pilot.market_id / run_id
    if destination.exists():
        raise ControlledRecollectionError("controlled recollection output directory already exists")
    destination.mkdir(parents=True, exist_ok=False)

    records = collect_youtube_comment_import_records(
        pilot=pilot,
        client=client,
        captured_at=captured_at,
        videos_per_query=videos_per_query,
        comment_pages_per_video=comment_pages_per_video,
        include_replies=include_replies,
    )
    candidate_path = destination / "community_candidate.json"
    write_json_export(records, candidate_path, append=False)
    assessment = assess_candidate_records(records)

    canonical_after = _sha256_file(canonical_community)
    if canonical_before != canonical_after:
        raise ControlledRecollectionError("canonical community export changed during controlled recollection")

    manifest = {
        "schema_version": CONTROLLED_RECOLLECTION_SCHEMA_VERSION,
        "layer": "EVIDENCE_CONTROLLED_RECOLLECTION",
        "mode": "CANDIDATE_ONLY_NO_PROMOTION",
        "market_id": pilot.market_id,
        "run_id": run_id,
        "created_at": _utc_now(),
        "network_access": "EXPLICIT_YOUTUBE_DATA_API_V3" if client is None else "INJECTED_CLIENT",
        "network_confirmation": bool(confirm_network),
        "credential_values_persisted": False,
        "canonical_import_mutation": False,
        "kernel_mutation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
        "automatic_promotion": False,
        "collection_bounds": {
            "seed_topics": len(pilot.seed_topics),
            "seed_topics_sha256": _sha256_json(list(pilot.seed_topics)),
            "videos_per_query": videos_per_query,
            "comment_pages_per_video": comment_pages_per_video,
            "include_replies": bool(include_replies),
        },
        "candidate_file": "community_candidate.json",
        "candidate_sha256": _sha256_file(candidate_path),
        "canonical_community_sha256_before": canonical_before,
        "canonical_community_sha256_after": canonical_after,
        "candidate_assessment": assessment.as_dict(),
    }
    (destination / "collection_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {"output_dir": str(destination), "manifest": manifest, "assessment": assessment.as_dict()}


def run_recollection_exit_control(
    *,
    project_root: str | Path,
    collection_run: str | Path,
    exit_run_id: str = "exit_control",
) -> dict[str, Any]:
    """Validate a candidate and rebuild discovery in isolation before promotion.

    PASS means the candidate is technically admissible for a later explicit
    promotion decision.  It is not Evidence and does not mutate canonical
    imports, Kernel truth, or business authority.
    """
    project_root = Path(project_root).resolve()
    collection_run = Path(collection_run).resolve()
    manifest_path = collection_run / "collection_manifest.json"
    candidate_path = collection_run / "community_candidate.json"
    if not manifest_path.exists() or not candidate_path.exists():
        raise ControlledRecollectionError("controlled recollection candidate/manifest missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != CONTROLLED_RECOLLECTION_SCHEMA_VERSION:
        raise ControlledRecollectionError("unsupported controlled recollection manifest")
    if manifest.get("candidate_sha256") != _sha256_file(candidate_path):
        raise ControlledRecollectionError("candidate hash mismatch")

    pilot_path = project_root / "pilot_dog_car_travel_5_seeds.json"
    pilot: MarketPilot = load_pilot(pilot_path)
    if manifest.get("market_id") != pilot.market_id:
        raise ControlledRecollectionError("candidate market mismatch")

    canonical_base = project_root / "second_market_pilot" / pilot.market_id / "opportunity_imports"
    canonical_community = canonical_base / "community.json"
    canonical_now = _sha256_file(canonical_community)
    canonical_unchanged = (
        canonical_now == manifest.get("canonical_community_sha256_before")
        and canonical_now == manifest.get("canonical_community_sha256_after")
    )

    records = json.loads(candidate_path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ControlledRecollectionError("candidate root is not a list")
    assessment = assess_candidate_records(records)
    import_readiness = validate_real_imports(
        search_path=canonical_base / "search.json",
        marketplace_path=canonical_base / "marketplace.json",
        community_path=candidate_path,
        pilot=pilot,
        credentials={"EBAY_CLIENT_ID": False, "EBAY_CLIENT_SECRET": False, "YOUTUBE_API_KEY": False},
    )

    prechecks = {
        **assessment.checks,
        "real_import_contract_ready": bool(import_readiness.ready),
        "canonical_community_unchanged": canonical_unchanged,
    }

    output_dir = collection_run / exit_run_id
    if output_dir.exists():
        raise ControlledRecollectionError("exit-control output directory already exists")
    output_dir.mkdir(parents=True, exist_ok=False)

    shadow_discovery_dir: Path | None = None
    provenance_readiness: dict[str, Any] | None = None
    authority_counts: dict[str, int] | None = None
    reconstruction_performed = False

    if all(prechecks.values()):
        shadow_discovery_dir = output_dir / "shadow_discovery"
        run_profiled_real_discovery(
            search_path=canonical_base / "search.json",
            marketplace_path=canonical_base / "marketplace.json",
            community_path=candidate_path,
            pilot_config=pilot_path,
            market_profile_path=project_root / "market_profiles" / f"{pilot.market_id}_v1.1.0.json",
            run_dir=shadow_discovery_dir,
            base_kernel_journal=project_root / "opportunity_data" / "kernel-journal.json",
        )
        reconstruction_performed = True
        authority_counts = _authority_counts(shadow_discovery_dir)
        readiness_result = run_provenance_readiness_audit(
            project_root=project_root,
            source_run=shadow_discovery_dir,
            output_root=output_dir / "readiness",
            audit_run_id="provenance_readiness",
        )
        provenance_readiness = readiness_result["readiness"]

    postchecks = {
        "isolated_reconstruction_performed": reconstruction_performed,
        "provenance_capable": bool(provenance_readiness and provenance_readiness.get("status") == PROVENANCE_CAPABLE),
        "zero_evidence_created": bool(authority_counts is not None and authority_counts.get("evidences") == 0),
        "zero_decision_created": bool(authority_counts is not None and authority_counts.get("decisions") == 0),
        "zero_opportunity_created": bool(authority_counts is not None and authority_counts.get("opportunity_candidates") == 0),
    }
    all_checks = {**prechecks, **postchecks}
    status = "PASS_ADMISSIBLE_FOR_EXPLICIT_PROMOTION_REVIEW" if all(all_checks.values()) else "BLOCKED_NO_PROMOTION"

    payload = {
        "schema_version": EXIT_CONTROL_SCHEMA_VERSION,
        "layer": "EVIDENCE_CONTROLLED_RECOLLECTION_EXIT_CONTROL",
        "mode": "SHADOW_VALIDATION_ONLY",
        "market_id": pilot.market_id,
        "collection_run_id": manifest.get("run_id"),
        "exit_run_id": exit_run_id,
        "status": status,
        "semantics": "TECHNICAL_PROVENANCE_ADMISSIBILITY_ONLY_NOT_EVIDENCE_NOT_INVESTIGATION_READY",
        "candidate_assessment": assessment.as_dict(),
        "import_readiness": {
            "ready": bool(import_readiness.ready),
            "report": import_readiness.report,
            "family_errors": {k: list(v) for k, v in import_readiness.family_errors.items()},
            "temporal_errors": list(import_readiness.temporal_errors),
        },
        "provenance_readiness": provenance_readiness,
        "authority_counts": authority_counts,
        "checks": all_checks,
        "canonical_community_sha256": canonical_now,
        "candidate_sha256": _sha256_file(candidate_path),
        "automatic_promotion": False,
        "promotion_performed": False,
        "kernel_mutation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
    }
    (output_dir / "exit_control.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    report = [
        "# Controlled Evidence Recollection — Exit Control",
        "",
        f"- Market: `{pilot.market_id}`",
        f"- Status: `{status}`",
        "- Meaning: technical/provenance admissibility only; never Evidence or INVESTIGATION_READY",
        "- Automatic promotion: `false`",
        "",
        "## Candidate",
        "",
        f"- Rows: {assessment.rows}",
        f"- Distinct author fingerprints: {assessment.distinct_authors} (need >= {MIN_DISTINCT_AUTHORS})",
        f"- Distinct video containers: {assessment.distinct_containers} (need >= {MIN_DISTINCT_CONTAINERS})",
        f"- Raw author identity fields persisted: {assessment.forbidden_raw_author_key_occurrences}",
        f"- Duplicate comment IDs: {assessment.duplicate_comment_ids}",
        f"- Real import contract ready: {import_readiness.ready}",
        "",
        "## Shadow reconstruction",
        "",
        f"- Performed: {reconstruction_performed}",
        f"- Provenance status: `{provenance_readiness.get('status') if provenance_readiness else 'NOT_RUN'}`",
        f"- Authority counts: `{json.dumps(authority_counts, sort_keys=True) if authority_counts is not None else 'NOT_RUN'}`",
        "",
        "## Promotion rule",
        "",
        "A PASS only makes the candidate admissible for a separate explicit promotion review. This runner contains no code path that overwrites the canonical community import.",
        "",
    ]
    (output_dir / "report.md").write_text("\n".join(report), encoding="utf-8")
    return {"output_dir": str(output_dir), "exit_control": payload}
