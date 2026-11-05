"""Run the bounded two-source DEMAND_ONLY_SANITY_RUN.

This command deliberately does not call the three-source real-data gate and
does not create supply, gap, opportunity, business, or experiment records.  It
is a reproducible demand-side diagnostic over already-authorised Google Trends
and YouTube exports only.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date, datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata
from typing import Any, Iterable

from cognitive_kernel import CognitiveKernel
from opportunity_engine.engine import OpportunityEngine
from opportunity_engine.imports import load_json_export
from opportunity_engine.market_pilot import DEFAULT_MARKET_PILOT, MarketPilot
from opportunity_engine.real_data_validation import _load_family, contains_secret
from opportunity_engine.sensors import ingest
from opportunity_engine.temporal import WindowConfig, summarize


PROTOCOL_NAME = "DEMAND_ONLY_SANITY_RUN"
EXPECTED_SEEDS = (
    "rangement petit espace",
    "rangement cuisine",
    "rangement sous évier",
    "organisateur tiroir",
    "rangement salle de bain",
)
PERSISTED_SIGNAL_TYPES = (
    "SEARCH_ACCELERATION",
    "PURCHASE_INTENT",
    "UNMET_REQUEST",
    "RECURRING_COMPLAINT",
    "ALTERNATIVE_REQUEST",
    "FEATURE_REQUEST",
    "NEW_USE_CASE",
    "PRICE_FRUSTRATION",
)
NON_PERSISTED_SIGNAL_TYPES = ("GENERAL_INTEREST", "URGENCY")
CLAIM_PRIORITY = (
    "SEARCH_ACCELERATION",
    "PURCHASE_INTENT",
    "UNMET_REQUEST",
    "FEATURE_REQUEST",
    "RECURRING_COMPLAINT",
    "ALTERNATIVE_REQUEST",
    "NEW_USE_CASE",
    "PRICE_FRUSTRATION",
)


class DemandOnlySanityError(RuntimeError):
    """The two-source protocol cannot continue truthfully."""


def demand_only_pilot() -> MarketPilot:
    """Freeze this protocol to its declared five seeds without mutating the pilot."""
    return replace(DEFAULT_MARKET_PILOT, seed_topics=EXPECTED_SEEDS)


def _date_from_timestamp(value: str) -> date:
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise DemandOnlySanityError("timestamp must include a timezone")
    return parsed.astimezone(timezone.utc).date()


def _normalise_text(value: str) -> str:
    """Normalise only for deterministic matching; original text is never replaced."""
    decomposed = unicodedata.normalize("NFD", value.casefold())
    without_accents = "".join(char for char in decomposed if unicodedata.category(char) != "Mn")
    return " ".join(
        without_accents.replace("’", "'").replace("‘", "'").replace("`", "'").split()
    )


def _strict_search_preflight(rows: list[dict[str, Any]], pilot: MarketPilot) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    queries = {row["provenance"]["query"] for row in rows}
    groups = {
        (
            row["provenance"]["series_id"],
            row["provenance"]["reference_query"],
            row["provenance"]["comparison_group"],
        )
        for row in rows
    }
    if queries != set(EXPECTED_SEEDS):
        errors.append("SEARCH_EXPECTED_FIVE_SEEDS_REQUIRED")
    if len(groups) != 1:
        errors.append("SEARCH_COMMON_REFERENCE_SERIES_REQUIRED")
    elif next(iter(groups))[1] != "rangement petit espace":
        errors.append("SEARCH_REFERENCE_QUERY_MISMATCH")
    if {row["data_classification"] for row in rows} != {"IMPORTED_REAL"}:
        errors.append("SEARCH_IMPORTED_REAL_REQUIRED")
    if {row["platform"] for row in rows} != {"google_trends"}:
        errors.append("SEARCH_PLATFORM_GOOGLE_TRENDS_REQUIRED")
    if {row["observable_metric"]["directness"] for row in rows} != {"DEMAND_PROXY"}:
        errors.append("SEARCH_DEMAND_PROXY_REQUIRED")
    if {row["observable_metric"]["unit"] for row in rows} != {"google_trends_index_0_100"}:
        errors.append("SEARCH_TRENDS_INDEX_UNIT_REQUIRED")
    if any(row["provenance"]["geo"] != "FR" for row in rows):
        errors.append("SEARCH_GEO_FR_REQUIRED")

    periods_by_query: dict[str, list[tuple[date, date]]] = defaultdict(list)
    observed_by_query: dict[str, list[date]] = defaultdict(list)
    for row in rows:
        query = row["provenance"]["query"]
        period = row["observable_metric"]["period"]
        periods_by_query[query].append((date.fromisoformat(period["start"]), date.fromisoformat(period["end"])))
        observed_by_query[query].append(_date_from_timestamp(row["published_at"]))
    for query in EXPECTED_SEEDS:
        periods = periods_by_query.get(query, [])
        if not periods or min(item[0] for item in periods) > pilot.total.start or max(item[1] for item in periods) < pilot.total.end:
            errors.append("SEARCH_SERIES_DOES_NOT_COVER_TOTAL:" + query)
        observed = sorted(observed_by_query.get(query, []))
        if len(observed) != len(set(observed)):
            errors.append("SEARCH_DUPLICATE_OBSERVATION_DATE:" + query)
        if any((later - earlier).days != 7 for earlier, later in zip(observed, observed[1:])):
            warnings.append("SEARCH_WEEKLY_CADENCE_GAP:" + query)

    all_observed = [item for values in observed_by_query.values() for item in values]
    all_periods = [item for values in periods_by_query.values() for item in values]
    details = {
        "queries": sorted(queries),
        "series_group_count": len(groups),
        "observation_date_range": None if not all_observed else {
            "start": min(all_observed).isoformat(), "end": max(all_observed).isoformat(),
        },
        "period_coverage": None if not all_periods else {
            "start": min(item[0] for item in all_periods).isoformat(),
            "end": max(item[1] for item in all_periods).isoformat(),
        },
    }
    return errors, warnings, details


def _strict_community_preflight(rows: list[dict[str, Any]], pilot: MarketPilot) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    queries = {query for row in rows for query in row["provenance"]["origin_queries"]}
    published = [_date_from_timestamp(row["published_at"]) for row in rows]
    if queries != set(EXPECTED_SEEDS):
        errors.append("COMMUNITY_EXPECTED_FIVE_SEEDS_REQUIRED")
    if {row["data_classification"] for row in rows} != {"LIVE"}:
        errors.append("COMMUNITY_LIVE_REQUIRED")
    if {row["platform"] for row in rows} != {"youtube"}:
        errors.append("COMMUNITY_PLATFORM_YOUTUBE_REQUIRED")
    if any(row["provenance"]["region_code"] != "FR" for row in rows):
        errors.append("COMMUNITY_REGION_FR_REQUIRED")
    if any(row["provenance"]["relevance_language"] != "fr" for row in rows):
        errors.append("COMMUNITY_LANGUAGE_FR_REQUIRED")
    if any(item < pilot.total.start or item > pilot.total.end for item in published):
        errors.append("COMMUNITY_PUBLISHED_AT_OUTSIDE_TOTAL")
    details = {
        "queries": sorted(queries),
        "published_date_range": None if not published else {
            "start": min(published).isoformat(), "end": max(published).isoformat(),
        },
        "unique_comment_ids": len({row["provenance"]["comment_id"] for row in rows}),
        "unique_videos": len({row["provenance"]["video_id"] for row in rows}),
        "unique_video_channels": len({row["provenance"]["video_channel_id"] for row in rows}),
    }
    return errors, [], details


def validate_demand_only_exports(search_path: str | Path, community_path: str | Path, *, pilot: MarketPilot | None = None) -> dict[str, Any]:
    """Validate only the authorised demand sources; never inspect eBay or .env."""
    active_pilot = pilot or demand_only_pilot()
    search = _load_family(search_path, "SEARCH_TREND", active_pilot)
    community = _load_family(community_path, "COMMUNITY_CONVERSATION", active_pilot)
    errors = list(search.errors) + list(community.errors)
    warnings: list[str] = []
    search_details: dict[str, Any] = {}
    community_details: dict[str, Any] = {}
    if search.valid:
        scoped_errors, scoped_warnings, search_details = _strict_search_preflight(search.rows, active_pilot)
        errors.extend(scoped_errors)
        warnings.extend(scoped_warnings)
    if community.valid:
        scoped_errors, scoped_warnings, community_details = _strict_community_preflight(community.rows, active_pilot)
        errors.extend(scoped_errors)
        warnings.extend(scoped_warnings)
    if search.secret_found or community.secret_found:
        errors.append("SECRET_PATTERN_DETECTED")
    if search.synthetic_found or community.synthetic_found:
        errors.append("SYNTHETIC_OR_FIXTURE_DATA_DETECTED")
    return {
        "valid": not errors,
        "errors": sorted(set(errors)),
        "warnings": sorted(set(warnings)),
        "search": {
            "valid": search.valid,
            "rows": len(search.rows),
            "secret_found": search.secret_found,
            "synthetic_found": search.synthetic_found,
            **search_details,
        },
        "community": {
            "valid": community.valid,
            "rows": len(community.rows),
            "secret_found": community.secret_found,
            "synthetic_found": community.synthetic_found,
            **community_details,
        },
    }


def _window_points(rows: Iterable[dict[str, Any]], start: date, end: date) -> list[dict[str, Any]]:
    points = []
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


def _compact_window_metrics(points: list[dict[str, Any]], *, pilot: MarketPilot, window_name: str) -> dict[str, Any]:
    values = [float(item["value"]) for item in points]
    result: dict[str, Any] = {
        "point_count": len(points),
        "observation_date_range": None if not points else {
            "start": points[0]["timestamp"], "end": points[-1]["timestamp"],
        },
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
    summary = summarize(
        points,
        metric_name="google_trends_search_interest_index",
        window=WindowConfig(
            short_term=pilot.short.name,
            medium_term=pilot.medium.name,
            baseline=pilot.baseline.name,
        ),
    )
    result["demand_level"] = {
        "value": summary["level"]["value"],
        "unit": summary["level"]["unit"],
        "definition": "last observed normalized weekly Google Trends index in this window",
    }
    result["demand_velocity"] = {
        "value": summary["velocity"]["value"],
        "unit": summary["velocity"]["unit"],
        "definition": "final observed weekly-to-weekly index change per elapsed day",
    }
    acceleration = summary["acceleration"]
    result["demand_acceleration"] = None if acceleration is None else {
        "value": acceleration["value"],
        "unit": acceleration["unit"],
        "definition": "change between the two most recent observed weekly velocities",
    }
    if len(points) < 3:
        result["limitations"].append("ACCELERATION_NOT_EVALUABLE")
    if result["amplitude"] is not None and result["amplitude"] <= 5:
        result["limitations"].append("LOW_AMPLITUDE_INDEX")
    if values and result["zero_count"] / len(values) >= 0.5:
        result["limitations"].append("ZERO_DENSE_INDEX")
    if window_name == "SHORT" and len(points) <= 4:
        result["limitations"].append("SHORT_WINDOW_HAS_FOUR_WEEKLY_POINTS")
    return result


def build_search_temporal_analysis(rows: list[dict[str, Any]], *, pilot: MarketPilot) -> dict[str, dict[str, Any]]:
    """Preserve level, velocity, and acceleration separately with no interpolation."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["provenance"]["query"]].append(row)
    result: dict[str, dict[str, Any]] = {}
    windows = {
        "BASELINE": pilot.baseline,
        "MEDIUM": pilot.medium,
        "SHORT": pilot.short,
    }
    for query in EXPECTED_SEEDS:
        query_rows = grouped[query]
        by_window = {
            name: _compact_window_metrics(
                _window_points(query_rows, window.start, window.end), pilot=pilot, window_name=name
            )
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
        reasons = []
        if short["point_count"] < 4:
            reasons.append("SHORT_INSUFFICIENT_WEEKLY_POINTS")
        if velocity is None or velocity["value"] <= 0:
            reasons.append("SHORT_FINAL_VELOCITY_NOT_POSITIVE")
        if acceleration is None or acceleration["value"] <= 0:
            reasons.append("SHORT_FINAL_ACCELERATION_NOT_POSITIVE")
        if "LOW_AMPLITUDE_INDEX" in short["limitations"]:
            reasons.append("SHORT_LOW_AMPLITUDE")
        if "ZERO_DENSE_INDEX" in short["limitations"]:
            reasons.append("SHORT_ZERO_DENSE")
        result[query] = {
            "windows": by_window,
            "search_acceleration_proposed": proposed,
            "search_acceleration_rule": {
                "requires": [
                    "at least four actual weekly points in SHORT",
                    "positive final observed velocity",
                    "positive final observed acceleration",
                    "no low-amplitude or zero-dense SHORT index",
                ],
                "not_proposed_reasons": [] if proposed else reasons,
            },
        }
    return result


_STORAGE_CONTEXT = re.compile(
    r"\b(?:rangements?|ranger|boites?|tiroirs?|rayons?|etageres?|armoires?|placards?|caissons?|"
    r"meubles?|paniers?|garde[ -]manger|sous l'?evier|crochets?|cuisine|salle de bain)\b"
)


def _matches_any(text: str, expressions: Iterable[str]) -> bool:
    return any(re.search(expression, text) is not None for expression in expressions)


def classify_community_text(text: str) -> list[dict[str, str | bool]]:
    """Return high-precision, deterministic proposals; never a demand finding."""
    normalized = _normalise_text(text)
    storage_context = _STORAGE_CONTEXT.search(normalized) is not None
    proposals: list[dict[str, str | bool]] = []

    def add(signal_type: str, rationale: str, *, persisted: bool = True) -> None:
        if all(item["signal_type"] != signal_type for item in proposals):
            proposals.append({"signal_type": signal_type, "rationale": rationale, "persisted": persisted})

    purchase_language = _matches_any(normalized, (
        r"\bou (?:avez[- ]vous|as[- ]tu) (?:achete|trouve)",
        r"\bou trouver\b",
        r"\bou as tu eu\b",
        r"\bje ne trouve pas la reference\b",
        r"\b(?:boites?|rayons?).{0,80}\b(?:trouve|achete)s? ou\b",
    ))
    if storage_context and purchase_language:
        add("PURCHASE_INTENT", "explicit French sourcing or purchase-location wording; deterministic proposal only")

    if storage_context and _matches_any(normalized, (
        r"\bou sont les rangements\b",
        r"\btres peu de systemes de rangement\b",
        r"\bil faudrait une armoire\b",
        r"\bj[' ]aimerais trouver une solution\b",
        r"\baucun lien.{0,160}\b(?:boites?|rangement|blocs?)\b",
    )):
        add("UNMET_REQUEST", "explicit missing-storage or solution-request wording; deterministic proposal only")

    if storage_context and _matches_any(normalized, (
        r"\bpourrais rajouter une etagere\b",
        r"\best[- ]il possible de fermer les armoires\b",
        r"\bil faudrait une taille de carton\b",
        r"\bil faudrait une armoire\b",
    )):
        add("FEATURE_REQUEST", "explicit requested storage configuration or variant; deterministic proposal only")

    if storage_context and _matches_any(normalized, (
        r"\b(?:bonne|une) alternative\b",
        r"\bau lieu de\b",
        r"\ba la place\b",
    )):
        add("ALTERNATIVE_REQUEST", "explicit alternative wording in a storage context; deterministic proposal only")

    if _matches_any(normalized, (
        r"\bj[' ]installe des caissons de cuisine dans la salle de bain\b",
        r"\bj[' ]ai fait moi meme.{0,180}\brangement.{0,120}\btiroirs?\b",
        r"\bon peut combiner des caissons.{0,160}\bmeubles\b",
    )):
        add("NEW_USE_CASE", "explicit repurposing or custom storage-use wording; deterministic proposal only")

    price_language = _matches_any(normalized, (
        r"\b(?:2|deux) fois moins cher\b",
        r"\b(?:boites?|rangement|caissons?).{0,120}\bmoins chers?\b",
        r"\btrop cher\b",
    ))
    if storage_context and price_language:
        add("PRICE_FRUSTRATION", "explicit relative-price or price-friction wording; deterministic proposal only")

    complaint_language = _matches_any(normalized, (
        r"\bprobleme de fuite\b",
        r"\bne tient pas\b",
        r"\bca casse\b",
    ))
    if storage_context and complaint_language:
        add("RECURRING_COMPLAINT", "explicit practical failure or pain-point wording; recurrence remains unproven")

    if storage_context and _matches_any(normalized, (
        r"\bj[' ]adore\b",
        r"\bj aime beaucoup\b",
        r"\bca donne envie\b",
        r"\bbelle organisation\b",
    )):
        add("GENERAL_INTEREST", "positive interest wording; not persisted as a demand signal", persisted=False)
    if storage_context and _matches_any(normalized, (r"\burgent\b", r"\burgente\b", r"\bau plus vite\b")):
        add("URGENCY", "explicit urgency wording; not persisted because the Engine has no URGENCY type", persisted=False)
    return proposals


def _signal_record(signal: dict[str, Any], row: dict[str, Any], *, rationale: str) -> dict[str, Any]:
    return {
        "signal_id": signal["id"],
        "observation_id": signal["observation_id"],
        "source_id": signal["source_id"],
        "source_record_id": row["provenance"]["source_record_id"],
        "query_seeds": list(row["provenance"].get("origin_queries", [row["provenance"].get("query")])),
        "published_at": row["published_at"],
        "data_classification": row["data_classification"],
        "provenance": row["provenance"],
        "signal_type": signal["signal_type"],
        "proposal_status": signal["proposal_status"],
        "independence_status": signal["independence_status"],
        "rationale": rationale,
        "excerpt": signal["excerpt"],
    }


def _add_search_acceleration_signals(
    *,
    engine: OpportunityEngine,
    search_rows: list[dict[str, Any]],
    observation_ids: list[str],
    analysis: dict[str, dict[str, Any]],
    pilot: MarketPilot,
) -> list[dict[str, Any]]:
    records_by_query: dict[str, list[tuple[dict[str, Any], str]]] = defaultdict(list)
    for row, observation_id in zip(search_rows, observation_ids):
        records_by_query[row["provenance"]["query"]].append((row, observation_id))
    signals: list[dict[str, Any]] = []
    for query in EXPECTED_SEEDS:
        if not analysis[query]["search_acceleration_proposed"]:
            continue
        candidates = [
            (row, observation_id)
            for row, observation_id in records_by_query[query]
            if pilot.short.start <= _date_from_timestamp(row["published_at"]) <= pilot.short.end
        ]
        row, observation_id = max(candidates, key=lambda item: item[0]["published_at"])
        acceleration = analysis[query]["windows"]["SHORT"]["demand_acceleration"]
        assert acceleration is not None
        metric = {
            "name": "search_interest_acceleration",
            "value": acceleration["value"],
            "unit": acceleration["unit"],
            "period": pilot.short.as_dict(),
            "method": "deterministic change between the two latest observed weekly Google Trends velocities; normalized index only",
            "directness": "DEMAND_PROXY",
        }
        signal = engine.add_demand_signal(
            observation_id,
            "SEARCH_ACCELERATION",
            row["content"],
            row["content"],
            timestamp=row["published_at"],
            proxy_type="TEMPORAL_DEMAND_PROXY",
            metric=metric,
            time_window=pilot.short.as_dict(),
            proposed_by="demand_only_temporal_rule_v1",
            data_classification=row["data_classification"],
            rationale="all strict weekly acceleration conditions were met; the index is not absolute volume",
        )
        signal_row = dict(row)
        signal_row["provenance"] = {**row["provenance"], "origin_queries": [query]}
        signals.append(_signal_record(signal, signal_row, rationale=signal["rationale"]))
    return signals


def _add_community_signals(
    *,
    engine: OpportunityEngine,
    community_rows: list[dict[str, Any]],
    observation_ids: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    persisted: list[dict[str, Any]] = []
    nonpersisted: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    duplicate_proposals_skipped = 0
    for row, observation_id in zip(community_rows, observation_ids):
        text_hash = hashlib.sha256(_normalise_text(row["content"]).encode("utf-8")).hexdigest()
        for proposal in classify_community_text(row["content"]):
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
                    "published_at": row["published_at"],
                    "signal_type": signal_type,
                    "rationale": rationale,
                    "excerpt": row["content"],
                })
                continue
            signal = engine.add_demand_signal(
                observation_id,
                signal_type,
                row["content"],
                row["content"],
                timestamp=row["published_at"],
                proxy_type="TEXTUAL_DEMAND_PROXY",
                proposed_by="deterministic_french_rule_v1",
                data_classification=row["data_classification"],
                rationale=rationale,
            )
            persisted.append(_signal_record(signal, row, rationale=rationale))
    return persisted, nonpersisted, duplicate_proposals_skipped


