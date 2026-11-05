from __future__ import annotations

import json
from pathlib import Path

from opportunity_engine.semantic_dry_run import build_dry_run_plan, dry_run_plan_sha256
from opportunity_engine.semantic_live_shadow import execute_live_shadow_smoke
from opportunity_engine.semantic_provider import (
    ProviderBudget,
    ProviderResult,
    ProviderUsage,
    SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
)

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "tests" / "fixtures" / "semantic_shadow" / "generic_market_profile.json"
MARKET = "GENERIC_PHASE2_FIXTURE_MARKET"


def _row(family: str, i: int, content: str) -> dict:
    return {
        "locator": f"fixture://{family}/{i}",
        "content": content,
        "captured_at": "2026-09-13T00:00:00Z",
        "published_at": "2026-09-12T00:00:00Z",
        "provenance": {
            "market_id": MARKET,
            "source_record_id": f"{family.lower()}:{i}",
        },
    }


def _imports(tmp_path: Path) -> Path:
    root = tmp_path / "imports"
    root.mkdir()
    rows = {
        "search.json": [_row("SEARCH_TREND", i, f'"2026-09-{i+1:02d}",10') for i in range(4)],
        "marketplace.json": [_row("MARKETPLACE_COMMERCE", i, f'{{"title":"portable product {i}"}}') for i in range(4)],
        "community.json": [_row("COMMUNITY_CONVERSATION", i, f"I need a portable product for travel {i}") for i in range(4)],
    }
    for name, payload in rows.items():
        (root / name).write_text(json.dumps(payload), encoding="utf-8")
    return root


def _plan(imports: Path, tmp_path: Path) -> Path:
    plan = build_dry_run_plan(imports_root=imports, market_id=MARKET, sample_size=6, replay_sample_size=2)
    envelope = {"status": "DRY_RUN_PLAN_READY", "plan_sha256": dry_run_plan_sha256(plan), "plan": plan}
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(envelope), encoding="utf-8")
    return path


class FixtureClient:
    provider_name = "FIXTURE_REAL_BOUNDARY"
    model_name = "fixture-model"
    model_version = "1"

    def execute(self, request):
        if request.source_type != "COMMUNITY_CONVERSATION":
            return ProviderResult(
                schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
                request_id=request.request_id,
                provider_name=self.provider_name,
                model_name=self.model_name,
                model_version=self.model_version,
                status="NO_PROPOSAL",
                proposal=None,
                raw_response_sha256="x",
                usage=ProviderUsage(input_tokens=20, output_tokens=5, total_tokens=25),
                latency_ms=1,
            )
        span = "need a portable product"
        start = request.observation_text.index(span)
        return ProviderResult(
            schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION,
            request_id=request.request_id,
            provider_name=self.provider_name,
            model_name=self.model_name,
            model_version=self.model_version,
            status="PROPOSAL",
            proposal={
                "exact_source_span": span,
                "exact_source_span_start": start,
                "exact_source_span_end": start + len(span),
                "proposed_signal_type": "UNMET_REQUEST",
                "proposed_components": ["PRODUCT", "PORTABLE"],
                "proposed_relations": ["FOR_TRAVEL"],
                "semantic_rationale": "Explicit demand wording.",
                "language": "en",
                "diagnostic_confidence": 0.8,
            },
            raw_response_sha256="y",
            usage=ProviderUsage(input_tokens=30, output_tokens=20, total_tokens=50),
            latency_ms=1,
        )


