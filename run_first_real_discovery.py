"""Run the first bounded, read-only discovery over the validated real triplet.

This protocol consumes existing exports only.  It does not collect data, read
credentials, call a network API, modify the production Kernel journal, or
create a business action.  eBay is deliberately treated as a single returned
sample: no marketplace temporal inference is available here.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from statistics import median
from typing import Any, Iterable

from cognitive_kernel import CognitiveKernel
from opportunity_engine.compositional import (
    COMPARISON_FULL_CONFIGURATION_VISIBLE,
    COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE,
    CONFIGURATION_ELIGIBLE_SIGNAL_TYPES,
    CONFIGURATION_STATUS_INSUFFICIENT,
    build_listing_configuration,
    comparison_status_distribution,
    compare_demand_to_listing,
    extract_demand_configuration,
    has_traceable_positioning_mismatch,
    is_configuration_eligible,
)
from opportunity_engine.engine import OpportunityEngine
from opportunity_engine.imports import load_json_export
from opportunity_engine.kernel_bridge import create_investigation
from opportunity_engine.market_pilot import MarketPilot, PilotConfigError, load_pilot
from opportunity_engine.real_data_validation import contains_secret, validate_real_imports
from opportunity_engine.sensors import ingest
from run_demand_only_sanity import (
    EXPECTED_SEEDS,
    _add_community_signals,
    _add_search_acceleration_signals,
    build_search_temporal_analysis,
    validate_demand_only_exports,
)


PROTOCOL_NAME = "FIRST_REAL_DISCOVERY"
MARKET_ID = "FR_HOME_ORGANIZATION_SMALL_SPACES"
MARKETPLACE_TEMPORAL_MODE = "CROSS_SECTIONAL_ONLY"
PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_PILOT_CONFIG = PROJECT_ROOT / "pilot_5_seeds.json"
BASE_KERNEL_JOURNAL = PROJECT_ROOT / "opportunity_data" / "kernel-journal.json"

ALLOWED_SAMPLE_SUPPLY_SIGNALS = {
    "OFFER_COUNT",
    "SELLER_COUNT",
    "PRICE_DISTRIBUTION",
    "AVAILABILITY",
    "DELIVERY_DELAY",
    "REVIEW_QUALITY_GAP",
    "FEATURE_GAP",
    "COMMERCIAL_SATURATION_PROXY",
}
FORBIDDEN_CROSS_SECTIONAL_OPERATIONS = {
    "SUPPLY_VELOCITY",
    "OFFER_GROWTH",
    "RECONSTRUCTED_SUPPLY_HISTORY",
    "TIMING_GAP",
    "ITEM_CREATION_DATE_TIME_SERIES",
    "API_TOTAL_AS_MARKET_VOLUME",
    "MARKET_SHARE",
}
ALLOWED_GAP_TYPES = {"QUALITY_GAP", "POSITIONING_GAP"}


class FirstRealDiscoveryError(RuntimeError):
    """Raised when the bounded real-discovery protocol cannot proceed safely."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run_directory_default() -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return PROJECT_ROOT / "first_real_discovery_runs" / timestamp


def _file_sha256(path: str | Path) -> str | None:
    candidate = Path(path)
    if not candidate.exists():
        return None
    digest = hashlib.sha256()
    with candidate.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _text_sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _read_json_rows(path: str | Path) -> list[dict[str, Any]] | None:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, list) else None


def _row_queries(row: dict[str, Any]) -> tuple[str, ...]:
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        return ()
    values: list[str] = []
    origin_queries = provenance.get("origin_queries")
    if isinstance(origin_queries, list):
        values.extend(item for item in origin_queries if isinstance(item, str) and item.strip())
    origin_query = provenance.get("origin_query")
    if isinstance(origin_query, str) and origin_query.strip():
        values.append(origin_query)
    return tuple(dict.fromkeys(values))


def _source_record_id(row: dict[str, Any]) -> str:
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        return ""
    value = provenance.get("source_record_id")
    return value if isinstance(value, str) else ""


def _record_type(row: dict[str, Any]) -> str:
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        return ""
    value = provenance.get("record_type")
    return value if isinstance(value, str) else ""


def _load_pilot_details(pilot_config: str | Path) -> tuple[MarketPilot | None, list[str]]:
    try:
        pilot = load_pilot(pilot_config)
    except (PilotConfigError, OSError, ValueError):
        return None, ["PILOT_5_SEEDS_CONFIG_INVALID"]
    errors: list[str] = []
    if pilot.market_id != MARKET_ID:
        errors.append("PILOT_MARKET_ID_MISMATCH")
    if tuple(pilot.seed_topics) != tuple(EXPECTED_SEEDS):
        errors.append("PILOT_EXPECTED_FIVE_SEEDS_REQUIRED")
    if pilot.geo != "FR" or pilot.territory != "France":
        errors.append("PILOT_FRANCE_SCOPE_REQUIRED")
    return pilot, errors


