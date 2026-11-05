from __future__ import annotations

import json

from opportunity_engine.semantic_provider import (
    SEMANTIC_PROVIDER_CONTRACT_VERSION,
    SEMANTIC_REQUEST_SCHEMA_VERSION,
    SemanticRequest,
)
from opportunity_engine.semantic_provider_openai import (
    EXPLICIT_DEMAND_BOUNDARY_VERSION,
    OpenAIResponsesConfig,
    build_openai_payload,
)


def _request(text: str) -> SemanticRequest:
    return SemanticRequest(
        request_id="semreq_phase442_hardening_test",
        schema_version=SEMANTIC_REQUEST_SCHEMA_VERSION,
        contract_version=SEMANTIC_PROVIDER_CONTRACT_VERSION,
        market_id="FR_DOG_CAR_TRAVEL_ACCESSORIES",
        profile_id="phase442-boundary-test",
        profile_version="1",
        observation_id="phase442-boundary-test",
        source_record_id="phase442-boundary-test",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp=None,
        observation_text=text,
        full_source_text_sha256="0" * 64,
        prompt_contract={"version": "PHASE4_4_2_EXPLICIT_DEMAND_BOUNDARY_V1"},
        allowed_signal_types=("FEATURE_REQUEST", "UNMET_REQUEST"),
        allowed_components=("CAR", "BARRIER", "SIDE_DOOR", "REAR_SEAT", "SEAT_BELT"),
        allowed_relations=("THROUGH_SIDE_DOOR", "ON_REAR_SEAT"),
    )


def _payload(text: str) -> tuple[dict, dict]:
    payload = build_openai_payload(
        _request(text),
        OpenAIResponsesConfig(
            model="gpt-5.6-luna",
            api_key="test-key-not-used",
            reasoning_effort="none",
        ),
    )
    return payload, json.loads(payload["input"])


def test_phase442_boundary_version_is_explicit_in_payload():
    payload, input_payload = _payload("Je cherche une solution.")
    assert EXPLICIT_DEMAND_BOUNDARY_VERSION == "PHASE4_4_2_EXPLICIT_DEMAND_BOUNDARY_V1"
    assert input_payload["explicit_demand_boundary_version"] == EXPLICIT_DEMAND_BOUNDARY_VERSION
    assert payload["store"] is False


def test_phase442_hardening_defines_positive_boundary():
    payload, input_payload = _payload("Je cherche une solution.")
    text = payload["instructions"] + "\n" + "\n".join(input_payload["rules"])

    assert "speaker or author" in text
    assert "active search" in text
    assert "explicit preference" in text
    assert "capability, availability, or compatibility question" in text
    assert "unresolved problem" in text
    assert "desired outcome" in text


def test_phase442_hardening_defines_negative_boundary():
    payload, input_payload = _payload("Il faut utiliser une cage.")
    text = payload["instructions"] + "\n" + "\n".join(input_payload["rules"])

    assert "Advice, recommendations, instructions, obligations, or prescriptions are not explicit demand" in text
    assert "Pain or a problem by itself is not explicit demand" in text
    assert "Describing an existing solution" in text
    assert "Purely informational questions" in text
    assert "Reported speech or another person's need" in text
    assert "Return NO_PROPOSAL when demand would have to be inferred" in text


def test_phase442_hardening_preserves_existing_surface_rules():
    _, input_payload = _payload("test")
    rules = "\n".join(input_payload["rules"])
    assert "Search metrics and marketplace listings are not demand statements by themselves" in rules
    assert "Promotional/affiliate calls-to-action are not user demand statements by themselves" in rules
    assert "exact_source_span must be copied verbatim" in rules
