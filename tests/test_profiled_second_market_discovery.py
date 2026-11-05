from __future__ import annotations

from datetime import date, timedelta
import json
from pathlib import Path
import socket

import pytest

from opportunity_engine.market_pilot import load_pilot
from opportunity_engine.market_profile import load_market_profile
from opportunity_engine.profiled_discovery import (
    ProfiledDiscoveryError,
    run_profiled_real_discovery,
    validate_profiled_real_exports,
)

ROOT = Path(__file__).resolve().parents[1]
PILOT_PATH = ROOT / "pilot_dog_car_travel_5_seeds.json"
PROFILE_PATH = ROOT / "market_profiles" / "FR_DOG_CAR_TRAVEL_ACCESSORIES.json"
CAPTURED_AT = "2026-09-12T12:00:00+00:00"
OBSERVED = (
    date(2025, 9, 12),
    date(2026, 6, 12),
    date(2026, 8, 16),
    date(2026, 8, 23),
    date(2026, 8, 30),
    date(2026, 9, 6),
)


def _base(pilot, record_id: str):
    return {
        "market_id": pilot.market_id,
        "territory": pilot.territory,
        "geo": pilot.geo,
        "source": "contract export",
        "acquisition_method": "contract test import",
        "source_record_id": record_id,
    }


def _search_rows(pilot):
    rows = []
    for topic_index, topic in enumerate(pilot.seed_topics):
        for index, observed in enumerate(OBSERVED):
            period_end = OBSERVED[index + 1] - timedelta(days=1) if index + 1 < len(OBSERVED) else pilot.total.end
            value = 10 + topic_index + index
            if index >= 2:
                value = (10, 12, 16, 24)[index - 2] + topic_index
            provenance = _base(pilot, f"search:{topic_index}:{observed.isoformat()}")
            provenance.update({
                "query": topic,
                "series_id": "second-market-contract-common",
                "reference_query": "rampe voiture chien",
                "comparison_group": "second-market-contract-common",
            })
            rows.append({
                "locator": "https://trends.google.com/trends/explore",
                "content": f"{observed.isoformat()},{value}",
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
                    "method": "contract normalized Google Trends index",
                    "directness": "DEMAND_PROXY",
                },
                "data_classification": "IMPORTED_REAL",
            })
    return rows


def _community_rows(pilot):
    texts = {
        "siège voiture chien": "Je cherche un siège voiture chien lavable pour mon petit chien.",
        "protection coffre chien": "Je voudrais une protection coffre chien imperméable et lavable.",
        "rampe voiture chien": "Je ne trouve pas de rampe pliable antidérapante pour mon grand chien dans le coffre de la voiture.",
        "barrière voiture chien": "Il faudrait une barrière chien réglable derrière les sièges de la voiture.",
        "ceinture chien voiture": "Je cherche une ceinture chien voiture réglable avec harnais pour mon chien.",
    }
    rows = []
    for index, topic in enumerate(pilot.seed_topics):
        provenance = _base(pilot, f"youtube-comment:c{index}")
        provenance.update({
            "record_type": "public_comment",
            "region_code": "FR",
            "relevance_language": "fr",
            "video_id": f"video-{index}",
            "comment_thread_id": f"thread-{index}",
            "comment_id": f"comment-{index}",
            "video_channel_id": f"channel-{index}",
            "video_channel_title": "Contract",
            "origin_queries": [topic],
        })
        rows.append({
            "locator": f"https://www.youtube.com/watch?v=video-{index}&lc=comment-{index}",
            "content": texts[topic],
            "captured_at": CAPTURED_AT,
            "published_at": "2026-08-23T10:00:00+00:00",
            "publisher": "Contract",
            "origin": f"youtube:channel-{index}",
            "platform": "youtube",
            "primary_authenticated": False,
            "provenance": provenance,
            "data_classification": "LIVE",
        })
    return rows


