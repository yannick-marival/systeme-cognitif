"""Explainable demand/supply asymmetry proposals, never knowledge decisions."""
from __future__ import annotations

from .engine import OpportunityEngine


class AsymmetryError(ValueError):
    pass


def _metric_value(metric):
    if not isinstance(metric, dict) or "value" not in metric:
        raise AsymmetryError("an observable metric record is required")
    return float(metric["value"])


def _require_temporal_eligibility(metric, label):
    if not isinstance(metric, dict):
        raise AsymmetryError(label + " must be an observable metric record")
    if metric.get("time_series_eligible") is False:
        raise AsymmetryError(label + " is cross-sectional and cannot support a timing gap")
    if metric.get("temporal_role") == "CROSS_SECTIONAL_LISTING_AGE_BUCKET":
        raise AsymmetryError(label + " is a listing-age bucket, not historical supply velocity")


def detect_timing_gap(engine: OpportunityEngine, demand_signal_ids, supply_signal_ids, *,
                      demand_velocity, supply_velocity, period, normalization_method,
                      limitations=None):
    """Create a timing candidate only after a declared normalization basis.

    Raw searches, offers, sellers and prices are not comparable by default;
    the caller must state the normalization that makes the two rates usable.
    """
    if not normalization_method:
        raise AsymmetryError("timing comparisons require an explicit normalization method")
    _require_temporal_eligibility(demand_velocity, "demand_velocity")
    _require_temporal_eligibility(supply_velocity, "supply_velocity")
    if _metric_value(demand_velocity) <= _metric_value(supply_velocity):
        return None
    return engine.create_gap_candidate(
        "TIMING_GAP", demand_signal_ids, supply_signal_ids, period=period,
        comparison_basis=normalization_method,
        metric_records=[demand_velocity, supply_velocity],
        trigger_reasons=["normalized demand velocity exceeds normalized supply velocity"],
        limitations=list(limitations or []),
    )


def detect_quality_gap(engine: OpportunityEngine, demand_signal_ids, supply_signal_ids, *,
                       period, observed_problem, limitations=None):
    if not observed_problem:
        return None
    return engine.create_gap_candidate(
        "QUALITY_GAP", demand_signal_ids, supply_signal_ids, period=period,
        trigger_reasons=["an observable complaint is mapped to an observable offer-quality signal"],
        limitations=list(limitations or []),
    )


def detect_positioning_gap(engine: OpportunityEngine, demand_signal_ids, supply_signal_ids, *,
                           period, uncovered_use_case, limitations=None):
    if not uncovered_use_case:
        return None
    return engine.create_gap_candidate(
        "POSITIONING_GAP", demand_signal_ids, supply_signal_ids, period=period,
        trigger_reasons=["new use case is paired with an observable feature or positioning gap"],
        limitations=list(limitations or []),
    )
