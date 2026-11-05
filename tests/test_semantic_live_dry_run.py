from __future__ import annotations

import json
from pathlib import Path

import pytest

from opportunity_engine.semantic_dry_run import build_dry_run_plan, dry_run_plan_sha256
from opportunity_engine.semantic_live_dry_run import (
    SemanticLiveDryRunError,
    execute_live_shadow_dry_run,
)
from opportunity_engine.semantic_provider import (
    PROVIDER_STATUS_NO_PROPOSAL,
    PROVIDER_STATUS_PROPOSAL,
    ProviderBudget,
    ProviderResult,
    ProviderUsage,
    SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
)

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "market_profiles" / "FR_DOG_CAR_TRAVEL_ACCESSORIES_v1.1.0.json"
MARKET = "FR_DOG_CAR_TRAVEL_ACCESSORIES"


def _imports(tmp_path: Path) -> Path:
    root = tmp_path / "imports"
    root.mkdir()
    specs = {
        "search.json": "SEARCH_TREND",
        "marketplace.json": "MARKETPLACE_COMMERCE",
        "community.json": "COMMUNITY_CONVERSATION",
    }
    for filename, family in specs.items():
        rows = []
        for i in range(10):
            text = f"Je ne trouve pas une rampe adaptée pour mon chien en voiture {family} {i}"
            rows.append({
                "content": text,
                "captured_at": "2026-09-13T00:00:00Z",
                "published_at": "2026-09-12T00:00:00Z",
                "provenance": {
                    "market_id": MARKET,
                    "source_record_id": f"{family.lower()}:{i}",
                },
            })
        (root / filename).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return root


def _plan(tmp_path: Path, imports: Path, *, sample_size: int = 30, replay_size: int = 5) -> Path:
    plan = build_dry_run_plan(
        imports_root=imports,
        market_id=MARKET,
        sample_size=sample_size,
        replay_sample_size=replay_size,
    )
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({
        "status": "DRY_RUN_PLAN_READY",
        "plan_sha256": dry_run_plan_sha256(plan),
        "plan": plan,
    }), encoding="utf-8")
    return path


def _proposal(request):
    text = request.observation_text
    return {
        "exact_source_span": text,
        "exact_source_span_start": 0,
        "exact_source_span_end": len(text),
        "proposed_signal_type": request.allowed_signal_types[0],
        "proposed_components": [],
        "proposed_relations": [],
        "semantic_rationale": "Explicit source-bound demand wording.",
        "language": "fr",
        "diagnostic_confidence": 0.8,
    }


class StableProvider:
    provider_name = "FAKE_STABLE"
    model_name = "fake"
    model_version = "1"

    def execute(self, request):
        is_community = request.source_type == "COMMUNITY_CONVERSATION"
        return ProviderResult(
            schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
            request_id=request.request_id,
            provider_name=self.provider_name,
            model_name=self.model_name,
            model_version=self.model_version,
            status=PROVIDER_STATUS_PROPOSAL if is_community else PROVIDER_STATUS_NO_PROPOSAL,
            proposal=_proposal(request) if is_community else None,
            raw_response_sha256="a" * 64,
            usage=ProviderUsage(input_tokens=100, output_tokens=20, total_tokens=120, estimated_cost=0.0001),
            latency_ms=10,
        )


class FlakyReplayProvider:
    provider_name = "FAKE_FLAKY"
    model_name = "fake"
    model_version = "1"

    def __init__(self):
        self.counts = {}

    def execute(self, request):
        count = self.counts.get(request.request_id, 0) + 1
        self.counts[request.request_id] = count
        proposal = _proposal(request) if count > 1 else None
        return ProviderResult(
            schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
            request_id=request.request_id,
            provider_name=self.provider_name,
            model_name=self.model_name,
            model_version=self.model_version,
            status=PROVIDER_STATUS_PROPOSAL if proposal else PROVIDER_STATUS_NO_PROPOSAL,
            proposal=proposal,
            raw_response_sha256="b" * 64,
            usage=ProviderUsage(input_tokens=100, output_tokens=20, total_tokens=120, estimated_cost=0.0001),
            latency_ms=10,
        )


def _budget():
    return ProviderBudget(
        max_requests=35,
        max_input_characters=1_000_000,
        max_output_characters=1_000_000,
        max_total_tokens=100_000,
        max_estimated_cost=1.0,
    )


