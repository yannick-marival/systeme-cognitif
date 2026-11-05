"""Tests for the first real-data pilot gate; all API responses are in-memory."""
from __future__ import annotations

from datetime import timedelta
import json

import pytest

from opportunity_engine.market_pilot import DEFAULT_MARKET_PILOT
from opportunity_engine.real_data_exports import (
    ApiCollectionError,
    CommentsDisabledError,
    CredentialRequiredError,
    EbayBrowseClient,
    RealDataExportError,
    YouTubeCommentsClient,
    build_ebay_import_records,
    build_youtube_comment_import_records,
    convert_google_trends_csv,
    read_google_trends_csv,
    write_json_export,
)
from opportunity_engine import real_data_exports
from opportunity_engine.real_data_validation import REPORT_FIELDS, contains_secret, validate_real_imports
from run_opportunity_engine import main as import_main


PILOT = DEFAULT_MARKET_PILOT
CAPTURED = "2026-09-09T12:00:00+00:00"


def _trends_csv(tmp_path):
    """A weekly common-reference series spanning the configured total window."""
    dates = []
    current = PILOT.total.start - timedelta(days=2)  # weekly period covers 2025-09-09
    while current <= PILOT.total.end:
        dates.append(current)
        current += timedelta(days=7)
    lines = [
        "Category: All categories",
        "Week,rangement petit espace: (France),rangement cuisine: (France)",
    ]
    for index, observed in enumerate(dates):
        lines.append("{},{},{}".format(observed.isoformat(), 20 + index % 50, 30 + index % 40))
    path = tmp_path / "trends.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _search_records(tmp_path):
    return convert_google_trends_csv(
        _trends_csv(tmp_path),
        series_id="fr-small-spaces-common-reference-2025-2026",
        reference_query="rangement petit espace",
        comparison_group="fr-small-spaces-common-reference-2025-2026",
        captured_at=CAPTURED,
    )


def _ebay_item(item_id="v1|123|0"):
    return {
        "itemId": item_id,
        "legacyItemId": "123",
        "itemWebUrl": "https://www.ebay.fr/itm/123",
        "title": "Organisateur sous évier",
        "shortDescription": "Organisateur réglable",
        "itemCreationDate": "2026-08-20T09:00:00.000Z",
        "price": {"value": "19.95", "currency": "EUR"},
        "seller": {"username": "vendeur_observable"},
        "listingMarketplaceId": "EBAY_FR",
        "condition": "New",
        "localizedAspects": [{"name": "Material", "value": "Steel"}],
        "availabilityStatus": "IN_STOCK",
        "shippingOptions": [{"minEstimatedDeliveryDate": "2026-09-10T00:00:00.000Z"}],
    }


def _marketplace_records():
    return build_ebay_import_records(
        [
            ("rangement sous évier", {"total": 1, "limit": 50, "offset": 0, "itemSummaries": [_ebay_item()]}),
            ("rangement cuisine", {"total": 1, "limit": 50, "offset": 0, "itemSummaries": [_ebay_item()]}),
        ],
        captured_at=CAPTURED,
    )


def _youtube_discovery(query="rangement sous évier"):
    return {
        "query": query,
        "video": {
            "id": {"videoId": "video-1"},
            "snippet": {"channelId": "channel-1", "channelTitle": "Chaîne rangement"},
        },
        "thread": {"id": "thread-1"},
        "comment": {
            "id": "comment-1",
            "snippet": {
                "videoId": "video-1",
                "publishedAt": "2026-08-25T10:00:00Z",
                "textDisplay": "Je cherche une solution plus simple pour mon petit espace.",
                # Display/profile data must never be copied to an import.
                "authorDisplayName": "personne_non_necessaire",
                "authorChannelId": {"value": "public-commenter-channel-id"},
            },
        },
        "endpoint": "commentThreads.list",
    }


def _community_records():
    return build_youtube_comment_import_records(
        [_youtube_discovery(), _youtube_discovery("rangement cuisine")],
        captured_at=CAPTURED,
    )


