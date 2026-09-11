"""Explicit temporal normalization for observable metrics."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


class TemporalError(ValueError):
    pass


@dataclass(frozen=True)
class WindowConfig:
    short_term: str
    medium_term: str
    baseline: str


def _instant(value: str):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError) as error:
        raise TemporalError("measurement timestamp must be ISO-8601") from error


def summarize(measurements: list[dict], *, metric_name: str, window: WindowConfig):
    """Return level/velocity/acceleration without silently fabricating a unit.

    A measurement has `timestamp`, numeric `value`, `unit`, `method`, `source`
    and directness (`DIRECT`, `DEMAND_PROXY` or `SUPPLY_PROXY`). All values in
    one series must use the same unit and directness.
    """
    if len(measurements) < 2:
        raise TemporalError("at least two measurements are required for velocity")
    if any(item.get("time_series_eligible") is False for item in measurements if isinstance(item, dict)):
        raise TemporalError("cross-sectional measurements are not eligible for temporal velocity")
    if any(item.get("temporal_role") == "CROSS_SECTIONAL_LISTING_AGE_BUCKET" for item in measurements if isinstance(item, dict)):
        raise TemporalError("listing-age buckets from one snapshot are not a historical time series")
    required = {"timestamp", "value", "unit", "method", "source", "directness"}
    if any(required - set(item) for item in measurements):
        raise TemporalError("each measurement needs timestamp, value, unit, method, source and directness")
    ordered = sorted(measurements, key=lambda item: _instant(item["timestamp"]))
    units = {item["unit"] for item in ordered}
    directness = {item["directness"] for item in ordered}
    if len(units) != 1 or len(directness) != 1:
        raise TemporalError("a normalized series requires one unit and directness")
    intervals = []
    for before, after in zip(ordered, ordered[1:]):
        days = (_instant(after["timestamp"]) - _instant(before["timestamp"])).total_seconds() / 86400
        if days <= 0:
            raise TemporalError("measurement timestamps must increase")
        intervals.append((float(after["value"]) - float(before["value"])) / days)
    acceleration = intervals[-1] - intervals[-2] if len(intervals) >= 2 else None
    period = {"start": ordered[0]["timestamp"], "end": ordered[-1]["timestamp"], "window": window.__dict__}
    common = {
        "metric_name": metric_name, "unit": units.pop(), "period": period,
        "method": [item["method"] for item in ordered], "source": [item["source"] for item in ordered],
        "directness": directness.pop(), "measurements": ordered,
    }
    return {
        "level": {**common, "value": float(ordered[-1]["value"])},
        "velocity": {**common, "value": intervals[-1], "unit": common["unit"] + "/day"},
        "acceleration": None if acceleration is None else {
            **common, "value": acceleration, "unit": common["unit"] + "/day²",
        },
    }
