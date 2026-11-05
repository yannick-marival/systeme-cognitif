"""Deterministic semantic fingerprints for replay comparison.

Runtime UUIDs and runtime-created timestamps are deliberately excluded.  Stable
source identifiers, source timestamps, provenance hashes, business semantics,
and all result counts remain included.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, Iterable

_DYNAMIC_KEYS = {
    "id",
    "event_id",
    "source_id",
    "observation_id",
    "signal_id",
    "source_signal_id",
    "configuration_id",
    "demand_configuration_id",
    "listing_configuration_id",
    "comparison_id",
    "gap_id",
    "investigation_id",
    "question_id",
    "claim_id",
    "decision_id",
    "evidence_id",
    "relation_id",
    "diagnostic_id",
    "parent_claim_id",
    "demand_signal_ids",
    "supply_signal_ids",
    "question_ids",
    "claim_ids",
    "evidence_ids",
    "observation_ids",
    "source_ids",
    "comparison_ids",
    "listing_configuration_ids",
    "marketplace_observation_ids",
    "demand_observation_ids",
    "supply_snapshot_observation_ids",
}

# Only timestamps created by the local replay are excluded.  Source-side
# timestamp/published_at/captured_at values are semantic and stay protected.
_RUNTIME_KEYS = {"created_at", "retrieved_at", "updated_at"}

_OPAQUE_ID_RE = re.compile(
    r"\b(?:evt|src|obs|q|clm|evd|rel|diag|dms|sps|gap|inv|dcfg|lcfg|cmp|opp|sig)_[0-9a-f]{12,}\b"
)


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def sha256_value(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def semantic_normalize(value: Any) -> Any:
    """Remove only known replay-opaque fields and normalize unordered lists.

    Stable identifiers such as source_record_id and listing_id are retained.
    The normalizer intentionally has a small, documented exclusion set; new
    unstable fields must be reviewed rather than silently ignored.
    """
    if isinstance(value, dict):
        normalized = {}
        for key, item in value.items():
            if key in _DYNAMIC_KEYS or key in _RUNTIME_KEYS:
                continue
            normalized[key] = semantic_normalize(item)
        return {key: normalized[key] for key in sorted(normalized)}
    if isinstance(value, list):
        normalized = [semantic_normalize(item) for item in value]
        return sorted(normalized, key=canonical_json)
    if isinstance(value, str):
        return _OPAQUE_ID_RE.sub("<OPAQUE_ID>", value)
    return value


def _analysis_discovery_view(analysis: dict[str, Any]) -> dict[str, Any]:
    # Compositional details receive their own fingerprint.  Everything else in
    # the analysis remains covered here, including demand/supply proposals,
    # provenance, counts, guards, boundaries, claims, and gap semantics.
    view = dict(analysis)
    view.pop("compositional_representation", None)
    return semantic_normalize(view)


def _analysis_compositional_view(analysis: dict[str, Any]) -> dict[str, Any]:
    return semantic_normalize(analysis.get("compositional_representation", {}))


def analysis_component_views(analysis: dict[str, Any]) -> dict[str, Any]:
    return {
        "discovery": _analysis_discovery_view(analysis),
        "compositional": _analysis_compositional_view(analysis),
    }


def triage_view(triage: dict[str, Any] | None) -> Any:
    if triage is None:
        return None
    return semantic_normalize(triage)


def semantic_views(
    *,
    analysis: dict[str, Any],
    kernel_journal: dict[str, Any],
    opportunity_journal: dict[str, Any],
    triage: dict[str, Any] | None = None,
    investigation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    analysis_views = analysis_component_views(analysis)
    return {
        "discovery": analysis_views["discovery"],
        "compositional": analysis_views["compositional"],
        "kernel": semantic_normalize(kernel_journal),
        "opportunity_engine": semantic_normalize(opportunity_journal),
        "triage": triage_view(triage),
        "investigation": semantic_normalize(investigation) if investigation is not None else None,
    }


def semantic_fingerprints(**kwargs: Any) -> dict[str, str | None]:
    views = semantic_views(**kwargs)
    result: dict[str, str | None] = {}
    for name, value in views.items():
        result[name] = None if value is None else sha256_value(value)
    aggregate = {key: value for key, value in result.items() if value is not None}
    result["aggregate"] = sha256_value(aggregate)
    return result


FLOAT_ULP_TOLERANCE = 2


def _floats_equivalent(left: float, right: float) -> bool:
    """Return True for exact equality or bounded cross-platform IEEE-754 noise.

    The tolerance is deliberately expressed in ULPs (units in the last place),
    not decimal digits or a percentage. This preserves sensitivity to material
    numeric changes while accepting the 1-ULP differences that can arise from
    platform/libm implementations of the same deterministic computation.
    """
    if left == right:
        return True
    if not (math.isfinite(left) and math.isfinite(right)):
        return False
    tolerance = FLOAT_ULP_TOLERANCE * max(math.ulp(left), math.ulp(right))
    return abs(left - right) <= tolerance


def diff_values(baseline: Any, replay: Any, path: str = "$") -> list[dict[str, Any]]:
    """Return stable machine-readable JSON-path differences.

    Float-to-float comparisons tolerate at most ``FLOAT_ULP_TOLERANCE`` ULPs
    to make replay comparison portable across IEEE-754 platforms. Raw values
    and exact semantic fingerprints are not modified.
    """
    differences: list[dict[str, Any]] = []
    if type(baseline) is not type(replay):
        return [{"path": path, "baseline": baseline, "replay": replay}]
    if isinstance(baseline, dict):
        for key in sorted(set(baseline) | set(replay)):
            child = f"{path}.{key}"
            if key not in baseline:
                differences.append({"path": child, "baseline": "<MISSING>", "replay": replay[key]})
            elif key not in replay:
                differences.append({"path": child, "baseline": baseline[key], "replay": "<MISSING>"})
            else:
                differences.extend(diff_values(baseline[key], replay[key], child))
        return differences
    if isinstance(baseline, list):
        if len(baseline) != len(replay):
            differences.append({"path": path + ".length", "baseline": len(baseline), "replay": len(replay)})
        for index, (left, right) in enumerate(zip(baseline, replay)):
            differences.extend(diff_values(left, right, f"{path}[{index}]"))
        return differences
    if isinstance(baseline, float):
        if not _floats_equivalent(baseline, replay):
            differences.append({"path": path, "baseline": baseline, "replay": replay})
        return differences
    if baseline != replay:
        differences.append({"path": path, "baseline": baseline, "replay": replay})
    return differences
