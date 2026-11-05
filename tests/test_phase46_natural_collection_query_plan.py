from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "tests/fixtures/semantic_provider/phase46_natural_collection_query_plan.json"
EXPECTED_SHA = "996703cc9879914e8133a6badb51f06b0df222b15db2ff7080051f537caa0351"


def _load():
    raw = PLAN.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHA
    return json.loads(raw.decode("utf-8"))


def test_selected_platforms_and_primary_queries_are_frozen():
    d = _load()
    assert d["selected_platforms"] == ["HACKER_NEWS", "GITHUB", "REDDIT"]
    assert [q["query"] for q in d["primary_queries"]] == [
        "email", "calendar", "browser", "music", "shopping", "maps"
    ]
    assert d["query_design"]["demand_keywords_forbidden_in_primary"] is True
    assert d["query_design"]["model_generated_queries_forbidden"] is True
    assert d["query_design"]["same_queries_on_all_platforms"] is True


def test_collection_quotas_are_fixed_before_network():
    d = _load()
    q = d["collection_quota"]
    assert q["requested_records_per_query_per_platform"] == 30
    assert q["maximum_raw_records_per_platform"] == 180
    assert q["maximum_raw_records_total"] == 540
    assert q["all_queries_attempted_once"] is True
    assert q["early_stop_based_on_semantic_content_forbidden"] is True


def test_primary_sampling_is_deterministic_and_capped():
    d = _load()
    s = d["primary_sampling"]
    assert s["sample_size"] == 120
    assert s["maximum_records_single_platform"] == 60
    assert s["minimum_platforms"] == 3
    assert s["semantic_score_used"] is False
    assert s["provider_output_used"] is False
    assert s["gold_label_used"] is False
    assert s["demand_keyword_used"] is False
    assert s["failure_if_less_than_120_eligible_records"] is True


def test_enrichment_is_preregistered_and_contingent():
    d = _load()
    e = d["contingent_enrichment"]
    assert e["enabled_only_if_primary_gold_positive_count_below"] == 20
    assert e["maximum_additional_records"] == 60
    assert e["maximum_additional_records_per_platform"] == 20
    assert e["reported_separately_from_primary"] is True
    assert e["provider_execution_before_enrichment_gold_freeze_allowed"] is False
    assert e["prompt_retuning_allowed"] is False
    assert len(e["queries"]) == 6


def test_provenance_and_authority_constraints_are_frozen():
    d = _load()
    assert d["required_provenance_fields"] == [
        "intent_id", "query_id", "query", "platform", "collection_run_id", "collected_at"
    ]
    c = d["collection_execution_constraints"]
    assert c["network_container_required"] == "cognitive-net"
    assert c["credentials_from_process_environment_only"] is True
    assert c["credential_values_must_not_be_logged"] is True
    assert c["no_kernel_mutation"] is True
    assert c["no_evidence_creation"] is True
    assert c["no_decision_creation"] is True
    assert c["no_opportunity_creation"] is True
