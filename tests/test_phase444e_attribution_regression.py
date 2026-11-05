from __future__ import annotations

import hashlib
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
EXPECTED_SHA = "572146ba70c43c11da292653c30a5fb06f4c49d15ce43006a6079ecefc801b88"


def _load():
    raw = FIXTURE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHA
    return json.loads(raw.decode("utf-8"))


def test_attribution_regression_counts_and_role():
    d = _load()
    assert d["suite_version"] == "PHASE4_4_4_E_ATTRIBUTION_REGRESSION_V1"
    assert d["scientific_role"] == "TARGETED_REGRESSION_NOT_HOLDOUT"
    assert d["strict_gate"] == "decision_only"
    assert d["signal_subtype_scored"] is False
    assert d["abstention_reason_scored"] is False

    cases = d["cases"]
    assert len(cases) == 20
    assert sum(c["expected_decision"] == "PROPOSAL" for c in cases) == 10
    assert sum(c["expected_decision"] == "NO_PROPOSAL" for c in cases) == 10
    assert len({c["pair_id"] for c in cases}) == 10


def test_historical_false_positive_is_frozen_as_negative():
    d = _load()
    by_id = {c["case_id"]: c for c in d["cases"]}
    c = by_id["ATTR_HIST_JULIE_NEG"]
    assert c["text"] == "Julie voudrait une vue calendrier pour ses tâches."
    assert c["expected_decision"] == "NO_PROPOSAL"
    assert c["attribution_class"] == "THIRD_PERSON_ONLY"


def test_every_pair_contains_one_positive_and_one_negative():
    d = _load()
    pairs = {}
    for c in d["cases"]:
        pairs.setdefault(c["pair_id"], []).append(c["expected_decision"])
    for values in pairs.values():
        assert sorted(values) == ["NO_PROPOSAL", "PROPOSAL"]


def test_expected_labels_and_attribution_metadata_do_not_leak_to_provider():
    d = _load()
    for case in d["cases"]:
        req = build_boundary_request(
            observation_id=case["case_id"],
            source_record_id=f"attr:{case['case_id']}",
            source_type="COMMUNITY_CONVERSATION",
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
        assert "attribution_class" not in raw
        assert case["pair_id"] not in raw
        assert "allowed_components" not in raw
        assert "allowed_relations" not in raw
