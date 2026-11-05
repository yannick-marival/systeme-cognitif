"""Contract tests for the isolated three-source real-discovery runner."""
from __future__ import annotations

from datetime import date, timedelta
import json
from pathlib import Path
import socket
import urllib.request

import pytest

from cognitive_kernel import CognitiveKernel
import run_first_real_discovery as discovery
from run_demand_only_sanity import EXPECTED_SEEDS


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


def _base_provenance(record_id: str) -> dict[str, str]:
    return {
        "market_id": "FR_HOME_ORGANIZATION_SMALL_SPACES",
        "territory": "France",
        "geo": "FR",
        "source": "authorised contract export",
        "acquisition_method": "contract test import",
        "source_record_id": record_id,
    }


def _search_rows() -> list[dict]:
    rows = []
    for topic_index, topic in enumerate(EXPECTED_SEEDS):
        for index, observed in enumerate(OBSERVED_DATES):
            period_end = (
                OBSERVED_DATES[index + 1] - timedelta(days=1)
                if index + 1 < len(OBSERVED_DATES)
                else observed + timedelta(days=6)
            )
            value = 10 + topic_index + index
            if index >= 5:
                value = (1, 2, 4, 7)[index - 5] + topic_index
            provenance = _base_provenance("search:{}:{}".format(topic_index, observed.isoformat()))
            provenance.update({
                "query": topic,
                "series_id": "contract-common-reference",
                "reference_query": "rangement petit espace",
                "comparison_group": "contract-common-reference",
            })
            rows.append({
                "locator": "https://trends.google.com/trends/explore?q=" + topic.replace(" ", "%20"),
                "content": "{},{}".format(observed.isoformat(), value),
                "captured_at": CAPTURED_AT,
                "published_at": observed.isoformat() + "T00:00:00+00:00",
                "publisher": "Google Trends",
                "origin": "Google Trends",
                "platform": "google_trends",
                "primary_authenticated": False,
                "provenance": provenance,
                "observable_metric": {
                    "name": "search_interest_index",
                    "value": value,
                    "unit": "google_trends_index_0_100",
                    "period": {"start": observed.isoformat(), "end": period_end.isoformat()},
                    "method": "contract normalized weekly Google Trends index",
                    "directness": "DEMAND_PROXY",
                },
                "data_classification": "IMPORTED_REAL",
            })
    return rows


def _community_rows() -> list[dict]:
    rows = []
    for index, topic in enumerate(EXPECTED_SEEDS):
        comment_id = "contract-comment-{}".format(index)
        text = "Où avez-vous acheté vos rangements numéro {} ?".format(index)
        if topic == "rangement salle de bain":
            text = "J'installe des caissons de cuisine dans la salle de bain."
        provenance = _base_provenance("youtube-comment:" + comment_id)
        provenance.update({
            "record_type": "public_comment",
            "region_code": "FR",
            "relevance_language": "fr",
            "video_id": "contract-video-{}".format(index),
            "comment_thread_id": "contract-thread-{}".format(index),
            "comment_id": comment_id,
            "video_channel_id": "contract-channel-{}".format(index),
            "video_channel_title": "Contract channel",
            "origin_queries": [topic],
        })
        rows.append({
            "locator": "https://www.youtube.com/watch?v=contract-video-{}&lc={}".format(index, comment_id),
            "content": text,
            "captured_at": CAPTURED_AT,
            "published_at": "2026-08-23T10:00:00+00:00",
            "publisher": "Contract channel",
            "origin": "youtube:contract-channel-{}".format(index),
            "platform": "youtube",
            "primary_authenticated": False,
            "provenance": provenance,
            "data_classification": "LIVE",
        })
    return rows


