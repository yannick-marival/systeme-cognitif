"""Second-order demand and fulfillment hypothesis mapping."""
from __future__ import annotations

from .engine import OpportunityEngine


SECOND_ORDER_CATEGORIES = {
    "DIRECT_PRODUCT", "IMPROVED_VERSION", "ACCESSORY", "PROTECTION", "STORAGE",
    "TRANSPORT", "CLEANING", "MAINTENANCE", "CONSUMABLE", "PERSONALISATION",
    "BUNDLE", "BUDGET_ALTERNATIVE", "PREMIUM_ALTERNATIVE", "SECOND_ORDER_PRODUCT",
}


def propose_second_order(engine: OpportunityEngine, trend_id, gap_id, proposals, *, proposed_by="llm"):
    """Persist alternatives as hypotheses, never as facts or supplier findings.

    Each proposal must describe a consequence path such as trend → new users →
    new behavior → new problem → possible fulfillment. The function deliberately
    does not search the web, admit Evidence, or create a Decision.
    """
    engine.get("trend_candidates", trend_id)
    hypotheses = []
    for proposal in proposals:
        category = proposal.get("category")
        description = proposal.get("description")
        if category not in SECOND_ORDER_CATEGORIES:
            raise ValueError("unknown second-order category")
        hypotheses.append(engine.create_fulfillment_hypothesis(
            gap_id, category, description, proposed_by=proposed_by,
            supporting_observation_ids=proposal.get("observation_ids"),
            limitations=["second-order hypothesis"] + list(proposal.get("limitations", [])),
        ))
    return hypotheses
