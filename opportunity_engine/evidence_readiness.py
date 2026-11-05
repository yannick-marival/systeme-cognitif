"""Offline provenance-readiness audit for Evidence Accumulation.

This audit answers one narrow question: does a source run expose enough
*provenance structure* that the frozen Evidence Accumulation gate could, in
principle, be satisfied by future valid semantic proposals?

It does not evaluate semantic convergence, create Evidence, or authorize an
investigation.  ``PROVENANCE_CAPABLE`` is necessary but never sufficient for
``INVESTIGATION_READY``.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from .evidence_accumulation import (
    MIN_DISTINCT_AUTHORS,
    MIN_DISTINCT_CONTAINERS,
    MIN_INDEPENDENT_SOURCE_FAMILIES,
    MIN_OBSERVATION_SPAN_DAYS,
    _AUTHOR_ID_FIELDS,
    _CONTAINER_ID_FIELDS,
    _extract_explicit_id,
    _parse_aware_timestamp,
    load_source_lineage,
)
from .semantic_shadow import _authority_counts, _project_authority_guard_hashes, sha256_file


PROVENANCE_READINESS_SCHEMA_VERSION = 1
PROVENANCE_CAPABLE = "PROVENANCE_CAPABLE"
PROVENANCE_BLOCKED = "PROVENANCE_BLOCKED"


class EvidenceReadinessError(RuntimeError):
    """Raised when a source-run readiness audit cannot be performed safely."""


def _nonempty(value: Any) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _source_hashes(source_run: Path, names: Sequence[str]) -> dict[str, str]:
    return {name: sha256_file(source_run / name) for name in names if (source_run / name).exists()}


def _market_id(source_run: Path, observations: Mapping[str, Mapping[str, Any]]) -> str:
    analysis_path = source_run / "analysis.json"
    if analysis_path.exists():
        try:
            payload = json.loads(analysis_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise EvidenceReadinessError("source analysis.json is unreadable") from exc
        market_id = _nonempty(payload.get("market_id")) if isinstance(payload, Mapping) else None
        if market_id:
            return market_id
    market_ids = {
        _nonempty((obs.get("provenance") or {}).get("market_id"))
        for obs in observations.values()
        if isinstance(obs.get("provenance"), Mapping)
    }
    market_ids.discard(None)
    if len(market_ids) != 1:
        raise EvidenceReadinessError("unable to resolve one market_id from source run")
    return next(iter(market_ids))


def assess_provenance_readiness(
    observations: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Compute necessary provenance preconditions without semantic inference."""
    families: Counter[str] = Counter()
    author_ids: set[str] = set()
    container_ids: set[str] = set()
    timestamps = []
    rows_with_author = 0
    rows_with_container = 0
    rows_with_parseable_time = 0

    for observation_id in sorted(observations):
        observation = observations[observation_id]
        provenance = observation.get("provenance")
        if not isinstance(provenance, Mapping):
            continue
        family = _nonempty(provenance.get("sensor_family"))
        if family:
            families[family] += 1
        author_id = _extract_explicit_id(provenance, _AUTHOR_ID_FIELDS)
        if author_id:
            author_ids.add(author_id)
            rows_with_author += 1
        container_id = _extract_explicit_id(provenance, _CONTAINER_ID_FIELDS)
        if container_id:
            container_ids.add(container_id)
            rows_with_container += 1
        timestamp = _parse_aware_timestamp(
            _nonempty(observation.get("published_at")) or _nonempty(provenance.get("captured_at"))
        )
        if timestamp is not None:
            timestamps.append(timestamp)
            rows_with_parseable_time += 1

    span_days: float | None
    if len(timestamps) >= 2:
        span_days = (max(timestamps) - min(timestamps)).total_seconds() / 86400.0
    elif timestamps:
        span_days = 0.0
    else:
        span_days = None

    checks = {
        "min_distinct_authors": len(author_ids) >= MIN_DISTINCT_AUTHORS,
        "min_distinct_containers": len(container_ids) >= MIN_DISTINCT_CONTAINERS,
        "min_independent_source_families": len(families) >= MIN_INDEPENDENT_SOURCE_FAMILIES,
        "min_observation_span_days": span_days is not None and span_days >= MIN_OBSERVATION_SPAN_DAYS,
    }
    status = PROVENANCE_CAPABLE if all(checks.values()) else PROVENANCE_BLOCKED
    blockers = [name for name, passed in checks.items() if not passed]

    return {
        "schema_version": PROVENANCE_READINESS_SCHEMA_VERSION,
        "status": status,
        "semantics": "NECESSARY_PROVENANCE_PRECONDITIONS_ONLY_NOT_INVESTIGATION_READINESS",
        "observations_total": len(observations),
        "metrics": {
            "distinct_authors": len(author_ids),
            "rows_with_explicit_author_identity": rows_with_author,
            "distinct_containers": len(container_ids),
            "rows_with_explicit_container_identity": rows_with_container,
            "independent_source_families": len(families),
            "source_family_observations": dict(sorted(families.items())),
            "observation_span_days": span_days,
            "rows_with_parseable_timestamp": rows_with_parseable_time,
            "first_observed_at": min(timestamps).isoformat() if timestamps else None,
            "last_observed_at": max(timestamps).isoformat() if timestamps else None,
        },
        "thresholds": {
            "min_distinct_authors": MIN_DISTINCT_AUTHORS,
            "min_distinct_containers": MIN_DISTINCT_CONTAINERS,
            "min_independent_source_families": MIN_INDEPENDENT_SOURCE_FAMILIES,
            "min_observation_span_days": MIN_OBSERVATION_SPAN_DAYS,
        },
        "checks": checks,
        "blockers": blockers,
        "not_assessed_here": [
            "valid_semantic_proposals",
            "same_canonical_configuration_proposals",
            "semantic_convergence",
            "contradictions",
        ],
    }