def _marketplace_rows() -> list[dict]:
    rows: list[dict] = []
    for index, topic in enumerate(EXPECTED_SEEDS):
        item_id = "v1|contract-{}|0".format(index)
        snapshot_provenance = _base_provenance("ebay-snapshot:" + topic)
        snapshot_provenance.update({
            "record_type": "search_snapshot",
            "marketplace_id": "EBAY_FR",
            "target_geo": "FR",
            "origin_query": topic,
            # This deliberately implausible value must never become a market
            # volume in analysis/report output.
            "api_total_returned_verbatim": 999999,
        })
        rows.append({
            "locator": "https://api.ebay.com/buy/browse/v1/item_summary/search",
            "content": json.dumps({"itemSummaries": [{"itemId": item_id, "title": "organisateur universel"}]}),
            "captured_at": CAPTURED_AT,
            "published_at": "2026-09-09T12:00:00+00:00",
            "publisher": "eBay Browse API",
            "origin": "ebay:EBAY_FR",
            "platform": "ebay",
            "primary_authenticated": False,
            "provenance": snapshot_provenance,
            "observable_metric": {
                "name": "listings_observed",
                "value": 1,
                "unit": "returned_listings",
                "period": {"start": "2026-09-10", "end": "2026-09-10"},
                "method": "one returned eBay Browse search snapshot",
                "directness": "SUPPLY_PROXY",
            },
            "data_classification": "LIVE",
        })

        title = "organisateur universel"
        categories = [{"categoryName": "Organisation"}]
        if topic == "rangement salle de bain":
            # This deliberately preserves only a subset of the demand-side
            # configuration (caisson + bathroom, not kitchen) so the contract
            # exercises a same-listing generic-trait mismatch.
            title = "Caisson de rangement pour salle de bain"
            categories = [{"categoryName": "Rangement salle de bain"}]
        item = {
            "itemId": item_id,
            "itemWebUrl": "https://www.ebay.fr/itm/contract-{}".format(index),
            "title": title,
            "categories": categories,
            "itemCreationDate": "2026-08-23T00:00:00+00:00",
            "price": {"value": "{}".format(10 + index), "currency": "EUR"},
            "seller": {"username": "contract-seller-{}".format(index)},
            "condition": "New",
        }
        listing_provenance = _base_provenance("ebay-listing:" + item_id)
        listing_provenance.update({
            "record_type": "listing",
            "marketplace_id": "EBAY_FR",
            "target_geo": "FR",
            "listing_id": item_id,
            "origin_queries": [topic],
            "observable_fields": ["itemId", "title", "itemCreationDate", "price", "seller", "condition"],
        })
        rows.append({
            "locator": item["itemWebUrl"],
            "content": json.dumps(item),
            "captured_at": CAPTURED_AT,
            "published_at": item["itemCreationDate"],
            "publisher": "eBay Browse API",
            "origin": "ebay:EBAY_FR",
            "platform": "ebay",
            "primary_authenticated": False,
            "provenance": listing_provenance,
            "observable_metric": {
                "name": "observed_price",
                "value": 10 + index,
                "currency": "EUR",
                "unit": "EUR",
                "period": {"start": "2026-08-23", "end": "2026-08-23"},
                "method": "visible eBay listing price",
                "directness": "DIRECT",
            },
            "data_classification": "LIVE",
        })

    for window_name, start, end in (
        ("TOTAL", "2025-09-09", "2026-09-09"),
        ("MEDIUM", "2026-06-10", "2026-08-12"),
        ("SHORT", "2026-08-13", "2026-09-09"),
    ):
        provenance = _base_provenance("ebay-age-bucket:" + window_name)
        provenance.update({
            "record_type": "created_listing_count",
            "marketplace_id": "EBAY_FR",
            "target_geo": "FR",
            "window": window_name,
        })
        rows.append({
            "locator": "https://api.ebay.com/buy/browse/v1/item_summary/search",
            "content": "returned-sample listing age bucket " + window_name,
            "captured_at": CAPTURED_AT,
            "published_at": "2026-09-09T12:00:00+00:00",
            "publisher": "eBay Browse API",
            "origin": "ebay:EBAY_FR",
            "platform": "ebay",
            "primary_authenticated": False,
            "provenance": provenance,
            "observable_metric": {
                "name": "listings_created_in_window",
                "value": 1,
                "unit": "returned_listings",
                "period": {"start": start, "end": end},
                "method": "one present-day returned eBay sample age bucket",
                "directness": "SUPPLY_PROXY",
                "time_series_eligible": False,
                "temporal_role": "CROSS_SECTIONAL_LISTING_AGE_BUCKET",
            },
            "data_classification": "LIVE",
        })
    return rows


def _write_triplet(tmp_path: Path) -> tuple[Path, Path, Path]:
    search_path = tmp_path / "search.json"
    marketplace_path = tmp_path / "marketplace.json"
    community_path = tmp_path / "community.json"
    search_path.write_text(json.dumps(_search_rows(), ensure_ascii=False), encoding="utf-8")
    marketplace_path.write_text(json.dumps(_marketplace_rows(), ensure_ascii=False), encoding="utf-8")
    community_path.write_text(json.dumps(_community_rows(), ensure_ascii=False), encoding="utf-8")
    return search_path, marketplace_path, community_path


def _run_contract_triplet(tmp_path: Path, name: str = "run") -> tuple[dict, Path]:
    search_path, marketplace_path, community_path = _write_triplet(tmp_path)
    run_dir = tmp_path / name
    result = discovery.run_first_real_discovery(
        search_path=search_path,
        marketplace_path=marketplace_path,
        community_path=community_path,
        run_dir=run_dir,
    )
    return result, run_dir


