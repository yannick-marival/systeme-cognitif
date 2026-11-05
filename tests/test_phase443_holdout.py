from __future__ import annotations

import json
from pathlib import Path

from opportunity_engine.semantic_phase443_holdout import (
    EXPECTED_CASES,
    EXPECTED_NEGATIVES,
    EXPECTED_POSITIVES,
    HOLDOUT_SUITE_VERSION,
    build_request,
    load_fixture,
    load_freeze,
    source_type_for_case,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "semantic_provider" / "phase443_unseen_holdout.json"
FREEZE = ROOT / "tests" / "fixtures" / "semantic_provider" / "phase443_holdout_freeze.json"


def test_phase443_holdout_counts_and_domains_are_frozen():
    freeze = load_freeze(FREEZE)
    suite = load_fixture(FIXTURE, freeze["fixture_sha256"])
    assert suite["suite_version"] == HOLDOUT_SUITE_VERSION
    assert len(suite["cases"]) == EXPECTED_CASES == 36
    assert sum(c["expected_decision"] == "PROPOSAL" for c in suite["cases"]) == EXPECTED_POSITIVES == 18
    assert sum(c["expected_decision"] == "NO_PROPOSAL" for c in suite["cases"]) == EXPECTED_NEGATIVES == 18
    assert len({c["domain"] for c in suite["cases"]}) == 9


def test_phase443_expected_labels_do_not_leak_into_request_contract():
    freeze = load_freeze(FREEZE)
    suite = load_fixture(FIXTURE, freeze["fixture_sha256"])
    for case in suite["cases"]:
        request = build_request(suite, case)
        visible = json.dumps(request.prompt_contract, ensure_ascii=False, sort_keys=True)
        assert "expected_decision" not in visible
        assert "NO_PROPOSAL" not in visible
        assert "PROPOSAL" not in visible
        assert case["text"] == request.observation_text


def test_phase443_surface_controls_are_frozen():
    freeze = load_freeze(FREEZE)
    suite = load_fixture(FIXTURE, freeze["fixture_sha256"])
    by_id = {c["case_id"]: c for c in suite["cases"]}
    assert source_type_for_case(by_id["H443_PHONE_04_NEG"]) == "SEARCH_TREND"
    assert by_id["H443_PHONE_04_NEG"]["expected_abstention_reason"] == "METRIC_ONLY"
    assert source_type_for_case(by_id["H443_SHIP_03_NEG"]) == "MARKETPLACE_COMMERCE"
    assert by_id["H443_SHIP_03_NEG"]["expected_abstention_reason"] == "LISTING_ONLY"
    assert by_id["H443_SHIP_04_NEG"]["expected_abstention_reason"] == "PROMOTIONAL"


def test_phase443_freeze_records_provider_before_execution():
    freeze = load_freeze(FREEZE)
    assert freeze["freeze_version"] == "PHASE4_4_3_HOLDOUT_FREEZE_V1"
    assert freeze["provider_execution_occurred"] is False
    assert freeze["prompt_modification_after_freeze_allowed"] is False
    assert len(freeze["provider_sha256"]) == 64
    assert len(freeze["fixture_sha256"]) == 64
