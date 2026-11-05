from __future__ import annotations

import hashlib

import pytest

import opportunity_engine.semantic_live_dry_run as phase43
import opportunity_engine.semantic_batch100 as phase44
from run_semantic_provider_batch100 import (
    EXPECTED_AUTHORITY,
    EXPECTED_BUDGET,
    EXPECTED_CORPUS_BY_FAMILY,
    EXPECTED_PLAN_VERSION,
    EXPECTED_PRIMARY_BY_FAMILY,
    EXPECTED_REPLAY_BY_FAMILY,
    Phase44ConfigurationError,
    _canonical_plan_sha,
    _compatibility_plan_document,
    _validate_plan_document,
)


MARKET = "FR_DOG_CAR_TRAVEL_ACCESSORIES"


def _items(counts):
    out = []
    i = 0
    for family, count in counts.items():
        for _ in range(count):
            record_id = f"{family}:{i}"
            out.append(
                {
                    "source_family": family,
                    "source_record_id": record_id,
                    "content_sha256": hashlib.sha256(record_id.encode()).hexdigest(),
                }
            )
            i += 1
    return out


def _document():
    primary = _items(EXPECTED_PRIMARY_BY_FAMILY)
    replay = []
    for family, count in EXPECTED_REPLAY_BY_FAMILY.items():
        replay.extend(
            [x for x in primary if x["source_family"] == family][:count]
        )

    plan = {
        "plan_version": EXPECTED_PLAN_VERSION,
        "market_id": MARKET,
        "source_plan": "semantic_provider_plans/x/phase4_1_plan.json",
        "source_plan_sha256": "a" * 64,
        "continuity": {
            "base_primary_preserved": 30,
            "base_replay_preserved": 5,
            "primary_is_strict_superset_of_phase4_3": True,
            "replay_is_strict_superset_of_phase4_3": True,
        },
        "corpus": {
            "total_observations": 539,
            "by_source_family": EXPECTED_CORPUS_BY_FAMILY,
        },
        "sample": {
            "selected": 100,
            "target_by_source_family": EXPECTED_PRIMARY_BY_FAMILY,
            "items": primary,
        },
        "replay_stability_sample": {
            "selected": 10,
            "target_by_source_family": EXPECTED_REPLAY_BY_FAMILY,
            "items": replay,
        },
        "frozen_gates": dict(phase44.DEFAULT_GATES),
        "frozen_budget": EXPECTED_BUDGET,
        "human_review_policy": {
            "required": True,
            "automatic_progression_after_batch": False,
        },
        "authority": EXPECTED_AUTHORITY,
        "execution": {
            "provider_requests_planned": 110,
            "historical_artifacts_mutation": False,
            "mandatory_stop_after_run": "HUMAN_REVIEW_BEFORE_ANY_FULL_CORPUS_RUN",
            "network_access": "EXPLICIT_PROVIDER_ONLY_AT_EXECUTION",
            "credential_access": "PROCESS_ENVIRONMENT_ONLY_AT_EXECUTION",
        },
    }
    return {"plan": plan, "plan_sha256": _canonical_plan_sha(plan)}


def test_phase44_is_dedicated_and_does_not_change_phase43_constants():
    assert phase43.PRIMARY_SAMPLE_SIZE == 30
    assert phase43.REPLAY_SAMPLE_SIZE == 5
    assert phase44.PRIMARY_SAMPLE_SIZE == 100
    assert phase44.REPLAY_SAMPLE_SIZE == 10
    assert phase44.LIVE_DRY_RUN_PROTOCOL_VERSION == "SEMANTIC_PROVIDER_BATCH100_V1"


def test_frozen_plan_contract_accepts_exact_batch100():
    doc = _document()
    plan, sha = _validate_plan_document(doc, market_id=MARKET)
    assert sha == doc["plan_sha256"]
    assert plan["sample"]["selected"] == 100
    assert plan["replay_stability_sample"]["selected"] == 10


def test_tampered_canonical_plan_hash_is_rejected():
    doc = _document()
    doc["plan"]["frozen_budget"] = dict(doc["plan"]["frozen_budget"])
    doc["plan"]["frozen_budget"]["max_requests"] = 111
    with pytest.raises(Phase44ConfigurationError, match="canonical plan SHA mismatch"):
        _validate_plan_document(doc, market_id=MARKET)


def test_rehashed_but_changed_budget_is_still_rejected():
    doc = _document()
    doc["plan"]["frozen_budget"] = dict(doc["plan"]["frozen_budget"])
    doc["plan"]["frozen_budget"]["max_requests"] = 111
    doc["plan_sha256"] = _canonical_plan_sha(doc["plan"])
    with pytest.raises(Phase44ConfigurationError, match="frozen budget changed"):
        _validate_plan_document(doc, market_id=MARKET)


def test_compatibility_wrapper_preserves_frozen_plan_hash():
    doc = _document()
    wrapper = _compatibility_plan_document(doc["plan"], doc["plan_sha256"])
    assert wrapper["status"] == "DRY_RUN_PLAN_READY"
    assert wrapper["plan_sha256"] == doc["plan_sha256"]
    assert _canonical_plan_sha(wrapper["plan"]) == doc["plan_sha256"]