def _marketplace_rows(pilot):
    titles = {
        "siège voiture chien": "Siège voiture chien confortable",
        "protection coffre chien": "Protection coffre chien imperméable",
        "rampe voiture chien": "Rampe chien voiture aluminium",
        "barrière voiture chien": "Barrière chien voiture universelle",
        "ceinture chien voiture": "Ceinture chien voiture avec harnais",
    }
    rows = []
    for index, topic in enumerate(pilot.seed_topics):
        item_id = f"v1|dog-{index}|0"
        snapshot_prov = _base(pilot, f"ebay-snapshot:{index}")
        snapshot_prov.update({
            "record_type": "search_snapshot",
            "marketplace_id": "EBAY_FR",
            "target_geo": "FR",
            "origin_query": topic,
            "api_total_returned_verbatim": 999999,
        })
        rows.append({
            "locator": "https://api.ebay.com/buy/browse/v1/item_summary/search",
            "content": json.dumps({"itemSummaries": [{"itemId": item_id, "title": titles[topic]}]}),
            "captured_at": CAPTURED_AT,
            "published_at": CAPTURED_AT,
            "publisher": "eBay Browse API",
            "origin": "ebay:EBAY_FR",
            "platform": "ebay",
            "primary_authenticated": False,
            "provenance": snapshot_prov,
            "observable_metric": {
                "name": "listings_observed",
                "value": 1,
                "unit": "returned_listings",
                "period": {"start": "2026-09-12", "end": "2026-09-12"},
                "method": "one returned eBay Browse search snapshot",
                "directness": "SUPPLY_PROXY",
            },
            "data_classification": "LIVE",
        })
        item = {
            "itemId": item_id,
            "itemWebUrl": f"https://www.ebay.fr/itm/dog-{index}",
            "title": titles[topic],
            "categories": [{"categoryName": "Accessoires chien voiture"}],
            "itemCreationDate": "2026-08-20T00:00:00+00:00",
            "price": {"value": str(20 + index), "currency": "EUR"},
            "seller": {"username": f"seller-{index}"},
            "condition": "New",
        }
        listing_prov = _base(pilot, f"ebay-listing:{item_id}")
        listing_prov.update({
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
            "provenance": listing_prov,
            "observable_metric": {
                "name": "observed_price",
                "value": 20 + index,
                "currency": "EUR",
                "unit": "EUR",
                "period": {"start": "2026-08-20", "end": "2026-08-20"},
                "method": "visible eBay listing price",
                "directness": "DIRECT",
            },
            "data_classification": "LIVE",
        })
    return rows


def _write_triplet(tmp_path: Path):
    pilot = load_pilot(PILOT_PATH)
    search, market, community = tmp_path / "search.json", tmp_path / "marketplace.json", tmp_path / "community.json"
    search.write_text(json.dumps(_search_rows(pilot), ensure_ascii=False), encoding="utf-8")
    market.write_text(json.dumps(_marketplace_rows(pilot), ensure_ascii=False), encoding="utf-8")
    community.write_text(json.dumps(_community_rows(pilot), ensure_ascii=False), encoding="utf-8")
    return pilot, search, market, community


def test_profiled_preflight_accepts_declared_second_market_triplet(tmp_path):
    pilot, search, market, community = _write_triplet(tmp_path)
    profile = load_market_profile(PROFILE_PATH)
    result = validate_profiled_real_exports(search_path=search, marketplace_path=market, community_path=community, pilot=pilot, profile=profile)
    assert result["valid"] is True
    assert result["errors"] == []


def test_profiled_discovery_uses_profile_and_stays_epistemically_bounded(tmp_path):
    _pilot, search, market, community = _write_triplet(tmp_path)
    result = run_profiled_real_discovery(
        search_path=search, marketplace_path=market, community_path=community,
        pilot_config=PILOT_PATH, market_profile_path=PROFILE_PATH, run_dir=tmp_path / "run",
    )
    assert result["status"] == "PASS"
    assert result["market_id"] == "FR_DOG_CAR_TRAVEL_ACCESSORIES"
    assert result["market_profile"]["profile_id"] == "FR_DOG_CAR_TRAVEL_ACCESSORIES_PROFILE"
    assert result["counts"]["positioning_gap_candidates"] >= 1
    assert result["counts"]["claims"]["SUPPORTED"] == 0
    assert result["counts"]["claims"]["REFUTED"] == 0
    assert result["boundaries"]["evidence_created"] == 0
    assert result["boundaries"]["kernel_decisions_created"] == 0
    assert result["boundaries"]["opportunities_created"] == 0


def test_profiled_discovery_never_combines_listings(tmp_path):
    _pilot, search, market, community = _write_triplet(tmp_path)
    result = run_profiled_real_discovery(
        search_path=search, marketplace_path=market, community_path=community,
        pilot_config=PILOT_PATH, market_profile_path=PROFILE_PATH, run_dir=tmp_path / "run",
    )
    assert all(item["same_listing_rule"] is True for item in result["compositional_representation"]["comparisons"])


def test_profiled_discovery_has_no_network_path(tmp_path, monkeypatch):
    _pilot, search, market, community = _write_triplet(tmp_path)
    def forbidden(*args, **kwargs):
        raise AssertionError("network attempted")
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    result = run_profiled_real_discovery(
        search_path=search, marketplace_path=market, community_path=community,
        pilot_config=PILOT_PATH, market_profile_path=PROFILE_PATH, run_dir=tmp_path / "run",
    )
    assert result["boundaries"]["network_access"] == "NONE"


def test_profiled_discovery_refuses_missing_triplet(tmp_path):
    with pytest.raises(ProfiledDiscoveryError, match="PREFLIGHT_FAILED"):
        run_profiled_real_discovery(
            search_path=tmp_path / "search.json", marketplace_path=tmp_path / "marketplace.json",
            community_path=tmp_path / "community.json", pilot_config=PILOT_PATH,
            market_profile_path=PROFILE_PATH, run_dir=tmp_path / "run",
        )
