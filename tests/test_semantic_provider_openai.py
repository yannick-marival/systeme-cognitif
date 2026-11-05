from __future__ import annotations

import json

from opportunity_engine.semantic_provider import build_semantic_request
from opportunity_engine.semantic_provider_openai import (
    HttpJsonResponse,
    OpenAIResponsesConfig,
    OpenAIResponsesSemanticProviderClient,
    build_openai_payload,
)
from opportunity_engine.semantic_shadow import PromptContract, SemanticProposalContext, sha256_text


def _request():
    text = "I need a portable product for travel"
    context = SemanticProposalContext(
        market_id="M",
        profile_id="P",
        profile_version="1",
        profile_sha256="sha",
        observation_id="obs",
        source_id="src",
        source_record_id="r1",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp="2026-09-13T00:00:00Z",
        observation_text=text,
        full_source_text_sha256=sha256_text(text),
        allowed_signal_types=("UNMET_REQUEST",),
        allowed_components=("PRODUCT", "PORTABLE"),
        allowed_relations=("FOR_TRAVEL",),
        prompt_contract=PromptContract(),
    )
    return build_semantic_request(context)


def test_openai_payload_is_stateless_tool_free_and_structured():
    request = _request()
    config = OpenAIResponsesConfig(model="gpt-test", api_key="secret")
    payload = build_openai_payload(request, config)
    assert payload["model"] == "gpt-test"
    assert payload["store"] is False
    assert "tools" not in payload
    assert payload["truncation"] == "disabled"
    assert payload["text"]["format"]["type"] == "json_schema"
    assert payload["text"]["format"]["strict"] is True
    assert "secret" not in json.dumps(payload)


def test_openai_client_parses_no_proposal_and_usage():
    def post(url, headers, payload, timeout):
        assert url.endswith("/v1/responses")
        assert headers["Authorization"] == "Bearer secret"
        assert payload["store"] is False
        body = {
            "status": "completed",
            "model": "gpt-test-snapshot",
            "output_text": json.dumps({"decision": "NO_PROPOSAL", "proposal": None, "abstention_reason": "NO_EXPLICIT_DEMAND", "abstention_rationale": "No explicit user demand is stated."}),
            "usage": {"input_tokens": 100, "output_tokens": 10, "total_tokens": 110},
        }
        return HttpJsonResponse(200, json.dumps(body), body)

    client = OpenAIResponsesSemanticProviderClient(
        OpenAIResponsesConfig(
            model="gpt-test", api_key="secret",
            input_cost_per_million=1.0, output_cost_per_million=2.0,
        ),
        http_post=post,
    )
    result = client.execute(_request())
    assert result.status == "NO_PROPOSAL"
    assert result.proposal is None
    assert result.model_name == "gpt-test-snapshot"
    assert result.usage.total_tokens == 110
    assert result.abstention_reason == "NO_EXPLICIT_DEMAND"
    assert result.abstention_rationale == "No explicit user demand is stated."
    assert abs(result.usage.estimated_cost - 0.00012) < 1e-12


def test_openai_client_parses_source_bound_proposal():
    request = _request()
    span = "need a portable product"
    start = request.observation_text.index(span)
    structured = {
        "decision": "PROPOSAL",
        "abstention_reason": None,
        "abstention_rationale": None,
        "proposal": {
            "exact_source_span": span,
            "exact_source_span_start": start,
            "exact_source_span_end": start + len(span),
            "proposed_signal_type": "UNMET_REQUEST",
            "proposed_components": ["PRODUCT", "PORTABLE"],
            "proposed_relations": ["FOR_TRAVEL"],
            "semantic_rationale": "Explicit need statement.",
            "language": "en",
            "diagnostic_confidence": 0.8,
        },
    }

    def post(url, headers, payload, timeout):
        body = {
            "status": "completed",
            "model": "gpt-test",
            "output": [{
                "type": "message",
                "content": [{"type": "output_text", "text": json.dumps(structured)}],
            }],
            "usage": {"input_tokens": 50, "output_tokens": 40, "total_tokens": 90},
        }
        return HttpJsonResponse(200, json.dumps(body), body)

    result = OpenAIResponsesSemanticProviderClient(
        OpenAIResponsesConfig(model="gpt-test", api_key="secret"), http_post=post,
    ).execute(request)
    assert result.status == "PROPOSAL"
    assert result.proposal["exact_source_span"] == span


def test_openai_client_converts_transport_failure_to_non_authoritative_error():
    def post(*args, **kwargs):
        raise RuntimeError("offline")

    result = OpenAIResponsesSemanticProviderClient(
        OpenAIResponsesConfig(model="gpt-test", api_key="secret"), http_post=post,
    ).execute(_request())
    assert result.status == "ERROR"
    assert result.error_code == "NETWORK_ERROR"
    assert result.proposal is None


def test_openai_client_rejects_no_proposal_without_auditable_reason():
    def post(url, headers, payload, timeout):
        body = {
            "status": "completed",
            "model": "gpt-test",
            "output_text": json.dumps({
                "decision": "NO_PROPOSAL",
                "proposal": None,
                "abstention_reason": None,
                "abstention_rationale": None,
            }),
            "usage": {"input_tokens": 20, "output_tokens": 5, "total_tokens": 25},
        }
        return HttpJsonResponse(200, json.dumps(body), body)

    result = OpenAIResponsesSemanticProviderClient(
        OpenAIResponsesConfig(model="gpt-test", api_key="secret"), http_post=post,
    ).execute(_request())
    assert result.status == "ERROR"
    assert result.error_code == "INVALID_ABSTENTION_METADATA"


def test_openai_client_rejects_abstention_metadata_on_proposal():
    request = _request()
    span = "need a portable product"
    start = request.observation_text.index(span)
    structured = {
        "decision": "PROPOSAL",
        "abstention_reason": "NO_EXPLICIT_DEMAND",
        "abstention_rationale": "contradictory metadata",
        "proposal": {
            "exact_source_span": span,
            "exact_source_span_start": start,
            "exact_source_span_end": start + len(span),
            "proposed_signal_type": "UNMET_REQUEST",
            "proposed_components": ["PRODUCT", "PORTABLE"],
            "proposed_relations": ["FOR_TRAVEL"],
            "semantic_rationale": "Explicit need statement.",
            "language": "en",
            "diagnostic_confidence": 0.8,
        },
    }

    def post(url, headers, payload, timeout):
        body = {
            "status": "completed",
            "model": "gpt-test",
            "output_text": json.dumps(structured),
            "usage": {"input_tokens": 20, "output_tokens": 20, "total_tokens": 40},
        }
        return HttpJsonResponse(200, json.dumps(body), body)

    result = OpenAIResponsesSemanticProviderClient(
        OpenAIResponsesConfig(model="gpt-test", api_key="secret"), http_post=post,
    ).execute(request)
    assert result.status == "ERROR"
    assert result.error_code == "INVALID_ABSTENTION_METADATA"
