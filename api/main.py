"""FastAPI surface over the opportunity pipeline (brief section 25).

Run with:
    uvicorn api.main:app --reload

The philosophy stays the same as the rest of the chain: the machine
searches, verifies and structures; the human validates, rejects or asks
to investigate (brief sections 1 and 23). This API only exposes what
run_pipeline.py already computed -- it does not re-run the pipeline.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agents.opportunity_object import explain
from agents.ranking_engine import BAND_ORDER
from agents.source_reputation import base_quality, effective_quality, load_reputation
from api import store
from api.ebay_account_deletion import router as ebay_account_deletion_router

app = FastAPI(title="Systeme Cognitif - Opportunity API")
app.include_router(ebay_account_deletion_router)

STATIC_DIR = Path(__file__).parent.parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class DecisionRequest(BaseModel):
    reason: Optional[str] = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/stats")
def stats():
    decisions = store.load_decisions()
    opportunities = [store.with_human_decision(o, decisions) for o in store.load_opportunities()]

    by_status: dict[str, int] = {}
    for opp in opportunities:
        by_status[opp["effective_status"]] = by_status.get(opp["effective_status"], 0) + 1

    return {
        "total_opportunities": len(opportunities),
        "by_status": by_status,
        "decisions_recorded": len(decisions),
    }


def _ranking_order(opportunity: dict):
    """Order by the Ranking engine's own output: band first, rank inside it.

    The API reads what the pipeline persisted -- it never re-ranks. An
    opportunity produced before the Ranking existed sorts last, by id, and
    NEVER falls back to the legacy hybrid score: silently reintroducing it
    here is exactly the divergence this chapter removes.
    """
    band = opportunity.get("priority_band")
    if band not in BAND_ORDER:
        return (len(BAND_ORDER), 0, opportunity.get("id", ""))
    return (BAND_ORDER.index(band), opportunity.get("rank_within_band") or 0,
            opportunity.get("id", ""))


@app.get("/opportunities")
def list_opportunities(status: Optional[str] = None, min_score: float = 0.0,
                       priority_band: Optional[str] = None):
    """Opportunities in the order decided by the Ranking engine.

    `min_score` still filters on the LEGACY hybrid score. It is kept as-is
    on purpose: it is a filter, not an ordering, an existing client
    contract depends on it, and deciding whether to drop it is a product
    call rather than part of this integration. `priority_band` is the
    coherent filter to use instead.
    """
    decisions = store.load_decisions()
    opportunities = [store.with_human_decision(o, decisions) for o in store.load_opportunities()]

    if min_score:
        opportunities = [o for o in opportunities if o["scores"]["OPPORTUNITY"] >= min_score]
    if status:
        opportunities = [o for o in opportunities if o["effective_status"] == status]
    if priority_band:
        opportunities = [o for o in opportunities if o.get("priority_band") == priority_band]

    opportunities.sort(key=_ranking_order)
    return opportunities


@app.get("/opportunities/{opportunity_id}")
def get_opportunity_detail(opportunity_id: str):
    opp = store.get_opportunity(opportunity_id)
    if opp is None:
        raise HTTPException(status_code=404, detail="opportunity not found")
    merged = store.with_human_decision(opp)
    merged["explanation"] = explain(opp)
    return merged


@app.get("/source-reputation")
def source_reputation_table():
    """What the system has learned from human decisions so far (brief
    section 19-20): per platform, how many times it was validated/rejected/
    investigated, and the resulting bounded adjustment to its quality weight."""
    reputation = load_reputation()
    return {
        platform: {
            **entry,
            "base_quality": base_quality(platform),
            "effective_quality": effective_quality(platform, reputation),
        }
        for platform, entry in reputation.items()
    }


@app.get("/evidence/{opportunity_id}")
def get_evidence(opportunity_id: str):
    evidence = store.get_evidence_for(opportunity_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="no evidence found for this opportunity id")
    return evidence


def _decide(opportunity_id: str, action: str, reason: Optional[str]) -> dict:
    if store.get_opportunity(opportunity_id) is None:
        raise HTTPException(status_code=404, detail="opportunity not found")
    if action == "reject" and not reason:
        # brief section 20: a rejection must carry a reason to be useful for learning later.
        raise HTTPException(status_code=422, detail="a reason is required to reject an opportunity")
    return store.record_decision(opportunity_id, action, reason)


@app.post("/opportunities/{opportunity_id}/validate")
def validate_opportunity(opportunity_id: str, body: Optional[DecisionRequest] = None):
    return _decide(opportunity_id, "validate", body.reason if body else None)


@app.post("/opportunities/{opportunity_id}/reject")
def reject_opportunity(opportunity_id: str, body: DecisionRequest):
    return _decide(opportunity_id, "reject", body.reason)


@app.post("/opportunities/{opportunity_id}/investigate")
def investigate_opportunity(opportunity_id: str, body: Optional[DecisionRequest] = None):
    return _decide(opportunity_id, "investigate", body.reason if body else None)


@app.get("/")
def dashboard():
    return FileResponse(STATIC_DIR / "index.html")
