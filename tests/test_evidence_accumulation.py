from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

import pytest

from opportunity_engine.evidence_accumulation import (
    ACCUMULATING,
    EVIDENCE_CLUSTER_SCHEMA_VERSION,
    FUSION_PROTOCOL_VERSION,
    INVESTIGATION_READY,
    EvidenceAccumulationError,
    accumulate_proposals,
    canonical_configuration,
    configuration_signature,
    run_accumulation,
)
from opportunity_engine.semantic_shadow import FakeProvider, run_shadow
from reliability.contracts import ContractViolation, validate_evidence_accumulation_artifact


ROOT = Path(__file__).resolve().parents[1]
SHADOW_FIXTURES = ROOT / "tests" / "fixtures" / "semantic_shadow"


@pytest.fixture
def phase2_semantic_run(tmp_path):
    """Regenerate the phase-2 offline demo shadow run from versioned fixtures.

    The previous on-disk run (semantic_shadow_runs/GENERIC_PHASE2_FIXTURE_MARKET/
    .../phase2_offline_demo_20260913T002000Z, git-ignored) was lost on
    2026-11-21. It was produced offline by the FAKE provider from these same
    fixtures, so it is rebuilt here in tmp_path instead of read from the repo.
    """
    result = run_shadow(
        project_root=ROOT,
        market_id="GENERIC_PHASE2_FIXTURE_MARKET",
        source_run=SHADOW_FIXTURES / "phase2_demo_source_run",
        profile_path=SHADOW_FIXTURES / "generic_market_profile.json",
        provider=FakeProvider.from_path(SHADOW_FIXTURES / "fake_plan.json"),
        output_root=tmp_path / "semantic_shadow_runs",
        shadow_run_id="phase2_offline_demo_fixture",
    )
    return Path(result["output_dir"])


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _fixture(count: int = 5, *, authors=True, containers=True, families=True, span_days=8):
    proposals = []
    observations = {}
    sources = {}
    start = datetime(2026, 9, 1, tzinfo=timezone.utc)
    for i in range(count):
        pid = f"p{i}"
        oid = f"o{i}"
        sid = f"s{i}"
        source_record = f"record:{i}"
        family = "COMMUNITY_CONVERSATION" if (not families or i < 3) else "SEARCH_TREND"
        observed = start + timedelta(days=(span_days * i / max(count - 1, 1)))
        provenance = {
            "source_record_id": source_record,
            "sensor_family": family,
        }
        if authors:
            provenance["author_id"] = f"author-{min(i, 3)}"
        if containers:
            provenance["container_id"] = f"container-{min(i // 2, 2)}"
        text = f"source text {i}"
        proposals.append({
            "proposal_id": pid,
            "schema_version": "1.0.0",
            "market_id": "MARKET",
            "profile_id": "PROFILE",
            "profile_version": "1.0.0",
            "profile_sha256": "profile-sha",
            "observation_id": oid,
            "source_id": sid,
            "source_record_id": source_record,
            "source_type": family,
            "source_timestamp": observed.isoformat(),
            "exact_source_span": text,
            "exact_source_span_sha256": _sha(text),
            "proposed_signal_type": "UNMET_REQUEST",
            "proposed_components": ["PRODUCT", "PORTABLE"],
            "proposed_relations": ["FOR_TRAVEL"],
            "validation_status": "VALID_SHADOW_PROPOSAL",
        })
        observations[oid] = {
            "id": oid,
            "source_id": sid,
            "published_at": observed.isoformat(),
            "provenance": provenance,
        }
        sources[sid] = {"id": sid, "canonical_locator": f"fixture://{i}"}
    return proposals, observations, sources


def _accumulate(**kwargs):
    proposals, observations, sources = _fixture(**kwargs)
    return accumulate_proposals(proposals, observations=observations, sources=sources)


def test_protocol_versions_are_frozen():
    assert EVIDENCE_CLUSTER_SCHEMA_VERSION == "1.0.0"
    assert FUSION_PROTOCOL_VERSION == "1.0.0"


