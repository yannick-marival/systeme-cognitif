from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from opportunity_engine.evidence_promotion import (
    EvidencePromotionError,
    perform_explicit_promotion,
    prepare_promotion_review,
)
from opportunity_engine.evidence_recollection import (
    collect_controlled_community_candidate,
    run_recollection_exit_control,
)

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
        video_id = f"promotion-video-{index}"
        self.video_to_comment[video_id] = index
        return [{
            "id": {"videoId": video_id},
            "snippet": {"channelId": f"publisher-{index}", "channelTitle": f"Publisher {index}"},
        }]

    def comments_for_video(self, video_id, *, max_pages=1, include_replies=True):
        index = self.video_to_comment[video_id]
        return [(
            {"id": f"promotion-thread-{index}"},
            {
                "id": f"promotion-comment-{index}",
                "snippet": {
                    "videoId": video_id,
                    "publishedAt": f"2026-08-{20 + index:02d}T10:00:00Z",
                    "textDisplay": f"Retour public promotion accessoire voiture chien {index}",
                    "authorDisplayName": f"Raw Promotion Author {index}",
                    "authorChannelId": {"value": f"promotion-author-{index}"},
                },
            },
            "commentThreads.list",
        )]


def _copy_project_inputs(tmp_path: Path) -> Path:
    project = tmp_path / "p"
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
    registry_src = ROOT / "experiment_registry"
    registry_dst = project / "experiment_registry"
    for source in registry_src.rglob("*"):
        if source.is_file():
            target = registry_dst / source.relative_to(registry_src)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
    return project


def _prepared_collection(tmp_path: Path):
    project = _copy_project_inputs(tmp_path)
    collected = collect_controlled_community_candidate(
        project_root=project,
        output_root=project / "controlled_recollection_runs",
        run_id="c",
        client=FakeYouTubeClient(),
        captured_at="2026-09-13T01:00:00Z",
    )
    exited = run_recollection_exit_control(
        project_root=project,
        collection_run=collected["output_dir"],
        exit_run_id="exit_control",
    )
    assert exited["exit_control"]["status"] == "PASS_ADMISSIBLE_FOR_EXPLICIT_PROMOTION_REVIEW"
    return project, Path(collected["output_dir"])


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_review_packet_is_non_mutating_and_ready(tmp_path):
    project, collection_run = _prepared_collection(tmp_path)
    canonical = project / "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/community.json"
    before = _sha(canonical)
    result = prepare_promotion_review(project_root=project, collection_run=collection_run, review_id="r")
    after = _sha(canonical)
    assert before == after
    review = result["review"]
    assert review["status"] == "READY_FOR_EXPLICIT_PROMOTION"
    assert review["automatic_promotion"] is False
    assert review["promotion_performed"] is False
    assert review["candidate_rows"] == 5
    assert review["distinct_authors"] == 5


def test_promotion_requires_explicit_confirmation(tmp_path):
    project, collection_run = _prepared_collection(tmp_path)
    review = prepare_promotion_review(project_root=project, collection_run=collection_run, review_id="r")
    with pytest.raises(EvidencePromotionError, match="CONFIRMATION_REQUIRED"):
        perform_explicit_promotion(project_root=project, review_packet=review["review_packet"])


def test_explicit_promotion_is_hash_guarded_backed_up_and_authority_neutral(tmp_path):
    project, collection_run = _prepared_collection(tmp_path)
    canonical = project / "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/community.json"
    old_hash = _sha(canonical)
    candidate = collection_run / "community_candidate.json"
    candidate_hash = _sha(candidate)
    kernel = project / "opportunity_data/kernel-journal.json"
    kernel_hash = _sha(kernel)

    review = prepare_promotion_review(project_root=project, collection_run=collection_run, review_id="r")
    result = perform_explicit_promotion(
        project_root=project,
        review_packet=review["review_packet"],
        confirm_promotion=True,
        promotion_id="p",
    )
    promoted = result["promotion"]
    assert promoted["status"] == "PROMOTED_CANONICAL_COMMUNITY_IMPORT"
    assert promoted["canonical_sha256_before"] == old_hash
    assert promoted["canonical_sha256_after"] == candidate_hash
    assert promoted["backup_sha256"] == old_hash
    assert promoted["real_import_contract_ready_after"] is True
    assert promoted["kernel_mutation"] is False
    assert promoted["evidence_creation"] is False
    assert promoted["decision_creation"] is False
    assert promoted["opportunity_creation"] is False
    assert _sha(canonical) == candidate_hash
    assert _sha(kernel) == kernel_hash
    backup = Path(result["output_dir"]) / "community_before.json"
    assert _sha(backup) == old_hash


def test_candidate_change_after_review_blocks_promotion(tmp_path):
    project, collection_run = _prepared_collection(tmp_path)
    review = prepare_promotion_review(project_root=project, collection_run=collection_run, review_id="r")
    candidate = collection_run / "community_candidate.json"
    rows = json.loads(candidate.read_text(encoding="utf-8"))
    rows[0]["text"] = str(rows[0].get("text", "")) + " tampered"
    candidate.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(EvidencePromotionError, match="candidate hash mismatch|candidate changed"):
        perform_explicit_promotion(
            project_root=project,
            review_packet=review["review_packet"],
            confirm_promotion=True,
            promotion_id="p",
        )


def test_canonical_change_after_review_blocks_promotion(tmp_path):
    project, collection_run = _prepared_collection(tmp_path)
    review = prepare_promotion_review(project_root=project, collection_run=collection_run, review_id="r")
    canonical = project / "second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/community.json"
    canonical.write_bytes(canonical.read_bytes() + b"\n")
    with pytest.raises(EvidencePromotionError, match="canonical community hash changed|canonical community changed"):
        perform_explicit_promotion(
            project_root=project,
            review_packet=review["review_packet"],
            confirm_promotion=True,
            promotion_id="p",
        )


def test_non_pass_exit_control_cannot_be_reviewed(tmp_path):
    project, collection_run = _prepared_collection(tmp_path)
    exit_path = collection_run / "exit_control/exit_control.json"
    payload = json.loads(exit_path.read_text(encoding="utf-8"))
    payload["status"] = "BLOCKED_NO_PROMOTION"
    exit_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(EvidencePromotionError, match="not admissible"):
        prepare_promotion_review(project_root=project, collection_run=collection_run, review_id="r")
