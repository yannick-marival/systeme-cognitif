from opportunity_engine.semantic_provider import (
    SEMANTIC_PROVIDER_CONTRACT_VERSION,
    SEMANTIC_REQUEST_SCHEMA_VERSION,
    SemanticRequest,
)
from opportunity_engine.semantic_provider_openai import (
    OpenAIResponsesConfig,
    build_openai_payload,
)


def _walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def _request():
    return SemanticRequest(
        request_id="semreq_phase441_schema_test",
        schema_version=SEMANTIC_REQUEST_SCHEMA_VERSION,
        contract_version=SEMANTIC_PROVIDER_CONTRACT_VERSION,
        market_id="FR_DOG_CAR_TRAVEL_ACCESSORIES",
        profile_id="schema-test",
        profile_version="1",
        observation_id="schema-test",
        source_record_id="schema-test",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp=None,
        observation_text="Je cherche une solution pour transporter mon chien en voiture.",
        full_source_text_sha256="0" * 64,
        prompt_contract={"version": "schema-test"},
        allowed_signal_types=("FEATURE_REQUEST", "UNMET_REQUEST"),
        allowed_components=("CAR", "DOG"),
        allowed_relations=("IN_CAR",),
    )


def test_strict_structured_output_schema_omits_unsupported_uniqueitems():
    payload = build_openai_payload(
        _request(),
        OpenAIResponsesConfig(
            model="gpt-5.6-luna",
            api_key="test-key-not-used",
            reasoning_effort="none",
        ),
    )

    fmt = payload["text"]["format"]
    assert fmt["type"] == "json_schema"
    assert fmt["strict"] is True

    schema = fmt["schema"]
    assert all("uniqueItems" not in node for node in _walk(schema))

    proposal = schema["properties"]["proposal"]["anyOf"][0]
    assert proposal["additionalProperties"] is False
    assert proposal["properties"]["proposed_components"]["type"] == "array"
    assert proposal["properties"]["proposed_relations"]["type"] == "array"