def test_current_valid_real_triplet_is_accepted_without_running_discovery():
    root = Path(__file__).resolve().parents[1]
    paths = [
        root / "opportunity_imports" / "search.json",
        root / "opportunity_imports" / "marketplace.json",
        root / "opportunity_imports" / "community.json",
    ]
    if not all(path.exists() for path in paths):
        pytest.skip("the local real triplet is intentionally not part of portable unit-test fixtures")

    preflight = discovery.validate_first_real_discovery_exports(
        search_path=paths[0], marketplace_path=paths[1], community_path=paths[2]
    )

    assert preflight["valid"], preflight["errors"]
    assert preflight["readiness"]["READY_FOR_REAL_RUN"] == "YES"
    assert preflight["credential_io"] == "NOT_PERFORMED"


def test_runner_accepts_a_valid_real_contract_triplet(tmp_path):
    search_path, marketplace_path, community_path = _write_triplet(tmp_path)

    preflight = discovery.validate_first_real_discovery_exports(
        search_path=search_path, marketplace_path=marketplace_path, community_path=community_path
    )
    result = discovery.run_first_real_discovery(
        search_path=search_path,
        marketplace_path=marketplace_path,
        community_path=community_path,
        run_dir=tmp_path / "run",
    )

    assert preflight["valid"], preflight["errors"]
    assert result["status"] == "PASS"
    assert result["counts"]["observations_total"] == len(_search_rows()) + len(_marketplace_rows()) + len(_community_rows())


def test_runner_uses_no_network(tmp_path, monkeypatch):
    def network_forbidden(*args, **kwargs):
        raise AssertionError("the read-only discovery runner attempted network access")

    monkeypatch.setattr(socket, "create_connection", network_forbidden)
    monkeypatch.setattr(socket.socket, "connect", network_forbidden)
    monkeypatch.setattr(socket.socket, "connect_ex", network_forbidden)
    monkeypatch.setattr(urllib.request, "urlopen", network_forbidden)
    try:
        import requests
    except ImportError:
        pass
    else:
        monkeypatch.setattr(requests.sessions.Session, "request", network_forbidden)
        monkeypatch.setattr(requests.sessions.Session, "send", network_forbidden)
    try:
        import httpx
    except ImportError:
        pass
    else:
        monkeypatch.setattr(httpx.Client, "request", network_forbidden)
        monkeypatch.setattr(httpx.Client, "send", network_forbidden)
        monkeypatch.setattr(httpx.AsyncClient, "request", network_forbidden)
        monkeypatch.setattr(httpx.AsyncClient, "send", network_forbidden)

    result, _ = _run_contract_triplet(tmp_path)

    assert result["boundaries"]["network_access"] == "NONE"
    assert result["input_manifest"]["network_access"] == "NONE"


def test_cross_sectional_ebay_never_creates_supply_velocity_or_offer_growth(tmp_path):
    result, _ = _run_contract_triplet(tmp_path)

    assert all(signal["signal_type"] != "OFFER_GROWTH" for signal in result["supply"]["signals"])
    assert all(signal["metric"]["time_series_eligible"] is False for signal in result["supply"]["signals"])
    assert result["temporal_guards"]["marketplace_temporal_mode"] == "CROSS_SECTIONAL_ONLY"
    with pytest.raises(discovery.FirstRealDiscoveryError, match="CROSS_SECTIONAL_ONLY"):
        discovery.forbid_cross_sectional_inference("SUPPLY_VELOCITY")
    with pytest.raises(discovery.FirstRealDiscoveryError, match="CROSS_SECTIONAL_ONLY"):
        discovery.forbid_cross_sectional_inference("OFFER_GROWTH")


def test_no_timing_or_demand_gap_is_created(tmp_path):
    result, run_dir = _run_contract_triplet(tmp_path)

    assert result["gap_candidates"]["timing"] == []
    assert result["gap_candidates"]["demand"] == []
    assert result["boundaries"]["timing_gap_candidates"] == 0
    report = (run_dir / "report.md").read_text(encoding="utf-8")
    assert "TIMING_GAP_CANDIDATES: 0 [CROSS_SECTIONAL_ONLY]" in report
    assert "DEMAND_GAP_CANDIDATES: 0 [no normalization]" in report


def test_api_total_returned_is_never_presented_as_market_supply_volume(tmp_path):
    result, run_dir = _run_contract_triplet(tmp_path)
    analysis = (run_dir / "analysis.json").read_text(encoding="utf-8")
    report = (run_dir / "report.md").read_text(encoding="utf-8")

    assert result["temporal_guards"]["api_total_returned_verbatim_used_as_supply_volume"] is False
    assert "999999" not in analysis
    assert "999999" not in report
    assert "never used or reported as market supply volume" in report