def test_canonical_configuration_is_order_invariant():
    proposals, *_ = _fixture(1)
    a = proposals[0]
    b = deepcopy(a)
    b["proposed_components"] = ["PORTABLE", "PRODUCT"]
    b["proposed_relations"] = ["FOR_TRAVEL", "FOR_TRAVEL"]
    assert canonical_configuration(a) == canonical_configuration(b)
    assert configuration_signature(a) == configuration_signature(b)


def test_minimum_frozen_thresholds_produce_investigation_ready():
    result = _accumulate()
    assert len(result["clusters"]) == 1
    cluster = result["clusters"][0]
    assert cluster.status == INVESTIGATION_READY
    assert all(cluster.gate_checks.values())
    assert cluster.metrics.valid_proposals == 5
    assert cluster.metrics.distinct_authors == 4
    assert cluster.metrics.distinct_containers == 3
    assert cluster.metrics.independent_source_families == 2
    assert cluster.metrics.observation_span_days == 8
    assert len(result["investigation_question_proposals"]) == 1


@pytest.mark.parametrize(
    ("fixture_kwargs", "failed_check"),
    [
        ({"count": 4}, "min_valid_proposals"),
        ({"authors": False}, "min_distinct_authors"),
        ({"containers": False}, "min_distinct_containers"),
        ({"families": False}, "min_independent_source_families"),
        ({"span_days": 6}, "min_observation_span_days"),
    ],
)
def test_each_threshold_blocks_readiness(fixture_kwargs, failed_check):
    result = _accumulate(**fixture_kwargs)
    cluster = result["clusters"][0]
    assert cluster.status == ACCUMULATING
    assert cluster.gate_checks[failed_check] is False
    assert result["investigation_question_proposals"] == []


def test_missing_author_identity_is_never_invented_from_source_or_platform():
    proposals, observations, sources = _fixture(authors=False)
    for source in sources.values():
        source["publisher"] = "display-name-must-not-count"
        source["platform"] = "youtube"
    result = accumulate_proposals(proposals, observations=observations, sources=sources)
    cluster = result["clusters"][0]
    assert cluster.author_ids == ()
    assert cluster.metrics.distinct_authors == 0
    assert cluster.status == ACCUMULATING


def test_youtube_video_id_counts_as_container_but_comment_thread_is_not_fallback():
    proposals, observations, sources = _fixture(1, authors=False, containers=False)
    observations["o0"]["provenance"]["video_id"] = "video-1"
    observations["o0"]["provenance"]["comment_thread_id"] = "comment-specific-thread"
    result = accumulate_proposals(proposals, observations=observations, sources=sources)
    cluster = result["clusters"][0]
    assert cluster.container_ids == ("video_id:video-1",)


def test_comment_thread_id_alone_does_not_fake_container_diversity():
    proposals, observations, sources = _fixture(5, containers=False)
    for i in range(5):
        observations[f"o{i}"]["provenance"]["comment_thread_id"] = f"comment-{i}"
    result = accumulate_proposals(proposals, observations=observations, sources=sources)
    assert result["clusters"][0].metrics.distinct_containers == 0


def test_invalid_semantic_proposals_are_never_accumulated():
    proposals, observations, sources = _fixture()
    proposals[0]["validation_status"] = "INVALID_COMPONENT"
    result = accumulate_proposals(proposals, observations=observations, sources=sources)
    assert result["clusters"][0].metrics.valid_proposals == 4
    assert result["input_counts"]["invalid_or_rejected_semantic_proposals"] == 1
    assert result["clusters"][0].status == ACCUMULATING


def test_strict_dedupe_rejects_repeated_proposal_id():
    proposals, observations, sources = _fixture()
    duplicate = deepcopy(proposals[0])
    proposals.append(duplicate)
    result = accumulate_proposals(proposals, observations=observations, sources=sources)
    assert result["input_counts"]["duplicates_rejected"] == 1
    assert result["clusters"][0].metrics.valid_proposals == 5


