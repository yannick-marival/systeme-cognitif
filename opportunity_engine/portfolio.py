"""Transparent Pareto selection, not a global opportunity score."""
from __future__ import annotations


DEFAULT_DIRECTIONS = {
    "capital_requirement": "min", "execution_time": "min", "demand_velocity": "max",
    "supply_velocity": "min", "observed_frustration": "max", "observed_purchase_intent": "max",
    "execution_complexity": "min", "saturation_proxy": "min", "uncertainty_count": "min",
}


def pareto_front(vectors: dict[str, dict], *, directions=None):
    """Return non-dominated candidates; unknown dimensions prevent comparison."""
    directions = directions or DEFAULT_DIRECTIONS
    eligible = {
        key: value for key, value in vectors.items()
        if all(dimension in value and value[dimension] is not None for dimension in directions)
    }
    front = []
    for candidate, vector in eligible.items():
        dominated = False
        for other, other_vector in eligible.items():
            if other == candidate:
                continue
            at_least_as_good = all(
                other_vector[key] >= vector[key] if direction == "max" else other_vector[key] <= vector[key]
                for key, direction in directions.items()
            )
            strictly_better = any(
                other_vector[key] > vector[key] if direction == "max" else other_vector[key] < vector[key]
                for key, direction in directions.items()
            )
            if at_least_as_good and strictly_better:
                dominated = True
                break
        if not dominated:
            front.append(candidate)
    return {"front": sorted(front), "excluded_unknown_dimensions": sorted(set(vectors) - set(eligible)),
            "directions": directions}
