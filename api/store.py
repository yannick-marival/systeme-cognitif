"""Lightweight JSON-file data access for the API.

Phases 1-3 already persist everything as JSON under memory/ -- the API
reads that same source of truth rather than introducing a second
database this early (brief section 24: SQLite only "at first", once an
actual need for concurrent writes or real querying shows up).

The API never re-runs the pipeline. It only reads what run_pipeline.py
produced and records human decisions on top of it -- machine searches
and structures, human decides (brief section 1).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from agents import source_reputation

ROOT = Path(__file__).parent.parent
MEMORY = ROOT / "memory"

OPPORTUNITIES_FILE = MEMORY / "opportunities.json"
EVIDENCE_FILE = MEMORY / "evidence.json"
DECISIONS_FILE = MEMORY / "decisions.json"

_write_lock = Lock()

# Human action -> status it stamps on the opportunity (brief section 15/20).
ACTION_STATUS = {
    "validate": "VALIDEE",
    "reject": "REJETEE",
    "investigate": "A_INVESTIGUER",
}


def _read_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def load_opportunities() -> list[dict]:
    return _read_json(OPPORTUNITIES_FILE, [])


def load_evidence() -> dict:
    return _read_json(EVIDENCE_FILE, {})


def load_decisions() -> dict:
    return _read_json(DECISIONS_FILE, {})


def _cluster_key(opportunity_id: str) -> str:
    return opportunity_id[len("opp_"):] if opportunity_id.startswith("opp_") else opportunity_id


def get_opportunity(opportunity_id: str) -> dict | None:
    for opp in load_opportunities():
        if opp["id"] == opportunity_id:
            return opp
    return None


def get_evidence_for(opportunity_id: str) -> list[dict] | None:
    return load_evidence().get(_cluster_key(opportunity_id))


def with_human_decision(opportunity: dict, decisions: dict | None = None) -> dict:
    """Overlay a human decision on top of the machine-computed opportunity.

    `status` stays the Quality Gate's own, immutable judgment.
    `effective_status` is what the dashboard should actually show: the
    human decision if one was made, the computed status otherwise.
    """
    decisions = load_decisions() if decisions is None else decisions
    decision = decisions.get(opportunity["id"])
    merged = dict(opportunity)
    merged["human_decision"] = decision
    merged["effective_status"] = decision["status"] if decision else opportunity["status"]
    return merged


def record_decision(opportunity_id: str, action: str, reason: str | None) -> dict:
    if action not in ACTION_STATUS:
        raise ValueError(f"unknown action: {action}")

    with _write_lock:
        decisions = load_decisions()
        decision = {
            "action": action,
            "status": ACTION_STATUS[action],
            "reason": reason,
            "decided_at": datetime.now(timezone.utc).isoformat(),
        }
        decisions[opportunity_id] = decision
        DECISIONS_FILE.write_text(json.dumps(decisions, indent=2, ensure_ascii=False), encoding="utf-8")

    # brief section 19-20: a human decision is a learning signal about the
    # platforms behind this opportunity's evidence, not just a status change.
    evidence_items = get_evidence_for(opportunity_id) or []
    source_reputation.update_from_decision(evidence_items, action)

    return decision