def test_strict_dedupe_rejects_same_content_configuration_across_sources():
    proposals, observations, sources = _fixture()
    proposals[1]["exact_source_span"] = proposals[0]["exact_source_span"]
    proposals[1]["exact_source_span_sha256"] = proposals[0]["exact_source_span_sha256"]
    result = accumulate_proposals(proposals, observations=observations, sources=sources)
    assert result["input_counts"]["duplicates_rejected"] == 1
    assert result["clusters"][0].metrics.valid_proposals == 4


def test_different_canonical_configuration_is_not_fused():
    proposals, observations, sources = _fixture()
    proposals[-1]["proposed_components"] = ["PRODUCT", "LARGE"]
    result = accumulate_proposals(proposals, observations=observations, sources=sources)
    assert len(result["clusters"]) == 2
    assert sorted(c.metrics.valid_proposals for c in result["clusters"]) == [1, 4]
    assert all(c.status == ACCUMULATING for c in result["clusters"])


def test_unresolved_critical_independent_contradiction_blocks_gate():
    proposals, observations, sources = _fixture()
    sig = configuration_signature(proposals[0])
    contradictions = [{
        "contradiction_id": "c1",
        "market_id": "MARKET",
        "configuration_signature": sig,
        "severity": "CRITICAL",
        "status": "UNRESOLVED",
        "source_record_id": "counter:1",
        "source_family": "MARKETPLACE_LISTING",
        "rationale": "independent counter-observation",
    }]
    result = accumulate_proposals(proposals, observations=observations, sources=sources, contradictions=contradictions)
    cluster = result["clusters"][0]
    assert cluster.metrics.unresolved_critical_independent_contradictions == 1
    assert cluster.gate_checks["zero_unresolved_critical_independent_contradictions"] is False
    assert cluster.status == ACCUMULATING


def test_resolved_critical_contradiction_does_not_block_gate():
    proposals, observations, sources = _fixture()
    contradictions = [{
        "contradiction_id": "c1",
        "market_id": "MARKET",
        "configuration_signature": configuration_signature(proposals[0]),
        "severity": "CRITICAL",
        "status": "RESOLVED",
        "source_record_id": "counter:1",
        "source_family": "MARKETPLACE_LISTING",
    }]
    result = accumulate_proposals(proposals, observations=observations, sources=sources, contradictions=contradictions)
    assert result["clusters"][0].status == INVESTIGATION_READY


def test_same_supporting_source_record_contradiction_is_not_independent():
    proposals, observations, sources = _fixture()
    contradictions = [{
        "contradiction_id": "c1",
        "market_id": "MARKET",
        "configuration_signature": configuration_signature(proposals[0]),
        "severity": "CRITICAL",
        "status": "UNRESOLVED",
        "source_record_id": proposals[0]["source_record_id"],
        "source_family": proposals[0]["source_type"],
    }]
    result = accumulate_proposals(proposals, observations=observations, sources=sources, contradictions=contradictions)
    cluster = result["clusters"][0]
    assert cluster.contradictions[0]["independent"] is False
    assert cluster.status == INVESTIGATION_READY


def test_critical_contradiction_with_unknown_independence_blocks_conservatively():
    proposals, observations, sources = _fixture()
    contradictions = [{
        "contradiction_id": "c1",
        "market_id": "MARKET",
        "configuration_signature": configuration_signature(proposals[0]),
        "severity": "CRITICAL",
        "status": "UNRESOLVED",
    }]
    result = accumulate_proposals(proposals, observations=observations, sources=sources, contradictions=contradictions)
    cluster = result["clusters"][0]
    assert cluster.contradictions[0]["independent"] is None
    assert cluster.status == ACCUMULATING


def test_lineage_mismatch_is_rejected_instead_of_repaired():
    proposals, observations, sources = _fixture(1)
    observations["o0"]["provenance"]["source_record_id"] = "different"
    with pytest.raises(EvidenceAccumulationError):
        accumulate_proposals(proposals, observations=observations, sources=sources)


