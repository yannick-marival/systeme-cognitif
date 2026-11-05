from __future__ import annotations

import json
from pathlib import Path

from opportunity_engine.demand_boundary import build_boundary_request
from opportunity_engine.demand_boundary_openai import (
    DemandBoundaryOpenAIConfig,
    build_demand_boundary_openai_payload,
    demand_boundary_schema,
    provider_visible_input,
)

ROOT = Path(__file__).resolve().parents[1]


def _request(text="Je veux un export CSV."):
    return build_boundary_request(
        observation_id="o1",
        source_record_id="s1",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp=None,
        observation_text=text,
    )


def _walk(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item)


def test_stage_a_payload_and_schema_are_ontology_free():
    req = _request()
    payload = build_demand_boundary_openai_payload(
        req,
        DemandBoundaryOpenAIConfig(model="gpt-5.6-luna"),
    )
    visible = provider_visible_input(payload)
    assert "allowed_components" not in visible
    assert "allowed_relations" not in visible
    assert "market_id" not in visible
    assert "profile_id" not in visible

    schema = payload["text"]["format"]["schema"]
    serialized = json.dumps(schema, ensure_ascii=False)
    assert "proposed_components" not in serialized
    assert "proposed_relations" not in serialized
    assert "CAR" not in serialized
    assert "BARRIER" not in serialized
    assert all("uniqueItems" not in node for node in _walk(schema))


def test_stage_a_schema_contains_only_boundary_proposal_fields():
    schema = demand_boundary_schema(_request())
    proposal = schema["properties"]["proposal"]["anyOf"][0]
    assert set(proposal["properties"]) == {
        "exact_source_span",
        "exact_source_span_start",
        "exact_source_span_end",
        "proposed_signal_type",
        "semantic_rationale",
        "language",
        "diagnostic_confidence",
    }


def test_phase442_and_phase443_fixture_texts_build_without_label_leakage():
    paths = [
        ROOT / "tests/fixtures/semantic_provider/phase442_explicit_demand_boundary.json",
        ROOT / "tests/fixtures/semantic_provider/phase443_unseen_holdout.json",
    ]
    expected_counts = [22, 36]
    for path, expected_count in zip(paths, expected_counts):
        fixture = json.loads(path.read_text(encoding="utf-8"))
        assert len(fixture["cases"]) == expected_count
        for case in fixture["cases"]:
            req = build_boundary_request(
                observation_id=case["case_id"],
                source_record_id=f"replay:{case['case_id']}",
                source_type=case.get("source_type", "COMMUNITY_CONVERSATION"),
                source_timestamp=None,
                observation_text=case["text"],
            )
            payload = build_demand_boundary_openai_payload(
                req,
                DemandBoundaryOpenAIConfig(model="gpt-5.6-luna"),
            )
            visible = provider_visible_input(payload)
            raw = json.dumps(visible, ensure_ascii=False, sort_keys=True)
            assert "expected_decision" not in raw
            assert "allowed_components" not in raw
            assert "allowed_relations" not in raw
