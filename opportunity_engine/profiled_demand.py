"""Profile-driven deterministic community-signal proposals.

This module only proposes signal labels from explicit regex rules declared in a
Market Profile. It does not infer demand truth, recurrence, independence, or
market size.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from .market_profile import MarketProfile


def _normalise_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.casefold())
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", without_accents).strip()


def _context_visible(normalized: str, profile: MarketProfile) -> bool:
    return any(_normalise_text(term) in normalized for term in profile.context_terms)


def classify_community_text(text: str, profile: MarketProfile) -> list[dict[str, Any]]:
    normalized = _normalise_text(text)
    context_visible = _context_visible(normalized, profile)
    proposals: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rule in profile.signal_rules:
        if rule.signal_type in seen:
            continue
        if rule.requires_context and not context_visible:
            continue
        if any(re.search(pattern, normalized) is not None for pattern in rule.patterns):
            proposals.append({
                "signal_type": rule.signal_type,
                "rationale": rule.rationale,
                "persisted": rule.persisted,
                "market_profile_id": profile.profile_id,
                "market_profile_version": profile.profile_version,
                "market_profile_sha256": profile.fingerprint,
            })
            seen.add(rule.signal_type)
    return proposals
