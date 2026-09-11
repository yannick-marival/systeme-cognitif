"""Opportunity Engine.

Detects candidate signals in raw articles by keyword matching.

IMPORTANT: the score produced here is NOT evidence. It only means
"this article might be worth looking into" -- it must never be treated
as proof that a problem or a market exists. That judgment belongs to
the Evidence Engine + Evidence Quality Gate, further down the chain.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

KEYWORD_CATEGORIES: dict[str, list[str]] = {
    "PAIN": [
        "problem", "problems", "issue", "issues", "pain", "frustrating",
        "frustration", "difficult", "hard", "annoying", "slow", "broken",
        "error", "can't", "cannot", "struggle",
    ],
    "NEED": [
        "need", "needs", "looking for", "looking", "how do i", "how to",
        "recommend", "recommendation", "alternative", "solution", "tool",
        "software",
    ],
    "PURCHASE": [
        "buy", "buying", "purchase", "pricing", "price", "cost", "pay",
        "paid", "subscription", "customer", "customers",
    ],
    "AUTOMATION": [
        "automation", "automate", "workflow", "manual", "integration",
        "api", "bot", "agent", "agents",
    ],
    "BUSINESS": [
        "business", "startup", "saas", "revenue", "profit", "sales",
        "market", "customer", "customers", "founder", "entrepreneur",
    ],
    "AI": [
        "ai", "artificial intelligence", "gpt", "claude", "gemini", "llm",
        "machine learning", "agent", "agents",
    ],
}

# A candidate needs signal in at least this many *distinct* categories
# before it is even worth passing to the Evidence Engine. A single
# category match (e.g. only "AI") is exactly the kind of shallow lexical
# match that produces false positives (see brief section 5).
MIN_CATEGORY_MATCHES = 2


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def match_keywords(article_text: str) -> dict[str, list[str]]:
    """Return, per category, the keywords found in the text (substring match)."""
    text = _normalize(article_text)
    matches: dict[str, list[str]] = {}
    for category, keywords in KEYWORD_CATEGORIES.items():
        found = [kw for kw in keywords if kw in text]
        if found:
            matches[category] = found
    return matches


@dataclass
class OpportunitySignal:
    article_id: str
    matched_categories: dict[str, list[str]]
    category_count: int
    opportunity_signal_score: float
    status: str

    def to_dict(self) -> dict:
        return {
            "article_id": self.article_id,
            "matched_categories": self.matched_categories,
            "category_count": self.category_count,
            "opportunity_signal_score": self.opportunity_signal_score,
            "status": self.status,
            "note": "Ce score indique un candidat potentiel. Ce n'est PAS une preuve.",
        }


def score_article(article: dict) -> OpportunitySignal:
    text = f"{article.get('title', '')} {article.get('text', '')}"
    matches = match_keywords(text)
    category_count = len(matches)
    keyword_count = sum(len(v) for v in matches.values())

    # Decomposable but deliberately simple: category *breadth* matters more
    # than keyword repetition, so one spammy category can't dominate the score.
    score = round(min(100, category_count * 15 + keyword_count * 3), 1)

    status = "SIGNAL" if category_count >= MIN_CATEGORY_MATCHES else "BRUIT"

    return OpportunitySignal(
        article_id=article["id"],
        matched_categories=matches,
        category_count=category_count,
        opportunity_signal_score=score,
        status=status,
    )


def detect_candidates(articles: Iterable[dict]) -> list[OpportunitySignal]:
    """Score every article and keep only those worth investigating further."""
    signals = [score_article(a) for a in articles]
    return [s for s in signals if s.status == "SIGNAL"]
