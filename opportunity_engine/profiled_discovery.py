"""Profile-aware bounded discovery for additional markets.

This module deliberately leaves the frozen first-market runner untouched.  It
reuses the same Kernel/OpportunityEngine semantics while parameterising only the
market vocabulary and declared seed set through a validated MarketProfile.

It consumes existing exports only: no collection, credential access, network,
Evidence admission, Kernel Decision, opportunity selection, or business action.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timezone
import hashlib
import json
import math
from pathlib import Path
from statistics import median
from typing import Any, Iterable, Mapping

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
from opportunity_engine.market_pilot import MarketPilot, load_pilot
from opportunity_engine.market_profile import MarketProfile, load_market_profile
from opportunity_engine.profiled_demand import classify_community_text
from opportunity_engine.real_data_validation import contains_secret, validate_real_imports
from opportunity_engine.sensors import ingest
from opportunity_engine.temporal import WindowConfig, summarize


MARKETPLACE_TEMPORAL_MODE = "CROSS_SECTIONAL_ONLY"
ALLOWED_SAMPLE_SUPPLY_SIGNALS = {
    "OFFER_COUNT", "SELLER_COUNT", "PRICE_DISTRIBUTION", "AVAILABILITY",
    "DELIVERY_DELAY", "REVIEW_QUALITY_GAP", "FEATURE_GAP",
    "COMMERCIAL_SATURATION_PROXY",
}
ALLOWED_GAP_TYPES = {"QUALITY_GAP", "POSITIONING_GAP"}
FORBIDDEN_CROSS_SECTIONAL_OPERATIONS = {
    "SUPPLY_VELOCITY", "OFFER_GROWTH", "RECONSTRUCTED_SUPPLY_HISTORY",
    "TIMING_GAP", "ITEM_CREATION_DATE_TIME_SERIES",
    "API_TOTAL_AS_MARKET_VOLUME", "MARKET_SHARE",
}


class ProfiledDiscoveryError(RuntimeError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha_file(path: str | Path) -> str | None:
    p = Path(path)
    if not p.exists():
        return None
    digest = hashlib.sha256()
    with p.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _sha_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _read_rows(path: str | Path) -> list[dict[str, Any]] | None:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, list) else None


def _row_queries(row: Mapping[str, Any]) -> tuple[str, ...]:
    provenance = row.get("provenance")
    if not isinstance(provenance, Mapping):
        return ()
    values: list[str] = []
    origin_queries = provenance.get("origin_queries")
    if isinstance(origin_queries, list):
        values.extend(item for item in origin_queries if isinstance(item, str) and item.strip())
    origin_query = provenance.get("origin_query")
    if isinstance(origin_query, str) and origin_query.strip():
        values.append(origin_query)
    query = provenance.get("query")
    if isinstance(query, str) and query.strip() and not values:
        values.append(query)
    return tuple(dict.fromkeys(values))


def _source_record_id(row: Mapping[str, Any]) -> str:
    provenance = row.get("provenance")
    if not isinstance(provenance, Mapping):
        return ""
    value = provenance.get("source_record_id")
    return value if isinstance(value, str) else ""


def _record_type(row: Mapping[str, Any]) -> str:
    provenance = row.get("provenance")
    if not isinstance(provenance, Mapping):
        return ""
    value = provenance.get("record_type")
    return value if isinstance(value, str) else ""


def _date_from_timestamp(value: str) -> date:
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    return datetime.fromisoformat(text).astimezone(timezone.utc).date()


def _date_period(timestamp: str) -> dict[str, str]:
    day = _date_from_timestamp(timestamp).isoformat()
    return {"start": day, "end": day}


def _input_manifest(*, search_path: str | Path, marketplace_path: str | Path,
                    community_path: str | Path, pilot_config: str | Path,
                    profile_path: str | Path) -> dict[str, Any]:
    return {
        "search_sha256": _sha_file(search_path),
        "marketplace_sha256": _sha_file(marketplace_path),
        "community_sha256": _sha_file(community_path),
        "pilot_config_sha256": _sha_file(pilot_config),
        "market_profile_sha256": _sha_file(profile_path),
        "network_access": "NONE",
        "credential_io": "NOT_PERFORMED",
    }


def validate_profiled_real_exports(*, search_path: str | Path, marketplace_path: str | Path,
                                   community_path: str | Path, pilot: MarketPilot,
                                   profile: MarketProfile) -> dict[str, Any]:
    """Strict read-only preflight for a profile-aware real run."""
    errors: list[str] = []
    if profile.market_id != pilot.market_id:
        errors.append("PROFILE_MARKET_ID_MISMATCH")
    if tuple(profile.seed_topics) != tuple(pilot.seed_topics):
        errors.append("PROFILE_SEEDS_MISMATCH")
    if profile.geo != pilot.geo or profile.territory != pilot.territory:
        errors.append("PROFILE_GEO_MISMATCH")
    if profile.marketplace_temporal_mode != MARKETPLACE_TEMPORAL_MODE:
        errors.append("PROFILE_MARKETPLACE_TEMPORAL_MODE_INVALID")

    readiness = validate_real_imports(
        search_path=search_path,
        marketplace_path=marketplace_path,
        community_path=community_path,
        pilot=pilot,
        credentials={},  # read-only discovery must not inspect .env
    )
    if not readiness.ready:
        errors.append("REAL_DATA_PREFLIGHT_NOT_READY")
    for family_errors in readiness.family_errors.values():
        errors.extend(family_errors)
    errors.extend(readiness.temporal_errors)

    expected = set(profile.seed_topics)
    search_rows = _read_rows(search_path)
    market_rows = _read_rows(marketplace_path)
    community_rows = _read_rows(community_path)
    if search_rows is None or market_rows is None or community_rows is None:
        errors.append("PROFILED_DISCOVERY_INPUT_INVALID_OR_MISSING_JSON")
        return {"valid": False, "errors": sorted(set(errors)), "readiness": dict(readiness.report)}

    search_queries = {row.get("provenance", {}).get("query") for row in search_rows}
    if search_queries != expected:
        errors.append("SEARCH_EXPECTED_PROFILE_SEEDS_REQUIRED")
    if {row.get("platform") for row in search_rows} != {"google_trends"}:
        errors.append("SEARCH_PLATFORM_GOOGLE_TRENDS_REQUIRED")
    groups = {
        (
            row.get("provenance", {}).get("series_id"),
            row.get("provenance", {}).get("reference_query"),
            row.get("provenance", {}).get("comparison_group"),
        )
        for row in search_rows
    }
    if len(groups) != 1:
        errors.append("SEARCH_COMMON_REFERENCE_SERIES_REQUIRED")
    elif next(iter(groups))[1] not in expected:
        errors.append("SEARCH_REFERENCE_QUERY_NOT_DECLARED_SEED")

    community_queries = {query for row in community_rows for query in _row_queries(row)}
    if community_queries != expected:
        errors.append("COMMUNITY_EXPECTED_PROFILE_SEEDS_REQUIRED")
    if {row.get("platform") for row in community_rows} != {"youtube"}:
        errors.append("COMMUNITY_PLATFORM_YOUTUBE_REQUIRED")

    snapshot_queries: set[str] = set()
    listing_queries: set[str] = set()
    for row in market_rows:
        record_type = _record_type(row)
        if record_type == "search_snapshot":
            snapshot_queries.update(_row_queries(row))
        elif record_type == "listing":
            listing_queries.update(_row_queries(row))
        elif record_type == "created_listing_count":
            metric = row.get("observable_metric")
            if isinstance(metric, Mapping) and metric.get("time_series_eligible") not in {None, False}:
                errors.append("MARKETPLACE_AGE_BUCKET_MUST_NOT_BE_TIME_SERIES")
    if snapshot_queries != expected:
        errors.append("MARKETPLACE_SNAPSHOT_EXPECTED_PROFILE_SEEDS_REQUIRED")
    if listing_queries != expected:
        errors.append("MARKETPLACE_LISTING_EXPECTED_PROFILE_SEEDS_REQUIRED")
    if {row.get("platform") for row in market_rows} != {"ebay"}:
        errors.append("MARKETPLACE_PLATFORM_EBAY_REQUIRED")

    return {
        "valid": not errors,
        "errors": sorted(set(errors)),
        "readiness": dict(readiness.report),
        "profile": {
            "profile_id": profile.profile_id,
            "profile_version": profile.profile_version,
            "fingerprint": profile.fingerprint,
        },
        "credential_io": "NOT_PERFORMED",
    }


def _window_points(rows: Iterable[dict[str, Any]], start: date, end: date) -> list[dict[str, Any]]:
    points: list[dict[str, Any]] = []
    for row in rows:
        observed = _date_from_timestamp(row["published_at"])
        if start <= observed <= end:
            metric = row["observable_metric"]
            points.append({
                "timestamp": row["published_at"],
                "value": metric["value"],
                "unit": metric["unit"],
                "method": metric["method"],
                "source": row["provenance"]["source"],
                "directness": metric["directness"],
                "source_record_id": row["provenance"]["source_record_id"],
            })
    return sorted(points, key=lambda item: item["timestamp"])


def _window_metrics(points: list[dict[str, Any]], *, pilot: MarketPilot) -> dict[str, Any]:
    values = [float(item["value"]) for item in points]
    result: dict[str, Any] = {
        "point_count": len(points),
        "observation_date_range": None if not points else {"start": points[0]["timestamp"], "end": points[-1]["timestamp"]},
        "zero_count": sum(value == 0 for value in values),
        "amplitude": None if not values else max(values) - min(values),
        "volatility_population_stddev": None,
        "demand_level": None,
        "demand_velocity": None,
        "demand_acceleration": None,
        "limitations": [],
    }
    if values:
        mean = sum(values) / len(values)
        result["volatility_population_stddev"] = math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))
    if len(points) < 2:
        result["limitations"].append("FEWER_THAN_TWO_OBSERVATIONS")
        return result
    summary = summarize(points, metric_name="google_trends_search_interest_index", window=WindowConfig(
        short_term=pilot.short.name, medium_term=pilot.medium.name, baseline=pilot.baseline.name,
    ))
    result["demand_level"] = {"value": summary["level"]["value"], "unit": summary["level"]["unit"]}
    result["demand_velocity"] = {"value": summary["velocity"]["value"], "unit": summary["velocity"]["unit"]}
    acc = summary["acceleration"]
    result["demand_acceleration"] = None if acc is None else {"value": acc["value"], "unit": acc["unit"]}
    if len(points) < 3:
        result["limitations"].append("ACCELERATION_NOT_EVALUABLE")
    if result["amplitude"] is not None and result["amplitude"] <= 5:
        result["limitations"].append("LOW_AMPLITUDE_INDEX")
    if values and result["zero_count"] / len(values) >= 0.5:
        result["limitations"].append("ZERO_DENSE_INDEX")
    return result


def build_profiled_search_temporal_analysis(rows: list[dict[str, Any]], *, pilot: MarketPilot,
                                            profile: MarketProfile) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["provenance"]["query"]].append(row)
    windows = {"BASELINE": pilot.baseline, "MEDIUM": pilot.medium, "SHORT": pilot.short}
    result: dict[str, dict[str, Any]] = {}
    for query in profile.seed_topics:
        by_window = {
            name: _window_metrics(_window_points(grouped.get(query, []), window.start, window.end), pilot=pilot)
            for name, window in windows.items()
        }
        short = by_window["SHORT"]
        acceleration = short["demand_acceleration"]
        velocity = short["demand_velocity"]
        proposed = (
            short["point_count"] >= 4
            and acceleration is not None and acceleration["value"] > 0
            and velocity is not None and velocity["value"] > 0
            and "LOW_AMPLITUDE_INDEX" not in short["limitations"]
            and "ZERO_DENSE_INDEX" not in short["limitations"]
        )
        result[query] = {"windows": by_window, "search_acceleration_proposed": proposed}
    return result


def _signal_record(signal: dict[str, Any], row: dict[str, Any], *, rationale: str) -> dict[str, Any]:
    return {
        "signal_id": signal["id"], "observation_id": signal["observation_id"],
        "source_id": signal["source_id"], "source_record_id": row["provenance"]["source_record_id"],
        "query_seeds": list(row["provenance"].get("origin_queries", [row["provenance"].get("query")])),
        "published_at": row["published_at"], "data_classification": row["data_classification"],
        "provenance": row["provenance"], "signal_type": signal["signal_type"],
        "proposal_status": signal["proposal_status"], "independence_status": signal["independence_status"],
        "rationale": rationale, "excerpt": signal["excerpt"],
    }


def add_profiled_search_signals(*, engine: OpportunityEngine, search_rows: list[dict[str, Any]],
                                observation_ids: list[str], analysis: dict[str, dict[str, Any]],
                                pilot: MarketPilot, profile: MarketProfile) -> list[dict[str, Any]]:
    records_by_query: dict[str, list[tuple[dict[str, Any], str]]] = defaultdict(list)
    for row, observation_id in zip(search_rows, observation_ids):
        records_by_query[row["provenance"]["query"]].append((row, observation_id))
    signals: list[dict[str, Any]] = []
    for query in profile.seed_topics:
        if not analysis[query]["search_acceleration_proposed"]:
            continue
        candidates = [
            (row, observation_id) for row, observation_id in records_by_query[query]
            if pilot.short.start <= _date_from_timestamp(row["published_at"]) <= pilot.short.end
        ]
        row, observation_id = max(candidates, key=lambda item: item[0]["published_at"])
        acc = analysis[query]["windows"]["SHORT"]["demand_acceleration"]
        assert acc is not None
        metric = {
            "name": "search_interest_acceleration", "value": acc["value"], "unit": acc["unit"],
            "period": pilot.short.as_dict(),
            "method": "deterministic change between the two latest observed weekly Google Trends velocities; normalized index only",
            "directness": "DEMAND_PROXY",
        }
        signal = engine.add_demand_signal(
            observation_id, "SEARCH_ACCELERATION", row["content"], row["content"],
            timestamp=row["published_at"], proxy_type="TEMPORAL_DEMAND_PROXY", metric=metric,
            time_window=pilot.short.as_dict(), proposed_by="profiled_temporal_rule_v1",
            data_classification=row["data_classification"],
            rationale="all strict weekly acceleration conditions were met; the index is not absolute volume",
        )
        local_row = dict(row)
        local_row["provenance"] = {**row["provenance"], "origin_queries": [query]}
        signals.append(_signal_record(signal, local_row, rationale=signal["rationale"]))
    return signals


def add_profiled_community_signals(*, engine: OpportunityEngine,
                                   community_rows: list[dict[str, Any]], observation_ids: list[str],
                                   profile: MarketProfile) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    persisted: list[dict[str, Any]] = []
    nonpersisted: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    duplicate_proposals_skipped = 0
    for row, observation_id in zip(community_rows, observation_ids):
        text_hash = _sha_text(" ".join(row["content"].casefold().split()))
        for proposal in classify_community_text(row["content"], profile):
            signal_type = str(proposal["signal_type"])
            key = (signal_type, text_hash)
            if key in seen:
                duplicate_proposals_skipped += 1
                continue
            seen.add(key)
            rationale = str(proposal["rationale"])
            if not proposal["persisted"]:
                nonpersisted.append({
                    "observation_id": observation_id,
                    "source_record_id": row["provenance"]["source_record_id"],
                    "query_seeds": list(row["provenance"]["origin_queries"]),
                    "published_at": row["published_at"], "signal_type": signal_type,
                    "rationale": rationale, "excerpt": row["content"],
                })
                continue
            signal = engine.add_demand_signal(
                observation_id, signal_type, row["content"], row["content"],
                timestamp=row["published_at"], proxy_type="TEXTUAL_DEMAND_PROXY",
                proposed_by=f"market_profile:{profile.profile_id}:{profile.profile_version}",
                data_classification=row["data_classification"], rationale=rationale,
            )
            persisted.append(_signal_record(signal, row, rationale=rationale))
    return persisted, nonpersisted, duplicate_proposals_skipped


def _compact_demand_signal(engine: OpportunityEngine, record: dict[str, Any]) -> dict[str, Any]:
    signal = engine.get("demand_signals", record["signal_id"])
    return {
        "signal_id": signal["id"], "observation_id": signal["observation_id"],
        "source_id": signal["source_id"], "source_record_id": record["source_record_id"],
        "query_seeds": list(record["query_seeds"]), "timestamp": signal["timestamp"],
        "signal_type": signal["signal_type"], "proposal_status": signal["proposal_status"],
        "independence_status": signal["independence_status"], "metric": signal["metric"],
        "rationale": signal["rationale"], "excerpt_sha256": _sha_text(signal["excerpt"]),
    }


def _cross_sectional_metric(metric: dict[str, Any], *, suffix: str) -> dict[str, Any]:
    copied = dict(metric)
    copied["method"] = f"{copied['method']}; {suffix}"
    copied["time_series_eligible"] = False
    copied["temporal_role"] = "CROSS_SECTIONAL_RETURNED_SAMPLE"
    limitations = list(copied.get("limitations") or [])
    limitations.append("CROSS_SECTIONAL_ONLY: observed in one returned eBay sample")
    copied["limitations"] = limitations
    return copied


def _append_supply_signal(*, engine: OpportunityEngine, row: dict[str, Any], observation_id: str,
                          signal_type: str, observed_as: str, metric: dict[str, Any],
                          rationale: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    if signal_type not in ALLOWED_SAMPLE_SUPPLY_SIGNALS:
        raise ProfiledDiscoveryError("unapproved returned-sample supply signal: " + signal_type)
    signal = engine.add_supply_signal(
        observation_id, signal_type, row["content"], row["content"], timestamp=row["captured_at"],
        observed_as=observed_as, metric=metric, proposed_by="profiled_discovery_returned_sample_v1",
        data_classification=row["data_classification"], rationale=rationale,
    )
    provenance = row["provenance"]
    result = {
        "signal_id": signal["id"], "observation_id": signal["observation_id"], "source_id": signal["source_id"],
        "source_record_id": provenance["source_record_id"], "record_type": provenance["record_type"],
        "listing_id": provenance.get("listing_id"), "query_seeds": list(_row_queries(row)),
        "timestamp": signal["timestamp"], "signal_type": signal["signal_type"],
        "proposal_status": signal["proposal_status"], "metric": signal["metric"],
        "observed_as": signal["observed_as"], "rationale": signal["rationale"],
        "excerpt_sha256": _sha_text(signal["excerpt"]), "scope": "observed in the returned eBay sample",
    }
    if extra:
        result.update(extra)
    return result


def _listing_payload(row: Mapping[str, Any]) -> dict[str, Any]:
    try:
        payload = json.loads(row["content"])
    except (KeyError, TypeError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _seller_identity(row: Mapping[str, Any]) -> str | None:
    seller = _listing_payload(row).get("seller")
    if not isinstance(seller, Mapping):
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
        result[currency] = {"count": len(ordered), "minimum": ordered[0], "median": median(ordered), "maximum": ordered[-1]}
    return result


def build_profiled_supply_signals(*, engine: OpportunityEngine, marketplace_rows: list[dict[str, Any]],
                                  observation_ids: list[str], profile: MarketProfile) -> dict[str, Any]:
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
            if not isinstance(metric, dict):
                continue
            for seed in queries:
                snapshots_by_seed[seed].append((row, observation_id))
                sample_counts[seed].append(float(metric["value"]))
                supply_signals.append(_append_supply_signal(
                    engine=engine, row=row, observation_id=observation_id, signal_type="OFFER_COUNT",
                    observed_as="one eBay Browse search snapshot returned for the declared seed",
                    metric=_cross_sectional_metric(metric, suffix="one returned eBay sample; not market supply or a time series"),
                    rationale="The value is the count visibly returned in this one declared eBay sample only.",
                ))
            continue
        if record_type != "listing":
            continue
        for seed in queries:
            listings_by_seed[seed].append((row, observation_id))
            listing_id = provenance.get("listing_id")
            if isinstance(listing_id, str) and listing_id:
                listing_ids_by_seed[seed].add(listing_id)
        if isinstance(metric, dict) and metric.get("name") == "observed_price":
            supply_signals.append(_append_supply_signal(
                engine=engine, row=row, observation_id=observation_id, signal_type="PRICE_DISTRIBUTION",
                observed_as="visible price on one returned eBay listing",
                metric=_cross_sectional_metric(metric, suffix="visible price in one returned eBay sample; not a market price distribution"),
                rationale="The direct price remains scoped to this visible returned listing.",
            ))
            currency, value = metric.get("currency"), metric.get("value")
            if isinstance(currency, str) and isinstance(value, (int, float)) and not isinstance(value, bool):
                for seed in queries:
                    prices_by_seed[seed][currency].append(float(value))
        seller = _seller_identity(row)
        if seller is not None:
            sellers.add(seller)
            seller_metric = {
                "name": "seller_identity_observed", "value": 1,
                "unit": "seller_identity_in_one_returned_listing", "period": _date_period(row["captured_at"]),
                "method": "one observable seller identity in one returned eBay listing; no market-wide seller count",
                "directness": "SUPPLY_PROXY", "time_series_eligible": False,
                "temporal_role": "CROSS_SECTIONAL_RETURNED_SAMPLE",
            }
            supply_signals.append(_append_supply_signal(
                engine=engine, row=row, observation_id=observation_id, signal_type="SELLER_COUNT",
                observed_as="one observable seller identity on one returned eBay listing", metric=seller_metric,
                rationale="This is one directly observed seller identity, never a count of all market sellers.",
            ))
    return {
        "signals": supply_signals,
        "snapshots_by_seed": snapshots_by_seed,
        "listings_by_seed": listings_by_seed,
        "sample_by_seed": {
            seed: {
                "search_snapshot_rows": len(snapshots_by_seed.get(seed, [])),
                "returned_listing_count_observed": sum(sample_counts.get(seed, [])),
                "unique_listing_ids_linked_to_seed": len(listing_ids_by_seed.get(seed, set())),
            }
            for seed in profile.seed_topics
        },
        "visible_price_distribution_by_seed": {
            seed: {
                "price_rows": sum(len(v) for v in prices_by_seed.get(seed, {}).values()),
                "by_currency": _price_distribution(prices_by_seed.get(seed, {})),
            }
            for seed in profile.seed_topics
        },
        "unique_listing_ids_observed": len({
            row["provenance"].get("listing_id") for row in marketplace_rows
            if _record_type(row) == "listing" and isinstance(row["provenance"].get("listing_id"), str)
        }),
        "unique_sellers_observed": len(sellers),
    }


def _create_gap(*, engine: OpportunityEngine, demand_signal_ids: list[str], supply_signal_ids: list[str],
                period: dict[str, str], trigger_reasons: list[str], comparison_basis: str,
                metric_records: list[dict[str, Any]], limitations: list[str]) -> dict[str, Any]:
    return engine.create_gap_candidate(
        "POSITIONING_GAP", demand_signal_ids, supply_signal_ids, period=period,
        trigger_reasons=trigger_reasons, comparison_basis=comparison_basis,
        metric_records=metric_records, limitations=limitations,
    )


def build_profiled_positioning_candidates(*, engine: OpportunityEngine, demand_records: list[dict[str, Any]],
                                          snapshots_by_seed: dict[str, list[tuple[dict[str, Any], str]]],
                                          listings_by_seed: dict[str, list[tuple[dict[str, Any], str]]],
                                          profile: MarketProfile) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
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
            config = build_listing_configuration(row, market_profile=profile)
            listing_id = config["listing_id"]
            existing = listing_configurations_by_id.get(listing_id)
            if existing is None:
                listing_configurations_by_id[listing_id] = config
            elif existing != config:
                raise ProfiledDiscoveryError("listing configuration inconsistent for stable listing ID")
            if listing_id not in seen_listing_ids:
                listing_entries_by_seed[seed].append((config, row, observation_id))
                seen_listing_ids.add(listing_id)

    ordered_demand = sorted(
        (record for record in demand_records if record["signal_type"] in CONFIGURATION_ELIGIBLE_SIGNAL_TYPES),
        key=lambda record: (record["source_record_id"], record["signal_id"]),
    )
    for demand in ordered_demand:
        dcfg = extract_demand_configuration(demand, market_profile=profile)
        demand_configurations.append(dcfg)
        if not is_configuration_eligible(dcfg):
            continue
        for seed in sorted(s for s in dcfg["seed_topics"] if s in set(profile.seed_topics)):
            listing_entries = listing_entries_by_seed.get(seed, [])
            snapshot_rows = snapshots_by_seed.get(seed, [])
            if not listing_entries or not snapshot_rows:
                continue
            seed_comparisons: list[dict[str, Any]] = []
            for listing_config, _row, _obs_id in listing_entries:
                comp = compare_demand_to_listing(dcfg, listing_config)
                comp["seed"] = seed
                seed_comparisons.append(comp)
                comparison_records.append(comp)
            counts = comparison_status_distribution(seed_comparisons)
            full_matches = [c for c in seed_comparisons if c["comparison_status"] == COMPARISON_FULL_CONFIGURATION_VISIBLE]
            generic_matches = [c for c in seed_comparisons if c["comparison_status"] == COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE]
            comparison_summaries.append({
                "demand_configuration_id": dcfg["configuration_id"], "source_signal_id": dcfg["source_signal_id"],
                "seed": seed, "same_listing_rule": True, "listing_configurations_compared": len(seed_comparisons),
                "comparison_status_distribution": counts,
                "full_configuration_visible_listing_ids": [c["listing_id"] for c in full_matches],
                "generic_trait_only_visible_listing_ids": [c["listing_id"] for c in generic_matches],
            })
            if not has_traceable_positioning_mismatch(seed_comparisons):
                continue
            snapshot_row, snapshot_observation_id = min(snapshot_rows, key=lambda item: _source_record_id(item[0]))
            feature_metric = {
                "name": "same_listing_full_configuration_visible_count", "value": 0,
                "unit": "full_configuration_matches_in_one_returned_listing",
                "period": _date_period(snapshot_row["captured_at"]),
                "method": "deterministic one-demand-configuration-to-one-listing comparison across one returned sample",
                "directness": "SUPPLY_PROXY", "time_series_eligible": False,
                "temporal_role": "CROSS_SECTIONAL_RETURNED_SAMPLE",
            }
            feature = _append_supply_signal(
                engine=engine, row=snapshot_row, observation_id=snapshot_observation_id,
                signal_type="FEATURE_GAP",
                observed_as="no same returned listing demonstrated every required demand configuration component",
                metric=feature_metric,
                rationale=f"Returned listings showed only a subset of the explicit configuration for seed {seed}; same-listing rule enforced.",
                extra={"compositional_observation": {
                    "demand_configuration_id": dcfg["configuration_id"], "seed": seed,
                    "same_listing_rule": True, "listing_configurations_compared": len(seed_comparisons),
                    "comparison_status_distribution": counts,
                }},
            )
            feature_signals.append(feature)
            candidate = _create_gap(
                engine=engine,
                demand_signal_ids=[demand["signal_id"]], supply_signal_ids=[feature["signal_id"]],
                period=_date_period(snapshot_row["captured_at"]),
                trigger_reasons=[
                    f"explicit traceable configuration in {dcfg['original_signal_type']} demand proposal",
                    "generic components are visible but no one returned listing demonstrated the complete configuration",
                ],
                comparison_basis="same declared seed + one demand configuration compared against each returned listing independently",
                metric_records=[
                    {
                        "role": "demand_configuration", "demand_configuration_id": dcfg["configuration_id"],
                        "source_signal_id": dcfg["source_signal_id"], "source_record_id": dcfg["source_record_id"],
                        "seed": seed,
                        "required_components": [c["canonical"] for c in dcfg["required_components"]],
                        "relations": [r["relation_type"] for r in dcfg["relations"]],
                    },
                    {
                        "role": "returned_sample_comparison", "source_record_id": _source_record_id(snapshot_row),
                        "seed": seed, "listing_configurations_compared": len(seed_comparisons),
                        "comparison_status_distribution": counts, "same_listing_rule": True,
                    },
                ],
                limitations=[
                    "Returned marketplace data are CROSS_SECTIONAL_ONLY.",
                    "No full configuration in the returned sample is not a market-wide absence claim.",
                    "Community wording is a deterministic proposal; purchase intent, recurrence and independence remain UNKNOWN.",
                ],
            )
            candidates.append(candidate)
            investigations.append(create_investigation(engine, candidate["id"], subject=f"{seed} / {dcfg['configuration_id']}"))

    compositional = {
        "market_profile": {"profile_id": profile.profile_id, "profile_version": profile.profile_version, "fingerprint": profile.fingerprint},
        "demand_configurations": demand_configurations,
        "listing_configurations": [listing_configurations_by_id[key] for key in sorted(listing_configurations_by_id)],
        "comparisons": comparison_records,
        "comparison_summaries": comparison_summaries,
        "comparison_status_distribution": comparison_status_distribution(comparison_records),
        "limitations": [
            "Profile rules are deterministic semantics, not truth.",
            "A listing comparison never combines components across listings.",
            "Comparison states describe the returned sample only.",
        ],
    }
    return feature_signals, candidates, investigations, compositional


def _compact_gap(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "gap_id": candidate["id"], "gap_type": candidate["gap_type"], "status": candidate["status"],
        "demand_signal_ids": list(candidate["demand_signal_ids"]), "supply_signal_ids": list(candidate["supply_signal_ids"]),
        "trigger_reasons": list(candidate["trigger_reasons"]), "comparison_basis": candidate["comparison_basis"],
        "period": dict(candidate["period"]), "limitations": list(candidate["limitations"]),
        "provenance": list(candidate["metric_records"]),
    }


def _claim_summaries(kernel: CognitiveKernel, investigations: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    claim_ids = [claim_id for inv in investigations for claim_id in inv["claim_ids"]]
    summaries, counts = [], Counter()
    for claim_id in claim_ids:
        claim = kernel.get("claims", claim_id)
        state = kernel.claim_knowledge_state(claim_id)
        counts[state] += 1
        summaries.append({
            "claim_id": claim_id, "claim_type": claim["claim_type"], "knowledge_state": state,
            "question_id": claim["question_id"], "policy": f"{claim['policy_id']}:{claim['policy_version']}",
        })
    return summaries, {"TOTAL": len(summaries), "SUPPORTED": counts.get("SUPPORTED", 0),
                       "UNKNOWN": counts.get("UNKNOWN", 0), "REFUTED": counts.get("REFUTED", 0)}


def _assert_boundaries(kernel: CognitiveKernel, engine: OpportunityEngine) -> None:
    if any(s["signal_type"] == "OFFER_GROWTH" for s in engine.list("supply_signals")):
        raise ProfiledDiscoveryError("CROSS_SECTIONAL_ONLY forbids OFFER_GROWTH")
    if any(g["gap_type"] not in ALLOWED_GAP_TYPES for g in engine.list("gap_candidates")):
        raise ProfiledDiscoveryError("forbidden gap type in profiled protocol")
    for kind in ("trend_candidates", "fulfillment_hypotheses", "opportunities", "feasibilities", "unit_economics",
                 "business_evaluations", "experiment_plans", "research_directives"):
        if engine.list(kind):
            raise ProfiledDiscoveryError("business/action record created: " + kind)
    if kernel.data["evidences"] or kernel.data["decisions"]:
        raise ProfiledDiscoveryError("profiled discovery must not create Evidence or Decision")


def _render_report(result: dict[str, Any]) -> str:
    c = result["counts"]
    lines = [
        "PROFILED_REAL_DISCOVERY_STATUS: PASS",
        f"MARKET: {result['market_id']} ({result['territory']}, {result['geo']})",
        f"PROFILE: {result['market_profile']['profile_id']} v{result['market_profile']['profile_version']}",
        f"OBSERVATIONS_TOTAL: {c['observations_total']}",
        f"SEARCH_ROWS: {c['search_rows']}", f"COMMUNITY_ROWS: {c['community_rows']}", f"MARKETPLACE_ROWS: {c['marketplace_rows']}",
        f"DEMAND_SIGNALS_TOTAL: {c['demand_signals_total']}", f"DEMAND_CONFIGURATIONS: {c['demand_configurations']}",
        f"INSUFFICIENT_CONFIGURATIONS: {c['insufficient_configurations']}", f"LISTING_CONFIGURATIONS: {c['listing_configurations']}",
        f"COMPOSITIONAL_COMPARISONS: {c['compositional_comparisons']}",
        "COMPARISON_STATUS_DISTRIBUTION: " + json.dumps(c["comparison_status_distribution"], ensure_ascii=False, sort_keys=True),
        f"POSITIONING_GAP_CANDIDATES: {c['positioning_gap_candidates']}",
        f"CLAIMS_SUPPORTED: {c['claims']['SUPPORTED']}", f"CLAIMS_UNKNOWN: {c['claims']['UNKNOWN']}", f"CLAIMS_REFUTED: {c['claims']['REFUTED']}",
        "TIMING_GAP_CANDIDATES: 0 [CROSS_SECTIONAL_ONLY]", "DEMAND_GAP_CANDIDATES: 0 [no normalization]",
        "SELECTED_OPPORTUNITY: NONE", "PRODUCTION_SPEND: NONE", "PRODUCTION_PUBLICATION: NONE",
        "", "BOUNDARY: Profile-aware discovery is read-only over the three real exports and creates no Evidence, Decision, OpportunityCandidate, TEST_READY dossier, experiment, spend or publication.",
    ]
    return "\n".join(lines) + "\n"


def _write_json(path: Path, payload: Any) -> None:
    if contains_secret(payload):
        raise ProfiledDiscoveryError("refusing to write output containing a likely secret")
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run_profiled_real_discovery(*, search_path: str | Path, marketplace_path: str | Path,
                                community_path: str | Path, pilot_config: str | Path,
                                market_profile_path: str | Path, run_dir: str | Path,
                                base_kernel_journal: str | Path | None = None) -> dict[str, Any]:
    pilot = load_pilot(pilot_config)
    profile = load_market_profile(market_profile_path)
    preflight = validate_profiled_real_exports(
        search_path=search_path, marketplace_path=marketplace_path, community_path=community_path,
        pilot=pilot, profile=profile,
    )
    if not preflight["valid"]:
        raise ProfiledDiscoveryError("PROFILED_REAL_DISCOVERY_PREFLIGHT_FAILED: " + ", ".join(preflight["errors"]))
    destination = Path(run_dir)
    if destination.exists():
        raise ProfiledDiscoveryError("run directory already exists")
    input_manifest = _input_manifest(
        search_path=search_path, marketplace_path=marketplace_path, community_path=community_path,
        pilot_config=pilot_config, profile_path=market_profile_path,
    )
    base_before = _sha_file(base_kernel_journal) if base_kernel_journal else None
    search_rows, marketplace_rows, community_rows = _read_rows(search_path), _read_rows(marketplace_path), _read_rows(community_path)
    if search_rows is None or marketplace_rows is None or community_rows is None:
        raise ProfiledDiscoveryError("PROFILED_DISCOVERY_INPUT_RELOAD_FAILED")

    kernel = CognitiveKernel()
    engine = OpportunityEngine(kernel)
    search_ingest = ingest(load_json_export(search_path, family="SEARCH_TREND"), kernel)
    community_ingest = ingest(load_json_export(community_path, family="COMMUNITY_CONVERSATION"), kernel)
    marketplace_ingest = ingest(load_json_export(marketplace_path, family="MARKETPLACE_COMMERCE"), kernel)

    temporal = build_profiled_search_temporal_analysis(search_rows, pilot=pilot, profile=profile)
    search_signals = add_profiled_search_signals(
        engine=engine, search_rows=search_rows, observation_ids=search_ingest.observation_ids,
        analysis=temporal, pilot=pilot, profile=profile,
    )
    community_signals, nonpersisted, duplicate_skipped = add_profiled_community_signals(
        engine=engine, community_rows=community_rows, observation_ids=community_ingest.observation_ids, profile=profile,
    )
    raw_demand = search_signals + community_signals
    demand_records = [_compact_demand_signal(engine, record) for record in raw_demand]
    supply = build_profiled_supply_signals(
        engine=engine, marketplace_rows=marketplace_rows, observation_ids=marketplace_ingest.observation_ids, profile=profile,
    )
    feature_signals, candidates, investigations, compositional = build_profiled_positioning_candidates(
        engine=engine, demand_records=raw_demand, snapshots_by_seed=supply["snapshots_by_seed"],
        listings_by_seed=supply["listings_by_seed"], profile=profile,
    )
    supply_records = supply["signals"] + feature_signals
    claims, claim_counts = _claim_summaries(kernel, investigations)
    _assert_boundaries(kernel, engine)

    if input_manifest != _input_manifest(
        search_path=search_path, marketplace_path=marketplace_path, community_path=community_path,
        pilot_config=pilot_config, profile_path=market_profile_path,
    ):
        raise ProfiledDiscoveryError("INPUT_EXPORT_CHANGED_DURING_READ_ONLY_ANALYSIS")
    if base_kernel_journal and base_before != _sha_file(base_kernel_journal):
        raise ProfiledDiscoveryError("BASE_KERNEL_JOURNAL_CHANGED_DURING_ANALYSIS")

    signal_counts = Counter(r["signal_type"] for r in demand_records)
    nonpersisted_counts = Counter(r["signal_type"] for r in nonpersisted)
    counts = {
        "observations_total": len(search_ingest.observation_ids) + len(community_ingest.observation_ids) + len(marketplace_ingest.observation_ids),
        "search_rows": len(search_rows), "community_rows": len(community_rows), "marketplace_rows": len(marketplace_rows),
        "demand_signals_total": len(demand_records), "demand_configurations": len(compositional["demand_configurations"]),
        "insufficient_configurations": sum(c["configuration_status"] == CONFIGURATION_STATUS_INSUFFICIENT for c in compositional["demand_configurations"]),
        "listing_configurations": len(compositional["listing_configurations"]), "compositional_comparisons": len(compositional["comparisons"]),
        "comparison_status_distribution": compositional["comparison_status_distribution"], "supply_signals_total": len(supply_records),
        "signals_by_type": dict(sorted(signal_counts.items())), "nonpersisted_labels": dict(sorted(nonpersisted_counts.items())),
        "duplicate_demand_proposals_skipped": duplicate_skipped, "unique_listings_observed": supply["unique_listing_ids_observed"],
        "unique_sellers_observed": supply["unique_sellers_observed"], "quality_gap_candidates": 0,
        "positioning_gap_candidates": len(candidates), "claims": claim_counts,
        "independence_unknown": sum(r["independence_status"] == "INDEPENDENCE_UNKNOWN" for r in demand_records),
    }
    result = {
        "protocol": "PROFILED_REAL_DISCOVERY_V1", "status": "PASS", "created_at": _utc_now(),
        "market_id": pilot.market_id, "territory": pilot.territory, "geo": pilot.geo, "period": pilot.total.as_dict(),
        "seed_topics": list(pilot.seed_topics),
        "market_profile": {"profile_id": profile.profile_id, "profile_version": profile.profile_version, "fingerprint": profile.fingerprint},
        "input_manifest": input_manifest, "preflight": preflight,
        "ingestion": {
            "SEARCH_TREND": {"sources": len(search_ingest.source_ids), "observations": len(search_ingest.observation_ids)},
            "COMMUNITY_CONVERSATION": {"sources": len(community_ingest.source_ids), "observations": len(community_ingest.observation_ids)},
            "MARKETPLACE_COMMERCE": {"sources": len(marketplace_ingest.source_ids), "observations": len(marketplace_ingest.observation_ids)},
        },
        "search_temporal_analysis": temporal,
        "demand": {"signals": demand_records, "semantic_proposals_not_persisted": dict(sorted(nonpersisted_counts.items()))},
        "supply": {"signals": supply_records, "sample_by_seed": supply["sample_by_seed"], "visible_price_distribution_by_seed": supply["visible_price_distribution_by_seed"]},
        "compositional_representation": compositional,
        "gap_candidates": {"quality": [], "positioning": [_compact_gap(c) for c in candidates], "timing": [], "demand": []},
        "investigations": [{"investigation_id": i["id"], "gap_id": i["gap_id"], "question_ids": list(i["question_ids"]), "claim_ids": list(i["claim_ids"])} for i in investigations],
        "claims": claims, "decisions": [],
        "temporal_guards": {"marketplace_temporal_mode": MARKETPLACE_TEMPORAL_MODE, "forbidden_operations": sorted(FORBIDDEN_CROSS_SECTIONAL_OPERATIONS)},
        "counts": counts,
        "boundaries": {
            "network_access": "NONE", "credential_io": "NOT_PERFORMED", "marketplace_temporal_mode": MARKETPLACE_TEMPORAL_MODE,
            "opportunities_created": 0, "business_evaluations_created": 0, "experiment_plans_created": 0,
            "evidence_created": 0, "kernel_decisions_created": 0, "production_spend": "NONE",
            "production_publication": "NONE", "external_actions": "NONE",
        },
        "known_limitations": [
            "Google Trends remains a normalized demand proxy, not absolute demand.",
            "YouTube comments are observations, not independent buyers or population estimates.",
            "eBay is CROSS_SECTIONAL_ONLY and returned samples can be ranking/top-K biased.",
            "Profile rules provide deterministic semantics only; they do not establish truth.",
        ],
        "next_epistemic_action": "Run deterministic candidate triage, then source-bound model review/investigation without admitting Evidence automatically.",
    }
    destination.mkdir(parents=True)
    _write_json(destination / "kernel-journal.json", {"schema_version": 1, "events": kernel.journal()})
    _write_json(destination / "opportunity-journal.json", {"schema_version": 1, "events": engine.journal()})
    _write_json(destination / "analysis.json", result)
    (destination / "report.md").write_text(_render_report(result), encoding="utf-8")
    return result
