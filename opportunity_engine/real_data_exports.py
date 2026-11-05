"""Authorised exporters for the declared first real-data pilot.

Nothing in this module runs at import time.  Google Trends is intentionally a
manual CSV conversion; eBay and YouTube use their documented public APIs only
when their explicit CLI subcommands are run with locally configured secrets.
All network errors are sanitised so URLs, headers and credentials never leak.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import base64
import csv
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any, Callable, Iterable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from agents.collectors.env import load_dotenv

from .market_pilot import DEFAULT_MARKET_PILOT, DateWindow, MarketPilot
from .marketplace_storage import MarketplaceStorageBusy, marketplace_write_lock, write_json_atomically
from .real_data_validation import contains_secret


ROOT = Path(__file__).parent.parent
MARKETPLACE_IMPORTS_ROOT = ROOT / "opportunity_imports"


class RealDataExportError(RuntimeError):
    """An export cannot be produced truthfully from the supplied source data."""


class CredentialRequiredError(RealDataExportError):
    """A local secret is missing; no request has been made."""


class ApiCollectionError(RealDataExportError):
    """A documented API rejected or could not serve an explicit request."""


Transport = Callable[[str, str, Mapping[str, str], bytes | None], dict[str, Any]]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _aware_iso(value: str | None) -> str:
    if value is None:
        return utc_now_iso()
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(text)
    except (TypeError, ValueError) as exc:
        raise RealDataExportError("captured_at must be an ISO-8601 timestamp with timezone") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise RealDataExportError("captured_at must be an ISO-8601 timestamp with timezone")
    return parsed.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def _date_from_api(value: Any) -> date | None:
    if not isinstance(value, str) or not value:
        return None
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return parsed.date()


def _date_iso_timestamp(value: date, *, end_of_day: bool = False) -> str:
    suffix = "T23:59:59+00:00" if end_of_day else "T00:00:00+00:00"
    return value.isoformat() + suffix


def _json_content(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write_json_export(records: list[dict[str, Any]], path: str | Path, *, append: bool = False) -> None:
    """Write a capture list, refusing a likely credential before it reaches disk."""
    if any(contains_secret(record) for record in records):
        raise RealDataExportError("refusing to write an export containing a likely secret")
    destination = Path(path)

    def write() -> None:
        _write_json_export(records, destination, append=append)

    is_ebay_export = any(
        isinstance(record, Mapping) and str(record.get("platform", "")).casefold() == "ebay"
        for record in records
    )
    if not is_ebay_export:
        write()
        return
    try:
        # The deletion webhook holds the same lock.  It protects a read-modify-
        # write append and prevents an export from overwriting a concurrent
        # account-data redaction.
        with marketplace_write_lock(MARKETPLACE_IMPORTS_ROOT):
            write()
    except MarketplaceStorageBusy as exc:
        raise RealDataExportError("eBay marketplace storage is busy; retry the explicit export") from exc


def _write_json_export(records: list[dict[str, Any]], destination: Path, *, append: bool) -> None:
    """Perform the actual JSON write while the caller holds any needed lock."""
    payload: list[dict[str, Any]] = []
    if append and destination.exists():
        try:
            existing = json.loads(destination.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RealDataExportError("existing export is not a valid JSON list") from exc
        if not isinstance(existing, list):
            raise RealDataExportError("existing export is not a JSON list")
        payload.extend(existing)
    payload.extend(records)
    if any(contains_secret(record) for record in payload):
        raise RealDataExportError("refusing to write an export containing a likely secret")
    destination.parent.mkdir(parents=True, exist_ok=True)
    write_json_atomically(destination, payload)


# ---------------------------------------------------------------------------
# Google Trends manual CSV conversion

_DATE_HEADERS = {"date", "day", "week", "semaine", "month", "mois", "time"}
_HEADER_SUFFIX = re.compile(r"\s*:\s*\([^)]*\)\s*$")


@dataclass(frozen=True)
class TrendsCsv:
    headers: tuple[str, ...]
    delimiter: str
    rows: tuple[tuple[str, tuple[str, ...]], ...]
    sha256: str


def _normalise_topic(value: str) -> str:
    return " ".join(value.casefold().split())


def _topic_from_header(value: str) -> str:
    return _HEADER_SUFFIX.sub("", value).strip()


def _find_trends_header(lines: list[str]) -> tuple[int, str]:
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        for delimiter in (",", ";", "\t"):
            cells = next(csv.reader([line], delimiter=delimiter), [])
            if len(cells) >= 2 and cells[0].strip().casefold() in _DATE_HEADERS:
                return index, delimiter
    raise RealDataExportError("Google Trends CSV header not found; expected Date/Day/Week/Month/Semaine/Mois/Time")


def read_google_trends_csv(path: str | Path) -> TrendsCsv:
    """Read the standard manual Google Trends CSV without downloading it."""
    source = Path(path)
    try:
        raw = source.read_bytes()
        text = raw.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise RealDataExportError("unable to read Google Trends CSV as UTF-8") from exc
    lines = text.splitlines()
    header_index, delimiter = _find_trends_header(lines)
    parsed_rows = list(csv.reader(lines[header_index:], delimiter=delimiter))
    if not parsed_rows or len(parsed_rows[0]) < 2:
        raise RealDataExportError("Google Trends CSV requires a date column and at least one query column")
    headers = tuple(cell.strip() for cell in parsed_rows[0])
    rows: list[tuple[str, tuple[str, ...]]] = []
    raw_data_lines = lines[header_index + 1:]
    for raw_line, cells in zip(raw_data_lines, parsed_rows[1:]):
        if not raw_line.strip() or not cells or not cells[0].strip():
            continue
        if len(cells) < len(headers):
            raise RealDataExportError("Google Trends CSV row has fewer columns than its header")
        try:
            date.fromisoformat(cells[0].strip())
        except ValueError as exc:
            raise RealDataExportError("Google Trends CSV has a non-ISO observation date") from exc
        rows.append((raw_line, tuple(cell.strip() for cell in cells[:len(headers)])))
    if not rows:
        raise RealDataExportError("Google Trends CSV contains no observation rows")
    return TrendsCsv(headers=headers, delimiter=delimiter, rows=tuple(rows), sha256=hashlib.sha256(raw).hexdigest())


def _trends_number(value: str) -> int | float:
    text = value.strip()
    # A relative interest time-series should be numeric.  Censoring (for
    # example '<1') cannot honestly be made into an arbitrary index value.
    if text.startswith("<"):
        raise RealDataExportError("Google Trends censored values cannot be converted to a numeric index")
    try:
        number = float(text.replace(",", "."))
    except ValueError as exc:
        raise RealDataExportError("Google Trends value is not numeric") from exc
    if not 0 <= number <= 100:
        raise RealDataExportError("Google Trends index must stay between 0 and 100")
    return int(number) if number.is_integer() else number


def _periods_for_dates(values: list[date]) -> list[tuple[date, date]]:
    ordered = sorted(values)
    if len(ordered) == 1:
        return [(ordered[0], ordered[0])]
    periods: list[tuple[date, date]] = []
    for index, current in enumerate(ordered):
        if index + 1 < len(ordered):
            next_date = ordered[index + 1]
            periods.append((current, next_date - timedelta(days=1)))
        else:
            cadence = current - ordered[index - 1]
            periods.append((current, current + cadence - timedelta(days=1)))
    return periods


def convert_google_trends_csv(
    path: str | Path,
    *,
    series_id: str,
    reference_query: str,
    comparison_group: str | None = None,
    pilot: MarketPilot = DEFAULT_MARKET_PILOT,
    captured_at: str | None = None,
    queries: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    """Convert one manual CSV to raw import captures; never estimate volume.

    ``series_id`` and ``reference_query`` must be reused across every batch
    intended for cross-topic comparison.  The converter keeps the original CSV
    row as ``content`` and labels values solely as a normalized 0--100 index.
    """
    if not series_id.strip() or not reference_query.strip():
        raise RealDataExportError("series_id and reference_query are required for a comparable Trends export")
    parsed = read_google_trends_csv(path)
    available = [(_topic_from_header(header), position) for position, header in enumerate(parsed.headers[1:], start=1)]
    reference_key = _normalise_topic(reference_query)
    if reference_key not in {_normalise_topic(topic) for topic, _ in available}:
        raise RealDataExportError("the declared reference_query is not present in this Google Trends CSV")
    requested = {_normalise_topic(item) for item in queries} if queries is not None else None
    selected = [(topic, position) for topic, position in available if requested is None or _normalise_topic(topic) in requested]
    if not selected:
        raise RealDataExportError("none of the requested queries is present in this Google Trends CSV")
    missing = requested - {_normalise_topic(topic) for topic, _ in selected} if requested else set()
    if missing:
        raise RealDataExportError("at least one requested Google Trends query is absent from the CSV")
    observed_dates = [date.fromisoformat(cells[0]) for _, cells in parsed.rows]
    if observed_dates != sorted(observed_dates):
        raise RealDataExportError("Google Trends observation dates must be ordered")
    periods = dict(zip(observed_dates, _periods_for_dates(observed_dates)))
    captured = _aware_iso(captured_at)
    group = comparison_group or series_id
    records: list[dict[str, Any]] = []
    for raw_line, cells in parsed.rows:
        observed_on = date.fromisoformat(cells[0])
        period_start, period_end = periods[observed_on]
        for topic, position in selected:
            value = _trends_number(cells[position])
            source_record_id = "google-trends:{}:{}:{}".format(parsed.sha256[:16], position, observed_on.isoformat())
            query_locator = "https://trends.google.com/trends/explore?" + urlencode({
                "date": "{} {}".format(pilot.total.start.isoformat(), pilot.total.end.isoformat()),
                "geo": pilot.geo,
                "q": topic,
            })
            records.append({
                "locator": query_locator,
                "content": raw_line,
                "captured_at": captured,
                "published_at": _date_iso_timestamp(observed_on),
                "publisher": "Google Trends",
                "origin": "Google Trends",
                "platform": "google_trends",
                "primary_authenticated": False,
                "provenance": {
                    **pilot.as_provenance(),
                    "source": "Google Trends",
                    "acquisition_method": "manual_csv_export",
                    "source_record_id": source_record_id,
                    "query": topic,
                    "geo": pilot.geo,
                    "series_id": series_id,
                    "reference_query": reference_query,
                    "comparison_group": group,
                    "csv_column": parsed.headers[position],
                    "source_csv_sha256": parsed.sha256,
                },
                "observable_metric": {
                    "name": "search_interest_index",
                    "value": value,
                    "unit": "google_trends_index_0_100",
                    "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
                    "method": "Google Trends manual CSV export; normalized index retained; common reference series declared as {}".format(reference_query),
                    "directness": "DEMAND_PROXY",
                },
                "data_classification": "IMPORTED_REAL",
            })
    return records


# ---------------------------------------------------------------------------
# eBay Browse API

EBAY_CONFIG_ERROR = "EBAY_CONFIG_ERROR"
EBAY_AUTH_ERROR = "EBAY_AUTH_ERROR"
EBAY_RATE_LIMIT = "EBAY_RATE_LIMIT"
EBAY_NETWORK_ERROR = "EBAY_NETWORK_ERROR"
EBAY_INVALID_RESPONSE = "EBAY_INVALID_RESPONSE"
EBAY_API_BASE = "https://api.ebay.com"
EBAY_OAUTH_SCOPE = "https://api.ebay.com/oauth/api_scope"


def _http_json(method: str, url: str, headers: Mapping[str, str], body: bytes | None, *, service: str) -> dict[str, Any]:
    request = Request(url, data=body, headers=dict(headers), method=method)
    try:
        with urlopen(request, timeout=20) as response:
            raw = response.read().decode("utf-8")
    except HTTPError as exc:
        if exc.code in {401, 403}:
            code = "{}_AUTH_ERROR".format(service)
        elif exc.code == 429:
            code = "{}_RATE_LIMIT".format(service)
        else:
            code = "{}_API_ERROR".format(service)
        # Do not include exc.url, request headers, API body or exception text:
        # all can contain a query key or a bearer token.
        raise ApiCollectionError("{}: HTTP {}".format(code, exc.code)) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ApiCollectionError("{}_NETWORK_ERROR: request failed".format(service)) from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ApiCollectionError("{}_INVALID_RESPONSE: response was not JSON".format(service)) from exc
    if not isinstance(payload, dict):
        raise ApiCollectionError("{}_INVALID_RESPONSE: response root was not an object".format(service))
    return payload


def _youtube_http_json(method: str, url: str, headers: Mapping[str, str], body: bytes | None) -> dict[str, Any]:
    """Read a YouTube error object privately so commentsDisabled can be skipped.

    The returned payload is processed locally by ``YouTubeCommentsClient``;
    neither the URL (which contains the API key) nor the response body is ever
    emitted in an exception.
    """
    request = Request(url, data=body, headers=dict(headers), method=method)
    try:
        with urlopen(request, timeout=20) as response:
            raw = response.read().decode("utf-8")
    except HTTPError as exc:
        try:
            raw = exc.read().decode("utf-8")
            payload = json.loads(raw)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            payload = None
        if isinstance(payload, dict):
            return payload
        if exc.code in {401, 403}:
            raise ApiCollectionError("{}: API key rejected".format(YOUTUBE_AUTH_ERROR)) from exc
        if exc.code == 429:
            raise ApiCollectionError("{}: quota exhausted".format(YOUTUBE_RATE_LIMIT)) from exc
        raise ApiCollectionError("YOUTUBE_API_ERROR: HTTP {}".format(exc.code)) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ApiCollectionError("{}: request failed".format(YOUTUBE_NETWORK_ERROR)) from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ApiCollectionError("{}: response was not JSON".format(YOUTUBE_INVALID_RESPONSE)) from exc
    if not isinstance(payload, dict):
        raise ApiCollectionError("{}: response root was not an object".format(YOUTUBE_INVALID_RESPONSE))
    return payload


class EbayBrowseClient:
    """Minimal application-token client for eBay's documented Browse API."""

    def __init__(
        self,
        client_id: str | None = None,
        client_secret: str | None = None,
        *,
        transport: Transport | None = None,
        api_base: str = EBAY_API_BASE,
    ):
        self._client_id = client_id or os.environ.get("EBAY_CLIENT_ID")
        self._client_secret = client_secret or os.environ.get("EBAY_CLIENT_SECRET")
        missing = [name for name, value in (("EBAY_CLIENT_ID", self._client_id), ("EBAY_CLIENT_SECRET", self._client_secret)) if not value]
        if missing:
            raise CredentialRequiredError(
                "{}: missing {}; create an eBay Developer application, put both values only in local .env, then rerun the eBay exporter".format(
                    EBAY_CONFIG_ERROR, " and ".join(missing)
                )
            )
        self._transport = transport or (lambda method, url, headers, body: _http_json(method, url, headers, body, service="EBAY"))
        self._api_base = api_base.rstrip("/")
        self._access_token: str | None = None

    def _request(self, method: str, url: str, headers: Mapping[str, str], body: bytes | None = None) -> dict[str, Any]:
        try:
            payload = self._transport(method, url, headers, body)
        except ApiCollectionError:
            raise
        except (URLError, TimeoutError, OSError) as exc:
            raise ApiCollectionError("{}: request failed".format(EBAY_NETWORK_ERROR)) from exc
        except Exception as exc:  # transport fakes and malformed clients stay sanitised too
            raise ApiCollectionError("{}: request failed".format(EBAY_NETWORK_ERROR)) from exc
        if not isinstance(payload, dict):
            raise ApiCollectionError("{}: response root was not an object".format(EBAY_INVALID_RESPONSE))
        return payload

    def application_access_token(self) -> str:
        if self._access_token:
            return self._access_token
        credentials = "{}:{}".format(self._client_id, self._client_secret).encode("utf-8")
        basic = base64.b64encode(credentials).decode("ascii")
        body = urlencode({"grant_type": "client_credentials", "scope": EBAY_OAUTH_SCOPE}).encode("ascii")
        payload = self._request(
            "POST",
            self._api_base + "/identity/v1/oauth2/token",
            {"Content-Type": "application/x-www-form-urlencoded", "Authorization": "Basic " + basic},
            body,
        )
        token = payload.get("access_token")
        if not isinstance(token, str) or not token:
            raise ApiCollectionError("{}: token response omitted access token".format(EBAY_INVALID_RESPONSE))
        self._access_token = token
        return token

    def search(self, query: str, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        if not query.strip():
            raise RealDataExportError("eBay query must not be empty")
        if not 1 <= limit <= 200 or offset < 0:
            raise RealDataExportError("eBay limit must be 1..200 and offset must be non-negative")
        endpoint = self._api_base + "/buy/browse/v1/item_summary/search?" + urlencode({
            "q": query,
            "limit": limit,
            "offset": offset,
        })
        return self._request(
            "GET",
            endpoint,
            {
                "Accept": "application/json",
                "Authorization": "Bearer " + self.application_access_token(),
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_FR",
            },
        )


def _price_metric(item: Mapping[str, Any], captured_date: date) -> dict[str, Any]:
    price = item.get("price")
    if isinstance(price, Mapping):
        raw_value = price.get("value")
        currency = price.get("currency")
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            value = None
        if value is not None and value >= 0 and isinstance(currency, str) and currency:
            return {
                "name": "observed_price",
                "value": value,
                "currency": currency,
                "unit": "listing_price",
                "period": {"start": captured_date.isoformat(), "end": captured_date.isoformat()},
                "method": "Visible eBay Browse API price captured for this listing",
                "directness": "DIRECT",
            }
    return {
        "name": "observed_listing_presence",
        "value": 1,
        "unit": "listing",
        "period": {"start": captured_date.isoformat(), "end": captured_date.isoformat()},
        "method": "Listing returned by eBay Browse API search; no price was supplied by the API",
        "directness": "SUPPLY_PROXY",
    }


def _listing_locator(item: Mapping[str, Any]) -> str | None:
    url = item.get("itemWebUrl")
    if isinstance(url, str) and url.startswith(("http://", "https://")):
        return url
    legacy_id = item.get("legacyItemId")
    if isinstance(legacy_id, str) and legacy_id:
        return "https://www.ebay.fr/itm/" + quote(legacy_id, safe="")
    return None


def _ebay_base_provenance(pilot: MarketPilot, source_record_id: str, *, record_type: str) -> dict[str, Any]:
    return {
        **pilot.as_provenance(),
        "source": "eBay Browse API",
        "acquisition_method": "official_browse_api",
        "source_record_id": source_record_id,
        "record_type": record_type,
        "marketplace_id": "EBAY_FR",
        "target_geo": pilot.geo,
        "api_endpoint": "buy/browse/v1/item_summary/search",
    }


def build_ebay_import_records(
    query_payloads: Iterable[tuple[str, Mapping[str, Any]]],
    *,
    pilot: MarketPilot = DEFAULT_MARKET_PILOT,
    captured_at: str | None = None,
) -> list[dict[str, Any]]:
    """Turn received Browse responses into raw captures, deduplicated by item ID.

    The function is deliberately pure: API collection happens elsewhere and
    tests can supply recorded response objects without a network connection.
    """
    captured = _aware_iso(captured_at)
    captured_date = _date_from_api(captured)
    assert captured_date is not None  # established by _aware_iso
    records: list[dict[str, Any]] = []
    items_by_id: dict[str, dict[str, Any]] = {}
    creation_dates: dict[str, date] = {}
    for page_index, (query, payload) in enumerate(query_payloads):
        if not isinstance(payload, Mapping):
            raise RealDataExportError("eBay response payload must be an object")
        summaries = payload.get("itemSummaries", [])
        if not isinstance(summaries, list):
            raise RealDataExportError("eBay response itemSummaries must be a list")
        snapshot_id = "ebay-search:{}:{}:{}".format(
            hashlib.sha256(query.encode("utf-8")).hexdigest()[:12], page_index, captured_date.isoformat()
        )
        records.append({
            "locator": "https://www.ebay.fr/sch/i.html?" + urlencode({"_nkw": query}),
            "content": _json_content(dict(payload)),
            "captured_at": captured,
            "publisher": "eBay",
            "origin": "ebay:EBAY_FR",
            "platform": "ebay",
            "primary_authenticated": False,
            "provenance": {
                **_ebay_base_provenance(pilot, snapshot_id, record_type="search_snapshot"),
                "origin_query": query,
                "returned_items": len(summaries),
                "api_total_returned_verbatim": payload.get("total"),
                "api_offset": payload.get("offset"),
                "api_limit": payload.get("limit"),
            },
            "observable_metric": {
                "name": "listings_observed",
                "value": len(summaries),
                "unit": "listings_observed_in_returned_page",
                "period": {"start": captured_date.isoformat(), "end": captured_date.isoformat()},
                "method": "Count of itemSummaries returned by one official eBay Browse API query page; not total market supply",
                "directness": "SUPPLY_PROXY",
            },
            "data_classification": "LIVE",
        })
        for raw_item in summaries:
            if not isinstance(raw_item, Mapping):
                continue
            listing_id = raw_item.get("itemId") or raw_item.get("legacyItemId")
            locator = _listing_locator(raw_item)
            if not isinstance(listing_id, str) or not listing_id or locator is None:
                # A response fragment without a stable public identity cannot
                # safely become an observation.  Its query-page capture above
                # remains an honest account of what was returned.
                continue
            if listing_id not in items_by_id:
                items_by_id[listing_id] = {"item": dict(raw_item), "queries": [query]}
            elif query not in items_by_id[listing_id]["queries"]:
                items_by_id[listing_id]["queries"].append(query)
    for listing_id, gathered in items_by_id.items():
        item = gathered["item"]
        locator = _listing_locator(item)
        assert locator is not None
        created = _date_from_api(item.get("itemCreationDate"))
        if created is not None:
            creation_dates[listing_id] = created
        seller = item.get("seller") if isinstance(item.get("seller"), Mapping) else {}
        seller_name = seller.get("username") if isinstance(seller.get("username"), str) else None
        source_record_id = "ebay-listing:{}".format(listing_id)
        provenance = {
            **_ebay_base_provenance(pilot, source_record_id, record_type="listing"),
            "listing_id": listing_id,
            "origin_queries": sorted(gathered["queries"]),
            "listing_marketplace_id": item.get("listingMarketplaceId"),
            "item_creation_date": item.get("itemCreationDate"),
            "observable_fields": [
                key for key in (
                    "itemId", "legacyItemId", "itemWebUrl", "title", "shortDescription", "itemCreationDate",
                    "price", "seller", "listingMarketplaceId", "condition", "localizedAspects", "availabilityStatus",
                    "shippingOptions", "deliveryOptions",
                ) if key in item
            ],
        }
        record = {
            "locator": locator,
            "content": _json_content(item),
            "captured_at": captured,
            "publisher": seller_name,
            "origin": "ebay:{}".format(item.get("listingMarketplaceId") or "EBAY_FR"),
            "platform": "ebay",
            "primary_authenticated": False,
            "provenance": provenance,
            "observable_metric": _price_metric(item, captured_date),
            "data_classification": "LIVE",
        }
        if isinstance(item.get("itemCreationDate"), str):
            record["published_at"] = item["itemCreationDate"]
        records.append(record)
    if creation_dates:
        for window in pilot.windows:
            matching_ids = sorted(item_id for item_id, created in creation_dates.items() if window.start <= created <= window.end)
            count_id = "ebay-created-listings:{}:{}".format(window.name.casefold(), captured_date.isoformat())
            records.append({
                "locator": "https://developer.ebay.com/api-docs/buy/browse/resources/item_summary/methods/search",
                "content": _json_content({
                    "record_type": "created_listing_count",
                    "window": window.as_dict(),
                    "listing_ids": matching_ids,
                    "scope": "deduplicated listings returned by this explicit export only",
                }),
                "captured_at": captured,
                "publisher": "eBay",
                "origin": "ebay:EBAY_FR",
                "platform": "ebay",
                "primary_authenticated": False,
                "provenance": {
                    **_ebay_base_provenance(pilot, count_id, record_type="created_listing_count"),
                    "window": window.name,
                    "listing_ids": matching_ids,
                    "creation_date_source": "itemCreationDate returned by Browse API",
                },
                "observable_metric": {
                    "name": "listings_created_in_window",
                    "value": len(matching_ids),
                    "unit": "deduplicated_listings_observed",
                    "period": window.as_dict(),
                    "method": "Cross-sectional age-bucket count of deduplicated listings surviving/ranking in this one Browse API export; not historical marketplace supply and not eligible for velocity",
                    "directness": "SUPPLY_PROXY",
                    "time_series_eligible": False,
                    "temporal_role": "CROSS_SECTIONAL_LISTING_AGE_BUCKET",
                    "limitations": [
                        "SURVIVORSHIP_BIAS",
                        "RANKING_OR_TOP_K_BIAS",
                        "NOT_A_HISTORICAL_SNAPSHOT_SERIES",
                    ],
                },
                "data_classification": "LIVE",
            })
    return records


def collect_ebay_import_records(
    *,
    pilot: MarketPilot = DEFAULT_MARKET_PILOT,
    client: EbayBrowseClient | None = None,
    captured_at: str | None = None,
    limit: int = 50,
    pages_per_topic: int = 1,
) -> list[dict[str, Any]]:
    """Execute explicitly requested official Browse API calls for pilot seeds."""
    if not 1 <= pages_per_topic <= 20:
        raise RealDataExportError("pages_per_topic must be between 1 and 20")
    if client is None:
        load_dotenv()
        client = EbayBrowseClient()
    payloads: list[tuple[str, Mapping[str, Any]]] = []
    for query in pilot.seed_topics:
        for page in range(pages_per_topic):
            payloads.append((query, client.search(query, limit=limit, offset=page * limit)))
    return build_ebay_import_records(payloads, pilot=pilot, captured_at=captured_at)


# ---------------------------------------------------------------------------
# YouTube Data API: public comments only, individually preserved

YOUTUBE_CONFIG_ERROR = "YOUTUBE_CONFIG_ERROR"
YOUTUBE_AUTH_ERROR = "YOUTUBE_AUTH_ERROR"
YOUTUBE_RATE_LIMIT = "YOUTUBE_RATE_LIMIT"
YOUTUBE_NETWORK_ERROR = "YOUTUBE_NETWORK_ERROR"
YOUTUBE_INVALID_RESPONSE = "YOUTUBE_INVALID_RESPONSE"
YOUTUBE_BASE = "https://www.googleapis.com/youtube/v3"


class CommentsDisabledError(ApiCollectionError):
    """A video exposes no public comments; it is skipped, not treated as zero."""


class YouTubeCommentsClient:
    """Small, injectable client for search.list, commentThreads.list and comments.list."""

    def __init__(self, api_key: str | None = None, *, transport: Transport | None = None, api_base: str = YOUTUBE_BASE):
        self._api_key = api_key or os.environ.get("YOUTUBE_API_KEY")
        if not self._api_key:
            raise CredentialRequiredError(
                "{}: missing YOUTUBE_API_KEY; enable YouTube Data API v3, create a restricted key, put it only in local .env, then rerun the YouTube exporter".format(
                    YOUTUBE_CONFIG_ERROR
                )
            )
        self._transport = transport or _youtube_http_json
        self._api_base = api_base.rstrip("/")

    def _get(self, resource: str, params: Mapping[str, Any]) -> dict[str, Any]:
        encoded = dict(params)
        # The official API expects the key in the query string for this
        # unauthenticated flow.  _http_json and every wrapper below avoid
        # reflecting the URL in exceptions.
        encoded["key"] = self._api_key
        endpoint = self._api_base + "/" + resource + "?" + urlencode(encoded)
        try:
            payload = self._transport("GET", endpoint, {"Accept": "application/json"}, None)
        except HTTPError as exc:
            if exc.code in {401, 403}:
                raise ApiCollectionError("{}: API key rejected".format(YOUTUBE_AUTH_ERROR)) from exc
            if exc.code == 429:
                raise ApiCollectionError("{}: quota exhausted".format(YOUTUBE_RATE_LIMIT)) from exc
            raise ApiCollectionError("YOUTUBE_API_ERROR: HTTP {}".format(exc.code)) from exc
        except ApiCollectionError:
            raise
        except (URLError, TimeoutError, OSError) as exc:
            raise ApiCollectionError("{}: request failed".format(YOUTUBE_NETWORK_ERROR)) from exc
        except Exception as exc:
            raise ApiCollectionError("{}: request failed".format(YOUTUBE_NETWORK_ERROR)) from exc
        if not isinstance(payload, dict):
            raise ApiCollectionError("{}: response root was not an object".format(YOUTUBE_INVALID_RESPONSE))
        error = payload.get("error")
        if isinstance(error, Mapping):
            reason = ""
            details = error.get("errors")
            if isinstance(details, list) and details and isinstance(details[0], Mapping):
                reason = str(details[0].get("reason") or "")
            if reason == "commentsDisabled":
                raise CommentsDisabledError("YOUTUBE_COMMENTS_DISABLED: public comments are disabled for this video")
            code = error.get("code")
            if code in {401, 403}:
                raise ApiCollectionError("{}: API key rejected or quota unavailable".format(YOUTUBE_AUTH_ERROR))
            if code == 429:
                raise ApiCollectionError("{}: quota exhausted".format(YOUTUBE_RATE_LIMIT))
            raise ApiCollectionError("{}: API returned an error".format(YOUTUBE_INVALID_RESPONSE))
        return payload

    def search_videos(self, query: str, *, pilot: MarketPilot, limit: int = 10) -> list[dict[str, Any]]:
        if not 1 <= limit <= 50:
            raise RealDataExportError("YouTube videos-per-query must be 1..50")
        payload = self._get("search", {
            "part": "snippet",
            "q": query,
            "type": "video",
            "maxResults": limit,
            "regionCode": pilot.geo,
            "relevanceLanguage": "fr",
            "publishedAfter": _date_iso_timestamp(pilot.total.start),
            "publishedBefore": _date_iso_timestamp(pilot.total.end, end_of_day=True),
            "order": "relevance",
        })
        items = payload.get("items", [])
        if not isinstance(items, list):
            raise ApiCollectionError("{}: search items was not a list".format(YOUTUBE_INVALID_RESPONSE))
        return [item for item in items if isinstance(item, dict)]

    def comments_for_video(
        self,
        video_id: str,
        *,
        max_pages: int = 1,
        include_replies: bool = True,
    ) -> list[tuple[dict[str, Any], dict[str, Any], str]]:
        """Return top-level comments plus every requested reply as separate records."""
        if not 1 <= max_pages <= 20:
            raise RealDataExportError("YouTube comment pages per video must be 1..20")
        comments: list[tuple[dict[str, Any], dict[str, Any], str]] = []
        page_token: str | None = None
        for _ in range(max_pages):
            params: dict[str, Any] = {
                "part": "snippet",
                "videoId": video_id,
                "maxResults": 100,
                "order": "time",
                "textFormat": "plainText",
            }
            if page_token:
                params["pageToken"] = page_token
            payload = self._get("commentThreads", params)
            threads = payload.get("items", [])
            if not isinstance(threads, list):
                raise ApiCollectionError("{}: comment threads was not a list".format(YOUTUBE_INVALID_RESPONSE))
            for thread in threads:
                if not isinstance(thread, dict):
                    continue
                snippet = thread.get("snippet")
                top = snippet.get("topLevelComment") if isinstance(snippet, dict) else None
                if not isinstance(top, dict):
                    continue
                comments.append((thread, top, "commentThreads.list"))
                if include_replies:
                    top_id = top.get("id")
                    if isinstance(top_id, str) and top_id:
                        comments.extend(self._replies(thread, top_id, max_pages=max_pages))
            next_token = payload.get("nextPageToken")
            if not isinstance(next_token, str) or not next_token:
                break
            page_token = next_token
        return comments

    def _replies(self, thread: dict[str, Any], parent_id: str, *, max_pages: int) -> list[tuple[dict[str, Any], dict[str, Any], str]]:
        replies: list[tuple[dict[str, Any], dict[str, Any], str]] = []
        page_token: str | None = None
        for _ in range(max_pages):
            params: dict[str, Any] = {"part": "snippet", "parentId": parent_id, "maxResults": 100, "textFormat": "plainText"}
            if page_token:
                params["pageToken"] = page_token
            payload = self._get("comments", params)
            items = payload.get("items", [])
            if not isinstance(items, list):
                raise ApiCollectionError("{}: replies was not a list".format(YOUTUBE_INVALID_RESPONSE))
            for item in items:
                if isinstance(item, dict):
                    replies.append((thread, item, "comments.list"))
            next_token = payload.get("nextPageToken")
            if not isinstance(next_token, str) or not next_token:
                break
            page_token = next_token
        return replies


def _youtube_text(comment: Mapping[str, Any]) -> tuple[str, str] | None:
    snippet = comment.get("snippet")
    if not isinstance(snippet, Mapping):
        return None
    original = snippet.get("textOriginal")
    if isinstance(original, str) and original:
        return original, "textOriginal"
    display = snippet.get("textDisplay")
    if isinstance(display, str) and display:
        # Public unauthenticated responses commonly expose textDisplay rather
        # than textOriginal.  textFormat=plainText makes it the source's public
        # comment text; provenance records the distinction instead of claiming
        # author-only original text.
        return display, "textDisplay"
    return None


def _youtube_base_provenance(pilot: MarketPilot, source_record_id: str) -> dict[str, Any]:
    return {
        **pilot.as_provenance(),
        "source": "YouTube Data API v3",
        "acquisition_method": "official_youtube_data_api_v3",
        "source_record_id": source_record_id,
        "record_type": "public_comment",
        "region_code": pilot.geo,
        "relevance_language": "fr",
    }


def _youtube_author_fingerprint(comment_snippet: Mapping[str, Any]) -> str | None:
    """Return a stable one-way fingerprint for a public YouTube author ID.

    The raw commenter channel ID and display name are deliberately not stored.
    The fingerprint exists only to measure repeated/distinct public authors for
    provenance diversity; it is not an identity claim and cannot authorize any
    epistemic or business transition.
    """
    value = comment_snippet.get("authorChannelId")
    if isinstance(value, Mapping):
        value = value.get("value")
    if not _nonempty(value):
        return None
    material = "youtube-author-channel-id-v1:" + str(value).strip()
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def build_youtube_comment_import_records(
    discoveries: Iterable[Mapping[str, Any]],
    *,
    pilot: MarketPilot = DEFAULT_MARKET_PILOT,
    captured_at: str | None = None,
) -> list[dict[str, Any]]:
    """Build one record per public comment, merging only repeat discovery provenance.

    Each discovery mapping contains ``query``, ``video``, ``thread``,
    ``comment`` and ``endpoint``.  Commenter profile/display data is
    intentionally not copied.  When the API exposes a stable public author
    channel ID, only a one-way SHA-256 fingerprint is retained for provenance
    diversity accounting.
    """
    captured = _aware_iso(captured_at)
    deduplicated: dict[str, dict[str, Any]] = {}
    for discovery in discoveries:
        query = discovery.get("query")
        video = discovery.get("video")
        thread = discovery.get("thread")
        comment = discovery.get("comment")
        endpoint = discovery.get("endpoint")
        if not _nonempty(query) or not isinstance(video, Mapping) or not isinstance(thread, Mapping) or not isinstance(comment, Mapping):
            continue
        comment_id = comment.get("id")
        text = _youtube_text(comment)
        comment_snippet = comment.get("snippet")
        if not _nonempty(comment_id) or text is None or not isinstance(comment_snippet, Mapping):
            continue
        published_at = comment_snippet.get("publishedAt")
        published_date = _date_from_api(published_at)
        if published_date is None or not (pilot.total.start <= published_date <= pilot.total.end):
            continue
        existing = deduplicated.get(comment_id)
        if existing is None:
            deduplicated[comment_id] = {
                "video": dict(video),
                "thread": dict(thread),
                "comment": dict(comment),
                "endpoints": [str(endpoint or "commentThreads.list")],
                "queries": [str(query)],
            }
        else:
            if str(query) not in existing["queries"]:
                existing["queries"].append(str(query))
            if str(endpoint or "commentThreads.list") not in existing["endpoints"]:
                existing["endpoints"].append(str(endpoint or "commentThreads.list"))
    records: list[dict[str, Any]] = []
    for comment_id, gathered in deduplicated.items():
        video = gathered["video"]
        thread = gathered["thread"]
        comment = gathered["comment"]
        comment_snippet = comment["snippet"]
        video_id = video.get("id", {}).get("videoId") if isinstance(video.get("id"), Mapping) else video.get("video_id")
        if not _nonempty(video_id):
            video_id = comment_snippet.get("videoId")
        thread_id = thread.get("id")
        if not _nonempty(video_id) or not _nonempty(thread_id):
            continue
        text, content_field = _youtube_text(comment) or ("", "")
        video_snippet = video.get("snippet") if isinstance(video.get("snippet"), Mapping) else {}
        channel_id = video_snippet.get("channelId") or comment_snippet.get("channelId")
        channel_title = video_snippet.get("channelTitle")
        author_fingerprint = _youtube_author_fingerprint(comment_snippet)
        source_record_id = "youtube-comment:{}".format(comment_id)
        record = {
            "locator": "https://www.youtube.com/watch?" + urlencode({"v": video_id, "lc": comment_id}),
            "content": text,
            "captured_at": captured,
            "published_at": comment_snippet["publishedAt"],
            "publisher": channel_title if _nonempty(channel_title) else None,
            "origin": "youtube:{}".format(channel_id) if _nonempty(channel_id) else "youtube",
            "platform": "youtube",
            "primary_authenticated": False,
            "provenance": {
                **_youtube_base_provenance(pilot, source_record_id),
                "video_id": video_id,
                "comment_thread_id": thread_id,
                "comment_id": comment_id,
                "parent_comment_id": comment_snippet.get("parentId"),
                "video_channel_id": channel_id,
                "video_channel_title": channel_title,
                **({"author_fingerprint_sha256": author_fingerprint} if author_fingerprint else {}),
                "origin_queries": sorted(gathered["queries"]),
                "api_endpoints": sorted(gathered["endpoints"]),
                "content_field": content_field,
                "text_format": "plainText",
            },
            "data_classification": "LIVE",
        }
        records.append(record)
    return records


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def collect_youtube_comment_import_records(
    *,
    pilot: MarketPilot = DEFAULT_MARKET_PILOT,
    client: YouTubeCommentsClient | None = None,
    captured_at: str | None = None,
    videos_per_query: int = 10,
    comment_pages_per_video: int = 1,
    include_replies: bool = True,
) -> list[dict[str, Any]]:
    """Execute explicitly requested public-comment API calls for pilot seeds."""
    if client is None:
        load_dotenv()
        client = YouTubeCommentsClient()
    discoveries: list[dict[str, Any]] = []
    for query in pilot.seed_topics:
        videos = client.search_videos(query, pilot=pilot, limit=videos_per_query)
        for video in videos:
            video_id = video.get("id", {}).get("videoId") if isinstance(video.get("id"), Mapping) else None
            if not _nonempty(video_id):
                continue
            try:
                comments = client.comments_for_video(
                    video_id, max_pages=comment_pages_per_video, include_replies=include_replies
                )
            except CommentsDisabledError:
                # Deliberately neither a fabricated zero nor a retry through a
                # private endpoint: comments are simply unavailable publicly.
                continue
            for thread, comment, endpoint in comments:
                discoveries.append({
                    "query": query,
                    "video": video,
                    "thread": thread,
                    "comment": comment,
                    "endpoint": endpoint,
                })
    return build_youtube_comment_import_records(discoveries, pilot=pilot, captured_at=captured_at)
