from __future__ import annotations

import hashlib
import json
from pathlib import Path

from opportunity_engine.demand_boundary import build_boundary_request
from opportunity_engine.demand_boundary_openai import (
    DemandBoundaryOpenAIConfig,
    build_demand_boundary_openai_payload,
)
from opportunity_engine.ontology_mapping import OntologyMappingResult

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "tests/fixtures/semantic_provider/phase444_decoupled_architecture.json"
EXPECTED_SHA = "3a29e19ac9a1219b42a0682ef34753917cb74c534d5d2bd42342a8e27d50a2ad"


def test_parallel_implementation_matches_frozen_architecture_contract():
    assert hashlib.sha256(CONTRACT.read_bytes()).hexdigest() == EXPECTED_SHA
    d = json.loads(CONTRACT.read_text(encoding="utf-8"))

    req = build_boundary_request(
        observation_id="o",
        source_record_id="s",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp=None,
        observation_text="Je veux une option.",
    )
    payload = build_demand_boundary_openai_payload(
        req,
        DemandBoundaryOpenAIConfig(model="gpt-5.6-luna"),
    )
    raw = json.dumps(payload, ensure_ascii=False)

    assert d["stage_a_demand_boundary"]["provider_visible_domain_ontology"] is False
    assert "allowed_components" not in raw
    assert "allowed_relations" not in raw
    assert "proposed_components" not in raw
    assert "proposed_relations" not in raw

    assert d["stage_b_ontology_mapping"]["unmapped_demand_must_be_preserved"] is True
    assert OntologyMappingResult.unmapped("x").mapping_status == "UNMAPPED"