def test_item_creation_date_is_not_used_as_a_marketplace_time_series(tmp_path):
    result, _ = _run_contract_triplet(tmp_path)

    listing_supply = [
        signal for signal in result["supply"]["signals"]
        if signal["record_type"] == "listing"
    ]
    assert listing_supply
    assert {signal["timestamp"] for signal in listing_supply} == {CAPTURED_AT}
    assert result["temporal_guards"]["marketplace_item_creation_date_used_as_time_series"] is False


def test_supply_signals_are_traceable_to_kernel_observations(tmp_path):
    result, run_dir = _run_contract_triplet(tmp_path)
    kernel = CognitiveKernel(run_dir / "kernel-journal.json")
    opportunity_journal = json.loads((run_dir / "opportunity-journal.json").read_text(encoding="utf-8"))
    supply_events = [event["record"] for event in opportunity_journal["events"] if event["kind"] == "supply_signals"]

    assert len(supply_events) == result["counts"]["supply_signals_total"]
    for signal in supply_events:
        observation = kernel.get("observations", signal["observation_id"])
        assert signal["excerpt"] in observation["captured_content"]
        assert signal["excerpt"] in signal["context"]
        assert signal["timestamp"] == CAPTURED_AT


def test_gap_candidates_are_traceable_to_signals_and_remain_candidates(tmp_path):
    result, _ = _run_contract_triplet(tmp_path)
    demand_ids = {signal["signal_id"] for signal in result["demand"]["signals"]}
    supply_ids = {signal["signal_id"] for signal in result["supply"]["signals"]}
    positioning = result["gap_candidates"]["positioning"]

    assert positioning
    for gap in positioning:
        assert gap["gap_type"] == "POSITIONING_GAP"
        assert gap["status"] == "CANDIDATE"
        assert set(gap["demand_signal_ids"]) <= demand_ids
        assert set(gap["supply_signal_ids"]) <= supply_ids
        assert gap["provenance"]
        assert gap["comparison_basis"]


def test_positioning_gap_period_is_bounded_to_the_supply_snapshot_capture_date(tmp_path):
    result, _ = _run_contract_triplet(tmp_path)
    pilot = discovery.load_pilot(discovery.DEFAULT_PILOT_CONFIG)
    expected_supply_period = {"start": "2026-09-10", "end": "2026-09-10"}
    expected_limitation = (
        "The gap candidate is evaluated at the eBay sample capture date only; "
        "it does not imply persistence before or after that observation."
    )

    assert result["gap_candidates"]["positioning"]
    for gap in result["gap_candidates"]["positioning"]:
        assert gap["period"] == expected_supply_period
        assert gap["period"] != pilot.total.as_dict()
        assert expected_limitation in gap["limitations"]
        demand_record, supply_record = gap["provenance"]
        assert demand_record["demand_signal_timestamp"] == "2026-08-23T10:00:00+00:00"
        assert demand_record["demand_signal_period"] == {"start": "2026-08-23", "end": "2026-08-23"}
        assert supply_record["supply_snapshot_captured_at"] == CAPTURED_AT
        assert supply_record["supply_snapshot_period"] == expected_supply_period


def test_gap_candidates_do_not_become_kernel_truth_without_evidence(tmp_path):
    result, run_dir = _run_contract_triplet(tmp_path)
    kernel = CognitiveKernel(run_dir / "kernel-journal.json")

    assert result["claims"]
    assert {claim["knowledge_state"] for claim in result["claims"]} == {"UNKNOWN"}
    assert kernel.data["evidences"] == {}
    assert kernel.data["decisions"] == {}
    assert result["counts"]["claims"]["SUPPORTED"] == 0


