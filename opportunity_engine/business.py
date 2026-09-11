"""Business states and economics; deliberately separate from Kernel states."""
from __future__ import annotations

from .engine import OpportunityEngine


def calculate_unit_economics(*, selling_price=None, product_cost=None, shipping=None,
                           fees=None, taxes=None, acquisition_cost=None,
                           returns_allowance=None):
    """Calculate contribution only when every required component is observed."""
    inputs = {
        "selling_price": selling_price, "product_cost": product_cost, "shipping": shipping,
        "fees": fees, "taxes": taxes, "acquisition_cost": acquisition_cost,
        "returns_allowance": returns_allowance,
    }
    unknown = [name for name, value in inputs.items() if value is None]
    if unknown:
        return {"status": "MARGIN_UNKNOWN", "unknown_inputs": unknown, "contribution": None}
    contribution = selling_price - product_cost - shipping - fees - taxes - acquisition_cost - returns_allowance
    return {"status": "NEGATIVE" if contribution < 0 else "CALCULATED", "unknown_inputs": [],
            "contribution": contribution, "inputs": inputs}


def evaluate_business(engine: OpportunityEngine, opportunity_id, investigation_id, *,
                      feasibility_id=None, economics_id=None, low_cost_test=False,
                      blocking_uncertainties=None):
    """Derive a business state from transparent conditions, never a truth state."""
    investigation = engine.get("investigations", investigation_id)
    opportunity = engine.get("opportunities", opportunity_id)
    if investigation["gap_id"] not in opportunity["gap_ids"]:
        raise ValueError("investigation does not belong to opportunity")
    claim_states = {
        role: engine.kernel.claim_knowledge_state(claim_id)
        for role, claim_id in investigation["claim_roles"].items()
    }
    blocking = list(blocking_uncertainties or [])
    feasibility = engine.get("feasibilities", feasibility_id) if feasibility_id else None
    economics = engine.get("unit_economics", economics_id) if economics_id else None
    reasons = []
    if claim_states.get("demand_signal") == "REFUTED":
        state, reasons = "DROP", ["principal demand claim is REFUTED"]
    elif feasibility and feasibility["status"] == "INFEASIBLE":
        state, reasons = "DROP", ["fulfillment is explicitly infeasible"]
    elif economics and economics["status"] == "NEGATIVE":
        state, reasons = "DROP", ["calculated contribution is negative"]
    elif (claim_states.get("demand_signal") == "SUPPORTED"
          and claim_states.get("gap_hypothesis") == "SUPPORTED"
          and feasibility and feasibility["status"] == "FEASIBLE"
          and low_cost_test and not blocking):
        state, reasons = "TEST_READY", ["declared demand/gap conditions, fulfillment and low-cost test are met"]
    elif any(value == "SUPPORTED" for value in claim_states.values()):
        state, reasons = "INVESTIGATE", ["at least one relevant claim is SUPPORTED; uncertainty remains"]
    else:
        state, reasons = "CANDIDATE", ["no business-ready knowledge condition is met"]
    return engine.add_business_evaluation(
        opportunity_id, state, reasons=reasons, claim_states=claim_states,
        blocking_uncertainties=blocking, feasibility_id=feasibility_id, economics_id=economics_id,
    )
