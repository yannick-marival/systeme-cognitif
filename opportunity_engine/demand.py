"""Conservative demand-intent proposals from preserved observations."""
from __future__ import annotations

from dataclasses import dataclass

from .engine import OpportunityEngine


INTENTS = {
    "INTEREST", "PROBLEM", "PURCHASE_INTENT", "UNMET_DEMAND", "COMPARISON",
    "ALTERNATIVE_REQUEST", "NEW_USE_CASE", "URGENCY",
}
INTENT_TO_SIGNAL = {
    "PURCHASE_INTENT": "PURCHASE_INTENT",
    "UNMET_DEMAND": "UNMET_REQUEST",
    "ALTERNATIVE_REQUEST": "ALTERNATIVE_REQUEST",
    "NEW_USE_CASE": "NEW_USE_CASE",
    "PROBLEM": "RECURRING_COMPLAINT",
}


@dataclass(frozen=True)
class DemandProposal:
    intent: str
    excerpt: str
    rationale: str
    proposed_by: str = "deterministic_pattern"


def propose_intent(text: str) -> DemandProposal:
    """Propose one conservative intent. It is never a finding by itself."""
    lower = text.casefold()
    if any(phrase in lower for phrase in ("où acheter", "where can i buy", "where to buy", "buy one")):
        return DemandProposal("PURCHASE_INTENT", text, "explicit purchase-location language")
    if any(phrase in lower for phrase in ("si seulement", "if only", "wish there were", "wish it existed")):
        return DemandProposal("UNMET_DEMAND", text, "explicit missing-option language")
    if any(phrase in lower for phrase in ("alternative", "instead of", "better option")):
        return DemandProposal("ALTERNATIVE_REQUEST", text, "explicit alternative request")
    if any(phrase in lower for phrase in ("new use", "use it for", "using it to")):
        return DemandProposal("NEW_USE_CASE", text, "new-use language")
    if any(phrase in lower for phrase in ("frustrating", "broken", "doesn't work", "does not work")):
        return DemandProposal("PROBLEM", text, "problem language")
    if any(phrase in lower for phrase in ("love", "adore", "like this")):
        return DemandProposal("INTEREST", text, "positive interest is not purchase intent")
    return DemandProposal("COMPARISON", text, "no stronger demand intent observed")


def register_proposed_signal(engine: OpportunityEngine, observation_id: str, *, timestamp,
                             proxy_type="TEXTUAL_DEMAND_PROXY", data_classification="IMPORTED_REAL"):
    """Create a DemandSignal only for a mapped demand intent.

    An `INTEREST` proposal intentionally remains only a proposal: liking a
    product is not silently upgraded to an intention to purchase it.
    """
    observation = engine.kernel.get("observations", observation_id)
    proposal = propose_intent(observation["captured_content"])
    signal_type = INTENT_TO_SIGNAL.get(proposal.intent)
    if signal_type is None:
        return proposal, None
    signal = engine.add_demand_signal(
        observation_id, signal_type, proposal.excerpt, proposal.excerpt,
        timestamp=timestamp, proxy_type=proxy_type, proposed_by=proposal.proposed_by,
        data_classification=data_classification, rationale=proposal.rationale,
    )
    return proposal, signal