def test_existing_phase2_fixture_remains_accumulating_and_creates_no_question(tmp_path, phase2_semantic_run):
    semantic_run = phase2_semantic_run
    source_run = SHADOW_FIXTURES / "phase2_demo_source_run"
    before_semantic = (semantic_run / "proposals.json").read_bytes()
    before_kernel = (source_run / "kernel-journal.json").read_bytes()
    result = run_accumulation(
        project_root=ROOT,
        semantic_run=semantic_run,
        source_run=source_run,
        output_root=tmp_path,
        accumulation_run_id="fixture-accumulation",
    )
    assert result["summary"]["clusters_total"] == 1
    assert result["summary"]["investigation_ready_clusters"] == 0
    assert result["summary"]["investigation_question_proposals"] == 0
    cluster = result["clusters"][0]
    assert cluster["metrics"]["distinct_authors"] == 0
    assert cluster["metrics"]["independent_source_families"] == 1
    assert before_semantic == (semantic_run / "proposals.json").read_bytes()
    assert before_kernel == (source_run / "kernel-journal.json").read_bytes()


def test_persisted_artifact_passes_additive_reliability_contract(tmp_path, phase2_semantic_run):
    semantic_run = phase2_semantic_run
    source_run = SHADOW_FIXTURES / "phase2_demo_source_run"
    result = run_accumulation(
        project_root=ROOT,
        semantic_run=semantic_run,
        source_run=source_run,
        output_root=tmp_path,
        accumulation_run_id="contract-check",
    )
    out = Path(result["output_dir"])
    loaded = [json.loads((out / name).read_text()) for name in (
        "manifest.json", "clusters.json", "investigation_question_proposals.json", "fusion_audit.json"
    )]
    validation = validate_evidence_accumulation_artifact(*loaded)
    assert validation["status"] == "PASS"
    assert validation["evidence_creation"] is False


def test_reliability_contract_rejects_truth_score_and_authority_leak():
    proposals, observations, sources = _fixture()
    result = accumulate_proposals(proposals, observations=observations, sources=sources)
    cluster = result["clusters"][0].as_dict()
    question = result["investigation_question_proposals"][0].as_dict()
    manifest = {
        "schema_version": 1,
        "evidence_cluster_schema_version": "1.0.0",
        "fusion_protocol_version": "1.0.0",
        "layer": "EVIDENCE_ACCUMULATION",
        "mode": "SHADOW_ONLY",
        "network_access": "NONE",
        "credential_io": "NOT_PERFORMED",
        "real_llm_access": "NOT_PERFORMED",
        "kernel_mutation": False,
        "engine_mutation": False,
        "demand_signal_creation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
        "global_truth_score": "NOT_COMPUTED",
        "majority_vote": "NOT_USED",
    }
    cluster["truth_score"] = 0.99
    with pytest.raises(ContractViolation):
        validate_evidence_accumulation_artifact(
            manifest,
            {"schema_version": 1, "clusters": [cluster]},
            {"schema_version": 1, "proposals": [question]},
            {"schema_version": 1},
        )


def test_reliability_contract_rejects_question_gate_bypass():
    proposals, observations, sources = _fixture(authors=False)
    result = accumulate_proposals(proposals, observations=observations, sources=sources)
    cluster = result["clusters"][0].as_dict()
    fake_question = {
        "proposal_id": "iqp_fake",
        "schema_version": "1.0.0",
        "authority": "QUESTION_PROPOSAL_ONLY",
        "cluster_id": cluster["cluster_id"],
        "market_id": "MARKET",
        "configuration_signature": cluster["configuration_signature"],
        "question": "Should not exist",
    }
    manifest = {
        "schema_version": 1,
        "evidence_cluster_schema_version": "1.0.0",
        "fusion_protocol_version": "1.0.0",
        "layer": "EVIDENCE_ACCUMULATION",
        "mode": "SHADOW_ONLY",
        "network_access": "NONE",
        "credential_io": "NOT_PERFORMED",
        "real_llm_access": "NOT_PERFORMED",
        "kernel_mutation": False,
        "engine_mutation": False,
        "demand_signal_creation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
        "global_truth_score": "NOT_COMPUTED",
        "majority_vote": "NOT_USED",
    }
    with pytest.raises(ContractViolation):
        validate_evidence_accumulation_artifact(
            manifest,
            {"schema_version": 1, "clusters": [cluster]},
            {"schema_version": 1, "proposals": [fake_question]},
            {"schema_version": 1},
        )
