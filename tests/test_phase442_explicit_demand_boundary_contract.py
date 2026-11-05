from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "semantic_provider" / "phase442_explicit_demand_boundary.json"
EXPECTED_SUITE_SHA256 = "16a2d90fc93d8c9f9023481e758493a5e6a5aa20dc1fe3d13b9e706dd3d2e391"
EXPECTED_VERSION = "PHASE4_4_2_EXPLICIT_DEMAND_BOUNDARY_V1"


def _load():
    raw = FIXTURE.read_bytes()
    payload = json.loads(raw.decode("utf-8"))
    return raw, payload


def test_phase442_regression_fixture_is_frozen_and_well_formed():
    import hashlib
    raw, payload = _load()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SUITE_SHA256
    assert payload["suite_version"] == EXPECTED_VERSION
    assert payload["contract_version"] == EXPECTED_VERSION
    assert payload["frozen_before_provider_hardening"] is True
    assert payload["historical_artifacts_mutation"] is False

    cases = payload["cases"]
    assert len(cases) == 22
    ids = [c["case_id"] for c in cases]
    assert len(ids) == len(set(ids))

    decisions = Counter(c["expected_decision"] for c in cases)
    assert decisions == {"PROPOSAL": 10, "NO_PROPOSAL": 12}


def test_phase442_historical_anchors_are_frozen():
    _, payload = _load()
    by_id = {c["case_id"]: c for c in payload["cases"]}

    assert by_id["HIST_01_REAR_WINDOW_COMPATIBILITY"]["expected_decision"] == "PROPOSAL"
    assert by_id["HIST_02_CAT_PLANNED"]["expected_decision"] == "PROPOSAL"

    fp = by_id["HIST_03_CAGE_RECOMMENDATION"]
    assert fp["expected_decision"] == "NO_PROPOSAL"
    assert fp["expected_abstention_reason"] == "NO_EXPLICIT_DEMAND"


def test_phase442_minimal_pairs_have_opposite_decisions():
    _, payload = _load()
    pairs = {}
    for case in payload["cases"]:
        pair_id = case.get("pair_id")
        if pair_id:
            pairs.setdefault(pair_id, []).append(case)

    assert len(pairs) == 8
    for pair_id, members in pairs.items():
        assert len(members) == 2, pair_id
        assert {m["expected_decision"] for m in members} == {"PROPOSAL", "NO_PROPOSAL"}, pair_id


def test_phase442_negative_boundary_cases_have_abstention_reason():
    _, payload = _load()
    negatives = [c for c in payload["cases"] if c["expected_decision"] == "NO_PROPOSAL"]
    assert negatives
    assert all(c.get("expected_abstention_reason") for c in negatives)


def test_phase442_authority_remains_shadow_only():
    _, payload = _load()
    authority = payload["authority"]
    assert authority == {
        "shadow_only": True,
        "kernel_mutation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
        "automatic_promotion": False,
    }
    assert payload["acceptance"]["full_corpus_automatic_progression"] is False