def test_live_shadow_smoke_uses_one_item_per_family_and_writes_shadow_only(tmp_path):
    imports = _imports(tmp_path)
    plan = _plan(imports, tmp_path)
    result = execute_live_shadow_smoke(
        project_root=ROOT,
        market_id=MARKET,
        plan_path=plan,
        imports_root=imports,
        profile_path=PROFILE,
        provider=FixtureClient(),
        budget=ProviderBudget(max_requests=3, max_total_tokens=1000),
        max_requests=3,
        output_root=tmp_path / "runs",
        run_id="fixture",
    )
    manifest = result["manifest"]
    assert manifest["status"] == "LIVE_SHADOW_SMOKE_COMPLETE"
    assert manifest["provider_requests"] == 3
    assert manifest["status_counts"] == {"NO_PROPOSAL": 2, "PROPOSAL": 1}
    assert manifest["validation_counts"] == {"NO_PROPOSAL": 2, "VALID_SHADOW_PROPOSAL": 1}
    assert manifest["authority"]["kernel_mutation"] is False
    assert manifest["authority"]["evidence_creation"] is False
    assert manifest["authority_guard_hashes_unchanged"] is True
    assert (Path(result["output_dir"]) / "records.json").exists()


def test_live_shadow_canonicalizes_unique_exact_span_offsets(tmp_path):
    imports = _imports(tmp_path)
    plan = _plan(imports, tmp_path)

    class OffsetClient(FixtureClient):
        def execute(self, request):
            result = super().execute(request)
            if request.source_type != "COMMUNITY_CONVERSATION":
                return result
            proposal = dict(result.proposal)
            proposal["exact_source_span_start"] += 1
            proposal["exact_source_span_end"] -= 1
            return ProviderResult(
                schema_version=result.schema_version,
                request_id=result.request_id,
                provider_name=result.provider_name,
                model_name=result.model_name,
                model_version=result.model_version,
                status=result.status,
                proposal=proposal,
                raw_response_sha256=result.raw_response_sha256,
                usage=result.usage,
                latency_ms=result.latency_ms,
            )

    result = execute_live_shadow_smoke(
        project_root=ROOT,
        market_id=MARKET,
        plan_path=plan,
        imports_root=imports,
        profile_path=PROFILE,
        provider=OffsetClient(),
        budget=ProviderBudget(max_requests=3, max_total_tokens=1000),
        max_requests=3,
        output_root=tmp_path / "runs",
        run_id="offset",
    )
    assert result["manifest"]["validation_counts"]["VALID_SHADOW_PROPOSAL"] == 1
    proposal_record = next(r for r in result["records"] if r["provider_result"]["status"] == "PROPOSAL")
    assert proposal_record["normalizations"] == ["CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS"]
    assert proposal_record["validated_proposal"]["exact_source_span_start"] == 2
    assert proposal_record["validated_proposal"]["exact_source_span_end"] == 25


def test_live_shadow_does_not_repair_ambiguous_exact_span(tmp_path):
    imports = _imports(tmp_path)
    community_path = imports / "community.json"
    rows = json.loads(community_path.read_text(encoding="utf-8"))
    for row in rows:
        row["content"] = "need a portable product / need a portable product"
    community_path.write_text(json.dumps(rows), encoding="utf-8")
    plan = _plan(imports, tmp_path)

    class AmbiguousClient(FixtureClient):
        def execute(self, request):
            result = super().execute(request)
            if request.source_type != "COMMUNITY_CONVERSATION":
                return result
            proposal = dict(result.proposal)
            proposal["exact_source_span_start"] = 1
            proposal["exact_source_span_end"] = 24
            return ProviderResult(
                schema_version=result.schema_version,
                request_id=result.request_id,
                provider_name=result.provider_name,
                model_name=result.model_name,
                model_version=result.model_version,
                status=result.status,
                proposal=proposal,
                raw_response_sha256=result.raw_response_sha256,
                usage=result.usage,
                latency_ms=result.latency_ms,
            )

    result = execute_live_shadow_smoke(
        project_root=ROOT,
        market_id=MARKET,
        plan_path=plan,
        imports_root=imports,
        profile_path=PROFILE,
        provider=AmbiguousClient(),
        budget=ProviderBudget(max_requests=3, max_total_tokens=1000),
        max_requests=3,
        output_root=tmp_path / "runs",
        run_id="ambiguous",
    )
    assert result["manifest"]["validation_counts"]["INVALID_EXACT_SOURCE_SPAN"] == 1
    proposal_record = next(r for r in result["records"] if r["provider_result"]["status"] == "PROPOSAL")
    assert proposal_record["normalizations"] == []