def _write_triplet(tmp_path):
    search = tmp_path / "search.json"
    marketplace = tmp_path / "marketplace.json"
    community = tmp_path / "community.json"
    search.write_text(json.dumps(_search_records(tmp_path)), encoding="utf-8")
    marketplace.write_text(json.dumps(_marketplace_records()), encoding="utf-8")
    community.write_text(json.dumps(_community_records()), encoding="utf-8")
    return search, marketplace, community


def test_google_trends_conversion_preserves_index_and_common_reference(tmp_path):
    records = _search_records(tmp_path)

    assert records
    assert {record["data_classification"] for record in records} == {"IMPORTED_REAL"}
    assert {record["observable_metric"]["directness"] for record in records} == {"DEMAND_PROXY"}
    assert {record["observable_metric"]["unit"] for record in records} == {"google_trends_index_0_100"}
    assert {record["provenance"]["reference_query"] for record in records} == {"rangement petit espace"}
    assert all("volume" not in record["observable_metric"]["unit"] for record in records)
    assert records[0]["content"].startswith("2025-09-07,")


def test_google_trends_converter_refuses_an_unseen_reference_query(tmp_path):
    with pytest.raises(Exception) as excinfo:
        convert_google_trends_csv(
            _trends_csv(tmp_path),
            series_id="common",
            reference_query="requête absente",
            captured_at=CAPTURED,
        )
    assert "reference_query" in str(excinfo.value)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_google_trends_time_header_preserves_official_values_and_reference(tmp_path, encoding):
    path = tmp_path / "official-time.csv"
    path.write_text(
        "\n".join([
            '"Time","protection coffre chien","rampe voiture chien","siège voiture chien","ceinture chien voiture","barrière voiture chien"',
            '"2025-09-07",0,0,0,0,0',
            '"2025-09-14",71,66,0,0,0',
        ]) + "\n",
        encoding=encoding,
    )

    parsed = read_google_trends_csv(path)
    records = convert_google_trends_csv(
        path,
        series_id="FR_DOG_CAR_TRAVEL_ACCESSORIES_20260912",
        reference_query="rampe voiture chien",
        queries=[
            "protection coffre chien",
            "rampe voiture chien",
            "siège voiture chien",
            "ceinture chien voiture",
            "barrière voiture chien",
        ],
        captured_at=CAPTURED,
    )

    assert parsed.headers[0] == "Time"
    assert [cells[0] for _, cells in parsed.rows] == ["2025-09-07", "2025-09-14"]
    assert {record["provenance"]["reference_query"] for record in records} == {"rampe voiture chien"}
    assert {
        (record["provenance"]["query"], record["published_at"][:10]): record["observable_metric"]["value"]
        for record in records
    } == {
        ("protection coffre chien", "2025-09-07"): 0,
        ("rampe voiture chien", "2025-09-07"): 0,
        ("siège voiture chien", "2025-09-07"): 0,
        ("ceinture chien voiture", "2025-09-07"): 0,
        ("barrière voiture chien", "2025-09-07"): 0,
        ("protection coffre chien", "2025-09-14"): 71,
        ("rampe voiture chien", "2025-09-14"): 66,
        ("siège voiture chien", "2025-09-14"): 0,
        ("ceinture chien voiture", "2025-09-14"): 0,
        ("barrière voiture chien", "2025-09-14"): 0,
    }


