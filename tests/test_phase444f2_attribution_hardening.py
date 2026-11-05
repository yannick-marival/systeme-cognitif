from __future__ import annotations

import json
from pathlib import Path

from opportunity_engine.demand_boundary import build_boundary_request
from opportunity_engine.demand_boundary_openai import (
    DemandBoundaryOpenAIConfig,
    build_demand_boundary_openai_payload,
    provider_visible_input,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/semantic_provider/phase444e_attribution_regression.json"


def test_hardening_adds_mandatory_author_attribution_gate_without_fixture_leakage():
    request = build_boundary_request(
        observation_id="offline-hardening-check",
        source_record_id="offline-hardening-check",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp=None,
        observation_text="Une personne voudrait une option, mais moi je cherche un export.",
    )
    payload = build_demand_boundary_openai_payload(
        request,
        DemandBoundaryOpenAIConfig(model="gpt-5.6-luna"),
    )

    instruction = payload["instructions"]
    assert "mandatory attribution gate" in instruction
    assert "current source author" in instruction
    assert "third party" in instruction
    assert "reported or quoted speech" in instruction
    assert "judge the author's own demand separately" in instruction

    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    forbidden = {
        case["case_id"]
        for case in fixture["cases"]
    } | {
        case["pair_id"]
        for case in fixture["cases"]
    }
    for token in forbidden:
        assert token not in instruction

    for name in ("Julie", "Paul", "Sophie", "Marc", "Marie"):
        assert name not in instruction


def test_hardening_keeps_stage_a_ontology_free_and_schema_unchanged_in_scope():
    request = build_boundary_request(
        observation_id="offline-schema-check",
        source_record_id="offline-schema-check",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp=None,
        observation_text="Je cherche une option.",
    )
    payload = build_demand_boundary_openai_payload(
        request,
        DemandBoundaryOpenAIConfig(model="gpt-5.6-luna"),
    )
    visible = provider_visible_input(payload)

    raw_input = json.dumps(visible, ensure_ascii=False, sort_keys=True)
    raw_schema = json.dumps(
        payload["text"]["format"]["schema"],
        ensure_ascii=False,
        sort_keys=True,
    )

    for token in (
        "allowed_components",
        "allowed_relations",
        "proposed_components",
        "proposed_relations",
        "market_id",
        "profile_id",
        "CAR",
        "BARRIER",
        "SIDE_DOOR",
        "REAR_SEAT",
        "SEAT_BELT",
    ):
        assert token not in raw_input
        assert token not in raw_schema

    assert payload["store"] is False
    assert "tools" not in payload
