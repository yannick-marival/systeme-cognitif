"""Conservative bridge from operational investigation to business eligibility."""
from __future__ import annotations

from typing import Any


class BusinessReadinessError(ValueError):
    pass


def assess_candidate_readiness(*, investigation_record: dict[str, Any], claim_states: dict[str, str] | None = None,
                               feasibility_status: str | None = None, economics_status: str | None = None,
                               low_cost_test_defined: bool = False) -> dict[str, Any]:
    """Return a business-gate result without creating any business object.

    TEST_READY is intentionally impossible unless operational investigation is
    READY_FOR_FURTHER_RESEARCH and the demand+gap claims are SUPPORTED.
    """
    status = investigation_record.get("operational_status")
    states = dict(claim_states or {})
    blockers: list[str] = []
    if status != "READY_FOR_FURTHER_RESEARCH":
        blockers.append(f"operational_status={status} is not READY_FOR_FURTHER_RESEARCH")
    if states.get("demand_signal") != "SUPPORTED":
        blockers.append("demand_signal claim is not SUPPORTED")
    if states.get("gap_hypothesis") != "SUPPORTED":
        blockers.append("gap_hypothesis claim is not SUPPORTED")
    if feasibility_status != "FEASIBLE":
        blockers.append("fulfillment feasibility is not FEASIBLE")
    if economics_status != "CALCULATED":
        blockers.append("unit economics are not CALCULATED")
    if not low_cost_test_defined:
        blockers.append("low-cost behavioral test is not defined")
    return {
        "candidate_id": investigation_record.get("candidate_id"),
        "status": "TEST_READY" if not blockers else "NO_GO",
        "blocking_reasons": blockers,
        "claim_states": states,
        "feasibility_status": feasibility_status,
        "economics_status": economics_status,
        "low_cost_test_defined": bool(low_cost_test_defined),
        "creates_opportunity_candidate": False,
        "creates_kernel_decision": False,
    }
