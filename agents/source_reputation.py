"""Source reputation learning (brief Phase 7 / section 19-20).

Every human decision recorded via the API (validate/reject/investigate)
is a signal about the platforms behind that opportunity's evidence: a
platform that keeps getting validated is worth trusting more; one that
keeps getting rejected is producing noise. This module turns that
history into a bounded adjustment on top of the static base weights in
evidence_engine.SOURCE_QUALITY_WEIGHTS.

It never replaces the base table, only nudges it -- and the nudge is
capped (MAX_ADJUSTMENT) so no amount of history can let a platform's
learned reputation overwhelm the hand-set base weights or dominate the
Quality Gate's scoring on its own.

A rejected opportunity is never deleted (brief section 20) -- the
counts recorded here ARE that memory, in aggregate form.
"""
from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from typing import Optional

from agents.evidence_engine import DEFAULT_SOURCE_QUALITY, SOURCE_QUALITY_WEIGHTS

ROOT = Path(__file__).parent.parent
REPUTATION_FILE = ROOT / "memory" / "source_reputation.json"

_write_lock = Lock()

# One net decision moves a platform's adjustment by this much; the total
# adjustment is capped so learned reputation can influence but never
# dominate the static base weights.
LEARNING_RATE = 0.03
MAX_ADJUSTMENT = 0.3

# How much each human action counts toward a platform's "net" score.
# Reject and validate are equally strong opposite signals; investigate is
# a weaker positive -- worth digging into, not yet a confirmed opportunity.
ACTION_WEIGHT = {"validate": 1.0, "reject": -1.0, "investigate": 0.5}


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def load_reputation() -> dict:
    if not REPUTATION_FILE.exists():
        return {}
    return json.loads(REPUTATION_FILE.read_text(encoding="utf-8"))


def save_reputation(reputation: dict) -> None:
    REPUTATION_FILE.parent.mkdir(exist_ok=True)
    REPUTATION_FILE.write_text(json.dumps(reputation, indent=2, ensure_ascii=False), encoding="utf-8")


def base_quality(platform: str) -> float:
    return SOURCE_QUALITY_WEIGHTS.get(platform, DEFAULT_SOURCE_QUALITY)


def effective_quality(platform: str, reputation: Optional[dict] = None) -> float:
    reputation = load_reputation() if reputation is None else reputation
    entry = reputation.get(platform)
    adjustment = entry["adjustment"] if entry else 0.0
    return round(_clamp(base_quality(platform) + adjustment, 0.05, 1.0), 3)


def update_from_decision(evidence_items: list[dict], action: str) -> dict:
    """Record one human decision's effect on every platform behind its
    evidence, persist it, and return the updated reputation table.

    Unknown actions are a no-op -- this must never raise on a decision
    the rest of the system already accepted.
    """
    if action not in ACTION_WEIGHT:
        return load_reputation()

    platforms = {e["platform"] for e in evidence_items}
    if not platforms:
        return load_reputation()

    with _write_lock:
        reputation = load_reputation()
        for platform in platforms:
            entry = reputation.setdefault(
                platform, {"validated": 0, "rejected": 0, "investigated": 0, "adjustment": 0.0}
            )
            if action == "validate":
                entry["validated"] += 1
            elif action == "reject":
                entry["rejected"] += 1
            elif action == "investigate":
                entry["investigated"] += 1

            net = (
                entry["validated"] * ACTION_WEIGHT["validate"]
                + entry["rejected"] * ACTION_WEIGHT["reject"]
                + entry["investigated"] * ACTION_WEIGHT["investigate"]
            )
            entry["adjustment"] = round(_clamp(net * LEARNING_RATE, -MAX_ADJUSTMENT, MAX_ADJUSTMENT), 3)

        save_reputation(reputation)
        return reputation


def apply_reputation(evidence_items: list[dict], reputation: Optional[dict] = None) -> list[dict]:
    """Return a copy of evidence_items with source_quality overridden by
    learned reputation (base weight + bounded, explainable adjustment)."""
    reputation = load_reputation() if reputation is None else reputation
    adjusted = []
    for item in evidence_items:
        item = dict(item)
        item["source_quality"] = effective_quality(item["platform"], reputation)
        adjusted.append(item)
    return adjusted
