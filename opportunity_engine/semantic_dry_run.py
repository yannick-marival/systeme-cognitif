"""Deterministic Phase 4.1 dry-run planning over imported market observations.

The planner is network-free and provider-free.  It inventories the current
corpus and freezes a reproducible sample for a later explicit network phase.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping


DRY_RUN_PLAN_SCHEMA_VERSION = 1
DRY_RUN_PLAN_VERSION = "SEMANTIC_PROVIDER_DRY_RUN_V1"
DEFAULT_SAMPLE_SIZE = 30
DEFAULT_REPLAY_SAMPLE_SIZE = 5

SOURCE_FAMILIES = (
    "SEARCH_TREND",
    "MARKETPLACE_COMMERCE",
    "COMMUNITY_CONVERSATION",
)

IMPORT_FILENAMES = {
    "SEARCH_TREND": "search.json",
    "MARKETPLACE_COMMERCE": "marketplace.json",
    "COMMUNITY_CONVERSATION": "community.json",
}


class SemanticDryRunError(ValueError):
    pass


@dataclass(frozen=True)
class DryRunCandidate:
    market_id: str
    source_family: str
    source_record_id: str
    content_sha256: str
    locator: str | None
    published_at: str | None
    captured_at: str | None
    selection_key: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "market_id": self.market_id,
            "source_family": self.source_family,
            "source_record_id": self.source_record_id,
            "content_sha256": self.content_sha256,
            "locator": self.locator,
            "published_at": self.published_at,
            "captured_at": self.captured_at,
            "selection_key": self.selection_key,
        }


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _selection_key(*, market_id: str, family: str, source_record_id: str, seed: str) -> str:
    raw = "\x1f".join((DRY_RUN_PLAN_VERSION, seed, market_id, family, source_record_id))
    return _sha256_text(raw)


def _load_family(path: Path, *, market_id: str, family: str, seed: str) -> list[DryRunCandidate]:
    if not path.exists():
        raise SemanticDryRunError(f"missing import file: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SemanticDryRunError(f"invalid import JSON: {path}") from exc
    if not isinstance(payload, list):
        raise SemanticDryRunError(f"import file must contain a JSON list: {path}")

    candidates: list[DryRunCandidate] = []
    seen: set[str] = set()
    for index, row in enumerate(payload):
        if not isinstance(row, Mapping):
            raise SemanticDryRunError(f"{path.name} row {index} must be an object")
        provenance = row.get("provenance")
        if not isinstance(provenance, Mapping):
            raise SemanticDryRunError(f"{path.name} row {index} missing provenance")
        row_market = provenance.get("market_id")
        if isinstance(row_market, str) and row_market and row_market != market_id:
            raise SemanticDryRunError(f"{path.name} row {index} belongs to another market")
        source_record_id = provenance.get("source_record_id")
        if not isinstance(source_record_id, str) or not source_record_id:
            raise SemanticDryRunError(f"{path.name} row {index} missing source_record_id")
        if source_record_id in seen:
            raise SemanticDryRunError(f"duplicate source_record_id in {path.name}: {source_record_id}")
        seen.add(source_record_id)
        content = row.get("content")
        if not isinstance(content, str):
            raise SemanticDryRunError(f"{path.name} row {index} content must be a string")
        locator = row.get("locator")
        published_at = row.get("published_at")
        captured_at = row.get("captured_at")
        candidates.append(DryRunCandidate(
            market_id=market_id,
            source_family=family,
            source_record_id=source_record_id,
            content_sha256=_sha256_text(content),
            locator=locator if isinstance(locator, str) else None,
            published_at=published_at if isinstance(published_at, str) else None,
            captured_at=captured_at if isinstance(captured_at, str) else None,
            selection_key=_selection_key(
                market_id=market_id,
                family=family,
                source_record_id=source_record_id,
                seed=seed,
            ),
        ))
    candidates.sort(key=lambda item: (item.selection_key, item.source_record_id))
    return candidates


def _balanced_quotas(counts: Mapping[str, int], sample_size: int) -> dict[str, int]:
    if not isinstance(sample_size, int) or isinstance(sample_size, bool) or sample_size <= 0:
        raise SemanticDryRunError("sample_size must be a positive integer")
    total = sum(counts.get(family, 0) for family in SOURCE_FAMILIES)
    if sample_size > total:
        raise SemanticDryRunError("sample_size exceeds available corpus")

    quotas = {family: 0 for family in SOURCE_FAMILIES}
    remaining = sample_size

    # Round-robin allocation is deterministic, balanced, and naturally
    # redistributes capacity when one family is smaller than its peers.
    while remaining:
        progressed = False
        for family in SOURCE_FAMILIES:
            if remaining == 0:
                break
            if quotas[family] < counts.get(family, 0):
                quotas[family] += 1
                remaining -= 1
                progressed = True
        if not progressed:
            raise SemanticDryRunError("unable to allocate dry-run quotas")
    return quotas


def build_dry_run_plan(
    *, imports_root: str | Path, market_id: str,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    replay_sample_size: int = DEFAULT_REPLAY_SAMPLE_SIZE,
    seed: str = DRY_RUN_PLAN_VERSION,
) -> dict[str, Any]:
    imports_root = Path(imports_root)
    if not isinstance(market_id, str) or not market_id:
        raise SemanticDryRunError("market_id must be a non-empty string")
    if not isinstance(seed, str) or not seed:
        raise SemanticDryRunError("seed must be a non-empty string")

    by_family: dict[str, list[DryRunCandidate]] = {}
    for family in SOURCE_FAMILIES:
        by_family[family] = _load_family(
            imports_root / IMPORT_FILENAMES[family],
            market_id=market_id,
            family=family,
            seed=seed,
        )

    counts = {family: len(by_family[family]) for family in SOURCE_FAMILIES}
    quotas = _balanced_quotas(counts, sample_size)

    selected: list[DryRunCandidate] = []
    for family in SOURCE_FAMILIES:
        selected.extend(by_family[family][:quotas[family]])
    selected.sort(key=lambda item: (SOURCE_FAMILIES.index(item.source_family), item.selection_key, item.source_record_id))

    if not isinstance(replay_sample_size, int) or isinstance(replay_sample_size, bool) or replay_sample_size < 0:
        raise SemanticDryRunError("replay_sample_size must be a non-negative integer")
    if replay_sample_size > sample_size:
        raise SemanticDryRunError("replay_sample_size cannot exceed sample_size")
    replay_ranked = sorted(
        selected,
        key=lambda item: _sha256_text("\x1f".join(("REPLAY", seed, item.source_family, item.source_record_id))),
    )
    replay = replay_ranked[:replay_sample_size]

    return {
        "schema_version": DRY_RUN_PLAN_SCHEMA_VERSION,
        "plan_version": DRY_RUN_PLAN_VERSION,
        "mode": "PLAN_ONLY",
        "market_id": market_id,
        "seed": seed,
        "corpus": {
            "total_observations": sum(counts.values()),
            "by_source_family": counts,
        },
        "sample": {
            "requested": sample_size,
            "selected": len(selected),
            "quota_by_source_family": quotas,
            "items": [item.as_dict() for item in selected],
        },
        "replay_stability_sample": {
            "requested": replay_sample_size,
            "selected": len(replay),
            "items": [item.as_dict() for item in replay],
        },
        "provider_execution": {
            "provider_requests": 0,
            "network_access": "NONE",
            "credential_access": False,
            "estimated_cost": 0,
            "currency": "NONE",
        },
        "authority": {
            "shadow_only": True,
            "kernel_mutation": False,
            "evidence_creation": False,
            "decision_creation": False,
            "opportunity_creation": False,
            "automatic_promotion": False,
        },
        "future_batch_sequence": [sample_size, 100, "FULL_CORPUS_AFTER_EXPLICIT_REVIEW"],
    }


def dry_run_plan_sha256(plan: Mapping[str, Any]) -> str:
    raw = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return _sha256_text(raw)
