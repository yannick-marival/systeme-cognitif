"""Contract tests for the bounded two-source demand-only runner."""
from __future__ import annotations

from datetime import date, timedelta
import json

from run_demand_only_sanity import EXPECTED_SEEDS, run_demand_only_sanity, validate_demand_only_exports


CAPTURED_AT = "2026-09-10T12:00:00+00:00"
OBSERVED_DATES = (
    date(2025, 9, 7),
    date(2025, 10, 5),
    date(2026, 6, 7),
    date(2026, 6, 14),
    date(2026, 8, 9),
    date(2026, 8, 16),
    date(2026, 8, 23),
    date(2026, 8, 30),
    date(2026, 9, 6),
)


def _search_rows():
    rows = []
    for topic_index, topic in enumerate(EXPECTED_SEEDS):
        for index, observed in enumerate(OBSERVED_DATES):
            end = OBSERVED_DATES[index + 1] - timedelta(days=1) if index + 1 < len(OBSERVED_DATES) else observed + timedelta(days=6)
            value = 10 + topic_index + index
            if index >= 5:
                # The four SHORT points intentionally create a real, positive
                # temporal acceleration without interpolating a missing point.
                value = (1, 2, 4, 7)[index - 5] + topic_index
            rows.append({
                "locator": "https://trends.google.com/trends/explore?q=" + topic.replace(" ", "%20"),
                "content": "{},{}".format(observed.isoformat(), value),
                "captured_at": CAPTURED_AT,
                "published_at": observed.isoformat() + "T00:00:00+00:00",
                "publisher": "Google Trends",
                "origin": "Google Trends",
                "platform": "google_trends",
                "primary_authenticated": False,
                "provenance": {
                    "market_id": "FR_HOME_ORGANIZATION_SMALL_SPACES",
                    "territory": "France",
                    "geo": "FR",
                    "source": "Google Trends",
                    "acquisition_method": "manual_csv_export",
                    "source_record_id": "search:{}:{}".format(topic_index, observed.isoformat()),
                    "query": topic,
                    "series_id": "test-common-reference",
                    "reference_query": "rangement petit espace",
                    "comparison_group": "test-common-reference",
                },
                "observable_metric": {
                    "name": "search_interest_index",
                    "value": value,
                    "unit": "google_trends_index_0_100",
                    "period": {"start": observed.isoformat(), "end": end.isoformat()},
                    "method": "test normalized Google Trends index",
                    "directness": "DEMAND_PROXY",
                },
                "data_classification": "IMPORTED_REAL",
            })
    return rows


def _community_rows():
    rows = []
    for index, topic in enumerate(EXPECTED_SEEDS):
        comment_id = "comment-{}".format(index)
        rows.append({
            "locator": "https://www.youtube.com/watch?v=video-{}&lc={}".format(index, comment_id),
            "content": "Où avez-vous acheté vos rangements numéro {} ?".format(index),
            "captured_at": CAPTURED_AT,
            "published_at": "2026-08-23T10:00:00+00:00",
            "publisher": "Test channel",
            "origin": "youtube:channel-{}".format(index),
            "platform": "youtube",
            "primary_authenticated": False,
            "provenance": {
                "market_id": "FR_HOME_ORGANIZATION_SMALL_SPACES",
                "territory": "France",
                "geo": "FR",
                "source": "YouTube Data API v3",
                "acquisition_method": "official_youtube_data_api_v3",
                "source_record_id": "youtube-comment:" + comment_id,
                "record_type": "public_comment",
                "region_code": "FR",
                "relevance_language": "fr",
                "video_id": "video-{}".format(index),
                "comment_thread_id": "thread-{}".format(index),
                "comment_id": comment_id,
                "video_channel_id": "channel-{}".format(index),
                "video_channel_title": "Test channel",
                "origin_queries": [topic],
            },
            "data_classification": "LIVE",
        })
    return rows


def _write_exports(tmp_path, *, omit_last_search_topic=False):
    search_rows = _search_rows()
    if omit_last_search_topic:
        search_rows = [row for row in search_rows if row["provenance"]["query"] != EXPECTED_SEEDS[-1]]
    search_path = tmp_path / "search.json"
    community_path = tmp_path / "community.json"
    search_path.write_text(json.dumps(search_rows), encoding="utf-8")
    community_path.write_text(json.dumps(_community_rows()), encoding="utf-8")
    return search_path, community_path


def test_preflight_rejects_missing_declared_seed(tmp_path):
    search_path, community_path = _write_exports(tmp_path, omit_last_search_topic=True)

    preflight = validate_demand_only_exports(search_path, community_path)

    assert not preflight["valid"]
    assert "SEARCH_EXPECTED_FIVE_SEEDS_REQUIRED" in preflight["errors"]


def test_run_isolated_to_demand_and_unknown_kernel_decisions(tmp_path):
    search_path, community_path = _write_exports(tmp_path)
    run_dir = tmp_path / "run"
    report_path = tmp_path / "report.md"

    result = run_demand_only_sanity(
        search_path=search_path,
        community_path=community_path,
        run_dir=run_dir,
        report_path=report_path,
    )

    assert result["status"] == "PASS"
    assert result["counts"]["signals_by_type"]["SEARCH_ACCELERATION"] == len(EXPECTED_SEEDS)
    assert result["counts"]["signals_by_type"]["PURCHASE_INTENT"] == len(EXPECTED_SEEDS)
    assert result["counts"]["trend_candidates"] == len(EXPECTED_SEEDS)
    assert result["counts"]["claims"]["SUPPORTED"] == 0
    assert result["counts"]["claims"]["UNKNOWN"] == 2
    assert result["boundaries"]["marketplace_commerce_used"] is False
    assert result["boundaries"]["gap_candidates_created"] == 0
    assert result["boundaries"]["opportunities_created"] == 0
    assert result["boundaries"]["experiment_plans_created"] == 0

    opportunity_journal = json.loads((run_dir / "opportunity-journal.json").read_text(encoding="utf-8"))
    assert {event["kind"] for event in opportunity_journal["events"]} <= {"demand_signals", "trend_candidates"}
    assert "TEST_READY: 0" in report_path.read_text(encoding="utf-8")