def test_phase43_stable_30_plus_5_passes_and_stops_for_review(tmp_path):
    imports = _imports(tmp_path)
    plan = _plan(tmp_path, imports)
    result = execute_live_shadow_dry_run(
        project_root=tmp_path,
        market_id=MARKET,
        plan_path=plan,
        imports_root=imports,
        profile_path=PROFILE,
        provider=StableProvider(),
        budget=_budget(),
        output_root=tmp_path / "runs",
        run_id="stable",
    )
    manifest = result["manifest"]
    assert manifest["primary_requests"] == 30
    assert manifest["replay_requests"] == 5
    assert manifest["provider_requests"] == 35
    assert manifest["status"] == "DRY_RUN_PASS_REVIEW_REQUIRED"
    assert manifest["gate"]["human_review_required"] is True
    assert manifest["gate"]["automatic_batch_100_progression"] is False
    assert manifest["replay_stability"]["replay_status_match_rate"] == 1.0
    assert manifest["replay_stability"]["replay_semantic_match_rate"] == 1.0
    assert manifest["authority_guard_hashes_unchanged"] is True
    assert (tmp_path / "runs" / MARKET / "stable" / "records.json").exists()
    assert (tmp_path / "runs" / MARKET / "stable" / "replay_pairs.json").exists()


def test_phase43_replay_instability_fails_gate_but_does_not_progress(tmp_path):
    imports = _imports(tmp_path)
    plan = _plan(tmp_path, imports)
    result = execute_live_shadow_dry_run(
        project_root=tmp_path,
        market_id=MARKET,
        plan_path=plan,
        imports_root=imports,
        profile_path=PROFILE,
        provider=FlakyReplayProvider(),
        budget=_budget(),
        output_root=tmp_path / "runs",
        run_id="flaky",
    )
    manifest = result["manifest"]
    assert manifest["status"] == "DRY_RUN_FAIL_REVIEW_REQUIRED"
    assert manifest["replay_stability"]["replay_status_match_rate"] == 0.0
    assert manifest["replay_stability"]["replay_semantic_match_rate"] == 0.0
    assert manifest["gate"]["automatic_batch_100_progression"] is False
    assert manifest["gate"]["automatic_full_corpus_progression"] is False


def test_phase43_refuses_plan_that_is_not_exactly_30_plus_5(tmp_path):
    imports = _imports(tmp_path)
    plan = _plan(tmp_path, imports, sample_size=29, replay_size=5)
    with pytest.raises(SemanticLiveDryRunError, match="exactly 30"):
        execute_live_shadow_dry_run(
            project_root=tmp_path,
            market_id=MARKET,
            plan_path=plan,
            imports_root=imports,
            profile_path=PROFILE,
            provider=StableProvider(),
            budget=_budget(),
            output_root=tmp_path / "runs",
        )


def test_phase43_no_proposals_make_proposal_only_gates_not_applicable_but_pass(tmp_path):
    imports = _imports(tmp_path)
    plan = _plan(tmp_path, imports)

    class NoProposalProvider(StableProvider):
        def execute(self, request):
            return ProviderResult(
                schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
                request_id=request.request_id,
                provider_name=self.provider_name,
                model_name=self.model_name,
                model_version=self.model_version,
                status=PROVIDER_STATUS_NO_PROPOSAL,
                proposal=None,
                raw_response_sha256="c" * 64,
                usage=ProviderUsage(input_tokens=100, output_tokens=10, total_tokens=110, estimated_cost=0.0001),
                latency_ms=10,
            )

    result = execute_live_shadow_dry_run(
        project_root=tmp_path,
        market_id=MARKET,
        plan_path=plan,
        imports_root=imports,
        profile_path=PROFILE,
        provider=NoProposalProvider(),
        budget=_budget(),
        output_root=tmp_path / "runs",
        run_id="none",
    )
    checks = result["manifest"]["gate"]["checks"]
    assert checks["validator_acceptance_rate"]["status"] == "NOT_APPLICABLE"
    assert checks["missing_support_rate"]["status"] == "NOT_APPLICABLE"
    assert checks["unsupported_assertion_rate"]["status"] == "NOT_APPLICABLE"
    assert result["manifest"]["status"] == "DRY_RUN_PASS_REVIEW_REQUIRED"
