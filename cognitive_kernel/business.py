"""Read-only business projection over cognitive Decisions."""
from __future__ import annotations

from .kernel import CognitiveKernel


def opportunity_view(kernel: CognitiveKernel, opportunity_id: str, claim_ids: list[str]) -> dict:
    """Build an application view without modifying the cognitive kernel."""
    claims = []
    for claim_id in claim_ids:
        claim = kernel.get("claims", claim_id)
        decisions = kernel.decisions_for_claim(claim_id)
        latest = decisions[-1] if decisions else None
        claims.append({
            "claim_id": claim_id,
            "proposition": claim["proposition"],
            "scope": claim["scope"],
            "knowledge_state": latest["result"] if latest else "UNKNOWN",
            "decision_id": latest["id"] if latest else None,
            "diagnostic_ids": latest["diagnostic_ids"] if latest else [],
        })
    return {
        "opportunity_id": opportunity_id,
        "claims": claims,
        "application_status": "REQUIRES_HUMAN_REVIEW",
    }
