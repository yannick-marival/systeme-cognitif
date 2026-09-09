"""Bounded research planning from Kernel diagnostics."""
from __future__ import annotations

from .engine import OpportunityEngine


DIAGNOSTIC_ACTIONS = {
    "RESEARCH_NOT_EXECUTED": "seek a relevant observable source",
    "INSUFFICIENT_EVIDENCE": "seek a relevant additional observation",
    "INDEPENDENCE_UNKNOWN": "seek primary attribution or dependency evidence",
    "CONTRADICTION_UNRESOLVED": "seek a scope-discriminating observation",
    "STALE_EVIDENCE": "seek a recent observation",
    "CLAIM_SCOPE_AMBIGUOUS": "propose an atomic claim split",
}


def plan_research(engine: OpportunityEngine, question_id, claim_id, *, budget):
    """Create a bounded research directive; it does not issue a network request."""
    if not isinstance(budget, dict):
        raise ValueError("budget must be a dictionary")
    limits = {
        "max_queries": int(budget.get("max_queries", 0)),
        "max_sources": int(budget.get("max_sources", 0)),
        "max_seconds": int(budget.get("max_seconds", 0)),
        "max_api_cost": budget.get("max_api_cost", 0),
    }
    decisions = engine.kernel.decisions_for_claim(claim_id)
    latest = decisions[-1] if decisions else None
    codes = latest.get("diagnostic_codes", []) if latest else ["RESEARCH_NOT_EXECUTED"]
    actions = [DIAGNOSTIC_ACTIONS[code] for code in codes if code in DIAGNOSTIC_ACTIONS]
    exhausted = limits["max_queries"] < 1 or limits["max_sources"] < 1 or limits["max_seconds"] < 1
    if exhausted or not actions:
        return engine.add_research_directive(
            question_id, claim_id, diagnostic_codes=codes, budget=limits,
            action="research additional not justified", stopped_because="BUDGET_OR_DIAGNOSTIC_STOP",
        )
    return engine.add_research_directive(
        question_id, claim_id, diagnostic_codes=codes, budget=limits,
        action="; ".join(actions),
    )
