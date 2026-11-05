"""Phase 4.1 semantic provider contract and offline execution guards.

This module defines the provider-facing boundary only.  It deliberately does
not implement any network transport or vendor SDK.  Real provider integration
belongs to a later explicitly network-enabled phase.

The provider remains non-authoritative: it may only return a source-bound
semantic proposal draft (or NO_PROPOSAL).  Deterministic validation and all
Evidence/Decision/Opportunity authority remain outside this boundary.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Mapping, Protocol

from .semantic_shadow import (
    PromptContract,
    ProviderOutputError,
    SemanticProposalContext,
    SemanticProposalDraft,
)


SEMANTIC_PROVIDER_CONTRACT_VERSION = "1.0.0"
SEMANTIC_REQUEST_SCHEMA_VERSION = "1.0.0"
SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION = "1.0.0"

PROVIDER_STATUS_PROPOSAL = "PROPOSAL"
PROVIDER_STATUS_NO_PROPOSAL = "NO_PROPOSAL"
PROVIDER_STATUS_ERROR = "ERROR"

ABSTENTION_REASON_NO_EXPLICIT_DEMAND = "NO_EXPLICIT_DEMAND"
ABSTENTION_REASON_METRIC_ONLY = "METRIC_ONLY"
ABSTENTION_REASON_LISTING_ONLY = "LISTING_ONLY"
ABSTENTION_REASON_PROMOTIONAL = "PROMOTIONAL"
ABSTENTION_REASON_INSUFFICIENT_CONTEXT = "INSUFFICIENT_CONTEXT"
ABSTENTION_REASON_AMBIGUOUS = "AMBIGUOUS"
ABSTENTION_REASON_OTHER = "OTHER"
ABSTENTION_REASONS = (
    ABSTENTION_REASON_NO_EXPLICIT_DEMAND,
    ABSTENTION_REASON_METRIC_ONLY,
    ABSTENTION_REASON_LISTING_ONLY,
    ABSTENTION_REASON_PROMOTIONAL,
    ABSTENTION_REASON_INSUFFICIENT_CONTEXT,
    ABSTENTION_REASON_AMBIGUOUS,
    ABSTENTION_REASON_OTHER,
)


class SemanticProviderContractError(ValueError):
    """A request/result violates the Phase 4.1 provider contract."""


class ProviderBudgetExceeded(RuntimeError):
    """A deterministic provider budget would be exceeded."""


@dataclass(frozen=True)
class ProviderExecutionPolicy:
    """Execution policy frozen before any real provider call.

    Phase 4.1 defaults are intentionally offline and credential-free.
    """

    network_allowed: bool = False
    credential_access_allowed: bool = False
    shadow_only: bool = True
    automatic_promotion_allowed: bool = False
    evidence_creation_allowed: bool = False
    decision_creation_allowed: bool = False
    opportunity_creation_allowed: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "network_allowed": self.network_allowed,
            "credential_access_allowed": self.credential_access_allowed,
            "shadow_only": self.shadow_only,
            "automatic_promotion_allowed": self.automatic_promotion_allowed,
            "evidence_creation_allowed": self.evidence_creation_allowed,
            "decision_creation_allowed": self.decision_creation_allowed,
            "opportunity_creation_allowed": self.opportunity_creation_allowed,
        }

    def validate_phase4_1(self) -> None:
        if self.network_allowed:
            raise SemanticProviderContractError("Phase 4.1 policy must keep network disabled")
        if self.credential_access_allowed:
            raise SemanticProviderContractError("Phase 4.1 policy must keep credential access disabled")
        if not self.shadow_only:
            raise SemanticProviderContractError("Phase 4.1 policy must remain SHADOW_ONLY")
        if any((
            self.automatic_promotion_allowed,
            self.evidence_creation_allowed,
            self.decision_creation_allowed,
            self.opportunity_creation_allowed,
        )):
            raise SemanticProviderContractError("Phase 4.1 cannot grant authority or automatic promotion")


@dataclass(frozen=True)
class ProviderBudget:
    """Hard deterministic limits for one provider run."""

    max_requests: int = 30
    max_input_characters: int = 600_000
    max_output_characters: int = 180_000
    max_total_tokens: int | None = None
    max_estimated_cost: float | None = None
    currency: str = "USD"

    def __post_init__(self) -> None:
        for name in ("max_requests", "max_input_characters", "max_output_characters"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                raise SemanticProviderContractError(f"{name} must be a positive integer")
        if self.max_total_tokens is not None and (
            not isinstance(self.max_total_tokens, int)
            or isinstance(self.max_total_tokens, bool)
            or self.max_total_tokens <= 0
        ):
            raise SemanticProviderContractError("max_total_tokens must be a positive integer when supplied")
        if self.max_estimated_cost is not None and (
            not isinstance(self.max_estimated_cost, (int, float))
            or isinstance(self.max_estimated_cost, bool)
            or self.max_estimated_cost < 0
        ):
            raise SemanticProviderContractError("max_estimated_cost must be non-negative when supplied")
        if not isinstance(self.currency, str) or not self.currency.strip():
            raise SemanticProviderContractError("currency must be a non-empty string")

    def as_dict(self) -> dict[str, Any]:
        return {
            "max_requests": self.max_requests,
            "max_input_characters": self.max_input_characters,
            "max_output_characters": self.max_output_characters,
            "max_total_tokens": self.max_total_tokens,
            "max_estimated_cost": self.max_estimated_cost,
            "currency": self.currency,
        }


@dataclass(frozen=True)
class ProviderUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost: float | None = None
    currency: str = "USD"

    def __post_init__(self) -> None:
        for name in ("input_tokens", "output_tokens", "total_tokens"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, int) or isinstance(value, bool) or value < 0
            ):
                raise SemanticProviderContractError(f"{name} must be a non-negative integer when supplied")
        if self.estimated_cost is not None and (
            not isinstance(self.estimated_cost, (int, float))
            or isinstance(self.estimated_cost, bool)
            or self.estimated_cost < 0
        ):
            raise SemanticProviderContractError("estimated_cost must be non-negative when supplied")
        if not isinstance(self.currency, str) or not self.currency.strip():
            raise SemanticProviderContractError("usage currency must be a non-empty string")

    def as_dict(self) -> dict[str, Any]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "estimated_cost": self.estimated_cost,
            "currency": self.currency,
        }


@dataclass(frozen=True)
class SemanticRequest:
    request_id: str
    schema_version: str
    contract_version: str
    market_id: str
    profile_id: str
    profile_version: str
    observation_id: str
    source_record_id: str
    source_type: str
    source_timestamp: str | None
    observation_text: str
    full_source_text_sha256: str
    prompt_contract: Mapping[str, Any]
    allowed_signal_types: tuple[str, ...]
    allowed_components: tuple[str, ...]
    allowed_relations: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "schema_version": self.schema_version,
            "contract_version": self.contract_version,
            "market_id": self.market_id,
            "profile_id": self.profile_id,
            "profile_version": self.profile_version,
            "observation_id": self.observation_id,
            "source_record_id": self.source_record_id,
            "source_type": self.source_type,
            "source_timestamp": self.source_timestamp,
            "observation_text": self.observation_text,
            "full_source_text_sha256": self.full_source_text_sha256,
            "prompt_contract": dict(self.prompt_contract),
            "allowed_signal_types": list(self.allowed_signal_types),
            "allowed_components": list(self.allowed_components),
            "allowed_relations": list(self.allowed_relations),
        }

    @property
    def input_characters(self) -> int:
        return len(json.dumps(self.as_dict(), ensure_ascii=False, sort_keys=True))


@dataclass(frozen=True)
class ProviderResult:
    schema_version: str
    request_id: str
    provider_name: str
    model_name: str
    model_version: str
    status: str
    proposal: Mapping[str, Any] | None
    raw_response_sha256: str | None
    usage: ProviderUsage
    latency_ms: int | None
    error_code: str | None = None
    error_detail: str | None = None
    abstention_reason: str | None = None
    abstention_rationale: str | None = None

    def __post_init__(self) -> None:
        if self.schema_version != SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION:
            raise SemanticProviderContractError("unsupported provider result schema_version")
        if self.status not in {
            PROVIDER_STATUS_PROPOSAL,
            PROVIDER_STATUS_NO_PROPOSAL,
            PROVIDER_STATUS_ERROR,
        }:
            raise SemanticProviderContractError("invalid provider result status")
        if self.status == PROVIDER_STATUS_PROPOSAL and not isinstance(self.proposal, Mapping):
            raise SemanticProviderContractError("PROPOSAL result requires proposal object")
        if self.status != PROVIDER_STATUS_PROPOSAL and self.proposal is not None:
            raise SemanticProviderContractError("non-PROPOSAL result cannot contain proposal")
        if self.latency_ms is not None and (
            not isinstance(self.latency_ms, int) or isinstance(self.latency_ms, bool) or self.latency_ms < 0
        ):
            raise SemanticProviderContractError("latency_ms must be non-negative when supplied")
        if self.status == PROVIDER_STATUS_ERROR and not self.error_code:
            raise SemanticProviderContractError("ERROR result requires error_code")
        if self.abstention_reason is not None:
            if self.status != PROVIDER_STATUS_NO_PROPOSAL:
                raise SemanticProviderContractError("abstention_reason is only valid for NO_PROPOSAL")
            if self.abstention_reason not in ABSTENTION_REASONS:
                raise SemanticProviderContractError("invalid abstention_reason")
        if self.abstention_rationale is not None:
            if self.status != PROVIDER_STATUS_NO_PROPOSAL:
                raise SemanticProviderContractError("abstention_rationale is only valid for NO_PROPOSAL")
            if not isinstance(self.abstention_rationale, str) or not self.abstention_rationale.strip():
                raise SemanticProviderContractError("abstention_rationale must be non-empty when supplied")

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "request_id": self.request_id,
            "provider_name": self.provider_name,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "status": self.status,
            "proposal": dict(self.proposal) if isinstance(self.proposal, Mapping) else None,
            "raw_response_sha256": self.raw_response_sha256,
            "usage": self.usage.as_dict(),
            "latency_ms": self.latency_ms,
            "error_code": self.error_code,
            "error_detail": self.error_detail,
            "abstention_reason": self.abstention_reason,
            "abstention_rationale": self.abstention_rationale,
        }


class SemanticProviderClient(Protocol):
    """Vendor-neutral execution interface.

    A later phase may implement this protocol with a real SDK or HTTP client.
    Phase 4.1 intentionally ships no network-backed implementation.
    """

    provider_name: str
    model_name: str
    model_version: str

    def execute(self, request: SemanticRequest) -> ProviderResult:
        ...


class DisabledSemanticProviderClient:
    """Safe default client proving no network/credential access is required."""

    provider_name = "DISABLED_REAL_PROVIDER"
    model_name = "NONE"
    model_version = "NONE"

    def execute(self, request: SemanticRequest) -> ProviderResult:
        return ProviderResult(
            schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
            request_id=request.request_id,
            provider_name=self.provider_name,
            model_name=self.model_name,
            model_version=self.model_version,
            status=PROVIDER_STATUS_NO_PROPOSAL,
            proposal=None,
            raw_response_sha256=None,
            usage=ProviderUsage(),
            latency_ms=0,
        )


@dataclass
class ProviderBudgetLedger:
    budget: ProviderBudget
    requests: int = 0
    input_characters: int = 0
    output_characters: int = 0
    total_tokens: int = 0
    estimated_cost: float = 0.0

    def reserve_request(self, request: SemanticRequest) -> None:
        next_requests = self.requests + 1
        next_input = self.input_characters + request.input_characters
        if next_requests > self.budget.max_requests:
            raise ProviderBudgetExceeded("max_requests exceeded")
        if next_input > self.budget.max_input_characters:
            raise ProviderBudgetExceeded("max_input_characters exceeded")
        self.requests = next_requests
        self.input_characters = next_input

    def record_result(self, result: ProviderResult) -> None:
        output_characters = 0
        if result.proposal is not None:
            output_characters = len(json.dumps(result.proposal, ensure_ascii=False, sort_keys=True))
        next_output = self.output_characters + output_characters
        if next_output > self.budget.max_output_characters:
            raise ProviderBudgetExceeded("max_output_characters exceeded")

        tokens = result.usage.total_tokens or 0
        next_tokens = self.total_tokens + tokens
        if self.budget.max_total_tokens is not None and next_tokens > self.budget.max_total_tokens:
            raise ProviderBudgetExceeded("max_total_tokens exceeded")

        cost = float(result.usage.estimated_cost or 0.0)
        next_cost = self.estimated_cost + cost
        if self.budget.max_estimated_cost is not None and next_cost > self.budget.max_estimated_cost:
            raise ProviderBudgetExceeded("max_estimated_cost exceeded")

        self.output_characters = next_output
        self.total_tokens = next_tokens
        self.estimated_cost = next_cost

    def as_dict(self) -> dict[str, Any]:
        return {
            "requests": self.requests,
            "input_characters": self.input_characters,
            "output_characters": self.output_characters,
            "total_tokens": self.total_tokens,
            "estimated_cost": self.estimated_cost,
            "currency": self.budget.currency,
            "limits": self.budget.as_dict(),
        }


def _request_id_material(context: SemanticProposalContext) -> str:
    payload = {
        "contract_version": SEMANTIC_PROVIDER_CONTRACT_VERSION,
        "prompt_contract_version": context.prompt_contract.version,
        "market_id": context.market_id,
        "profile_id": context.profile_id,
        "profile_version": context.profile_version,
        "observation_id": context.observation_id,
        "source_record_id": context.source_record_id,
        "source_type": context.source_type,
        "full_source_text_sha256": context.full_source_text_sha256,
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def build_semantic_request(context: SemanticProposalContext) -> SemanticRequest:
    """Build a deterministic, vendor-neutral request from the Phase-2 context."""
    if not isinstance(context.prompt_contract, PromptContract):
        raise SemanticProviderContractError("context prompt_contract must be PromptContract")
    request_id = "semreq_" + _request_id_material(context)[:24]
    return SemanticRequest(
        request_id=request_id,
        schema_version=SEMANTIC_REQUEST_SCHEMA_VERSION,
        contract_version=SEMANTIC_PROVIDER_CONTRACT_VERSION,
        market_id=context.market_id,
        profile_id=context.profile_id,
        profile_version=context.profile_version,
        observation_id=context.observation_id,
        source_record_id=context.source_record_id,
        source_type=context.source_type,
        source_timestamp=context.source_timestamp,
        observation_text=context.observation_text,
        full_source_text_sha256=context.full_source_text_sha256,
        prompt_contract=context.prompt_contract.as_dict(),
        allowed_signal_types=context.allowed_signal_types,
        allowed_components=context.allowed_components,
        allowed_relations=context.allowed_relations,
    )


def result_to_proposal_mapping(result: ProviderResult) -> Mapping[str, Any] | None:
    """Convert a provider result to the existing SemanticProposalDraft boundary.

    Parsing here deliberately reuses the existing deterministic draft schema so
    a provider cannot silently extend its authority.
    """
    if result.status == PROVIDER_STATUS_NO_PROPOSAL:
        return None
    if result.status == PROVIDER_STATUS_ERROR:
        return None
    if result.status != PROVIDER_STATUS_PROPOSAL or result.proposal is None:
        raise SemanticProviderContractError("invalid provider result transition")
    draft = SemanticProposalDraft.from_mapping(result.proposal)
    # Return only the fields admitted by the established Phase-2 draft parser.
    return {
        "exact_source_span": draft.exact_source_span,
        "exact_source_span_start": draft.exact_source_span_start,
        "exact_source_span_end": draft.exact_source_span_end,
        "proposed_signal_type": draft.proposed_signal_type,
        "proposed_components": list(draft.proposed_components),
        "proposed_relations": list(draft.proposed_relations),
        "semantic_rationale": draft.semantic_rationale,
        "language": draft.language,
        **({"diagnostic_confidence": draft.diagnostic_confidence} if draft.diagnostic_confidence is not None else {}),
    }


def sha256_raw_response(raw: str | bytes) -> str:
    payload = raw.encode("utf-8") if isinstance(raw, str) else raw
    return hashlib.sha256(payload).hexdigest()
