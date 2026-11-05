from __future__ import annotations

import json
from pathlib import Path

import pytest

from opportunity_engine.semantic_dry_run import (
    SOURCE_FAMILIES,
    SemanticDryRunError,
    build_dry_run_plan,
    dry_run_plan_sha256,
)


def _row(market: str, family: str, index: int) -> dict:
    return {
        "locator": f"fixture://{family}/{index}",
        "content": f"content {family} {index}",
        "captured_at": "2026-09-13T00:00:00+00:00",
        "published_at": "2026-09-12T00:00:00+00:00",
        "provenance": {
            "market_id": market,
            "source_record_id": f"{family.lower()}:{index}",
        },
    }


def _write_imports(root: Path, *, market: str, counts=(20, 20, 20)) -> None:
    root.mkdir(parents=True)
    names = {
        "SEARCH_TREND": "search.json",
        "MARKETPLACE_COMMERCE": "marketplace.json",
        "COMMUNITY_CONVERSATION": "community.json",
    }
    for family, count in zip(SOURCE_FAMILIES, counts):
        rows = [_row(market, family, index) for index in range(count)]
        (root / names[family]).write_text(json.dumps(rows), encoding="utf-8")


def test_dry_run_plan_balances_30_across_three_source_families(tmp_path):
    imports = tmp_path / "imports"
    _write_imports(imports, market="M", counts=(50, 40, 30))
    plan = build_dry_run_plan(imports_root=imports, market_id="M")
    assert plan["corpus"]["total_observations"] == 120
    assert plan["sample"]["selected"] == 30
    assert plan["sample"]["quota_by_source_family"] == {
        "SEARCH_TREND": 10,
        "MARKETPLACE_COMMERCE": 10,
        "COMMUNITY_CONVERSATION": 10,
    }
    assert plan["provider_execution"]["provider_requests"] == 0
    assert plan["provider_execution"]["network_access"] == "NONE"
    assert plan["authority"]["kernel_mutation"] is False


def test_dry_run_plan_is_deterministic(tmp_path):
    imports = tmp_path / "imports"
    _write_imports(imports, market="M", counts=(15, 15, 15))
    first = build_dry_run_plan(imports_root=imports, market_id="M", seed="fixed")
    second = build_dry_run_plan(imports_root=imports, market_id="M", seed="fixed")
    assert first == second
    assert dry_run_plan_sha256(first) == dry_run_plan_sha256(second)


def test_different_seed_changes_selection_without_changing_quota(tmp_path):
    imports = tmp_path / "imports"
    _write_imports(imports, market="M", counts=(50, 50, 50))
    first = build_dry_run_plan(imports_root=imports, market_id="M", seed="a")
    second = build_dry_run_plan(imports_root=imports, market_id="M", seed="b")
    first_ids = [item["source_record_id"] for item in first["sample"]["items"]]
    second_ids = [item["source_record_id"] for item in second["sample"]["items"]]
    assert first_ids != second_ids
    assert first["sample"]["quota_by_source_family"] == second["sample"]["quota_by_source_family"]


def test_quota_redistributes_when_one_family_is_small(tmp_path):
    imports = tmp_path / "imports"
    _write_imports(imports, market="M", counts=(2, 20, 20))
    plan = build_dry_run_plan(imports_root=imports, market_id="M", sample_size=30)
    quotas = plan["sample"]["quota_by_source_family"]
    assert quotas["SEARCH_TREND"] == 2
    assert sum(quotas.values()) == 30
    assert quotas["MARKETPLACE_COMMERCE"] == 14
    assert quotas["COMMUNITY_CONVERSATION"] == 14


def test_replay_sample_is_subset_of_main_sample(tmp_path):
    imports = tmp_path / "imports"
    _write_imports(imports, market="M", counts=(20, 20, 20))
    plan = build_dry_run_plan(imports_root=imports, market_id="M", replay_sample_size=5)
    main = {(x["source_family"], x["source_record_id"]) for x in plan["sample"]["items"]}
    replay = {(x["source_family"], x["source_record_id"]) for x in plan["replay_stability_sample"]["items"]}
    assert len(replay) == 5
    assert replay <= main


def test_dry_run_rejects_duplicate_source_record_ids(tmp_path):
    imports = tmp_path / "imports"
    _write_imports(imports, market="M", counts=(10, 10, 10))
    path = imports / "community.json"
    rows = json.loads(path.read_text())
    rows.append(dict(rows[0]))
    path.write_text(json.dumps(rows))
    with pytest.raises(SemanticDryRunError, match="duplicate source_record_id"):
        build_dry_run_plan(imports_root=imports, market_id="M", sample_size=3)


def test_dry_run_rejects_cross_market_row(tmp_path):
    imports = tmp_path / "imports"
    _write_imports(imports, market="M", counts=(10, 10, 10))
    path = imports / "search.json"
    rows = json.loads(path.read_text())
    rows[0]["provenance"]["market_id"] = "OTHER"
    path.write_text(json.dumps(rows))
    with pytest.raises(SemanticDryRunError, match="another market"):
        build_dry_run_plan(imports_root=imports, market_id="M", sample_size=3)
