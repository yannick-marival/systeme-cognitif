from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

from opportunity_engine.evidence_readiness import (
    PROVENANCE_BLOCKED,
    PROVENANCE_CAPABLE,
    assess_provenance_readiness,
    run_provenance_readiness_audit,
)
from reliability.contracts import validate_evidence_provenance_readiness_artifact


ROOT = Path(__file__).resolve().parents[1]


def _obs(index: int, *, family: str, author: str | None, container: str | None, day: int) -> dict:
    provenance = {
        "source_record_id": f"record:{index}",
        "sensor_family": family,
        "captured_at": (datetime(2026, 9, 1, tzinfo=timezone.utc) + timedelta(days=day)).isoformat(),
        "market_id": "MARKET",
    }
    if author is not None:
        provenance["author_fingerprint_sha256"] = hashlib.sha256(author.encode()).hexdigest()
    if container is not None:
        provenance["container_id"] = container
    return {
        "id": f"obs_{index}",
        "source_id": f"src_{index}",
        "published_at": provenance["captured_at"],
        "provenance": provenance,
    }


def _capable_observations() -> dict[str, dict]:
    rows = [
        _obs(0, family="COMMUNITY_CONVERSATION", author="a0", container="c0", day=0),
        _obs(1, family="COMMUNITY_CONVERSATION", author="a1", container="c0", day=1),
        _obs(2, family="COMMUNITY_CONVERSATION", author="a2", container="c1", day=2),
        _obs(3, family="COMMUNITY_CONVERSATION", author="a3", container="c2", day=3),
        _obs(4, family="SEARCH_TREND", author=None, container=None, day=8),
    ]
    return {row["id"]: row for row in rows}


def test_capability_audit_passes_only_necessary_provenance_preconditions():
    result = assess_provenance_readiness(_capable_observations())
    assert result["status"] == PROVENANCE_CAPABLE
    assert result["metrics"]["distinct_authors"] == 4
    assert result["metrics"]["distinct_containers"] == 3
    assert result["metrics"]["independent_source_families"] == 2
    assert result["metrics"]["observation_span_days"] == 8.0
    assert result["not_assessed_here"] == [
        "valid_semantic_proposals",
        "same_canonical_configuration_proposals",
        "semantic_convergence",
        "contradictions",
    ]


def test_missing_authors_blocks_even_when_publishers_or_origins_might_exist():
    observations = _capable_observations()
    for observation in observations.values():
        observation["provenance"].pop("author_fingerprint_sha256", None)
        observation["provenance"]["publisher"] = "not-an-author"
        observation["provenance"]["origin"] = f"origin:{observation['id']}"
    result = assess_provenance_readiness(observations)
    assert result["status"] == PROVENANCE_BLOCKED
    assert result["metrics"]["distinct_authors"] == 0
    assert result["checks"]["min_distinct_authors"] is False
    assert result["blockers"] == ["min_distinct_authors"]


def test_multiple_origins_do_not_inflate_source_family_count():
    observations = _capable_observations()
    for observation in observations.values():
        observation["provenance"]["sensor_family"] = "COMMUNITY_CONVERSATION"
        observation["provenance"]["origin"] = f"youtube:channel:{observation['id']}"
    result = assess_provenance_readiness(observations)
    assert result["metrics"]["independent_source_families"] == 1
    assert result["checks"]["min_independent_source_families"] is False
    assert result["status"] == PROVENANCE_BLOCKED


def test_hashed_author_identity_counts_without_raw_profile_data():
    observations = _capable_observations()
    result = assess_provenance_readiness(observations)
    serialised = json.dumps(result)
    assert "a0" not in serialised
    assert "a1" not in serialised
    assert result["metrics"]["distinct_authors"] == 4


def test_runner_isolated_and_contract_valid(tmp_path):
    source_run = tmp_path / "source_run"
    source_run.mkdir()
    observations = _capable_observations()
    events = []
    for index, observation in enumerate(observations.values()):
        source = {
            "id": observation["source_id"],
            "platform": "fixture",
            "origin": "fixture",
            "canonical_locator": f"fixture://{index}",
        }
        events.append({"kind": "sources", "record": source})
        events.append({"kind": "observations", "record": observation})
    (source_run / "kernel-journal.json").write_text(json.dumps({"schema_version": 1, "events": events}), encoding="utf-8")
    (source_run / "opportunity-journal.json").write_text(json.dumps({"schema_version": 1, "events": []}), encoding="utf-8")
    (source_run / "analysis.json").write_text(json.dumps({"market_id": "MARKET"}), encoding="utf-8")

    result = run_provenance_readiness_audit(
        project_root=ROOT,
        source_run=source_run,
        output_root=tmp_path / "out",
        audit_run_id="fixture_readiness",
    )
    assert result["readiness"]["status"] == PROVENANCE_CAPABLE
    assert result["manifest"]["kernel_mutation"] is False
    assert result["manifest"]["engine_mutation"] is False
    assert validate_evidence_provenance_readiness_artifact(result["manifest"], result["readiness"])["status"] == "PASS"
    output = Path(result["output_dir"])
    assert (output / "manifest.json").exists()
    assert (output / "readiness.json").exists()
    assert (output / "report.md").exists()


def test_real_second_market_run_is_honestly_blocked_by_missing_author_provenance():
    source_run = ROOT / "second_market_pilot" / "FR_DOG_CAR_TRAVEL_ACCESSORIES" / "runs" / "20260912T230500Z"
    kernel = json.loads((source_run / "kernel-journal.json").read_text(encoding="utf-8"))
    observations = {
        event["record"]["id"]: event["record"]
        for event in kernel["events"]
        if event.get("kind") == "observations"
    }
    result = assess_provenance_readiness(observations)
    assert result["observations_total"] == 616
    assert result["metrics"]["distinct_authors"] == 0
    assert result["metrics"]["distinct_containers"] == 281
    assert result["metrics"]["independent_source_families"] == 3
    assert result["status"] == PROVENANCE_BLOCKED
    assert result["blockers"] == ["min_distinct_authors"]
