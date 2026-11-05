from __future__ import annotations

import json
from pathlib import Path

from opportunity_engine.semantic_dry_run import build_dry_run_plan, dry_run_plan_sha256
from opportunity_engine.semantic_live_dry_run import execute_live_shadow_dry_run
from opportunity_engine.semantic_provider import ProviderBudget, ProviderResult, ProviderUsage, SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION
from opportunity_engine.semantic_revalidation import revalidate_live_dry_run

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "tests" / "fixtures" / "semantic_shadow" / "generic_market_profile.json"
MARKET = "GENERIC_PHASE2_FIXTURE_MARKET"


def _row(family: str, i: int, content: str) -> dict:
    return {"locator": f"fixture://{family}/{i}", "content": content, "captured_at": "2026-09-13T00:00:00Z", "published_at": "2026-09-12T00:00:00Z", "provenance": {"market_id": MARKET, "source_record_id": f"{family.lower()}:{i}"}}


def _imports(tmp_path: Path) -> Path:
    root = tmp_path / "imports"; root.mkdir()
    payloads = {
        "search.json": [_row("SEARCH_TREND", i, f'"2026-09-{i+1:02d}",10') for i in range(10)],
        "marketplace.json": [_row("MARKETPLACE_COMMERCE", i, f'{{"title":"portable product {i}"}}') for i in range(10)],
        "community.json": [_row("COMMUNITY_CONVERSATION", i, f"Bonjour, \\nPeut-on ouvrir les vitres arrières malgré les attaches à leur niveau ? {i}") for i in range(10)],
    }
    for name, rows in payloads.items(): (root / name).write_text(json.dumps(rows), encoding="utf-8")
    return root


class OffsetProvider:
    provider_name = "OFFSET_FIXTURE"; model_name = "fixture"; model_version = "1"
    def execute(self, request):
        if request.source_type != "COMMUNITY_CONVERSATION":
            return ProviderResult(schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION, request_id=request.request_id, provider_name=self.provider_name, model_name=self.model_name, model_version=self.model_version, status="NO_PROPOSAL", proposal=None, raw_response_sha256="a"*64, usage=ProviderUsage(input_tokens=10, output_tokens=2, total_tokens=12), latency_ms=1)
        span = "Peut-on ouvrir les vitres arrières malgré les attaches à leur niveau ?"
        return ProviderResult(schema_version=SEMANTIC_PROVIDER_RESULT_SCHEMA_VERSION, request_id=request.request_id, provider_name=self.provider_name, model_name=self.model_name, model_version=self.model_version, status="PROPOSAL", proposal={"exact_source_span": span, "exact_source_span_start": 11, "exact_source_span_end": 78, "proposed_signal_type": "UNMET_REQUEST", "proposed_components": [], "proposed_relations": [], "semantic_rationale": "explicit question", "language": "fr", "diagnostic_confidence": 0.8}, raw_response_sha256="b"*64, usage=ProviderUsage(input_tokens=20, output_tokens=10, total_tokens=30), latency_ms=1)


def test_offline_revalidation_repairs_unique_offset_false_negative(tmp_path):
    imports = _imports(tmp_path)
    plan = build_dry_run_plan(imports_root=imports, market_id=MARKET, sample_size=30, replay_sample_size=5)
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps({"status":"DRY_RUN_PLAN_READY","plan_sha256":dry_run_plan_sha256(plan),"plan":plan}), encoding="utf-8")
    live = execute_live_shadow_dry_run(project_root=ROOT, market_id=MARKET, plan_path=plan_path, imports_root=imports, profile_path=PROFILE, provider=OffsetProvider(), budget=ProviderBudget(max_requests=35, max_total_tokens=10000), output_root=tmp_path / "live", run_id="source")
    # New live logic already canonicalizes. Rewrite the stored source artifact to simulate the historical 4.3 run.
    records_path = Path(live["output_dir"]) / "records.json"
    records = json.loads(records_path.read_text())
    for r in records:
        if r["provider_result"]["status"] == "PROPOSAL":
            r["validated_proposal"] = dict(r["provider_result"]["proposal"])
            r["validation_status"] = "INVALID_EXACT_SOURCE_SPAN"
            r["validation_failures"] = ["INVALID_EXACT_SOURCE_SPAN"]
            r["normalizations"] = []
    records_path.write_text(json.dumps(records), encoding="utf-8")
    result = revalidate_live_dry_run(project_root=ROOT, market_id=MARKET, source_run_dir=live["output_dir"], imports_root=imports, profile_path=PROFILE, output_root=tmp_path / "reval", revalidation_id="r1")
    m = result["manifest"]
    assert m["provider_requests"] == 0
    assert m["network_access"] == "NONE"
    assert m["normalization_counts"]["CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS"] >= 10
    assert m["metrics"]["missing_support_count"] == 0
    assert m["metrics"]["validator_acceptance_rate"] == 1.0
    assert m["gate"]["verdict"] == "DRY_RUN_PASS_REVIEW_REQUIRED"
