from __future__ import annotations

import json

import pytest

from opportunity_engine.demand_boundary import (
    DECISION_NO_PROPOSAL,
    DECISION_PROPOSAL,
    build_boundary_request,
)
from opportunity_engine.demand_boundary_openai_live import (
    OPENAI_RESPONSES_ENDPOINT,
    DemandBoundaryLiveConfig,
    DemandBoundaryProviderExecutionError,
    HttpJsonResponse,
    OpenAIResponsesDemandBoundaryClient,
)


def _request(text="Je veux un export CSV."):
    return build_boundary_request(
        observation_id="o1",
        source_record_id="s1",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp=None,
        observation_text=text,
    )


def _response(output, *, usage=True):
    body = {
        "model": "gpt-5.6-luna",
        "output_text": json.dumps(output, ensure_ascii=False),
    }
    if usage:
        body["usage"] = {
            "input_tokens": 100,
            "output_tokens": 20,
            "total_tokens": 120,
        }
    return HttpJsonResponse(
        status_code=200,
        text=json.dumps(body),
        json_payload=body,
    )


def _proposal_output(text):
    return {
        "decision": "PROPOSAL",
        "proposal": {
            "exact_source_span": text,
            "exact_source_span_start": 0,
            "exact_source_span_end": len(text),
            "proposed_signal_type": "FEATURE_REQUEST",
            "semantic_rationale": "explicit request",
            "language": "fr",
            "diagnostic_confidence": 0.99,
        },
        "abstention_reason": None,
        "abstention_rationale": None,
    }


def test_live_adapter_parses_proposal_and_never_sends_ontology_or_key_in_payload():
    text = "Je veux un export CSV."
    captured = {}

    def post(url, headers, payload, timeout):
        captured.update(
            url=url,
            headers=dict(headers),
            payload=dict(payload),
            timeout=timeout,
        )
        return _response(_proposal_output(text))

    client = OpenAIResponsesDemandBoundaryClient(
        DemandBoundaryLiveConfig(
            model="gpt-5.6-luna",
            api_key="secret-test-key",
            input_cost_per_million=0.20,
            output_cost_per_million=1.20,
        ),
        http_post=post,
    )
    execution = client.execute(_request(text))

    assert execution.status == DECISION_PROPOSAL
    assert execution.boundary_result is not None
    assert execution.boundary_result.proposal.exact_source_span == text
    assert execution.usage.total_tokens == 120
    assert execution.usage.estimated_cost == pytest.approx(0.000044)

    assert captured["url"] == OPENAI_RESPONSES_ENDPOINT
    assert captured["headers"]["Authorization"] == "Bearer secret-test-key"
    serialized_payload = json.dumps(captured["payload"], ensure_ascii=False)
    assert "secret-test-key" not in serialized_payload
    assert "allowed_components" not in serialized_payload
    assert "allowed_relations" not in serialized_payload
    assert "proposed_components" not in serialized_payload
    assert "proposed_relations" not in serialized_payload
    assert captured["payload"]["store"] is False


def test_live_adapter_parses_no_proposal():
    output = {
        "decision": "NO_PROPOSAL",
        "proposal": None,
        "abstention_reason": "NO_EXPLICIT_DEMAND",
        "abstention_rationale": "descriptive statement only",
    }
    client = OpenAIResponsesDemandBoundaryClient(
        DemandBoundaryLiveConfig(model="gpt-5.6-luna", api_key="x"),
        http_post=lambda *args: _response(output),
    )
    execution = client.execute(_request("Le logiciel exporte en PDF."))
    assert execution.status == DECISION_NO_PROPOSAL
    assert execution.boundary_result.proposal is None
    assert execution.boundary_result.abstention_reason == "NO_EXPLICIT_DEMAND"


def test_live_adapter_rejects_legacy_component_fields_in_provider_output():
    text = "Je veux un export CSV."
    output = _proposal_output(text)
    output["proposal"]["proposed_components"] = ["CAR"]

    client = OpenAIResponsesDemandBoundaryClient(
        DemandBoundaryLiveConfig(model="gpt-5.6-luna", api_key="x"),
        http_post=lambda *args: _response(output),
    )
    execution = client.execute(_request(text))
    assert execution.status == "ERROR"
    assert execution.error_code == "INVALID_BOUNDARY_OUTPUT"


def test_live_adapter_handles_http_and_network_errors_without_authority():
    http_client = OpenAIResponsesDemandBoundaryClient(
        DemandBoundaryLiveConfig(model="gpt-5.6-luna", api_key="x"),
        http_post=lambda *args: HttpJsonResponse(
            status_code=400,
            text="bad",
            json_payload={"error": "bad"},
        ),
    )
    http_execution = http_client.execute(_request())
    assert http_execution.status == "ERROR"
    assert http_execution.error_code == "HTTP_400"
    assert http_execution.boundary_result is None

    def boom(*args):
        raise RuntimeError("boom")

    net_client = OpenAIResponsesDemandBoundaryClient(
        DemandBoundaryLiveConfig(model="gpt-5.6-luna", api_key="x"),
        http_post=boom,
    )
    net_execution = net_client.execute(_request())
    assert net_execution.status == "ERROR"
    assert net_execution.error_code == "NETWORK_ERROR"
    assert net_execution.boundary_result is None


def test_evaluate_raises_on_provider_error():
    client = OpenAIResponsesDemandBoundaryClient(
        DemandBoundaryLiveConfig(model="gpt-5.6-luna", api_key="x"),
        http_post=lambda *args: HttpJsonResponse(
            status_code=500,
            text="bad",
            json_payload={"error": "bad"},
        ),
    )
    with pytest.raises(DemandBoundaryProviderExecutionError):
        client.evaluate(_request())
