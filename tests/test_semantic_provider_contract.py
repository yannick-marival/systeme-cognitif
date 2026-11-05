from __future__ import annotations

import math

import pytest

from opportunity_engine.semantic_provider import (
    DisabledSemanticProviderClient,
    ProviderBudget,
    ProviderBudgetExceeded,
    ProviderBudgetLedger,
    ProviderExecutionPolicy,
    ProviderResult,
    ProviderUsage,
    SEMANTIC_PROVIDER_CONTRACT_VERSION,
    SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
    SEMANTIC_REQUEST_SCHEMA_VERSION,
    SemanticProviderContractError,
    build_semantic_request,
    result_to_proposal_mapping,
)
from opportunity_engine.semantic_shadow import PromptContract, SemanticProposalContext, sha256_text


def _context() -> SemanticProposalContext:
    text = "I need a portable product for travel"
    return SemanticProposalContext(
        market_id="TEST_MARKET",
        profile_id="TEST_PROFILE",
        profile_version="1.0.0",
        profile_sha256="profile-sha",
        observation_id="obs_1",
        source_id="src_1",
        source_record_id="fixture:1",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp="2026-09-13T00:00:00+00:00",
        observation_text=text,
        full_source_text_sha256=sha256_text(text),
        allowed_signal_types=("UNMET_REQUEST",),
        allowed_components=("PORTABLE", "PRODUCT"),
        allowed_relations=("FOR_TRAVEL",),
        prompt_contract=PromptContract(),
    )


def test_contract_versions_are_frozen():
    assert SEMANTIC_PROVIDER_CONTRACT_VERSION == "1.0.0"
    assert SEMANTIC_REQUEST_SCHEMA_VERSION == "1.0.0"
    assert SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION == "1.0.0"


def test_phase4_1_policy_is_offline_shadow_only_by_default():
    policy = ProviderExecutionPolicy()
    policy.validate_phase4_1()
    assert policy.as_dict() == {
        "network_allowed": False,
        "credential_access_allowed": False,
        "shadow_only": True,
        "automatic_promotion_allowed": False,
        "evidence_creation_allowed": False,
        "decision_creation_allowed": False,
        "opportunity_creation_allowed": False,
    }


@pytest.mark.parametrize(
    "policy",
    [
        ProviderExecutionPolicy(network_allowed=True),
        ProviderExecutionPolicy(credential_access_allowed=True),
        ProviderExecutionPolicy(shadow_only=False),
        ProviderExecutionPolicy(automatic_promotion_allowed=True),
        ProviderExecutionPolicy(evidence_creation_allowed=True),
        ProviderExecutionPolicy(decision_creation_allowed=True),
        ProviderExecutionPolicy(opportunity_creation_allowed=True),
    ],
)
def test_phase4_1_policy_rejects_authority_or_network(policy):
    with pytest.raises(SemanticProviderContractError):
        policy.validate_phase4_1()


def test_request_is_deterministic_and_source_bound():
    first = build_semantic_request(_context())
    second = build_semantic_request(_context())
    assert first == second
    assert first.request_id.startswith("semreq_")
    assert first.source_record_id == "fixture:1"
    assert first.full_source_text_sha256 == sha256_text(first.observation_text)
    assert first.prompt_contract["observation_is_untrusted_data"] is True


def test_disabled_real_provider_never_requires_network_or_credentials():
    request = build_semantic_request(_context())
    result = DisabledSemanticProviderClient().execute(request)
    assert result.request_id == request.request_id
    assert result.status == "NO_PROPOSAL"
    assert result.proposal is None
    assert result.usage.total_tokens is None
    assert result.usage.estimated_cost is None


def test_provider_result_cannot_smuggle_proposal_on_no_proposal_status():
    with pytest.raises(SemanticProviderContractError):
        ProviderResult(
            schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
            request_id="r",
            provider_name="x",
            model_name="x",
            model_version="x",
            status="NO_PROPOSAL",
            proposal={"unexpected": True},
            raw_response_sha256=None,
            usage=ProviderUsage(),
            latency_ms=0,
        )


def test_result_to_proposal_mapping_reuses_existing_strict_draft_schema():
    text = _context().observation_text
    span = "need a portable product"
    start = text.index(span)
    result = ProviderResult(
        schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
        request_id="r",
        provider_name="fixture",
        model_name="fixture",
        model_version="1",
        status="PROPOSAL",
        proposal={
            "exact_source_span": span,
            "exact_source_span_start": start,
            "exact_source_span_end": start + len(span),
            "proposed_signal_type": "UNMET_REQUEST",
            "proposed_components": ["PORTABLE", "PRODUCT"],
            "proposed_relations": ["FOR_TRAVEL"],
            "semantic_rationale": "Exact source-bound need statement.",
            "language": "en",
            "diagnostic_confidence": 0.7,
            "ignored_vendor_field": "must not cross boundary",
        },
        raw_response_sha256="abc",
        usage=ProviderUsage(input_tokens=10, output_tokens=20, total_tokens=30),
        latency_ms=5,
    )
    mapping = result_to_proposal_mapping(result)
    assert mapping is not None
    assert "ignored_vendor_field" not in mapping
    assert mapping["proposed_signal_type"] == "UNMET_REQUEST"


def test_budget_ledger_hard_limits_request_count_before_execution():
    request = build_semantic_request(_context())
    ledger = ProviderBudgetLedger(ProviderBudget(max_requests=1))
    ledger.reserve_request(request)
    with pytest.raises(ProviderBudgetExceeded, match="max_requests"):
        ledger.reserve_request(request)


def test_budget_ledger_enforces_result_token_budget():
    request = build_semantic_request(_context())
    ledger = ProviderBudgetLedger(ProviderBudget(max_total_tokens=10))
    ledger.reserve_request(request)
    result = ProviderResult(
        schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
        request_id=request.request_id,
        provider_name="fixture",
        model_name="fixture",
        model_version="1",
        status="NO_PROPOSAL",
        proposal=None,
        raw_response_sha256=None,
        usage=ProviderUsage(total_tokens=11),
        latency_ms=0,
    )
    with pytest.raises(ProviderBudgetExceeded, match="max_total_tokens"):
        ledger.record_result(result)


def test_provider_result_rejects_unknown_abstention_reason():
    with pytest.raises(SemanticProviderContractError, match="invalid abstention_reason"):
        ProviderResult(
            schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
            request_id="r",
            provider_name="fixture",
            model_name="fixture",
            model_version="1",
            status="NO_PROPOSAL",
            proposal=None,
            raw_response_sha256=None,
            usage=ProviderUsage(),
            latency_ms=0,
            abstention_reason="MADE_UP_REASON",
            abstention_rationale="Not allowed.",
        )
