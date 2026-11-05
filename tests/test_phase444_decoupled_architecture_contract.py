from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "tests" / "fixtures" / "semantic_provider" / "phase444_decoupled_architecture.json"
EXPECTED_SHA = "3a29e19ac9a1219b42a0682ef34753917cb74c534d5d2bd42342a8e27d50a2ad"


def _load():
    raw = CONTRACT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHA
    return json.loads(raw.decode("utf-8"))


def test_phase444_contract_identity_and_pipeline():
    d = _load()
    assert d["contract_version"] == "PHASE4_4_4_DECOUPLED_DEMAND_ONTOLOGY_ARCHITECTURE_V1"
    assert d["status"] == "FROZEN_BEFORE_IMPLEMENTATION"
    assert d["pipeline"] == [
        "OBSERVATION",
        "DEMAND_BOUNDARY",
        "ONTOLOGY_MAPPING",
        "DETERMINISTIC_VALIDATION",
        "SHADOW_STORAGE",
    ]


def test_stage_a_is_ontology_free():
    d = _load()["stage_a_demand_boundary"]
    assert d["provider_visible_domain_ontology"] is False
    assert d["provider_visible_allowed_components"] is False
    assert d["provider_visible_allowed_relations"] is False
    assert "proposed_components" in d["must_not_output"]
    assert "proposed_relations" in d["must_not_output"]
    fields = set(d["outputs"]["proposal_fields"])
    assert "proposed_components" not in fields
    assert "proposed_relations" not in fields


def test_stage_b_cannot_erase_demand():
    d = _load()["stage_b_ontology_mapping"]
    assert d["invoked_only_when"] == "STAGE_A_DECISION_IS_PROPOSAL"
    assert d["cannot_change_stage_a_decision"] is True
    assert d["unmapped_demand_must_be_preserved"] is True
    assert "UNMAPPED" in d["outputs"]["mapping_status"]


def test_shadow_authority_remains_frozen():
    d = _load()["shadow_storage"]
    assert d["store_stage_a_even_if_stage_b_unmapped"] is True
    assert d["kernel_mutation"] is False
    assert d["evidence_creation"] is False
    assert d["decision_creation"] is False
    assert d["opportunity_creation"] is False
    assert d["automatic_promotion"] is False


def test_parallel_migration_requires_fresh_holdout():
    d = _load()
    assert d["compatibility"]["legacy_semantic_provider_kept_unchanged_during_parallel_implementation"] is True
    assert d["compatibility"]["historical_artifacts_immutable"] is True
    a = d["acceptance_before_replacing_legacy_path"]
    assert a["frozen_22_regression_decisions_preserved"] == "22/22"
    assert a["phase443_ablation_diagnostic_replay_preserved"] == "36/36"
    assert a["fresh_holdout_required_before_generalization_claim"] is True
