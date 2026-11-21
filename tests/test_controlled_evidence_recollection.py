from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from opportunity_engine.evidence_recollection import (
    ControlledRecollectionError,
    assess_candidate_records,
    collect_controlled_community_candidate,
    run_recollection_exit_control,
)
from opportunity_engine.market_pilot import load_pilot
from opportunity_engine.real_data_exports import build_youtube_comment_import_records
from reliability.contracts import validate_controlled_recollection_exit_control


ROOT = Path(__file__).resolve().parents[1]


# Synthetic stand-ins for data inputs. The real second-market imports were lost
# on 2026-11-21 (docs/incident-2026-11-21.md); the base kernel is replaced by an
# empty synthetic journal so these tests depend on no real data at all.
_FIXTURES = ROOT / "tests" / "fixtures" / "second_market_imports"
SYNTHETIC_INPUTS = {
    "opportunity_data/kernel-journal.json": _FIXTURES / "empty_base_kernel_journal.json",
    "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/search.json": _FIXTURES / "search.json",
    "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/marketplace.json": _FIXTURES / "marketplace.json",
    "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/community.json": _FIXTURES / "community.json",
}


class FakeYouTubeClient:
    def __init__(self):
        self.video_to_comment = {}

    def search_videos(self, query, *, pilot, limit=10):
        index = list(pilot.seed_topics).index(query)
        video_id = f"controlled-video-{index}"
        self.video_to_comment[video_id] = index
        return [{
            "id": {"videoId": video_id},
            "snippet": {"channelId": f"publisher-{index}", "channelTitle": f"Publisher {index}"},
        }]

    def comments_for_video(self, video_id, *, max_pages=1, include_replies=True):
        index = self.video_to_comment[video_id]
        thread = {"id": f"controlled-thread-{index}"}
        comment = {
            "id": f"controlled-comment-{index}",
            "snippet": {
                "videoId": video_id,
                "publishedAt": f"2026-08-{20 + index:02d}T10:00:00Z",
                "textDisplay": f"Retour public sur accessoire voiture chien {index}",
                "authorDisplayName": f"Raw Author {index}",
                "authorChannelUrl": f"https://youtube.invalid/raw-{index}",
                "authorProfileImageUrl": f"https://youtube.invalid/avatar-{index}.jpg",
                "authorChannelId": {"value": f"public-author-channel-{index}"},
            },
        }
        return [(thread, comment, "commentThreads.list")]


def _copy_project_inputs(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    for rel in (
        "pilot_dog_car_travel_5_seeds.json",
        "opportunity_data/kernel-journal.json",
        "market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES_v1.1.0.json",
        "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/search.json",
        "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/marketplace.json",
        "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/community.json",
    ):
        source = SYNTHETIC_INPUTS.get(rel, ROOT / rel)
        target = project / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    return project


def test_candidate_assessment_requires_real_hashed_authors_and_containers():
    pilot = load_pilot(ROOT / "pilot_dog_car_travel_5_seeds.json")
    discoveries = []
    for index in range(4):
        discoveries.append({
            "query": pilot.seed_topics[index],
            "video": {"id": {"videoId": f"v{index}"}, "snippet": {"channelId": f"p{index}", "channelTitle": "publisher"}},
            "thread": {"id": f"t{index}"},
            "comment": {"id": f"c{index}", "snippet": {
                "videoId": f"v{index}", "publishedAt": "2026-08-25T00:00:00Z",
                "textDisplay": "public text", "authorChannelId": {"value": f"a{index}"},
                "authorDisplayName": f"raw-{index}",
            }},
            "endpoint": "commentThreads.list",
        })
    rows = build_youtube_comment_import_records(discoveries, pilot=pilot, captured_at="2026-09-13T01:00:00Z")
    assessment = assess_candidate_records(rows)
    assert assessment.acceptable
    assert assessment.distinct_authors == 4
    assert assessment.distinct_containers == 4
    assert assessment.forbidden_raw_author_key_occurrences == 0
    serialised = json.dumps(rows)
    assert "authorChannelId" not in serialised
    assert "authorDisplayName" not in serialised
    assert "raw-0" not in serialised
    assert "a0" not in serialised


def test_missing_author_provenance_blocks_candidate():
    rows = [{
        "provenance": {"video_id": f"v{i}", "comment_id": f"c{i}"},
    } for i in range(5)]
    assessment = assess_candidate_records(rows)
    assert not assessment.acceptable
    assert assessment.distinct_authors == 0
    assert assessment.checks["min_distinct_authors"] is False


def test_real_collection_requires_explicit_network_confirmation(tmp_path):
    project = _copy_project_inputs(tmp_path)
    with pytest.raises(ControlledRecollectionError, match="NETWORK_CONFIRMATION_REQUIRED"):
        collect_controlled_community_candidate(project_root=project, output_root=tmp_path / "out")


def test_controlled_candidate_never_mutates_canonical_import(tmp_path):
    project = _copy_project_inputs(tmp_path)
    canonical = project / "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/community.json"
    before = hashlib.sha256(canonical.read_bytes()).hexdigest()
    result = collect_controlled_community_candidate(
        project_root=project,
        output_root=tmp_path / "out",
        run_id="fixture_collection",
        client=FakeYouTubeClient(),
        captured_at="2026-09-13T01:00:00Z",
    )
    after = hashlib.sha256(canonical.read_bytes()).hexdigest()
    assert before == after
    assert result["assessment"]["distinct_authors"] == 5
    assert result["assessment"]["distinct_containers"] == 5
    assert result["manifest"]["automatic_promotion"] is False
    candidate = json.loads((Path(result["output_dir"]) / "community_candidate.json").read_text())
    assert all("author_fingerprint_sha256" in row["provenance"] for row in candidate)
    assert "Raw Author" not in json.dumps(candidate)
    assert "public-author-channel" not in json.dumps(candidate)


def test_exit_control_rebuilds_in_shadow_and_passes_provenance_capability(tmp_path):
    project = _copy_project_inputs(tmp_path)
    collected = collect_controlled_community_candidate(
        project_root=project,
        output_root=tmp_path / "out",
        run_id="fixture_collection",
        client=FakeYouTubeClient(),
        captured_at="2026-09-13T01:00:00Z",
    )
    result = run_recollection_exit_control(
        project_root=project,
        collection_run=collected["output_dir"],
        exit_run_id="fixture_exit",
    )
    control = result["exit_control"]
    assert control["status"] == "PASS_ADMISSIBLE_FOR_EXPLICIT_PROMOTION_REVIEW"
    assert control["provenance_readiness"]["status"] == "PROVENANCE_CAPABLE"
    assert control["provenance_readiness"]["metrics"]["distinct_authors"] == 5
    assert control["checks"]["zero_raw_author_identity_fields"] is True
    assert control["checks"]["canonical_community_unchanged"] is True
    assert control["authority_counts"] == {"evidences": 0, "decisions": 0, "opportunity_candidates": 0}
    assert control["promotion_performed"] is False
    assert validate_controlled_recollection_exit_control(control)["status"] == "PASS"