def _render_report(market_id: str, source_run_id: str, readiness: Mapping[str, Any]) -> str:
    metrics = readiness["metrics"]
    checks = readiness["checks"]
    return "\n".join([
        "# Evidence Accumulation — Provenance Readiness Audit",
        "",
        f"- Market: `{market_id}`",
        f"- Source run: `{source_run_id}`",
        f"- Status: `{readiness['status']}`",
        "- Semantics: necessary provenance preconditions only",
        "- Network access: `NONE`",
        "- Kernel/Engine mutation: `false`",
        "",
        "## Corpus capability",
        "",
        f"- Observations: {readiness['observations_total']}",
        f"- Distinct explicit authors: {metrics['distinct_authors']} (need >= {MIN_DISTINCT_AUTHORS}) — {'PASS' if checks['min_distinct_authors'] else 'BLOCK'}",
        f"- Distinct explicit containers: {metrics['distinct_containers']} (need >= {MIN_DISTINCT_CONTAINERS}) — {'PASS' if checks['min_distinct_containers'] else 'BLOCK'}",
        f"- Source families: {metrics['independent_source_families']} (need >= {MIN_INDEPENDENT_SOURCE_FAMILIES}) — {'PASS' if checks['min_independent_source_families'] else 'BLOCK'}",
        f"- Observation span days: {metrics['observation_span_days']} (need >= {MIN_OBSERVATION_SPAN_DAYS}) — {'PASS' if checks['min_observation_span_days'] else 'BLOCK'}",
        "",
        "## Interpretation",
        "",
        "`PROVENANCE_CAPABLE` does not mean a cluster is INVESTIGATION_READY. It only means the source run is not structurally prevented from satisfying the provenance/diversity part of the frozen gate.",
        "Semantic proposal count, same-configuration convergence, and contradiction handling are intentionally not assessed here.",
        "Historical rows are never retroactively assigned an author identity that was not captured at ingestion time.",
        "",
    ])


def run_provenance_readiness_audit(
    *,
    project_root: str | Path,
    source_run: str | Path,
    output_root: str | Path | None = None,
    audit_run_id: str | None = None,
) -> dict[str, Any]:
    """Persist an isolated, deterministic readiness audit for one source run."""
    project_root = Path(project_root).resolve()
    source_run = Path(source_run).resolve()
    lineage = load_source_lineage(source_run)
    market_id = _market_id(source_run, lineage["observations"])

    tracked = ("analysis.json", "kernel-journal.json", "opportunity-journal.json")
    source_before = _source_hashes(source_run, tracked)
    guards_before = _project_authority_guard_hashes(project_root)
    counts_before = _authority_counts(source_run, project_root=project_root)

    readiness = assess_provenance_readiness(lineage["observations"])

    source_after = _source_hashes(source_run, tracked)
    guards_after = _project_authority_guard_hashes(project_root)
    counts_after = _authority_counts(source_run, project_root=project_root)
    if source_before != source_after:
        raise EvidenceReadinessError("source run changed during readiness audit")
    if guards_before != guards_after:
        raise EvidenceReadinessError("project authority guard files changed during readiness audit")
    if counts_before != counts_after:
        raise EvidenceReadinessError("Kernel/Engine authority counts changed during readiness audit")

    now = _utc_now()
    run_id = audit_run_id or "provenance_readiness_" + now.replace(":", "").replace("-", "").replace("+00:00", "Z").replace(".", "")
    root = Path(output_root).resolve() if output_root is not None else project_root / "evidence_accumulation_readiness_runs"
    destination = root / market_id / source_run.name / run_id
    if destination.exists():
        raise EvidenceReadinessError("readiness output directory already exists")
    destination.mkdir(parents=True, exist_ok=False)

    manifest = {
        "schema_version": PROVENANCE_READINESS_SCHEMA_VERSION,
        "layer": "EVIDENCE_ACCUMULATION_PROVENANCE_READINESS",
        "mode": "SHADOW_ONLY",
        "market_id": market_id,
        "source_run_id": source_run.name,
        "audit_run_id": run_id,
        "created_at": now,
        "network_access": "NONE",
        "credential_io": "NOT_PERFORMED",
        "real_llm_access": "NOT_PERFORMED",
        "kernel_mutation": False,
        "engine_mutation": False,
        "demand_signal_creation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
        "semantic_gate_assessment": "NOT_PERFORMED",
        "source_input_hashes": source_before,
        "authority_counts_before": counts_before,
        "authority_counts_after": counts_after,
        "project_authority_guard_hashes": guards_before,
    }
    (destination / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (destination / "readiness.json").write_text(json.dumps(readiness, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (destination / "report.md").write_text(_render_report(market_id, source_run.name, readiness), encoding="utf-8")

    return {
        "output_dir": str(destination),
        "manifest": manifest,
        "readiness": readiness,
    }