def _strict_marketplace_preflight(rows: list[dict[str, Any]], *, pilot: MarketPilot) -> tuple[list[str], dict[str, Any]]:
    """Apply only the additional five-seed and cross-sectional checks.

    The common schema, secret, synthetic-data, market, provenance, timestamp,
    listing-ID, and directness checks remain owned by ``real_data_validation``.
    """
    errors: list[str] = []
    expected = set(EXPECTED_SEEDS)
    record_types = Counter(_record_type(row) for row in rows)
    snapshot_queries: set[str] = set()
    listing_queries: set[str] = set()
    listing_ids: set[str] = set()
    age_bucket_rows = 0

    if {row.get("data_classification") for row in rows} != {"LIVE"}:
        errors.append("MARKETPLACE_LIVE_REQUIRED")
    if {row.get("platform") for row in rows} != {"ebay"}:
        errors.append("MARKETPLACE_PLATFORM_EBAY_REQUIRED")

    for row in rows:
        record_type = _record_type(row)
        queries = set(_row_queries(row))
        if record_type == "search_snapshot":
            if len(queries) != 1:
                errors.append("MARKETPLACE_SNAPSHOT_ONE_DECLARED_SEED_REQUIRED")
            snapshot_queries.update(queries)
        elif record_type == "listing":
            if not queries:
                errors.append("MARKETPLACE_LISTING_ORIGIN_QUERIES_REQUIRED")
            listing_queries.update(queries)
            provenance = row.get("provenance") or {}
            listing_id = provenance.get("listing_id")
            if isinstance(listing_id, str) and listing_id:
                listing_ids.add(listing_id)
        elif record_type == "created_listing_count":
            age_bucket_rows += 1
            metric = row.get("observable_metric") or {}
            if metric.get("time_series_eligible") is True:
                errors.append("MARKETPLACE_AGE_BUCKET_TIME_SERIES_FORBIDDEN")
            role = metric.get("temporal_role")
            if role not in {None, "CROSS_SECTIONAL_LISTING_AGE_BUCKET"}:
                errors.append("MARKETPLACE_AGE_BUCKET_TEMPORAL_ROLE_INVALID")
        else:
            errors.append("MARKETPLACE_RECORD_TYPE_INVALID")

    if snapshot_queries != expected:
        errors.append("MARKETPLACE_SNAPSHOT_EXPECTED_FIVE_SEEDS_REQUIRED")
    if listing_queries != expected:
        errors.append("MARKETPLACE_LISTING_EXPECTED_FIVE_SEEDS_REQUIRED")
    if snapshot_queries - expected or listing_queries - expected:
        errors.append("MARKETPLACE_UNDECLARED_SEED_DETECTED")

    details = {
        "rows": len(rows),
        "record_types": dict(sorted(record_types.items())),
        "snapshot_queries": sorted(snapshot_queries),
        "listing_queries": sorted(listing_queries),
        "unique_listing_ids": len(listing_ids),
        "age_bucket_rows": age_bucket_rows,
        "temporal_mode": MARKETPLACE_TEMPORAL_MODE,
    }
    return sorted(set(errors)), details


def validate_first_real_discovery_exports(
    *,
    search_path: str | Path,
    marketplace_path: str | Path,
    community_path: str | Path,
    pilot_config: str | Path = DEFAULT_PILOT_CONFIG,
) -> dict[str, Any]:
    """Run a strict, side-effect-free real-discovery preflight.

    Explicit empty credential metadata prevents this read-only runner from
    loading ``.env``.  Credentials are irrelevant once the three exports exist.
    """
    pilot, errors = _load_pilot_details(pilot_config)
    if pilot is None:
        return {
            "valid": False,
            "errors": sorted(set(errors)),
            "readiness": None,
            "demand": None,
            "marketplace": None,
            "credential_io": "NOT_PERFORMED",
        }

    readiness = validate_real_imports(
        search_path=search_path,
        marketplace_path=marketplace_path,
        community_path=community_path,
        pilot=pilot,
        credentials={},
    )
    if not readiness.ready:
        errors.append("REAL_DATA_PREFLIGHT_NOT_READY")
    for family_errors in readiness.family_errors.values():
        errors.extend(family_errors)
    errors.extend(readiness.temporal_errors)
    if readiness.report["SECRETS_EXPOSED"] == "YES":
        errors.append("SECRET_PATTERN_DETECTED")
    if readiness.report["SYNTHETIC_DATA_PRESENT"] == "YES":
        errors.append("SYNTHETIC_OR_FIXTURE_DATA_DETECTED")

    demand = validate_demand_only_exports(search_path, community_path, pilot=pilot)
    if not demand["valid"]:
        errors.extend(demand["errors"])

    marketplace_rows = _read_json_rows(marketplace_path)
    marketplace_details: dict[str, Any] | None = None
    if marketplace_rows is None:
        errors.append("MARKETPLACE_COMMERCE:INVALID_OR_MISSING_JSON")
    else:
        marketplace_errors, marketplace_details = _strict_marketplace_preflight(marketplace_rows, pilot=pilot)
        errors.extend(marketplace_errors)

    return {
        "valid": not errors,
        "errors": sorted(set(errors)),
        "pilot": {
            "market_id": pilot.market_id,
            "territory": pilot.territory,
            "geo": pilot.geo,
            "seed_topics": list(pilot.seed_topics),
            "period": pilot.total.as_dict(),
        },
        "readiness": dict(readiness.report),
        "demand": demand,
        "marketplace": marketplace_details,
        "credential_io": "NOT_PERFORMED",
    }


def forbid_cross_sectional_inference(operation: str) -> None:
    """Reject every prohibited eBay temporal or market-level inference.

    All creation paths in this runner pass through this guard.  Keeping it
    callable also makes an accidental future temporal extension fail loudly in
    tests instead of silently producing a misleading result.
    """
    normalized = operation.strip().upper()
    if normalized in FORBIDDEN_CROSS_SECTIONAL_OPERATIONS:
        raise FirstRealDiscoveryError(
            "CROSS_SECTIONAL_ONLY forbids {} for the returned eBay sample".format(normalized)
        )


def _timestamp_date_period(timestamp: str) -> dict[str, str]:
    normalized = timestamp[:-1] + "+00:00" if timestamp.endswith("Z") else timestamp
    day = datetime.fromisoformat(normalized).astimezone(timezone.utc).date().isoformat()
    return {"start": day, "end": day}


def _capture_date_period(row: dict[str, Any]) -> dict[str, str]:
    return _timestamp_date_period(row["captured_at"])


def _cross_sectional_metric(metric: dict[str, Any], *, suffix: str) -> dict[str, Any]:
    """Copy a visible metric while prohibiting any later temporal reuse."""
    copied = dict(metric)
    copied["method"] = "{}; {}".format(copied["method"], suffix)
    copied["time_series_eligible"] = False
    copied["temporal_role"] = "CROSS_SECTIONAL_RETURNED_SAMPLE"
    existing_limitations = copied.get("limitations")
    limitations = list(existing_limitations) if isinstance(existing_limitations, list) else []
    limitations.append("CROSS_SECTIONAL_ONLY: observed in one returned eBay sample")
    copied["limitations"] = limitations
    return copied


def _compact_demand_signal(engine: OpportunityEngine, record: dict[str, Any]) -> dict[str, Any]:
    signal = engine.get("demand_signals", record["signal_id"])
    return {
        "signal_id": signal["id"],
        "observation_id": signal["observation_id"],
        "source_id": signal["source_id"],
        "source_record_id": record["source_record_id"],
        "query_seeds": list(record["query_seeds"]),
        "timestamp": signal["timestamp"],
        "signal_type": signal["signal_type"],
        "proposal_status": signal["proposal_status"],
        "independence_status": signal["independence_status"],
        "metric": signal["metric"],
        "rationale": signal["rationale"],
        "excerpt_sha256": _text_sha256(signal["excerpt"]),
    }