def test_google_trends_time_header_refuses_a_missing_requested_term(tmp_path):
    path = tmp_path / "missing-term.csv"
    path.write_text(
        "\n".join([
            '"Time","protection coffre chien","rampe voiture chien","siège voiture chien","barrière voiture chien"',
            '"2025-09-07",0,0,0,0',
            '"2025-09-14",71,66,0,0',
        ]) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(RealDataExportError, match="requested Google Trends query is absent"):
        convert_google_trends_csv(
            path,
            series_id="FR_DOG_CAR_TRAVEL_ACCESSORIES_20260912",
            reference_query="rampe voiture chien",
            queries=["rampe voiture chien", "ceinture chien voiture"],
            captured_at=CAPTURED,
        )


def test_google_trends_time_header_does_not_alias_distinct_belt_queries(tmp_path):
    path = tmp_path / "strict-query.csv"
    path.write_text(
        "\n".join([
            '"Time","protection coffre chien","rampe voiture chien","siège voiture chien","ceinture chien voiture","barrière voiture chien"',
            '"2025-09-07",0,0,0,0,0',
            '"2025-09-14",71,66,0,0,0',
        ]) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(RealDataExportError, match="reference_query"):
        convert_google_trends_csv(
            path,
            series_id="FR_DOG_CAR_TRAVEL_ACCESSORIES_20260912",
            reference_query="ceinture sécurité chien voiture",
            captured_at=CAPTURED,
        )


def test_ebay_builder_deduplicates_listing_ids_and_keeps_proxy_labels():
    records = _marketplace_records()
    listings = [record for record in records if record["provenance"]["record_type"] == "listing"]
    snapshots = [record for record in records if record["provenance"]["record_type"] == "search_snapshot"]
    created_counts = [record for record in records if record["provenance"]["record_type"] == "created_listing_count"]

    assert len(listings) == 1
    assert listings[0]["provenance"]["origin_queries"] == ["rangement cuisine", "rangement sous évier"]
    assert listings[0]["observable_metric"]["directness"] == "DIRECT"
    assert len(snapshots) == 2
    assert {record["observable_metric"]["directness"] for record in snapshots} == {"SUPPLY_PROXY"}
    assert len(created_counts) == 3
    assert all(record["observable_metric"]["directness"] == "SUPPLY_PROXY" for record in created_counts)
    assert all(record["observable_metric"]["time_series_eligible"] is False for record in created_counts)
    assert {record["observable_metric"]["temporal_role"] for record in created_counts} == {"CROSS_SECTIONAL_LISTING_AGE_BUCKET"}


def test_ebay_export_write_uses_the_shared_atomic_marketplace_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(real_data_exports, "MARKETPLACE_IMPORTS_ROOT", tmp_path)
    output = tmp_path / "marketplace.json"

    write_json_export(_marketplace_records(), output)
    write_json_export(_marketplace_records(), output, append=True)

    saved = json.loads(output.read_text(encoding="utf-8"))
    assert len(saved) == 12
    assert (tmp_path / ".marketplace-write.lock").exists()
    assert not list(tmp_path.glob(".*.tmp"))


def test_youtube_builder_keeps_individual_comment_without_author_profile_data():
    records = _community_records()

    assert len(records) == 1
    record = records[0]
    assert record["content"] == "Je cherche une solution plus simple pour mon petit espace."
    assert record["provenance"]["origin_queries"] == ["rangement cuisine", "rangement sous évier"]
    serialised = json.dumps(record)
    assert "personne_non_necessaire" not in serialised
    assert "public-commenter-channel-id" not in serialised
    fingerprint = record["provenance"]["author_fingerprint_sha256"]
    assert len(fingerprint) == 64
    assert all(char in "0123456789abcdef" for char in fingerprint)
    assert record["data_classification"] == "LIVE"


def test_missing_credentials_fail_before_a_transport_call(monkeypatch):
    calls = []
    monkeypatch.delenv("EBAY_CLIENT_ID", raising=False)
    monkeypatch.delenv("EBAY_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    with pytest.raises(CredentialRequiredError):
        EbayBrowseClient(transport=lambda *args: calls.append(args))
    with pytest.raises(CredentialRequiredError):
        YouTubeCommentsClient(transport=lambda *args: calls.append(args))
    assert calls == []


def test_client_errors_do_not_reflect_credentials():
    secret = "never-display-this-secret"
    ebay = EbayBrowseClient(
        client_id="client-id",
        client_secret=secret,
        transport=lambda *args: (_ for _ in ()).throw(OSError("connection reset")),
    )
    with pytest.raises(ApiCollectionError) as excinfo:
        ebay.application_access_token()
    assert secret not in str(excinfo.value)


def test_youtube_comments_disabled_is_explicit_and_not_a_zero_or_secret_leak():
    key = "AIza_fake_key_that_must_not_appear_in_errors_12345"
    client = YouTubeCommentsClient(
        api_key=key,
        transport=lambda *args: {"error": {"code": 403, "errors": [{"reason": "commentsDisabled"}]}},
    )
    with pytest.raises(CommentsDisabledError) as excinfo:
        client.comments_for_video("video-1")
    assert "COMMENTS_DISABLED" in str(excinfo.value)
    assert key not in str(excinfo.value)


def test_valid_triplet_passes_gate_and_report_has_exact_required_fields(tmp_path):
    search, marketplace, community = _write_triplet(tmp_path)
    readiness = validate_real_imports(
        search_path=search,
        marketplace_path=marketplace,
        community_path=community,
        credentials={"EBAY_CLIENT_ID": False, "EBAY_CLIENT_SECRET": False, "YOUTUBE_API_KEY": False},
    )

    assert readiness.ready
    assert readiness.report["READY_FOR_REAL_RUN"] == "YES"
    assert readiness.report["MISSING_CREDENTIALS"] == "NONE"
    assert readiness.report["TEMPORAL_COMPARABILITY"] == "YES"
    assert [line.split(":", 1)[0] for line in readiness.render().splitlines()] == list(REPORT_FIELDS)


def test_community_capture_after_window_is_valid_when_comment_publication_is_in_window(tmp_path):
    search, marketplace, community = _write_triplet(tmp_path)
    payload = json.loads(community.read_text(encoding="utf-8"))
    payload[0]["captured_at"] = "2026-09-10T12:00:00+00:00"
    community.write_text(json.dumps(payload), encoding="utf-8")

    readiness = validate_real_imports(
        search_path=search,
        marketplace_path=marketplace,
        community_path=community,
        credentials={"EBAY_CLIENT_ID": False, "EBAY_CLIENT_SECRET": False, "YOUTUBE_API_KEY": True},
    )

    assert readiness.ready
    assert readiness.report["TEMPORAL_COMPARABILITY"] == "YES"


def test_gate_rejects_synthetic_content_and_secret_patterns(tmp_path):
    search, marketplace, community = _write_triplet(tmp_path)
    payload = json.loads(search.read_text(encoding="utf-8"))
    payload[0]["data_classification"] = "SYNTHETIC_TEST"
    payload[0]["content"] = "AIza123456789012345678901234567890"
    search.write_text(json.dumps(payload), encoding="utf-8")
    readiness = validate_real_imports(
        search_path=search,
        marketplace_path=marketplace,
        community_path=community,
        credentials={"EBAY_CLIENT_ID": True, "EBAY_CLIENT_SECRET": True, "YOUTUBE_API_KEY": True},
    )

    assert not readiness.ready
    assert readiness.report["SYNTHETIC_DATA_PRESENT"] == "YES"
    assert readiness.report["SECRETS_EXPOSED"] == "YES"
    assert readiness.report["SEARCH_TREND_STATUS"] == "INVALID"
    assert contains_secret({"nested": ["AIza123456789012345678901234567890"]})


def test_real_import_cli_preflights_all_three_before_creating_a_journal(tmp_path):
    journal = tmp_path / "kernel-journal.json"
    report = tmp_path / "readiness.md"
    with pytest.raises(SystemExit):
        import_main([
            "--kernel-journal", str(journal),
            "--search-export", str(tmp_path / "missing-search.json"),
            "--marketplace-export", str(tmp_path / "missing-marketplace.json"),
            "--community-export", str(tmp_path / "missing-community.json"),
            "--require-real-triplet",
            "--readiness-report", str(report),
        ])

    assert not journal.exists()
    assert report.exists()
    assert "READY_FOR_REAL_RUN: NO" in report.read_text(encoding="utf-8")
