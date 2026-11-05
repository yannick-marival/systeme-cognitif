"""Phase 4.2.1 deterministic abstention/content audit helpers.

This layer is descriptive only. It does not create SemanticProposal, Evidence,
Decision or Opportunity authority and does not alter provider output.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

CONTENT_AUDIT_VERSION = "1.1.0"

CONTENT_CLASS_TRIVIAL = "TRIVIAL"
CONTENT_CLASS_METRIC_ONLY = "METRIC_ONLY"
CONTENT_CLASS_LISTING_ONLY = "LISTING_ONLY"
CONTENT_CLASS_PROMOTIONAL = "PROMOTIONAL"
CONTENT_CLASS_CONVERSATIONAL = "CONVERSATIONAL"
CONTENT_CLASS_UNCLASSIFIED = "UNCLASSIFIED"

AUDIT_FLAG_NONE = "NONE"
AUDIT_FLAG_EXPECTED_ABSTENTION = "ABSTENTION_EXPECTED_SURFACE"
AUDIT_FLAG_REVIEW_CONVERSATIONAL_ABSTENTION = "REVIEW_CONVERSATIONAL_ABSTENTION"
AUDIT_FLAG_REVIEW_LOW_SIGNAL_PROPOSAL = "REVIEW_PROPOSAL_ON_LOW_SIGNAL_SURFACE"
AUDIT_FLAG_PROVIDER_ERROR = "PROVIDER_ERROR"

_LOW_SIGNAL_CLASSES = {
    CONTENT_CLASS_TRIVIAL,
    CONTENT_CLASS_METRIC_ONLY,
    CONTENT_CLASS_LISTING_ONLY,
    CONTENT_CLASS_PROMOTIONAL,
}

_URL_RE = re.compile(r"(?:https?://|www\.)", re.IGNORECASE)
_AFFILIATE_RE = re.compile(
    r"(?:\bamzn\.to\b|\bamazon\b|\bpartenaire\s+amazon\b|"
    r"\baffiliate\b|\baffiliation\b|\blien\s+affilie\b|"
    r"\bcommission\b|\bbenefice\s+sur\s+les\s+achats\b)",
    re.IGNORECASE,
)

_PROMOTIONAL_RE = re.compile(
    r"(?:\bconsultez\b|\bdécouvrez\b|\bdecouvrez\b|\bcliquez\b|"
    r"\bguide complet\b|\bmeilleur(?:e|s|es)?\b|\btop\s*\d+\b|"
    r"\bnos\s+\d+\s+meilleurs?\b|\bavis\b|\bbuy now\b|\bshop now\b|"
    r"\bcheck out\b|\bfull guide\b|\bbest\b)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ContentQualityAssessment:
    classifier_version: str
    classification: str
    signals: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "classifier_version": self.classifier_version,
            "classification": self.classification,
            "signals": list(self.signals),
        }


def assess_content_quality(source_family: str, content: str) -> ContentQualityAssessment:
    """Classify the observation surface deterministically, without semantic inference."""
    if not isinstance(source_family, str) or not isinstance(content, str):
        raise TypeError("source_family and content must be strings")

    stripped = content.strip()
    signals: list[str] = []
    if not stripped or len(stripped) < 8:
        return ContentQualityAssessment(CONTENT_AUDIT_VERSION, CONTENT_CLASS_TRIVIAL, ("SHORT_OR_EMPTY",))

    has_url = bool(_URL_RE.search(stripped))
    has_promo = bool(_PROMOTIONAL_RE.search(stripped))
    has_affiliate = bool(_AFFILIATE_RE.search(stripped))
    if has_url:
        signals.append("HAS_URL")
    if has_promo:
        signals.append("PROMOTIONAL_LEXICON")
    if has_affiliate:
        signals.append("AFFILIATE_MARKER")

    if source_family == "SEARCH_TREND":
        signals.append("SEARCH_TREND_SOURCE")
        return ContentQualityAssessment(CONTENT_AUDIT_VERSION, CONTENT_CLASS_METRIC_ONLY, tuple(signals))

    if source_family == "MARKETPLACE_COMMERCE":
        signals.append("MARKETPLACE_SOURCE")
        return ContentQualityAssessment(CONTENT_AUDIT_VERSION, CONTENT_CLASS_LISTING_ONLY, tuple(signals))

    if source_family == "COMMUNITY_CONVERSATION":
        signals.append("COMMUNITY_SOURCE")
        if has_url and (has_promo or has_affiliate):
            return ContentQualityAssessment(CONTENT_AUDIT_VERSION, CONTENT_CLASS_PROMOTIONAL, tuple(signals))
        return ContentQualityAssessment(CONTENT_AUDIT_VERSION, CONTENT_CLASS_CONVERSATIONAL, tuple(signals))

    return ContentQualityAssessment(CONTENT_AUDIT_VERSION, CONTENT_CLASS_UNCLASSIFIED, tuple(signals))


def abstention_audit_flag(*, provider_status: str, content_classification: str) -> str:
    """Return a review flag only; never change provider/validator authority."""
    if provider_status == "ERROR":
        return AUDIT_FLAG_PROVIDER_ERROR
    if provider_status == "NO_PROPOSAL":
        if content_classification in _LOW_SIGNAL_CLASSES:
            return AUDIT_FLAG_EXPECTED_ABSTENTION
        if content_classification == CONTENT_CLASS_CONVERSATIONAL:
            return AUDIT_FLAG_REVIEW_CONVERSATIONAL_ABSTENTION
        return AUDIT_FLAG_NONE
    if provider_status == "PROPOSAL" and content_classification in _LOW_SIGNAL_CLASSES:
        return AUDIT_FLAG_REVIEW_LOW_SIGNAL_PROPOSAL
    return AUDIT_FLAG_NONE