def test_compositional_funnel_preserves_same_listing_and_protocol_boundaries(tmp_path):
    result, run_dir = _run_contract_triplet(tmp_path)
    compositional = result["compositional_representation"]
    kernel = CognitiveKernel(run_dir / "kernel-journal.json")
    opportunity_journal = json.loads((run_dir / "opportunity-journal.json").read_text(encoding="utf-8"))

    assert compositional["method"] == "deterministic_closed_phrase_rules_v1"
    assert compositional["demand_configurations"]
    assert compositional["listing_configurations"]
    assert compositional["comparisons"]
    assert all(item["same_listing_rule"] is True for item in compositional["comparisons"])
    assert {
        item["original_signal_type"] for item in compositional["demand_configurations"]
    } <= {
        "FEATURE_REQUEST", "ALTERNATIVE_REQUEST", "UNMET_REQUEST",
        "RECURRING_COMPLAINT", "PURCHASE_INTENT", "NEW_USE_CASE",
    }
    assert result["counts"]["comparison_status_distribution"] == compositional["comparison_status_distribution"]
    assert result["boundaries"]["marketplace_temporal_mode"] == "CROSS_SECTIONAL_ONLY"
    assert result["boundaries"]["evidence_created"] == 0
    assert result["boundaries"]["kernel_decisions_created"] == 0
    assert result["boundaries"]["opportunities_created"] == 0
    assert result["boundaries"]["external_actions"] == "NONE"
    assert kernel.data["evidences"] == {}
    assert kernel.data["decisions"] == {}
    assert not any(event["kind"] == "opportunities" for event in opportunity_journal["events"])


def test_no_business_or_external_action_is_created(tmp_path):
    result, run_dir = _run_contract_triplet(tmp_path)
    opportunity_journal = json.loads((run_dir / "opportunity-journal.json").read_text(encoding="utf-8"))
    kinds = {event["kind"] for event in opportunity_journal["events"]}

    assert result["boundaries"]["production_spend"] == "NONE"
    assert result["boundaries"]["production_publication"] == "NONE"
    assert result["boundaries"]["external_actions"] == "NONE"
    assert kinds.isdisjoint({
        "opportunities", "fulfillment_hypotheses", "feasibilities", "unit_economics",
        "business_evaluations", "experiment_plans", "research_directives",
    })


def test_synthetic_or_fixture_classification_is_rejected_before_a_run_directory_exists(tmp_path):
    search_path, marketplace_path, community_path = _write_triplet(tmp_path)
    rows = json.loads(search_path.read_text(encoding="utf-8"))
    rows[0]["data_classification"] = "FIXTURE"
    search_path.write_text(json.dumps(rows), encoding="utf-8")

    preflight = discovery.validate_first_real_discovery_exports(
        search_path=search_path, marketplace_path=marketplace_path, community_path=community_path
    )
    destination = tmp_path / "must-not-exist"

    assert not preflight["valid"]
    assert any("SYNTHETIC_OR_FIXTURE" in error for error in preflight["errors"])
    with pytest.raises(discovery.FirstRealDiscoveryError, match="PREFLIGHT_FAILED"):
        discovery.run_first_real_discovery(
            search_path=search_path,
            marketplace_path=marketplace_path,
            community_path=community_path,
            run_dir=destination,
        )
    assert not destination.exists()


def test_runs_are_isolated_and_semantically_reproducible(tmp_path):
    search_path, marketplace_path, community_path = _write_triplet(tmp_path)
    first = discovery.run_first_real_discovery(
        search_path=search_path, marketplace_path=marketplace_path, community_path=community_path, run_dir=tmp_path / "first"
    )
    second = discovery.run_first_real_discovery(
        search_path=search_path, marketplace_path=marketplace_path, community_path=community_path, run_dir=tmp_path / "second"
    )

    for name in ("first", "second"):
        assert {path.name for path in (tmp_path / name).iterdir()} == {
            "kernel-journal.json", "opportunity-journal.json", "analysis.json", "report.md"
        }
    assert first["input_manifest"] == second["input_manifest"]
    assert first["counts"] == second["counts"]
    assert first["supply"]["sample_by_seed"] == second["supply"]["sample_by_seed"]
    assert first["supply"]["visible_price_distribution_by_seed"] == second["supply"]["visible_price_distribution_by_seed"]
    assert [gap["gap_type"] for gap in first["gap_candidates"]["positioning"]] == [
        gap["gap_type"] for gap in second["gap_candidates"]["positioning"]
    ]


def test_runner_does_not_modify_the_imported_base_kernel_journal(tmp_path, monkeypatch):
    base_journal = tmp_path / "opportunity_data" / "kernel-journal.json"
    base_journal.parent.mkdir()
    original = b'{"schema_version": 1, "events": []}\n'
    base_journal.write_bytes(original)
    monkeypatch.setattr(discovery, "BASE_KERNEL_JOURNAL", base_journal)

    _run_contract_triplet(tmp_path)

    assert base_journal.read_bytes() == original


def test_cli_requires_explicit_human_confirmation_before_any_real_run():
    assert discovery.main([]) == 2


def test_first_real_discovery_output_directory_is_gitignored():
    gitignore = (Path(__file__).resolve().parents[1] / ".gitignore").read_text(encoding="utf-8")

    assert "first_real_discovery_runs/" in gitignore.splitlines()