def _create_trend_candidates(
    *, engine: OpportunityEngine, signals: list[dict[str, Any]], pilot: MarketPilot
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for seed in EXPECTED_SEEDS:
        related = [item for item in signals if seed in item["query_seeds"]]
        search = [item for item in related if item["signal_type"] == "SEARCH_ACCELERATION"]
        community = [item for item in related if item["signal_type"] != "SEARCH_ACCELERATION"]
        if not search or not community:
            continue
        candidate = engine.create_trend_candidate(
            seed + " — convergence demande à investiguer",
            [item["signal_id"] for item in search + community],
            scope={
                "market_id": pilot.market_id,
                "territory": pilot.territory,
                "seed": seed,
                "period": pilot.total.as_dict(),
                "source_classifications": sorted({item["data_classification"] for item in search + community}),
                "reason": "strict search acceleration plus a distinct community demand-signal proposal",
            },
            limitations=[
                "candidate is demand-side only",
                "comment independence is unknown",
                "Google Trends index is normalized and not absolute volume",
                "no marketplace data were used",
            ],
            data_classification="IMPORTED_REAL",
        )
        candidates.append(candidate)
    return candidates


def _create_atomic_claims(kernel: CognitiveKernel, signals: list[dict[str, Any]], *, pilot: MarketPilot) -> list[dict[str, Any]]:
    """Exercise admission and sufficiency without turning proposals into market facts."""
    kernel.register_policy(
        "demand_only_observable_signal",
        "1",
        "PRIMARY_FACT",
        rationale="A bounded verbatim observation can be assessed only through the normal primary-source policy.",
    )
    representative: list[dict[str, Any]] = []
    seen_types: set[str] = set()
    for signal_type in CLAIM_PRIORITY:
        for signal in signals:
            if signal["signal_type"] == signal_type and signal_type not in seen_types:
                representative.append(signal)
                seen_types.add(signal_type)
                break
    claims: list[dict[str, Any]] = []
    for signal in representative:
        question = kernel.open_question(
            "Does the preserved observation contain the verbatim passage used for this demand-signal proposal?",
            reason="Bounded demand-only evidence assessment; no market-wide inference is requested.",
            created_by="demand_only_sanity_runner",
        )
        claim = kernel.create_claim(
            "Observation {} contains the verbatim passage preserved for the {} proposal.".format(
                signal["observation_id"], signal["signal_type"]
            ),
            {
                "market_id": pilot.market_id,
                "observation_id": signal["observation_id"],
                "source_record_id": signal["source_record_id"],
                "signal_type": signal["signal_type"],
            },
            "PRIMARY_FACT",
            "demand_only_observable_signal",
            "1",
            question_id=question["id"],
            created_by="demand_only_sanity_runner",
        )
        candidate = kernel.candidate_evidence(
            claim["id"],
            signal["observation_id"],
            signal["excerpt"],
            signal["excerpt"],
            "SUPPORTS",
            proposed_by="deterministic_demand_only_sanity_rule",
        )
        admitted = kernel.admit_evidence(candidate["id"])
        decision = kernel.evaluate_claim(claim["id"])
        claims.append({
            "question_id": question["id"],
            "claim_id": claim["id"],
            "signal_id": signal["signal_id"],
            "signal_type": signal["signal_type"],
            "candidate_evidence_id": candidate["id"],
            "admitted_evidence_id": admitted["id"],
            "evidence_status": admitted["status"],
            "decision_id": decision["id"],
            "decision": decision["result"],
            "diagnostic_codes": decision["diagnostic_codes"],
            "independence_statuses": decision["evidence_dependency_statuses"],
        })
    return claims


def _compact_community_summary(signals: list[dict[str, Any]], nonpersisted: list[dict[str, Any]]) -> dict[str, Any]:
    relevant_observations = {item["observation_id"] for item in signals}
    relevant_videos = {item["provenance"]["video_id"] for item in signals}
    by_seed: Counter[str] = Counter()
    by_type: Counter[str] = Counter(item["signal_type"] for item in signals)
    for signal in signals:
        by_seed.update(signal["query_seeds"])
    labels = Counter(item["signal_type"] for item in nonpersisted)
    return {
        "relevant_observation_count": len(relevant_observations),
        "distinct_relevant_videos": len(relevant_videos),
        "signals_by_seed": {seed: by_seed.get(seed, 0) for seed in EXPECTED_SEEDS},
        "signals_by_type": {signal_type: by_type.get(signal_type, 0) for signal_type in PERSISTED_SIGNAL_TYPES},
        "nonpersisted_labels": {signal_type: labels.get(signal_type, 0) for signal_type in NON_PERSISTED_SIGNAL_TYPES},
        "examples": [
            {
                "signal_type": item["signal_type"],
                "query_seeds": item["query_seeds"],
                "source_record_id": item["source_record_id"],
                "excerpt": item["excerpt"],
            }
            for item in signals[:10]
        ],
    }


def _run_directory_default() -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Path("demand_only_runs") / timestamp


def _render_report(result: dict[str, Any]) -> str:
    counts = result["counts"]
    claims = counts["claims"]
    by_type = counts["signals_by_type"]
    preflight = result["preflight"]
    search_dates = preflight["search"].get("observation_date_range") or {}
    search_coverage = preflight["search"].get("period_coverage") or {}
    community_dates = preflight["community"].get("published_date_range") or {}
    limitations = [
        "Google Trends is a weekly normalized 0-100 index, never absolute search volume.",
        "Search observation dates {} -> {}; weekly bucket coverage {} -> {}; no missing dates were fabricated.".format(
            search_dates.get("start", "MISSING"), search_dates.get("end", "MISSING"),
            search_coverage.get("start", "MISSING"), search_coverage.get("end", "MISSING"),
        ),
        "SHORT contains four actual weekly points per seed; low-amplitude and zero-dense series are flagged in the analysis.",
        "Community comments are not buyers or independent consumers; repeated text, common videos, and common channels remain INDEPENDENCE_UNKNOWN.",
        "Public imports remain primary_authenticated=false, so admitted bounded-observation evidence can correctly remain UNKNOWN under the Kernel policy.",
        "MARKETPLACE_COMMERCE was not observed; no supply, quality, positioning, timing, or economic conclusion is possible.",
    ]
    next_data = (
        "Official eBay FR listing observations: stable item/listing ID, URL/locator, title, observable description, "
        "itemCreationDate, captured_at, price/currency, observable seller, condition, marketplace, aspects/features, "
        "availability, shipping/delivery fields, query source, and provenance."
    )
    lines = [
        "DEMAND_ONLY_RUN_STATUS: PASS",
        "MARKET: {} ({})".format(result["market_id"], result["territory"]),
        "DATA_PERIOD: {} -> {}".format(result["period"]["start"], result["period"]["end"]),
        "SEARCH_TREND_READY: YES (isolated preflight valid)",
        "COMMUNITY_CONVERSATION_READY: YES (isolated preflight valid)",
        "MARKETPLACE_COMMERCE_READY: NO (intentionally absent from this protocol)",
        "SEARCH_ROWS: {}".format(preflight["search"]["rows"]),
        "COMMUNITY_ROWS: {}".format(preflight["community"]["rows"]),
        "SEED_TOPICS: {}".format(" | ".join(EXPECTED_SEEDS)),
        "DEMAND_SIGNALS_TOTAL: {}".format(counts["demand_signals"]),
        "SEARCH_ACCELERATION_SIGNALS: {}".format(by_type["SEARCH_ACCELERATION"]),
        "PURCHASE_INTENT_SIGNALS: {}".format(by_type["PURCHASE_INTENT"]),
        "UNMET_REQUEST_SIGNALS: {}".format(by_type["UNMET_REQUEST"]),
        "RECURRING_COMPLAINT_SIGNALS: {}".format(by_type["RECURRING_COMPLAINT"]),
        "ALTERNATIVE_REQUEST_SIGNALS: {}".format(by_type["ALTERNATIVE_REQUEST"]),
        "FEATURE_REQUEST_SIGNALS: {}".format(by_type["FEATURE_REQUEST"]),
        "NEW_USE_CASE_SIGNALS: {}".format(by_type["NEW_USE_CASE"]),
        "TREND_CANDIDATES: {}".format(counts["trend_candidates"]),
        "CLAIMS_CREATED: {}".format(claims["TOTAL"]),
        "CLAIMS_SUPPORTED: {}".format(claims["SUPPORTED"]),
        "CLAIMS_UNKNOWN: {}".format(claims["UNKNOWN"]),
        "CLAIMS_REFUTED: {}".format(claims["REFUTED"]),
        "ADAPTIVE_RESEARCH_RUNS: 0 (not justified: no additional permitted collection would change the source-authentication or independence diagnostics)",
        "INDEPENDENCE_UNKNOWN_COUNT: {} (evaluated claim evidences; all {} demand-signal proposals also remain non-independent by default)".format(
            counts["independence_unknown"], counts["demand_signals"]
        ),
        "CONTRADICTIONS: {}".format(counts["contradictions"]),
        "DEMAND_GAP_STATUS: NOT_EVALUABLE",
        "QUALITY_GAP_STATUS: NOT_EVALUABLE",
        "POSITIONING_GAP_STATUS: NOT_EVALUABLE",
        "TIMING_GAP_STATUS: NOT_EVALUABLE",
        "TEST_READY: 0",
        "SELECTED_OPPORTUNITY: NONE",
        "PRODUCTION_SPEND: NONE",
        "PRODUCTION_PUBLICATION: NONE",
        "KNOWN_LIMITATIONS: " + " ".join(limitations),
        "NEXT_REQUIRED_DATA: " + next_data,
    ]
    community_dates  # Kept explicit for the report's audit payload, not a hidden gate input.
    return "\n".join(lines) + "\n"


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    if contains_secret(payload):
        raise DemandOnlySanityError("refusing to write an analysis containing a likely secret")
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_journal_snapshot(path: Path, events: list[dict[str, Any]]) -> None:
    """Persist a completed in-memory append-only journal in its native schema.

    The desktop workspace can deny a Windows atomic replacement while a file
    watcher has a journal open.  Keeping this bounded run in memory and writing
    its exact event sequence only after success avoids a half-written decision
    journal without altering the Kernel or Opportunity Engine implementation.
    """
    _write_json(path, {"schema_version": 1, "events": events})


def run_demand_only_sanity(
    *,
    search_path: str | Path,
    community_path: str | Path,
    run_dir: str | Path,
    report_path: str | Path,
    replace_report: bool = False,
) -> dict[str, Any]:
    """Execute the isolated demand-side path after a strict two-source preflight."""
    pilot = demand_only_pilot()
    preflight = validate_demand_only_exports(search_path, community_path, pilot=pilot)
    if not preflight["valid"]:
        raise DemandOnlySanityError("DEMAND_ONLY_PREFLIGHT_FAILED: " + ", ".join(preflight["errors"]))
    destination = Path(run_dir)
    report_destination = Path(report_path)
    if destination.exists():
        raise DemandOnlySanityError("run directory already exists; choose a fresh directory")
    if report_destination.exists() and not replace_report:
        raise DemandOnlySanityError("report already exists; pass replace_report only for an authorised rerun")

    search_rows = json.loads(Path(search_path).read_text(encoding="utf-8"))
    community_rows = json.loads(Path(community_path).read_text(encoding="utf-8"))
    destination.mkdir(parents=True)
    # The two native journals are persisted as full snapshots after the run.
    # See _write_journal_snapshot for the Windows workspace constraint.
    kernel = CognitiveKernel()
    engine = OpportunityEngine(kernel)
    search_ingest = ingest(load_json_export(search_path, family="SEARCH_TREND"), kernel)
    community_ingest = ingest(load_json_export(community_path, family="COMMUNITY_CONVERSATION"), kernel)

    temporal = build_search_temporal_analysis(search_rows, pilot=pilot)
    search_signals = _add_search_acceleration_signals(
        engine=engine,
        search_rows=search_rows,
        observation_ids=search_ingest.observation_ids,
        analysis=temporal,
        pilot=pilot,
    )
    community_signals, nonpersisted_labels, duplicate_proposals_skipped = _add_community_signals(
        engine=engine,
        community_rows=community_rows,
        observation_ids=community_ingest.observation_ids,
    )
    signals = search_signals + community_signals
    trend_candidates = _create_trend_candidates(engine=engine, signals=signals, pilot=pilot)
    claims = _create_atomic_claims(kernel, signals, pilot=pilot)
    decision_counts = Counter(item["decision"] for item in claims)
    independence_unknown = sum(
        1
        for item in claims
        for status in item["independence_statuses"].values()
        if status == "INDEPENDENCE_UNKNOWN"
    )
    contradictions = sum(len(kernel.get("decisions", item["decision_id"])["contradiction_relation_ids"]) for item in claims)
    signal_counts = Counter(item["signal_type"] for item in signals)
    counts = {
        "demand_signals": len(signals),
        "signals_by_type": {signal_type: signal_counts.get(signal_type, 0) for signal_type in PERSISTED_SIGNAL_TYPES},
        "trend_candidates": len(trend_candidates),
        "claims": {"TOTAL": len(claims), "SUPPORTED": decision_counts.get("SUPPORTED", 0), "UNKNOWN": decision_counts.get("UNKNOWN", 0), "REFUTED": decision_counts.get("REFUTED", 0)},
        "independence_unknown": independence_unknown,
        "contradictions": contradictions,
        "duplicate_proposals_skipped": duplicate_proposals_skipped,
    }
    result = {
        "protocol": PROTOCOL_NAME,
        "status": "PASS",
        "market_id": pilot.market_id,
        "territory": pilot.territory,
        "period": pilot.total.as_dict(),
        "preflight": preflight,
        "ingestion": {
            "SEARCH_TREND": {"sources": len(search_ingest.source_ids), "observations": len(search_ingest.observation_ids)},
            "COMMUNITY_CONVERSATION": {"sources": len(community_ingest.source_ids), "observations": len(community_ingest.observation_ids)},
        },
        "search_temporal_analysis": temporal,
        "community_analysis": _compact_community_summary(community_signals, nonpersisted_labels),
        "demand_signals": signals,
        "nonpersisted_labels": nonpersisted_labels,
        "trend_candidates": trend_candidates,
        "claims": claims,
        "counts": counts,
        "adaptive_research_runs": 0,
        "boundaries": {
            "marketplace_commerce_used": False,
            "gap_candidates_created": 0,
            "opportunities_created": 0,
            "business_evaluations_created": 0,
            "experiment_plans_created": 0,
            "production_spend": "NONE",
            "production_publication": "NONE",
        },
    }
    _write_journal_snapshot(destination / "kernel-journal.json", kernel.journal())
    _write_journal_snapshot(destination / "opportunity-journal.json", engine.journal())
    _write_json(destination / "analysis.json", result)
    report_destination.write_text(_render_report(result), encoding="utf-8")
    return result


def _cli_summary(result: dict[str, Any]) -> dict[str, Any]:
    preflight = result["preflight"]
    counts = result["counts"]
    return {
        "SEARCH_TREND_READY": "YES",
        "SEARCH_ROWS": preflight["search"]["rows"],
        "SEARCH_QUERIES": preflight["search"]["queries"],
        "SEARCH_DATE_RANGE": {
            "observation_dates": preflight["search"]["observation_date_range"],
            "weekly_period_coverage": preflight["search"]["period_coverage"],
        },
        "SEARCH_SCHEMA_VALID": "YES",
        "COMMUNITY_CONVERSATION_READY": "YES",
        "DEMAND_ONLY_SANITY_RUN": result["status"],
        "DEMAND_SIGNALS_TOTAL": counts["demand_signals"],
        "TREND_CANDIDATES": counts["trend_candidates"],
        "CLAIMS_SUPPORTED": counts["claims"]["SUPPORTED"],
        "CLAIMS_UNKNOWN": counts["claims"]["UNKNOWN"],
        "CLAIMS_REFUTED": counts["claims"]["REFUTED"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--search", type=Path, default=Path("opportunity_imports/search.json"))
    parser.add_argument("--community", type=Path, default=Path("opportunity_imports/community.json"))
    parser.add_argument("--run-dir", type=Path, default=_run_directory_default())
    parser.add_argument("--report", type=Path, default=Path("DEMAND_ONLY_SANITY_RUN_REPORT.md"))
    parser.add_argument("--replace-report", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run_demand_only_sanity(
            search_path=args.search,
            community_path=args.community,
            run_dir=args.run_dir,
            report_path=args.report,
            replace_report=args.replace_report,
        )
    except (DemandOnlySanityError, OSError, ValueError) as exc:
        print("DEMAND_ONLY_SANITY_ERROR: " + str(exc))
        return 2
    print(json.dumps(_cli_summary(result), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
