"""Phase 4.4.4 Stage A: ontology-free explicit-demand boundary.

This module is intentionally independent of market/domain ontology. It decides
only whether one observation explicitly contains author-attributed demand.
It has no authority to create Evidence, Decision, Opportunity, or mutate Kernel.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
from typing import Any, Mapping

BOUNDARY_CONTRACT_VERSION = "PHASE4_4_2_EXPLICIT_DEMAND_BOUNDARY_V1"
BOUNDARY_SCHEMA_VERSION = "DEMAND_BOUNDARY_V1"

DECISION_PROPOSAL = "PROPOSAL"
DECISION_NO_PROPOSAL = "NO_PROPOSAL"
DECISIONS = (DECISION_PROPOSAL, DECISION_NO_PROPOSAL)

SIGNAL_FEATURE_REQUEST = "FEATURE_REQUEST"
SIGNAL_UNMET_REQUEST = "UNMET_REQUEST"
SIGNAL_TYPES = (SIGNAL_FEATURE_REQUEST, SIGNAL_UNMET_REQUEST)

ABSTENTION_REASONS = (
    "NO_EXPLICIT_DEMAND",
    "METRIC_ONLY",
    "LISTING_ONLY",
    "PROMOTIONAL",
    "INSUFFICIENT_CONTEXT",
    "AMBIGUOUS",
    "OTHER",
)

NORMALIZATION_UNIQUE_SPAN_OFFSETS = "CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS"


class DemandBoundaryError(ValueError):
    pass


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class DemandBoundaryRequest:
    request_id: str
    observation_id: str
    source_record_id: str
    source_type: str
    source_timestamp: str | None
    observation_text: str
    full_source_text_sha256: str
    prompt_contract: Mapping[str, Any]
    allowed_signal_types: tuple[str, ...] = SIGNAL_TYPES

    def __post_init__(self) -> None:
        for name in ("request_id", "observation_id", "source_record_id", "source_type"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise DemandBoundaryError(f"{name} must be non-empty")
        if not isinstance(self.observation_text, str):
            raise DemandBoundaryError("observation_text must be a string")
        if sha256_text(self.observation_text) != self.full_source_text_sha256:
            raise DemandBoundaryError("full_source_text_sha256 does not match observation_text")
        if tuple(self.allowed_signal_types) != SIGNAL_TYPES:
            raise DemandBoundaryError("Stage A signal types are frozen")
        if not isinstance(self.prompt_contract, Mapping):
            raise DemandBoundaryError("prompt_contract must be a mapping")

    def as_dict(self) -> dict[str, Any]:
        # Deliberately no market_id/profile_id/components/relations/domain ontology.
        return {
            "request_id": self.request_id,
            "observation_id": self.observation_id,
            "source_record_id": self.source_record_id,
            "source_type": self.source_type,
            "source_timestamp": self.source_timestamp,
            "observation_text": self.observation_text,
            "full_source_text_sha256": self.full_source_text_sha256,
            "prompt_contract": dict(self.prompt_contract),
            "allowed_signal_types": list(self.allowed_signal_types),
        }

    @property
    def input_characters(self) -> int:
        return len(json.dumps(self.as_dict(), ensure_ascii=False, sort_keys=True))


@dataclass(frozen=True)
class DemandBoundaryProposal:
    exact_source_span: str
    exact_source_span_start: int
    exact_source_span_end: int
    proposed_signal_type: str
    semantic_rationale: str
    language: str
    diagnostic_confidence: float

    def __post_init__(self) -> None:
        if not isinstance(self.exact_source_span, str) or not self.exact_source_span:
            raise DemandBoundaryError("exact_source_span must be non-empty")
        if (
            not isinstance(self.exact_source_span_start, int)
            or isinstance(self.exact_source_span_start, bool)
            or self.exact_source_span_start < 0
        ):
            raise DemandBoundaryError("exact_source_span_start must be a non-negative integer")
        if (
            not isinstance(self.exact_source_span_end, int)
            or isinstance(self.exact_source_span_end, bool)
            or self.exact_source_span_end <= 0
        ):
            raise DemandBoundaryError("exact_source_span_end must be a positive integer")
        if self.exact_source_span_end <= self.exact_source_span_start:
            raise DemandBoundaryError("exact_source_span_end must be greater than start")
        if self.proposed_signal_type not in SIGNAL_TYPES:
            raise DemandBoundaryError("unsupported proposed_signal_type")
        if not isinstance(self.semantic_rationale, str) or not self.semantic_rationale:
            raise DemandBoundaryError("semantic_rationale must be non-empty")
        if not isinstance(self.language, str) or not self.language:
            raise DemandBoundaryError("language must be non-empty")
        if (
            not isinstance(self.diagnostic_confidence, (int, float))
            or isinstance(self.diagnostic_confidence, bool)
            or not 0 <= float(self.diagnostic_confidence) <= 1
        ):
            raise DemandBoundaryError("diagnostic_confidence must be between 0 and 1")

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> "DemandBoundaryProposal":
        if not isinstance(payload, Mapping):
            raise DemandBoundaryError("proposal payload must be a mapping")
        expected = {
            "exact_source_span",
            "exact_source_span_start",
            "exact_source_span_end",
            "proposed_signal_type",
            "semantic_rationale",
            "language",
            "diagnostic_confidence",
        }
        if set(payload) != expected:
            extra = sorted(set(payload) - expected)
            missing = sorted(expected - set(payload))
            raise DemandBoundaryError(f"proposal fields mismatch missing={missing} extra={extra}")
        return cls(
            exact_source_span=payload["exact_source_span"],
            exact_source_span_start=payload["exact_source_span_start"],
            exact_source_span_end=payload["exact_source_span_end"],
            proposed_signal_type=payload["proposed_signal_type"],
            semantic_rationale=payload["semantic_rationale"],
            language=payload["language"],
            diagnostic_confidence=float(payload["diagnostic_confidence"]),
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "exact_source_span": self.exact_source_span,
            "exact_source_span_start": self.exact_source_span_start,
            "exact_source_span_end": self.exact_source_span_end,
            "proposed_signal_type": self.proposed_signal_type,
            "semantic_rationale": self.semantic_rationale,
            "language": self.language,
            "diagnostic_confidence": float(self.diagnostic_confidence),
        }


@dataclass(frozen=True)
class DemandBoundaryResult:
    decision: str
    proposal: DemandBoundaryProposal | None
    abstention_reason: str | None
    abstention_rationale: str | None

    def __post_init__(self) -> None:
        if self.decision not in DECISIONS:
            raise DemandBoundaryError("unsupported boundary decision")
        if self.decision == DECISION_PROPOSAL:
            if self.proposal is None:
                raise DemandBoundaryError("PROPOSAL requires proposal")
            if self.abstention_reason is not None or self.abstention_rationale is not None:
                raise DemandBoundaryError("PROPOSAL cannot contain abstention metadata")
        else:
            if self.proposal is not None:
                raise DemandBoundaryError("NO_PROPOSAL cannot contain proposal")
            if self.abstention_reason not in ABSTENTION_REASONS:
                raise DemandBoundaryError("NO_PROPOSAL requires frozen abstention_reason")
            if not isinstance(self.abstention_rationale, str) or not self.abstention_rationale:
                raise DemandBoundaryError("NO_PROPOSAL requires abstention_rationale")

    @classmethod
    def proposal_result(cls, proposal: DemandBoundaryProposal) -> "DemandBoundaryResult":
        return cls(
            decision=DECISION_PROPOSAL,
            proposal=proposal,
            abstention_reason=None,
            abstention_rationale=None,
        )

    @classmethod
    def no_proposal(
        cls,
        reason: str,
        rationale: str,
    ) -> "DemandBoundaryResult":
        return cls(
            decision=DECISION_NO_PROPOSAL,
            proposal=None,
            abstention_reason=reason,
            abstention_rationale=rationale,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision,
            "proposal": self.proposal.as_dict() if self.proposal is not None else None,
            "abstention_reason": self.abstention_reason,
            "abstention_rationale": self.abstention_rationale,
        }


def build_boundary_request(
    *,
    observation_id: str,
    source_record_id: str,
    source_type: str,
    source_timestamp: str | None,
    observation_text: str,
) -> DemandBoundaryRequest:
    content_sha = sha256_text(observation_text)
    material = "|".join(
        (
            BOUNDARY_SCHEMA_VERSION,
            BOUNDARY_CONTRACT_VERSION,
            observation_id,
            source_record_id,
            source_type,
            content_sha,
        )
    )
    request_id = "dbreq_" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:24]
    return DemandBoundaryRequest(
        request_id=request_id,
        observation_id=observation_id,
        source_record_id=source_record_id,
        source_type=source_type,
        source_timestamp=source_timestamp,
        observation_text=observation_text,
        full_source_text_sha256=content_sha,
        prompt_contract={
            "version": BOUNDARY_CONTRACT_VERSION,
            "mode": "DECOUPLED_DEMAND_BOUNDARY",
            "authority": "SHADOW_ONLY",
        },
    )


def _occurrences(text: str, span: str) -> list[int]:
    found: list[int] = []
    pos = 0
    while True:
        idx = text.find(span, pos)
        if idx < 0:
            return found
        found.append(idx)
        pos = idx + 1


def source_bound(proposal: DemandBoundaryProposal, observation_text: str) -> bool:
    start = proposal.exact_source_span_start
    end = proposal.exact_source_span_end
    return (
        0 <= start < end <= len(observation_text)
        and observation_text[start:end] == proposal.exact_source_span
    )


def canonicalize_unique_verbatim(
    proposal: DemandBoundaryProposal,
    observation_text: str,
) -> tuple[DemandBoundaryProposal, tuple[str, ...]]:
    if source_bound(proposal, observation_text):
        return proposal, ()

    hits = _occurrences(observation_text, proposal.exact_source_span)
    if len(hits) != 1:
        raise DemandBoundaryError(
            "exact_source_span is not uniquely canonicalizable against observation_text"
        )
    start = hits[0]
    canonical = replace(
        proposal,
        exact_source_span_start=start,
        exact_source_span_end=start + len(proposal.exact_source_span),
    )
    if not source_bound(canonical, observation_text):
        raise DemandBoundaryError("canonicalization failed source-bound invariant")
    return canonical, (NORMALIZATION_UNIQUE_SPAN_OFFSETS,)
