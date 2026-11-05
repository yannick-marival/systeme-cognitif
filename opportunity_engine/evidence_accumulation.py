"""Deterministic Evidence Accumulation Layer.

This module accumulates *validated semantic proposals* into non-authoritative
``EvidenceCluster`` records.  A cluster is explicitly **not** Evidence, a truth
state, a Decision, or an Opportunity.  The only downstream hand-off produced
by this layer is an ``InvestigationQuestionProposal`` when every frozen
investigation-readiness threshold is satisfied.

The implementation is offline, deterministic, and read-only with respect to
the CognitiveKernel and OpportunityEngine journals.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .semantic_shadow import (
    VALID_SHADOW_PROPOSAL,
    _authority_counts,
    _project_authority_guard_hashes,
    sha256_file,
)


EVIDENCE_CLUSTER_SCHEMA_VERSION = "1.0.0"
FUSION_PROTOCOL_VERSION = "1.0.0"
INVESTIGATION_QUESTION_PROPOSAL_SCHEMA_VERSION = "1.0.0"
ACCUMULATION_RUN_SCHEMA_VERSION = 1

ACCUMULATING = "ACCUMULATING"
INVESTIGATION_READY = "INVESTIGATION_READY"

MIN_VALID_PROPOSALS = 5
MIN_DISTINCT_AUTHORS = 4
MIN_DISTINCT_CONTAINERS = 3
MIN_INDEPENDENT_SOURCE_FAMILIES = 2
MIN_SAME_CONFIGURATION_PROPOSALS = 4
MIN_OBSERVATION_SPAN_DAYS = 7

# Explicit ID-like fields only.  Display names/publishers are intentionally not
# promoted into person identities.
_AUTHOR_ID_FIELDS = (
    # Privacy-preserving stable identity produced by supported importers.
    "author_fingerprint_sha256",
    "author_id",
    "author_user_id",
    "user_id",
    "commenter_id",
    "actor_id",
    "account_id",
)
_CONTAINER_ID_FIELDS = (
    "container_id",
    "video_id",
    "post_id",
    "story_id",
    "submission_id",
    "issue_id",
    "repository_id",
    "listing_id",
    "thread_id",
)


class EvidenceAccumulationError(RuntimeError):
    """Raised when accumulation input/isolation contracts are violated."""


def _json_canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256_json(value: Any) -> str:
    return hashlib.sha256(_json_canonical(value).encode("utf-8")).hexdigest()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_aware_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _nonempty_string(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def canonical_configuration(proposal: Mapping[str, Any]) -> dict[str, Any]:
    """Return the frozen canonical configuration used by the fusion protocol.

    Component/relation order is irrelevant; duplicates are collapsed.  The
    semantic validator is expected to have already enforced vocabulary rules.
    """
    signal_type = _nonempty_string(proposal.get("proposed_signal_type"))
    components = proposal.get("proposed_components")
    relations = proposal.get("proposed_relations")
    if signal_type is None:
        raise EvidenceAccumulationError("valid proposal is missing proposed_signal_type")
    if not isinstance(components, list) or any(_nonempty_string(item) is None for item in components):
        raise EvidenceAccumulationError("valid proposal has invalid proposed_components")
    if not isinstance(relations, list) or any(_nonempty_string(item) is None for item in relations):
        raise EvidenceAccumulationError("valid proposal has invalid proposed_relations")
    return {
        "signal_type": signal_type,
        "components": sorted(set(str(item).strip() for item in components)),
        "relations": sorted(set(str(item).strip() for item in relations)),
    }


def configuration_signature(proposal: Mapping[str, Any]) -> str:
    return "cfg_" + _sha256_json(canonical_configuration(proposal))[:24]


def _latest_records(journal: Mapping[str, Any], kind: str) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    events = journal.get("events", []) if isinstance(journal, Mapping) else []
    if not isinstance(events, list):
        raise EvidenceAccumulationError("journal events must be a list")
    for event in events:
        if not isinstance(event, Mapping) or event.get("kind") != kind:
            continue
        record = event.get("record")
        if not isinstance(record, Mapping):
            continue
        record_id = _nonempty_string(record.get("id"))
        if record_id is not None:
            latest[record_id] = dict(record)
    return latest


def load_source_lineage(source_run: str | Path) -> dict[str, Any]:
    source_run = Path(source_run)
    kernel_path = source_run / "kernel-journal.json"
    if not kernel_path.exists():
        raise EvidenceAccumulationError("source run is missing kernel-journal.json")
    try:
        kernel = json.loads(kernel_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvidenceAccumulationError("source kernel journal is unreadable") from exc
    return {
        "observations": _latest_records(kernel, "observations"),
        "sources": _latest_records(kernel, "sources"),
    }


def load_semantic_run(semantic_run: str | Path) -> dict[str, Any]:
    semantic_run = Path(semantic_run)
    required = ("manifest.json", "proposals.json", "validation.json", "comparison.json")
    payloads: dict[str, Any] = {}
    for name in required:
        path = semantic_run / name
        if not path.exists():
            raise EvidenceAccumulationError(f"semantic run is missing {name}")
        try:
            payloads[name] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise EvidenceAccumulationError(f"semantic run {name} is unreadable") from exc
    proposals = payloads["proposals.json"]
    rows = proposals.get("proposals") if isinstance(proposals, Mapping) else None
    if proposals.get("schema_version") != 1 or not isinstance(rows, list):
        raise EvidenceAccumulationError("semantic proposals artifact has unsupported schema")
    payloads["proposal_rows"] = rows
    return payloads


def _extract_explicit_id(provenance: Mapping[str, Any], fields: Sequence[str]) -> str | None:
    for field in fields:
        value = _nonempty_string(provenance.get(field))
        if value is not None:
            return f"{field}:{value}"
    return None


def _lineage_for_proposal(
    proposal: Mapping[str, Any],
    observations: Mapping[str, Mapping[str, Any]],
    sources: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    observation_id = _nonempty_string(proposal.get("observation_id"))
    source_id = _nonempty_string(proposal.get("source_id"))
    source_record_id = _nonempty_string(proposal.get("source_record_id"))
    if observation_id is None or source_id is None or source_record_id is None:
        raise EvidenceAccumulationError("valid proposal is missing source lineage identifiers")
    observation = observations.get(observation_id)
    source = sources.get(source_id)
    if observation is None or source is None:
        raise EvidenceAccumulationError("valid proposal references missing source lineage")
    if observation.get("source_id") != source_id:
        raise EvidenceAccumulationError("observation/source lineage mismatch")
    provenance = observation.get("provenance")
    if not isinstance(provenance, Mapping):
        raise EvidenceAccumulationError("observation is missing provenance")
    if provenance.get("source_record_id") != source_record_id:
        raise EvidenceAccumulationError("proposal/source_record_id lineage mismatch")
    source_family = _nonempty_string(proposal.get("source_type"))
    if source_family is None or provenance.get("sensor_family") != source_family:
        raise EvidenceAccumulationError("proposal/source-family lineage mismatch")

    timestamp_text = _nonempty_string(proposal.get("source_timestamp"))
    if timestamp_text is None:
        timestamp_text = _nonempty_string(observation.get("published_at"))
    timestamp = _parse_aware_timestamp(timestamp_text)

    return {
        "observation_id": observation_id,
        "source_id": source_id,
        "source_record_id": source_record_id,
        "source_family": source_family,
        "author_id": _extract_explicit_id(provenance, _AUTHOR_ID_FIELDS),
        "container_id": _extract_explicit_id(provenance, _CONTAINER_ID_FIELDS),
        "observed_at": timestamp.isoformat() if timestamp is not None else None,
        "observed_at_parseable": timestamp is not None,
        "canonical_locator": _nonempty_string(source.get("canonical_locator")),
    }


def _strict_dedupe_keys(proposal: Mapping[str, Any], cfg_signature: str) -> tuple[str, str, str]:
    proposal_id = _nonempty_string(proposal.get("proposal_id"))
    source_record_id = _nonempty_string(proposal.get("source_record_id"))
    span_hash = _nonempty_string(proposal.get("exact_source_span_sha256"))
    if proposal_id is None or source_record_id is None or span_hash is None:
        raise EvidenceAccumulationError("valid proposal is missing strict deduplication material")
    return (
        "proposal:" + proposal_id,
        "source-span-config:" + _sha256_json([source_record_id, span_hash, cfg_signature]),
        "content-config:" + _sha256_json([span_hash, cfg_signature]),
    )


def _cluster_id(market_id: str, profile_id: str, profile_version: str, cfg_signature: str) -> str:
    return "evc_" + _sha256_json([market_id, profile_id, profile_version, cfg_signature])[:24]


def _question_id(cluster_id: str) -> str:
    return "iqp_" + hashlib.sha256(cluster_id.encode("utf-8")).hexdigest()[:24]


def _normalise_contradictions(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, Mapping):
        rows = value.get("contradictions", [])
    else:
        rows = value
    if not isinstance(rows, list):
        raise EvidenceAccumulationError("contradictions must be a list or an object containing a contradictions list")
    result: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise EvidenceAccumulationError("contradiction rows must be objects")
        result.append(dict(row, _input_index=index))
    return result


def _blocking_contradictions(
    contradictions: Iterable[Mapping[str, Any]],
    *, market_id: str,
    cfg_signature: str,
    supporting_source_record_ids: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    relevant: list[dict[str, Any]] = []
    blocking: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in contradictions:
        if row.get("market_id") not in (None, market_id):
            continue
        if row.get("configuration_signature") not in (None, cfg_signature):
            continue
        severity = str(row.get("severity", "")).upper()
        status = str(row.get("status", "")).upper()
        if severity not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
            raise EvidenceAccumulationError("contradiction severity must be LOW/MEDIUM/HIGH/CRITICAL")
        if status not in {"UNRESOLVED", "RESOLVED"}:
            raise EvidenceAccumulationError("contradiction status must be UNRESOLVED or RESOLVED")
        source_record_id = _nonempty_string(row.get("source_record_id"))
        source_family = _nonempty_string(row.get("source_family"))
        contradiction_id = _nonempty_string(row.get("contradiction_id"))
        dedupe_material = contradiction_id or _sha256_json([
            market_id, cfg_signature, severity, status, source_record_id, source_family,
            _nonempty_string(row.get("rationale")),
        ])
        if dedupe_material in seen:
            continue
        seen.add(dedupe_material)
        # A contradiction is independent when it is explicitly tied to a
        # source record outside the supporting records.  If independence cannot
        # be established (missing source_record_id/family), a critical unresolved
        # contradiction remains blocking rather than being silently dismissed.
        independent: bool | None
        if source_record_id is None or source_family is None:
            independent = None
        else:
            independent = source_record_id not in supporting_source_record_ids
        normalised = {
            "contradiction_id": contradiction_id or "ctr_" + _sha256_json(dedupe_material)[:24],
            "severity": severity,
            "status": status,
            "source_record_id": source_record_id,
            "source_family": source_family,
            "independent": independent,
            "rationale": _nonempty_string(row.get("rationale")),
        }
        relevant.append(normalised)
        if severity == "CRITICAL" and status == "UNRESOLVED" and independent is not False:
            blocking.append(normalised)
    return relevant, blocking


@dataclass(frozen=True)
class ClusterMetrics:
    valid_proposals: int
    distinct_authors: int
    distinct_containers: int
    independent_source_families: int
    same_configuration_proposals: int
    observation_span_days: float | None
    unresolved_critical_independent_contradictions: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "valid_proposals": self.valid_proposals,
            "distinct_authors": self.distinct_authors,
            "distinct_containers": self.distinct_containers,
            "independent_source_families": self.independent_source_families,
            "same_configuration_proposals": self.same_configuration_proposals,
            "observation_span_days": self.observation_span_days,
            "unresolved_critical_independent_contradictions": self.unresolved_critical_independent_contradictions,
        }


@dataclass(frozen=True)
class EvidenceCluster:
    cluster_id: str
    market_id: str
    profile_id: str
    profile_version: str
    profile_sha256: str
    configuration_signature: str
    canonical_configuration: dict[str, Any]
    proposal_ids: tuple[str, ...]
    source_record_ids: tuple[str, ...]
    source_families: tuple[str, ...]
    author_ids: tuple[str, ...]
    container_ids: tuple[str, ...]
    first_observed_at: str | None
    last_observed_at: str | None
    metrics: ClusterMetrics
    gate_checks: dict[str, bool]
    status: str
    fusion_lineage: tuple[dict[str, Any], ...]
    contradictions: tuple[dict[str, Any], ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "cluster_id": self.cluster_id,
            "schema_version": EVIDENCE_CLUSTER_SCHEMA_VERSION,
            "fusion_protocol_version": FUSION_PROTOCOL_VERSION,
            "authority": "NON_EVIDENCE_ACCUMULATION_ONLY",
            "market_id": self.market_id,
            "profile_id": self.profile_id,
            "profile_version": self.profile_version,
            "profile_sha256": self.profile_sha256,
            "configuration_signature": self.configuration_signature,
            "canonical_configuration": self.canonical_configuration,
            "proposal_ids": list(self.proposal_ids),
            "source_record_ids": list(self.source_record_ids),
            "source_families": list(self.source_families),
            "author_ids": list(self.author_ids),
            "container_ids": list(self.container_ids),
            "first_observed_at": self.first_observed_at,
            "last_observed_at": self.last_observed_at,
            "metrics": self.metrics.as_dict(),
            "gate_checks": dict(self.gate_checks),
            "status": self.status,
            "fusion_lineage": list(self.fusion_lineage),
            "contradictions": list(self.contradictions),
            "semantic_note": "Cluster accumulation is not Evidence and does not assert truth, support, Decision, or Opportunity status.",
        }


@dataclass(frozen=True)
class InvestigationQuestionProposal:
    proposal_id: str
    cluster_id: str
    market_id: str
    configuration_signature: str
    question: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "schema_version": INVESTIGATION_QUESTION_PROPOSAL_SCHEMA_VERSION,
            "authority": "QUESTION_PROPOSAL_ONLY",
            "cluster_id": self.cluster_id,
            "market_id": self.market_id,
            "configuration_signature": self.configuration_signature,
            "question": self.question,
            "semantic_note": "This is a question proposal only; it is not Evidence, a hypothesis truth state, a Decision, or an Opportunity.",
        }


def _gate_checks(metrics: ClusterMetrics) -> dict[str, bool]:
    return {
        "min_valid_proposals": metrics.valid_proposals >= MIN_VALID_PROPOSALS,
        "min_distinct_authors": metrics.distinct_authors >= MIN_DISTINCT_AUTHORS,
        "min_distinct_containers": metrics.distinct_containers >= MIN_DISTINCT_CONTAINERS,
        "min_independent_source_families": metrics.independent_source_families >= MIN_INDEPENDENT_SOURCE_FAMILIES,
        "min_same_configuration_proposals": metrics.same_configuration_proposals >= MIN_SAME_CONFIGURATION_PROPOSALS,
        "min_observation_span_days": metrics.observation_span_days is not None and metrics.observation_span_days >= MIN_OBSERVATION_SPAN_DAYS,
        "zero_unresolved_critical_independent_contradictions": metrics.unresolved_critical_independent_contradictions == 0,
    }


def _investigation_question(cluster: EvidenceCluster) -> str:
    cfg = cluster.canonical_configuration
    components = ", ".join(cfg["components"]) if cfg["components"] else "aucun composant déclaré"
    relations = ", ".join(cfg["relations"]) if cfg["relations"] else "aucune relation déclarée"
    return (
        "Investiguer de manière indépendante la récurrence, les contextes, les alternatives et les contre-exemples "
        f"de la configuration {cfg['signal_type']} / composants [{components}] / relations [{relations}] "
        f"sur le marché {cluster.market_id}, sans traiter le cluster comme une Evidence."
    )


def accumulate_proposals(
    proposal_rows: Sequence[Mapping[str, Any]],
    *,
    observations: Mapping[str, Mapping[str, Any]],
    sources: Mapping[str, Mapping[str, Any]],
    contradictions: Any = None,
) -> dict[str, Any]:
    """Fuse valid semantic proposals conservatively and evaluate the frozen gate."""
    contradiction_rows = _normalise_contradictions(contradictions)
    seen_dedupe: set[str] = set()
    duplicate_rows: list[dict[str, Any]] = []
    invalid_rows: list[dict[str, Any]] = []
    grouped: dict[tuple[str, str, str, str, str], list[dict[str, Any]]] = {}

    sorted_rows = sorted(
        [dict(row) for row in proposal_rows if isinstance(row, Mapping)],
        key=lambda row: (
            str(row.get("market_id", "")), str(row.get("profile_id", "")),
            str(row.get("profile_version", "")), str(row.get("proposal_id", "")),
        ),
    )
    for row in sorted_rows:
        if row.get("validation_status") != VALID_SHADOW_PROPOSAL:
            invalid_rows.append({
                "proposal_id": row.get("proposal_id"),
                "validation_status": row.get("validation_status"),
            })
            continue
        market_id = _nonempty_string(row.get("market_id"))
        profile_id = _nonempty_string(row.get("profile_id"))
        profile_version = _nonempty_string(row.get("profile_version"))
        profile_sha256 = _nonempty_string(row.get("profile_sha256"))
        if None in (market_id, profile_id, profile_version, profile_sha256):
            raise EvidenceAccumulationError("valid proposal is missing market/profile lineage")
        cfg = canonical_configuration(row)
        cfg_signature = configuration_signature(row)
        keys = _strict_dedupe_keys(row, cfg_signature)
        duplicate_key = next((key for key in keys if key in seen_dedupe), None)
        if duplicate_key is not None:
            duplicate_rows.append({
                "proposal_id": row.get("proposal_id"),
                "reason": duplicate_key.split(":", 1)[0].upper() + "_DUPLICATE",
            })
            continue
        seen_dedupe.update(keys)
        lineage = _lineage_for_proposal(row, observations, sources)
        proposal_id = str(row["proposal_id"])
        span_hash = str(row["exact_source_span_sha256"])
        member = {
            "proposal_id": proposal_id,
            "observation_id": lineage["observation_id"],
            "source_id": lineage["source_id"],
            "source_record_id": lineage["source_record_id"],
            "source_family": lineage["source_family"],
            "author_id": lineage["author_id"],
            "container_id": lineage["container_id"],
            "observed_at": lineage["observed_at"],
            "observed_at_parseable": lineage["observed_at_parseable"],
            "exact_source_span_sha256": span_hash,
            "configuration_signature": cfg_signature,
        }
        key = (market_id, profile_id, profile_version, profile_sha256, cfg_signature)
        grouped.setdefault(key, []).append(member)

    clusters: list[EvidenceCluster] = []
    questions: list[InvestigationQuestionProposal] = []
    for (market_id, profile_id, profile_version, profile_sha256, cfg_signature), members in sorted(grouped.items()):
        # All members have the same configuration signature by construction;
        # use a source proposal to reconstruct the explicit canonical form.
        proposal_by_id = {str(row.get("proposal_id")): row for row in sorted_rows}
        cfg = canonical_configuration(proposal_by_id[members[0]["proposal_id"]])
        proposal_ids = tuple(sorted(member["proposal_id"] for member in members))
        source_record_ids = tuple(sorted({member["source_record_id"] for member in members}))
        source_families = tuple(sorted({member["source_family"] for member in members if member["source_family"]}))
        author_ids = tuple(sorted({member["author_id"] for member in members if member["author_id"]}))
        container_ids = tuple(sorted({member["container_id"] for member in members if member["container_id"]}))
        times = sorted(
            parsed for parsed in (_parse_aware_timestamp(member["observed_at"]) for member in members)
            if parsed is not None
        )
        first_at = times[0].isoformat() if times else None
        last_at = times[-1].isoformat() if times else None
        span_days = (times[-1] - times[0]).total_seconds() / 86400 if len(times) >= 2 else (0.0 if len(times) == 1 else None)
        relevant_contradictions, blocking = _blocking_contradictions(
            contradiction_rows,
            market_id=market_id,
            cfg_signature=cfg_signature,
            supporting_source_record_ids=set(source_record_ids),
        )
        metrics = ClusterMetrics(
            valid_proposals=len(members),
            distinct_authors=len(author_ids),
            distinct_containers=len(container_ids),
            independent_source_families=len(source_families),
            same_configuration_proposals=len(members),
            observation_span_days=span_days,
            unresolved_critical_independent_contradictions=len(blocking),
        )
        checks = _gate_checks(metrics)
        status = INVESTIGATION_READY if all(checks.values()) else ACCUMULATING
        cluster = EvidenceCluster(
            cluster_id=_cluster_id(market_id, profile_id, profile_version, cfg_signature),
            market_id=market_id,
            profile_id=profile_id,
            profile_version=profile_version,
            profile_sha256=profile_sha256,
            configuration_signature=cfg_signature,
            canonical_configuration=cfg,
            proposal_ids=proposal_ids,
            source_record_ids=source_record_ids,
            source_families=source_families,
            author_ids=author_ids,
            container_ids=container_ids,
            first_observed_at=first_at,
            last_observed_at=last_at,
            metrics=metrics,
            gate_checks=checks,
            status=status,
            fusion_lineage=tuple(sorted(members, key=lambda item: item["proposal_id"])),
            contradictions=tuple(relevant_contradictions),
        )
        clusters.append(cluster)
        if status == INVESTIGATION_READY:
            questions.append(InvestigationQuestionProposal(
                proposal_id=_question_id(cluster.cluster_id),
                cluster_id=cluster.cluster_id,
                market_id=market_id,
                configuration_signature=cfg_signature,
                question=_investigation_question(cluster),
            ))

    return {
        "clusters": clusters,
        "investigation_question_proposals": questions,
        "duplicates": duplicate_rows,
        "invalid_or_rejected_semantic_proposals": invalid_rows,
        "input_counts": {
            "semantic_proposals_total": len(sorted_rows),
            "valid_semantic_proposals_after_strict_dedup": sum(len(c.fusion_lineage) for c in clusters),
            "duplicates_rejected": len(duplicate_rows),
            "invalid_or_rejected_semantic_proposals": len(invalid_rows),
            "contradiction_records_declared": len(contradiction_rows),
        },
    }


def _artifact_hashes(directory: Path, names: Sequence[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for name in names:
        path = directory / name
        if path.exists():
            result[name] = sha256_file(path)
    return result


def _render_report(summary: Mapping[str, Any]) -> str:
    thresholds = summary["thresholds"]
    return "\n".join([
        "# Evidence Accumulation Run",
        "",
        f"- Accumulation run: `{summary['accumulation_run_id']}`",
        f"- Semantic run: `{summary['semantic_run_id']}`",
        f"- Source run: `{summary['source_run_id']}`",
        f"- Market: `{summary['market_id']}`",
        "- Mode: `SHADOW_ONLY`",
        "- Network access: `NONE`",
        "- Kernel mutation: `false`",
        "- Engine mutation: `false`",
        "",
        "## Frozen investigation gate",
        "",
        f"- Valid semantic proposals: >= {thresholds['min_valid_proposals']}",
        f"- Distinct explicit authors: >= {thresholds['min_distinct_authors']}",
        f"- Distinct explicit containers: >= {thresholds['min_distinct_containers']}",
        f"- Independent source families: >= {thresholds['min_independent_source_families']}",
        f"- Same canonical configuration proposals: >= {thresholds['min_same_configuration_proposals']}",
        f"- Observation span: >= {thresholds['min_observation_span_days']} days",
        "- Unresolved critical independent contradictions: 0",
        "",
        "## Results",
        "",
        f"- Clusters: {summary['clusters_total']}",
        f"- INVESTIGATION_READY: {summary['investigation_ready_clusters']}",
        f"- ACCUMULATING: {summary['accumulating_clusters']}",
        f"- InvestigationQuestionProposal: {summary['investigation_question_proposals']}",
        f"- Strict duplicates rejected: {summary['duplicates_rejected']}",
        f"- Invalid/rejected semantic proposals ignored: {summary['invalid_or_rejected_semantic_proposals']}",
        "",
        "No global truth score or majority vote is computed. A cluster is not Evidence. "
        "INVESTIGATION_READY authorizes only an InvestigationQuestionProposal; it does not create Evidence, a Decision, or an OpportunityCandidate.",
        "",
    ])


def run_accumulation(
    *,
    project_root: str | Path,
    semantic_run: str | Path,
    source_run: str | Path,
    output_root: str | Path | None = None,
    accumulation_run_id: str | None = None,
    contradictions: Any = None,
) -> dict[str, Any]:
    """Run the isolated accumulation layer and persist only shadow artifacts."""
    project_root = Path(project_root).resolve()
    semantic_run = Path(semantic_run).resolve()
    source_run = Path(source_run).resolve()

    semantic_payload = load_semantic_run(semantic_run)
    manifest = semantic_payload["manifest.json"]
    market_id = _nonempty_string(manifest.get("market_id"))
    if market_id is None:
        raise EvidenceAccumulationError("semantic manifest is missing market_id")
    source_run_id = _nonempty_string(manifest.get("source_run_id"))
    if source_run_id is not None and source_run_id != source_run.name:
        raise EvidenceAccumulationError("semantic/source run lineage mismatch")
    if manifest.get("network_access") != "NONE" or manifest.get("kernel_mutation") is not False or manifest.get("engine_mutation") is not False:
        raise EvidenceAccumulationError("semantic input is not an isolated shadow run")

    lineage = load_source_lineage(source_run)
    semantic_hashes_before = _artifact_hashes(semantic_run, ("manifest.json", "proposals.json", "validation.json", "comparison.json", "report.md"))
    source_hashes_before = _artifact_hashes(source_run, ("analysis.json", "kernel-journal.json", "opportunity-journal.json"))
    guards_before = _project_authority_guard_hashes(project_root)
    counts_before = _authority_counts(source_run, project_root=project_root)

    accumulated = accumulate_proposals(
        semantic_payload["proposal_rows"],
        observations=lineage["observations"],
        sources=lineage["sources"],
        contradictions=contradictions,
    )

    semantic_hashes_after = _artifact_hashes(semantic_run, ("manifest.json", "proposals.json", "validation.json", "comparison.json", "report.md"))
    source_hashes_after = _artifact_hashes(source_run, ("analysis.json", "kernel-journal.json", "opportunity-journal.json"))
    guards_after = _project_authority_guard_hashes(project_root)
    counts_after = _authority_counts(source_run, project_root=project_root)
    if semantic_hashes_before != semantic_hashes_after:
        raise EvidenceAccumulationError("semantic input changed during accumulation")
    if source_hashes_before != source_hashes_after:
        raise EvidenceAccumulationError("source run changed during accumulation")
    if guards_before != guards_after:
        raise EvidenceAccumulationError("project authority guard files changed during accumulation")
    if counts_before != counts_after:
        raise EvidenceAccumulationError("Kernel/Engine authority counts changed during accumulation")

    now = _utc_now()
    run_id = accumulation_run_id or "evidence_accumulation_" + now.replace(":", "").replace("-", "").replace("+00:00", "Z").replace(".", "")
    root = Path(output_root).resolve() if output_root is not None else project_root / "evidence_accumulation_runs"
    destination = root / market_id / semantic_run.name / run_id
    if destination.exists():
        raise EvidenceAccumulationError("accumulation output directory already exists")
    destination.mkdir(parents=True, exist_ok=False)

    clusters = [cluster.as_dict() for cluster in accumulated["clusters"]]
    questions = [question.as_dict() for question in accumulated["investigation_question_proposals"]]
    ready_count = sum(cluster["status"] == INVESTIGATION_READY for cluster in clusters)
    thresholds = {
        "min_valid_proposals": MIN_VALID_PROPOSALS,
        "min_distinct_authors": MIN_DISTINCT_AUTHORS,
        "min_distinct_containers": MIN_DISTINCT_CONTAINERS,
        "min_independent_source_families": MIN_INDEPENDENT_SOURCE_FAMILIES,
        "min_same_configuration_proposals": MIN_SAME_CONFIGURATION_PROPOSALS,
        "min_observation_span_days": MIN_OBSERVATION_SPAN_DAYS,
        "max_unresolved_critical_independent_contradictions": 0,
    }
    run_manifest = {
        "schema_version": ACCUMULATION_RUN_SCHEMA_VERSION,
        "evidence_cluster_schema_version": EVIDENCE_CLUSTER_SCHEMA_VERSION,
        "fusion_protocol_version": FUSION_PROTOCOL_VERSION,
        "layer": "EVIDENCE_ACCUMULATION",
        "mode": "SHADOW_ONLY",
        "market_id": market_id,
        "semantic_run_id": semantic_run.name,
        "source_run_id": source_run.name,
        "accumulation_run_id": run_id,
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
        "global_truth_score": "NOT_COMPUTED",
        "majority_vote": "NOT_USED",
        "thresholds": thresholds,
        "semantic_input_hashes": semantic_hashes_before,
        "source_input_hashes": source_hashes_before,
        "authority_counts_before": counts_before,
        "authority_counts_after": counts_after,
        "project_authority_guard_hashes": guards_before,
    }
    summary = {
        "accumulation_run_id": run_id,
        "semantic_run_id": semantic_run.name,
        "source_run_id": source_run.name,
        "market_id": market_id,
        "clusters_total": len(clusters),
        "investigation_ready_clusters": ready_count,
        "accumulating_clusters": len(clusters) - ready_count,
        "investigation_question_proposals": len(questions),
        "duplicates_rejected": accumulated["input_counts"]["duplicates_rejected"],
        "invalid_or_rejected_semantic_proposals": accumulated["input_counts"]["invalid_or_rejected_semantic_proposals"],
        "thresholds": thresholds,
        "semantic_input_unchanged": semantic_hashes_before == semantic_hashes_after,
        "source_input_unchanged": source_hashes_before == source_hashes_after,
        "authority_counts_unchanged": counts_before == counts_after,
        "project_authority_guards_unchanged": guards_before == guards_after,
    }

    def write_json(name: str, payload: Any) -> None:
        (destination / name).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    write_json("manifest.json", run_manifest)
    write_json("clusters.json", {"schema_version": 1, "clusters": clusters})
    write_json("investigation_question_proposals.json", {"schema_version": 1, "proposals": questions})
    write_json("fusion_audit.json", {
        "schema_version": 1,
        "duplicates_rejected": accumulated["duplicates"],
        "invalid_or_rejected_semantic_proposals": accumulated["invalid_or_rejected_semantic_proposals"],
        "input_counts": accumulated["input_counts"],
    })
    (destination / "report.md").write_text(_render_report(summary), encoding="utf-8")

    return {
        "manifest": run_manifest,
        "summary": summary,
        "output_dir": str(destination),
        "clusters": clusters,
        "investigation_question_proposals": questions,
        "fusion_audit": accumulated,
    }