def _append_sample_supply_signal(
    *,
    engine: OpportunityEngine,
    row: dict[str, Any],
    observation_id: str,
    signal_type: str,
    observed_as: str,
    metric: dict[str, Any],
    rationale: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if signal_type not in ALLOWED_SAMPLE_SUPPLY_SIGNALS:
        forbid_cross_sectional_inference(signal_type)
        raise FirstRealDiscoveryError("unapproved returned-sample supply signal: " + signal_type)
    signal = engine.add_supply_signal(
        observation_id,
        signal_type,
        row["content"],
        row["content"],
        timestamp=row["captured_at"],
        observed_as=observed_as,
        metric=metric,
        proposed_by="first_real_discovery_returned_sample_rule_v1",
        data_classification=row["data_classification"],
        rationale=rationale,
    )
    provenance = row["provenance"]
    result = {
        "signal_id": signal["id"],
        "observation_id": signal["observation_id"],
        "source_id": signal["source_id"],
        "source_record_id": provenance["source_record_id"],
        "record_type": provenance["record_type"],
        "listing_id": provenance.get("listing_id"),
        "query_seeds": list(_row_queries(row)),
        "timestamp": signal["timestamp"],
        "signal_type": signal["signal_type"],
        "proposal_status": signal["proposal_status"],
        "metric": signal["metric"],
        "observed_as": signal["observed_as"],
        "rationale": signal["rationale"],
        "excerpt_sha256": _text_sha256(signal["excerpt"]),
        "scope": "observed in the returned eBay sample",
    }
    if extra:
        result.update(extra)
    return result


def _listing_payload(row: dict[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads(row["content"])
    except (TypeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _seller_identity(row: dict[str, Any]) -> str | None:
    seller = _listing_payload(row).get("seller")
    if not isinstance(seller, dict):
        return None
    for key in ("username", "userId", "eiasToken"):
        value = seller.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return None


def _price_distribution(values: dict[str, list[float]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for currency, prices in sorted(values.items()):
        ordered = sorted(prices)
        result[currency] = {
            "count": len(ordered),
            "minimum": ordered[0],
            "median": median(ordered),
            "maximum": ordered[-1],
            "scope": "visible prices observed in the returned eBay sample",
        }
    return result


def _build_base_supply_signals(
    *,
    engine: OpportunityEngine,
    marketplace_rows: list[dict[str, Any]],
    observation_ids: list[str],
) -> dict[str, Any]:
    """Build only direct returned-sample proposals; no eBay time series."""
    snapshots_by_seed: dict[str, list[tuple[dict[str, Any], str]]] = defaultdict(list)
    listings_by_seed: dict[str, list[tuple[dict[str, Any], str]]] = defaultdict(list)
    sample_counts: dict[str, list[float]] = defaultdict(list)
    prices_by_seed: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    listing_ids_by_seed: dict[str, set[str]] = defaultdict(set)
    sellers: set[str] = set()
    supply_signals: list[dict[str, Any]] = []

    for row, observation_id in zip(marketplace_rows, observation_ids):
        record_type = _record_type(row)
        queries = _row_queries(row)
        provenance = row["provenance"]
        metric = row.get("observable_metric")

        if record_type == "search_snapshot":
            assert isinstance(metric, dict)
            for seed in queries:
                snapshots_by_seed[seed].append((row, observation_id))
                sample_counts[seed].append(float(metric["value"]))
                supply_signals.append(_append_sample_supply_signal(
                    engine=engine,
                    row=row,
                    observation_id=observation_id,
                    signal_type="OFFER_COUNT",
                    observed_as="one eBay Browse search snapshot returned for the declared seed",
                    metric=_cross_sectional_metric(
                        metric,
                        suffix="one returned eBay sample; not market supply or a time series",
                    ),
                    rationale="The value is the count visibly returned in this one declared eBay sample only.",
                ))
            continue

        if record_type != "listing":
            # ``created_listing_count`` is deliberately imported as an
            # Observation but is never transformed into a SupplySignal here.
            continue

        for seed in queries:
            listings_by_seed[seed].append((row, observation_id))
            listing_id = provenance.get("listing_id")
            if isinstance(listing_id, str) and listing_id:
                listing_ids_by_seed[seed].add(listing_id)

        if isinstance(metric, dict) and metric.get("name") == "observed_price":
            supply_signals.append(_append_sample_supply_signal(
                engine=engine,
                row=row,
                observation_id=observation_id,
                signal_type="PRICE_DISTRIBUTION",
                observed_as="visible price on one returned eBay listing",
                metric=_cross_sectional_metric(
                    metric,
                    suffix="visible price in one returned eBay sample; not a market price distribution",
                ),
                rationale="The direct price remains scoped to this visible returned listing.",
            ))
            currency = metric.get("currency")
            value = metric.get("value")
            if isinstance(currency, str) and isinstance(value, (int, float)) and not isinstance(value, bool):
                for seed in queries:
                    prices_by_seed[seed][currency].append(float(value))

        seller_identity = _seller_identity(row)
        if seller_identity is not None:
            sellers.add(seller_identity)
            seller_metric = {
                "name": "seller_identity_observed",
                "value": 1,
                "unit": "seller_identity_in_one_returned_listing",
                "period": _capture_date_period(row),
                "method": "one observable seller identity in one returned eBay listing; no market-wide seller count",
                "directness": "SUPPLY_PROXY",
                "time_series_eligible": False,
                "temporal_role": "CROSS_SECTIONAL_RETURNED_SAMPLE",
                "limitations": [
                    "CROSS_SECTIONAL_ONLY: one seller identity observed in one returned eBay listing",
                    "Not a count of all sellers in the French market.",
                ],
            }
            supply_signals.append(_append_sample_supply_signal(
                engine=engine,
                row=row,
                observation_id=observation_id,
                signal_type="SELLER_COUNT",
                observed_as="one observable seller identity on one returned eBay listing",
                metric=seller_metric,
                rationale="This is one directly observed seller identity, never a count of all market sellers.",
            ))

    supply_sample_by_seed = {
        seed: {
            "search_snapshot_rows": len(snapshots_by_seed.get(seed, [])),
            "returned_listing_count_observed": sum(sample_counts.get(seed, [])),
            "unique_listing_ids_linked_to_seed": len(listing_ids_by_seed.get(seed, set())),
            "scope": "observed in the returned eBay sample for this declared seed",
        }
        for seed in EXPECTED_SEEDS
    }
    visible_price_distribution_by_seed = {
        seed: {
            "price_rows": sum(len(values) for values in prices_by_seed.get(seed, {}).values()),
            "by_currency": _price_distribution(prices_by_seed.get(seed, {})),
            "scope": "visible prices observed in the returned eBay sample for this declared seed",
        }
        for seed in EXPECTED_SEEDS
    }
    return {
        "signals": supply_signals,
        "snapshots_by_seed": snapshots_by_seed,
        "listings_by_seed": listings_by_seed,
        "sample_by_seed": supply_sample_by_seed,
        "visible_price_distribution_by_seed": visible_price_distribution_by_seed,
        "unique_listing_ids_observed": len({
            row["provenance"].get("listing_id")
            for row in marketplace_rows
            if _record_type(row) == "listing" and isinstance(row["provenance"].get("listing_id"), str)
        }),
        "unique_sellers_observed": len(sellers),
    }


def _create_admissible_gap(
    *,
    engine: OpportunityEngine,
    gap_type: str,
    demand_signal_ids: list[str],
    supply_signal_ids: list[str],
    period: dict[str, str],
    trigger_reasons: list[str],
    comparison_basis: str,
    metric_records: list[dict[str, Any]],
    limitations: list[str],
) -> dict[str, Any]:
    if gap_type not in ALLOWED_GAP_TYPES:
        if gap_type in {"TIMING_GAP", "DEMAND_GAP"}:
            forbid_cross_sectional_inference(gap_type)
        raise FirstRealDiscoveryError("gap type is outside this bounded protocol: " + gap_type)
    return engine.create_gap_candidate(
        gap_type,
        demand_signal_ids,
        supply_signal_ids,
        period=period,
        trigger_reasons=trigger_reasons,
        comparison_basis=comparison_basis,
        metric_records=metric_records,
        limitations=limitations,
    )


def _build_positioning_candidates(
    *,
    engine: OpportunityEngine,
    demand_records: list[dict[str, Any]],
    snapshots_by_seed: dict[str, list[tuple[dict[str, Any], str]]],
    listings_by_seed: dict[str, list[tuple[dict[str, Any], str]]],
    pilot: MarketPilot,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Compare explicit configurations one demand proposal/listing at a time.

    A candidate needs a same-seed generic component match and no same-listing
    full configuration match.  This is deliberately narrower than an absence
    rule: a result that is merely not demonstrated in a returned listing stays
    unresolved rather than becoming a positioning candidate.
    """
    del pilot  # The comparison is constrained by declared seeds, not windows.
    feature_signals: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    investigations: list[dict[str, Any]] = []
    demand_configurations: list[dict[str, Any]] = []
    comparison_records: list[dict[str, Any]] = []
    comparison_summaries: list[dict[str, Any]] = []

    listing_configurations_by_id: dict[str, dict[str, Any]] = {}
    listing_entries_by_seed: dict[str, list[tuple[dict[str, Any], dict[str, Any], str]]] = defaultdict(list)
    for seed, rows in listings_by_seed.items():
        seen_listing_ids: set[str] = set()
        for row, observation_id in rows:
            configuration = build_listing_configuration(row)
            listing_id = configuration["listing_id"]
            existing = listing_configurations_by_id.get(listing_id)
            if existing is None:
                listing_configurations_by_id[listing_id] = configuration
            elif existing != configuration:
                raise FirstRealDiscoveryError("listing configuration is inconsistent for stable listing ID")
            if listing_id not in seen_listing_ids:
                listing_entries_by_seed[seed].append((configuration, row, observation_id))
                seen_listing_ids.add(listing_id)

    ordered_demand = sorted(
        (record for record in demand_records if record["signal_type"] in CONFIGURATION_ELIGIBLE_SIGNAL_TYPES),
        key=lambda record: (record["source_record_id"], record["signal_id"]),
    )
    for demand in ordered_demand:
        demand_configuration = extract_demand_configuration(demand)
        demand_configurations.append(demand_configuration)
        if not is_configuration_eligible(demand_configuration):
            continue
        for seed in sorted(seed for seed in demand_configuration["seed_topics"] if seed in EXPECTED_SEEDS):
            listing_entries = listing_entries_by_seed.get(seed, [])
            snapshot_rows = snapshots_by_seed.get(seed, [])
            if not listing_entries or not snapshot_rows:
                continue
            seed_comparisons: list[dict[str, Any]] = []
            for listing_configuration, _row, _observation_id in listing_entries:
                comparison = compare_demand_to_listing(demand_configuration, listing_configuration)
                comparison["seed"] = seed
                seed_comparisons.append(comparison)
                comparison_records.append(comparison)
            status_counts = comparison_status_distribution(seed_comparisons)
            full_matches = [
                item for item in seed_comparisons
                if item["comparison_status"] == COMPARISON_FULL_CONFIGURATION_VISIBLE
            ]
            generic_matches = [
                item for item in seed_comparisons
                if item["comparison_status"] == COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE
            ]
            comparison_summaries.append({
                "demand_configuration_id": demand_configuration["configuration_id"],
                "source_signal_id": demand_configuration["source_signal_id"],
                "seed": seed,
                "same_listing_rule": True,
                "listing_configurations_compared": len(seed_comparisons),
                "comparison_status_distribution": status_counts,
                "full_configuration_visible_listing_ids": [item["listing_id"] for item in full_matches],
                "generic_trait_only_visible_listing_ids": [item["listing_id"] for item in generic_matches],
            })
            if not has_traceable_positioning_mismatch(seed_comparisons):
                continue

            snapshot_row, snapshot_observation_id = min(
                snapshot_rows, key=lambda item: _source_record_id(item[0])
            )
            snapshot_capture_period = _capture_date_period(snapshot_row)
            feature_metric = {
                "name": "same_listing_full_configuration_visible_count",
                "value": 0,
                "unit": "full_configuration_matches_in_one_returned_listing",
                "period": snapshot_capture_period,
                "method": (
                    "deterministic one-demand-configuration-to-one-listing comparison across the returned "
                    "sample for one declared seed; generic component overlap is not a full configuration"
                ),
                "directness": "SUPPLY_PROXY",
                "time_series_eligible": False,
                "temporal_role": "CROSS_SECTIONAL_RETURNED_SAMPLE",
                "limitations": [
                    "CROSS_SECTIONAL_ONLY: one returned eBay sample at its capture date",
                    "No full configuration was demonstrated in a single returned listing; this is not market-wide absence.",
                ],
            }
            feature = _append_sample_supply_signal(
                engine=engine,
                row=snapshot_row,
                observation_id=snapshot_observation_id,
                signal_type="FEATURE_GAP",
                observed_as="no same returned listing demonstrated every required demand configuration component",
                metric=feature_metric,
                rationale=(
                    "One or more returned listings showed only a subset of the explicit demand configuration for "
                    "seed {}. Components were compared within individual listings only."
                ).format(seed),
                extra={
                    "compositional_observation": {
                        "demand_configuration_id": demand_configuration["configuration_id"],
                        "seed": seed,
                        "same_listing_rule": True,
                        "listing_configurations_compared": len(seed_comparisons),
                        "comparison_status_distribution": status_counts,
                        "generic_trait_only_visible_listing_ids": [item["listing_id"] for item in generic_matches],
                    }
                },
            )
            feature_signals.append(feature)
            limitations = [
                "Community wording is a deterministic proposal; commenter purchase intent and independence remain UNKNOWN.",
                "The eBay result is one returned cross-sectional sample, subject to ranking/top-K and survivorship bias.",
                "A generic component visible in a listing does not demonstrate the full demand configuration.",
                "Components were never combined across listings, and no non-full result is a market-absence claim.",
                "No demand/supply level normalization, supply velocity, or timing inference was used.",
                "The gap candidate is evaluated at the eBay sample capture date only; "
                "it does not imply persistence before or after that observation.",
            ]
            candidate = _create_admissible_gap(
                engine=engine,
                gap_type="POSITIONING_GAP",
                demand_signal_ids=[demand["signal_id"]],
                supply_signal_ids=[feature["signal_id"]],
                period=snapshot_capture_period,
                trigger_reasons=[
                    "explicit traceable configuration in {} demand proposal".format(demand_configuration["original_signal_type"]),
                    "one or more same-seed listings show only generic required-component overlap, with no full configuration visible in one listing",
                ],
                comparison_basis=(
                    "same declared seed; every comparison is one demand configuration against one returned listing, "
                    "with no cross-listing aggregation or level normalization"
                ),
                metric_records=[
                    {
                        "role": "demand_configuration",
                        "signal_id": demand["signal_id"],
                        "observation_id": demand["observation_id"],
                        "source_record_id": demand["source_record_id"],
                        "demand_signal_timestamp": demand["published_at"],
                        "demand_signal_period": _timestamp_date_period(demand["published_at"]),
                        "seed": seed,
                        "demand_configuration_id": demand_configuration["configuration_id"],
                        "original_signal_type": demand_configuration["original_signal_type"],
                        "required_component_keys": [
                            component["canonical"] for component in demand_configuration["required_components"]
                        ],
                    },
                    {
                        "role": "returned_sample_compositional_observation",
                        "signal_id": feature["signal_id"],
                        "observation_id": feature["observation_id"],
                        "source_record_id": feature["source_record_id"],
                        "supply_snapshot_captured_at": snapshot_row["captured_at"],
                        "supply_snapshot_period": snapshot_capture_period,
                        "seed": seed,
                        "same_listing_rule": True,
                        "listing_configurations_compared": len(seed_comparisons),
                        "comparison_status_distribution": status_counts,
                        "generic_trait_only_visible_listing_ids": [item["listing_id"] for item in generic_matches],
                        "full_configuration_visible_count": 0,
                    },
                ],
                limitations=limitations,
            )
            subject = "{} / {}".format(seed, demand_configuration["configuration_id"])
            investigation = create_investigation(engine, candidate["id"], subject=subject)
            candidates.append(candidate)
            investigations.append(investigation)
    compositional = {
        "method": "deterministic_closed_phrase_rules_v1",
        "configuration_eligible_signal_types": sorted(CONFIGURATION_ELIGIBLE_SIGNAL_TYPES),
        "demand_configurations": demand_configurations,
        "listing_configurations": [
            listing_configurations_by_id[listing_id]
            for listing_id in sorted(listing_configurations_by_id)
        ],
        "comparisons": comparison_records,
        "comparison_summaries": comparison_summaries,
        "comparison_status_distribution": comparison_status_distribution(comparison_records),
        "limitations": [
            "The layer uses deterministic literal phrase rules only; no embeddings, LLM, or global score is used.",
            "A listing comparison is limited to its already available textual fields and never combines evidence across listings.",
            "Comparison states describe the returned sample only and are not market truths.",
        ],
    }
    return feature_signals, candidates, investigations, compositional


def _compact_gap(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "gap_id": candidate["id"],
        "gap_type": candidate["gap_type"],
        "status": candidate["status"],
        "demand_signal_ids": list(candidate["demand_signal_ids"]),
        "supply_signal_ids": list(candidate["supply_signal_ids"]),
        "trigger_reasons": list(candidate["trigger_reasons"]),
        "comparison_basis": candidate["comparison_basis"],
        "period": dict(candidate["period"]),
        "limitations": list(candidate["limitations"]),
        "provenance": list(candidate["metric_records"]),
    }


def _claim_summaries(kernel: CognitiveKernel, investigations: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    claim_ids = [claim_id for investigation in investigations for claim_id in investigation["claim_ids"]]
    summaries: list[dict[str, Any]] = []
    counts = Counter()
    for claim_id in claim_ids:
        claim = kernel.get("claims", claim_id)
        state = kernel.claim_knowledge_state(claim_id)
        counts[state] += 1
        summaries.append({
            "claim_id": claim_id,
            "claim_type": claim["claim_type"],
            "knowledge_state": state,
            "question_id": claim["question_id"],
            "policy": "{}:{}".format(claim["policy_id"], claim["policy_version"]),
        })
    return summaries, {
        "TOTAL": len(summaries),
        "SUPPORTED": counts.get("SUPPORTED", 0),
        "UNKNOWN": counts.get("UNKNOWN", 0),
        "REFUTED": counts.get("REFUTED", 0),
    }


def _assert_protocol_boundaries(kernel: CognitiveKernel, engine: OpportunityEngine) -> None:
    forbidden_supply = [
        signal["signal_type"] for signal in engine.list("supply_signals")
        if signal["signal_type"] == "OFFER_GROWTH"
    ]
    if forbidden_supply:
        forbid_cross_sectional_inference("OFFER_GROWTH")
    forbidden_gaps = [
        gap["gap_type"] for gap in engine.list("gap_candidates")
        if gap["gap_type"] not in ALLOWED_GAP_TYPES
    ]
    if forbidden_gaps:
        forbid_cross_sectional_inference(forbidden_gaps[0])
        raise FirstRealDiscoveryError("forbidden gap type in bounded protocol")
    for kind in (
        "trend_candidates",
        "fulfillment_hypotheses",
        "opportunities",
        "feasibilities",
        "unit_economics",
        "business_evaluations",
        "experiment_plans",
        "research_directives",
    ):
        if engine.list(kind):
            raise FirstRealDiscoveryError("business/action record was created: " + kind)
    if kernel.data["evidences"]:
        raise FirstRealDiscoveryError("this protocol must not create candidate or admitted Evidence")
    if kernel.data["decisions"]:
        raise FirstRealDiscoveryError("this protocol must not create a Kernel Decision")


def _input_manifest(
    *, search_path: str | Path, marketplace_path: str | Path, community_path: str | Path, pilot_config: str | Path
) -> dict[str, Any]:
    return {
        "search_sha256": _file_sha256(search_path),
        "marketplace_sha256": _file_sha256(marketplace_path),
        "community_sha256": _file_sha256(community_path),
        "pilot_5_seeds_sha256": _file_sha256(pilot_config),
        "network_access": "NONE",
        "credential_io": "NOT_PERFORMED",
    }


def _render_report(result: dict[str, Any]) -> str:
    counts = result["counts"]
    claims = counts["claims"]
    boundaries = result["boundaries"]
    limitations = result["known_limitations"]
    json_line = lambda value: json.dumps(value, ensure_ascii=False, sort_keys=True)
    lines = [
        "FIRST_REAL_DISCOVERY_STATUS: PASS",
        "MARKET: {} ({}, {})".format(result["market_id"], result["territory"], result["geo"]),
        "OBSERVATIONS_TOTAL: {}".format(counts["observations_total"]),
        "SEARCH_ROWS: {}".format(counts["search_rows"]),
        "COMMUNITY_ROWS: {}".format(counts["community_rows"]),
        "MARKETPLACE_ROWS: {}".format(counts["marketplace_rows"]),
        "DEMAND_SIGNALS_TOTAL: {}".format(counts["demand_signals_total"]),
        "DEMAND_CONFIGURATIONS: {}".format(counts["demand_configurations"]),
        "INSUFFICIENT_CONFIGURATIONS: {}".format(counts["insufficient_configurations"]),
        "LISTING_CONFIGURATIONS: {}".format(counts["listing_configurations"]),
        "COMPOSITIONAL_COMPARISONS: {}".format(counts["compositional_comparisons"]),
        "COMPARISON_STATUS_DISTRIBUTION: " + json_line(counts["comparison_status_distribution"]),
        "FULL_CONFIGURATION_VISIBLE: {}".format(
            counts["comparison_status_distribution"].get(COMPARISON_FULL_CONFIGURATION_VISIBLE, 0)
        ),
        "GENERIC_TRAIT_ONLY_VISIBLE: {}".format(
            counts["comparison_status_distribution"].get(COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE, 0)
        ),
        "CONFIGURATION_NOT_DEMONSTRATED: {}".format(
            counts["comparison_status_distribution"].get("CONFIGURATION_NOT_DEMONSTRATED", 0)
        ),
        "INSUFFICIENT_SUPPLY_DESCRIPTION: {}".format(
            counts["comparison_status_distribution"].get("INSUFFICIENT_SUPPLY_DESCRIPTION", 0)
        ),
        "SUPPLY_SIGNALS_TOTAL: {}".format(counts["supply_signals_total"]),
        "SUPPLY_SAMPLE_BY_SEED: " + json_line(result["supply"]["sample_by_seed"]),
        "UNIQUE_LISTINGS_OBSERVED: {} (returned eBay sample only)".format(counts["unique_listings_observed"]),
        "UNIQUE_SELLERS_OBSERVED: {} (returned eBay sample only)".format(counts["unique_sellers_observed"]),
        "VISIBLE_PRICE_DISTRIBUTION_BY_SEED: " + json_line(result["supply"]["visible_price_distribution_by_seed"]),
        "QUALITY_GAP_CANDIDATES: {}".format(counts["quality_gap_candidates"]),
        "POSITIONING_GAP_CANDIDATES: {}".format(counts["positioning_gap_candidates"]),
        "TIMING_GAP_CANDIDATES: 0 [CROSS_SECTIONAL_ONLY]",
        "DEMAND_GAP_CANDIDATES: 0 [no normalization]",
        "CLAIMS_SUPPORTED: {}".format(claims["SUPPORTED"]),
        "CLAIMS_UNKNOWN: {}".format(claims["UNKNOWN"]),
        "CLAIMS_REFUTED: {}".format(claims["REFUTED"]),
        "INDEPENDENCE_UNKNOWN: {}".format(counts["independence_unknown"]),
        "SELECTED_OPPORTUNITY: NONE",
        "PRODUCTION_SPEND: NONE",
        "PRODUCTION_PUBLICATION: NONE",
        "",
        "OBSERVATION: Raw authorised exports are preserved only in this run's Kernel journal.",
        "PROPOSITION: Demand and supply signals are deterministic proposals, not findings or market facts.",
        "CANDIDATE: Only QUALITY_GAP/POSITIONING_GAP records may exist and remain CANDIDATE.",
        "CLAIM: Investigation claims remain UNKNOWN because this protocol admits no Evidence.",
        "DECISION: No Kernel Decision, opportunity selection, business evaluation, or external action was created.",
        "",
        "KNOWN_LIMITATIONS: " + " ".join(limitations),
        "NEXT_EPISTEMIC_ACTION: " + result["next_epistemic_action"],
        "BOUNDARIES: " + json_line(boundaries),
    ]
    return "\n".join(lines) + "\n"


def _write_json(path: Path, payload: Any) -> None:
    if contains_secret(payload):
        raise FirstRealDiscoveryError("refusing to write an output containing a likely secret")
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_outputs(destination: Path, *, kernel: CognitiveKernel, engine: OpportunityEngine, result: dict[str, Any]) -> None:
    if destination.exists():
        raise FirstRealDiscoveryError("run directory already exists; choose a fresh isolated directory")
    report = _render_report(result)
    if contains_secret({"report": report}):
        raise FirstRealDiscoveryError("refusing to write a report containing a likely secret")
    destination.mkdir(parents=True)
    _write_json(destination / "kernel-journal.json", {"schema_version": 1, "events": kernel.journal()})
    _write_json(destination / "opportunity-journal.json", {"schema_version": 1, "events": engine.journal()})
    _write_json(destination / "analysis.json", result)
    (destination / "report.md").write_text(report, encoding="utf-8")


def run_first_real_discovery(
    *,
    search_path: str | Path,
    marketplace_path: str | Path,
    community_path: str | Path,
    run_dir: str | Path,
    pilot_config: str | Path = DEFAULT_PILOT_CONFIG,
) -> dict[str, Any]:
    """Execute the isolated, read-only analysis after a strict triplet gate."""
    preflight = validate_first_real_discovery_exports(
        search_path=search_path,
        marketplace_path=marketplace_path,
        community_path=community_path,
        pilot_config=pilot_config,
    )
    if not preflight["valid"]:
        raise FirstRealDiscoveryError(
            "FIRST_REAL_DISCOVERY_PREFLIGHT_FAILED: " + ", ".join(preflight["errors"])
        )
    destination = Path(run_dir)
    if destination.exists():
        raise FirstRealDiscoveryError("run directory already exists; choose a fresh isolated directory")

    pilot, pilot_errors = _load_pilot_details(pilot_config)
    if pilot is None or pilot_errors:
        raise FirstRealDiscoveryError("PILOT_5_SEEDS_CONFIG_INVALID")
    input_manifest = _input_manifest(
        search_path=search_path,
        marketplace_path=marketplace_path,
        community_path=community_path,
        pilot_config=pilot_config,
    )
    base_kernel_before = _file_sha256(BASE_KERNEL_JOURNAL)

    search_rows = _read_json_rows(search_path)
    marketplace_rows = _read_json_rows(marketplace_path)
    community_rows = _read_json_rows(community_path)
    if search_rows is None or marketplace_rows is None or community_rows is None:
        raise FirstRealDiscoveryError("FIRST_REAL_DISCOVERY_INPUT_RELOAD_FAILED")

    # Fresh in-memory journals are serialized only after the bounded analysis
    # succeeds, leaving the imported production journal untouched.
    kernel = CognitiveKernel()
    engine = OpportunityEngine(kernel)
    search_ingest = ingest(load_json_export(search_path, family="SEARCH_TREND"), kernel)
    community_ingest = ingest(load_json_export(community_path, family="COMMUNITY_CONVERSATION"), kernel)
    marketplace_ingest = ingest(load_json_export(marketplace_path, family="MARKETPLACE_COMMERCE"), kernel)

    temporal = build_search_temporal_analysis(search_rows, pilot=pilot)
    search_signal_records = _add_search_acceleration_signals(
        engine=engine,
        search_rows=search_rows,
        observation_ids=search_ingest.observation_ids,
        analysis=temporal,
        pilot=pilot,
    )
    community_signal_records, nonpersisted_labels, duplicate_proposals_skipped = _add_community_signals(
        engine=engine,
        community_rows=community_rows,
        observation_ids=community_ingest.observation_ids,
    )
    raw_demand_records = search_signal_records + community_signal_records
    demand_records = [_compact_demand_signal(engine, record) for record in raw_demand_records]

    supply = _build_base_supply_signals(
        engine=engine,
        marketplace_rows=marketplace_rows,
        observation_ids=marketplace_ingest.observation_ids,
    )
    feature_signals, positioning_candidates, investigations, compositional = _build_positioning_candidates(
        engine=engine,
        # Keep verbatim text in memory only for the deterministic lexical
        # matcher.  The persisted analysis uses the compact, hash-only signal
        # summaries above so it does not duplicate public comment text.
        demand_records=raw_demand_records,
        snapshots_by_seed=supply["snapshots_by_seed"],
        listings_by_seed=supply["listings_by_seed"],
        pilot=pilot,
    )
    supply_records = supply["signals"] + feature_signals
    gap_records = [_compact_gap(candidate) for candidate in positioning_candidates]
    claim_records, claim_counts = _claim_summaries(kernel, investigations)
    _assert_protocol_boundaries(kernel, engine)

    # Detect any concurrent mutation rather than accidentally documenting a
    # mixture of two imports.  This runner itself has no input write path.
    if input_manifest != _input_manifest(
        search_path=search_path,
        marketplace_path=marketplace_path,
        community_path=community_path,
        pilot_config=pilot_config,
    ):
        raise FirstRealDiscoveryError("INPUT_EXPORT_CHANGED_DURING_READ_ONLY_ANALYSIS")
    if base_kernel_before != _file_sha256(BASE_KERNEL_JOURNAL):
        raise FirstRealDiscoveryError("BASE_KERNEL_JOURNAL_CHANGED_DURING_ANALYSIS")

    signal_counts = Counter(record["signal_type"] for record in demand_records)
    nonpersisted_counts = Counter(record["signal_type"] for record in nonpersisted_labels)
    quality_candidates: list[dict[str, Any]] = []
    known_limitations = [
        "Google Trends is a normalized weekly 0-100 DEMAND_PROXY, never absolute search volume, sales, or market size.",
        "Community comments are textual observations; interest, purchase intent, recurrence, and independence are not inferred automatically.",
        "eBay is CROSS_SECTIONAL_ONLY: returned samples can have ranking/top-K and survivorship bias and do not support supply velocity or timing inference.",
        "itemCreationDate remains preserved raw provenance only; it is not used as a supply time series or historical market evolution.",
        "api_total_returned_verbatim is preserved as raw source provenance only and is never used or reported as market supply volume.",
        "Visible listing prices, seller identities, titles, categories, and features are scoped to returned samples, not the French market as a whole.",
        "No review corpus was available for REVIEW_QUALITY_GAP; no QUALITY_GAP is created without direct observable quality evidence.",
        "Compositional comparison uses only closed deterministic literal phrase rules and same-listing evidence; non-full results are not market absence claims.",
    ]
    boundaries = {
        "network_access": "NONE",
        "credential_io": "NOT_PERFORMED",
        "marketplace_temporal_mode": MARKETPLACE_TEMPORAL_MODE,
        "supply_velocity_attempts": 0,
        "timing_gap_candidates": 0,
        "demand_gap_candidates": 0,
        "opportunities_created": 0,
        "business_evaluations_created": 0,
        "experiment_plans_created": 0,
        "evidence_created": 0,
        "kernel_decisions_created": 0,
        "production_spend": "NONE",
        "production_publication": "NONE",
        "external_actions": "NONE",
        "base_kernel_journal": "UNCHANGED",
    }
    counts = {
        "observations_total": len(search_ingest.observation_ids) + len(community_ingest.observation_ids) + len(marketplace_ingest.observation_ids),
        "search_rows": len(search_rows),
        "community_rows": len(community_rows),
        "marketplace_rows": len(marketplace_rows),
        "demand_signals_total": len(demand_records),
        "demand_configurations": len(compositional["demand_configurations"]),
        "insufficient_configurations": sum(
            item["configuration_status"] == CONFIGURATION_STATUS_INSUFFICIENT
            for item in compositional["demand_configurations"]
        ),
        "listing_configurations": len(compositional["listing_configurations"]),
        "compositional_comparisons": len(compositional["comparisons"]),
        "comparison_status_distribution": compositional["comparison_status_distribution"],
        "supply_signals_total": len(supply_records),
        "signals_by_type": dict(sorted(signal_counts.items())),
        "nonpersisted_labels": dict(sorted(nonpersisted_counts.items())),
        "duplicate_demand_proposals_skipped": duplicate_proposals_skipped,
        "unique_listings_observed": supply["unique_listing_ids_observed"],
        "unique_sellers_observed": supply["unique_sellers_observed"],
        "quality_gap_candidates": len(quality_candidates),
        "positioning_gap_candidates": len(positioning_candidates),
        "claims": claim_counts,
        "independence_unknown": sum(
            record["independence_status"] == "INDEPENDENCE_UNKNOWN" for record in demand_records
        ),
    }
    result = {
        "protocol": PROTOCOL_NAME,
        "status": "PASS",
        "created_at": _utc_now(),
        "market_id": pilot.market_id,
        "territory": pilot.territory,
        "geo": pilot.geo,
        "period": pilot.total.as_dict(),
        "seed_topics": list(pilot.seed_topics),
        "input_manifest": input_manifest,
        "preflight": preflight,
        "ingestion": {
            "SEARCH_TREND": {"sources": len(search_ingest.source_ids), "observations": len(search_ingest.observation_ids)},
            "COMMUNITY_CONVERSATION": {"sources": len(community_ingest.source_ids), "observations": len(community_ingest.observation_ids)},
            "MARKETPLACE_COMMERCE": {"sources": len(marketplace_ingest.source_ids), "observations": len(marketplace_ingest.observation_ids)},
        },
        "search_temporal_analysis": temporal,
        "demand": {
            "signals": demand_records,
            "semantic_proposals_not_persisted": dict(sorted(nonpersisted_counts.items())),
        },
        "supply": {
            "signals": supply_records,
            "sample_by_seed": supply["sample_by_seed"],
            "visible_price_distribution_by_seed": supply["visible_price_distribution_by_seed"],
            "quality_gap_policy": "No quality candidate without directly observable quality evidence or reviews.",
        },
        "compositional_representation": compositional,
        "gap_candidates": {
            "quality": quality_candidates,
            "positioning": gap_records,
            "timing": [],
            "demand": [],
        },
        "investigations": [
            {
                "investigation_id": item["id"],
                "gap_id": item["gap_id"],
                "question_ids": list(item["question_ids"]),
                "claim_ids": list(item["claim_ids"]),
            }
            for item in investigations
        ],
        "claims": claim_records,
        "decisions": [],
        "temporal_guards": {
            "marketplace_temporal_mode": MARKETPLACE_TEMPORAL_MODE,
            "forbidden_operations": sorted(FORBIDDEN_CROSS_SECTIONAL_OPERATIONS),
            "marketplace_item_creation_date_used_as_time_series": False,
            "api_total_returned_verbatim_used_as_supply_volume": False,
        },
        "counts": counts,
        "boundaries": boundaries,
        "known_limitations": known_limitations,
        "next_epistemic_action": (
            "Human review of the bounded candidates and, only if justified, design a new explicitly authorised "
            "observation protocol that can reduce one named UNKNOWN without executing it here."
        ),
    }
    _write_outputs(destination, kernel=kernel, engine=engine, result=result)
    return result


def _cli_summary(result: dict[str, Any]) -> dict[str, Any]:
    counts = result["counts"]
    return {
        "FIRST_REAL_DISCOVERY_STATUS": result["status"],
        "MARKET": result["market_id"],
        "OBSERVATIONS_TOTAL": counts["observations_total"],
        "DEMAND_SIGNALS_TOTAL": counts["demand_signals_total"],
        "DEMAND_CONFIGURATIONS": counts["demand_configurations"],
        "COMPOSITIONAL_COMPARISONS": counts["compositional_comparisons"],
        "SUPPLY_SIGNALS_TOTAL": counts["supply_signals_total"],
        "QUALITY_GAP_CANDIDATES": counts["quality_gap_candidates"],
        "POSITIONING_GAP_CANDIDATES": counts["positioning_gap_candidates"],
        "TIMING_GAP_CANDIDATES": 0,
        "DEMAND_GAP_CANDIDATES": 0,
        "SELECTED_OPPORTUNITY": "NONE",
        "PRODUCTION_SPEND": "NONE",
        "PRODUCTION_PUBLICATION": "NONE",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--search", type=Path, default=PROJECT_ROOT / "opportunity_imports" / "search.json")
    parser.add_argument("--marketplace", type=Path, default=PROJECT_ROOT / "opportunity_imports" / "marketplace.json")
    parser.add_argument("--community", type=Path, default=PROJECT_ROOT / "opportunity_imports" / "community.json")
    parser.add_argument("--pilot-config", type=Path, default=DEFAULT_PILOT_CONFIG)
    parser.add_argument("--run-dir", type=Path, default=_run_directory_default())
    parser.add_argument(
        "--confirm-real-discovery",
        action="store_true",
        help="required explicit acknowledgement before the real-export analysis can write an isolated run directory",
    )
    args = parser.parse_args(argv)
    if not args.confirm_real_discovery:
        print("FIRST_REAL_DISCOVERY_ERROR: pass --confirm-real-discovery to execute the isolated analysis")
        return 2
    try:
        result = run_first_real_discovery(
            search_path=args.search,
            marketplace_path=args.marketplace,
            community_path=args.community,
            pilot_config=args.pilot_config,
            run_dir=args.run_dir,
        )
    except (FirstRealDiscoveryError, OSError, ValueError) as exc:
        print("FIRST_REAL_DISCOVERY_ERROR: " + str(exc))
        return 2
    print(json.dumps(_cli_summary(result), ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
