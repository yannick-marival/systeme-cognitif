"""Strict, side-effect-free gate for the first real market-data import.

The generic import contract intentionally also supports fixtures used by the
test suite.  This module is the stricter boundary used for a commercial pilot:
it accepts only explicit real captures from all three required source families
and never instantiates the Cognitive Kernel.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any, Iterable, Mapping
from urllib.parse import parse_qsl, urlparse

from .market_pilot import DEFAULT_MARKET_PILOT, MarketPilot


REAL_CLASSIFICATIONS = {"LIVE", "IMPORTED_REAL"}
SYNTHETIC_CLASSIFICATIONS = {"FIXTURE", "SYNTHETIC_TEST"}
DIRECTNESS = {"DIRECT", "DEMAND_PROXY", "SUPPLY_PROXY"}
REQUIRED_FAMILIES = ("SEARCH_TREND", "MARKETPLACE_COMMERCE", "COMMUNITY_CONVERSATION")
REPORT_FIELDS = (
    "MARKET",
    "SEARCH_TREND_STATUS",
    "MARKETPLACE_STATUS",
    "COMMUNITY_STATUS",
    "SEARCH_ROWS",
    "MARKETPLACE_ROWS",
    "COMMUNITY_ROWS",
    "DATE_RANGE_SEARCH",
    "DATE_RANGE_MARKETPLACE",
    "DATE_RANGE_COMMUNITY",
    "SCHEMA_VALID",
    "SECRETS_EXPOSED",
    "SYNTHETIC_DATA_PRESENT",
    "TEMPORAL_COMPARABILITY",
    "MARKETPLACE_TEMPORAL_MODE",
    "MISSING_CREDENTIALS",
    "MISSING_HUMAN_ACTIONS",
    "READY_FOR_REAL_RUN",
)

_SENSITIVE_KEY = re.compile(
    r"(?:^|[_-])(api[_-]?key|client[_-]?secret|access[_-]?token|authorization|password|token)(?:$|[_-])",
    re.IGNORECASE,
)
_SECRET_VALUE = re.compile(
    r"(?:AIza[0-9A-Za-z_-]{20,}|v\^1\.1\.[A-Za-z0-9._~+/=-]{12,}|"
    r"(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{16,}|"
    r"(?:api[_-]?key|client[_-]?secret|access[_-]?token)\s*[:=])",
    re.IGNORECASE,
)
_SENSITIVE_QUERY_NAMES = {"key", "api_key", "apikey", "token", "access_token", "client_secret"}


@dataclass
class FamilyValidation:
    family: str
    path: Path
    rows: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    dates: list[date] = field(default_factory=list)
    periods: list[tuple[date, date]] = field(default_factory=list)
    secret_found: bool = False
    synthetic_found: bool = False

    @property
    def valid(self) -> bool:
        return bool(self.rows) and not self.errors

    @property
    def date_range(self) -> str:
        if not self.dates and not self.periods:
            return "MISSING"
        dates = list(self.dates)
        for start, end in self.periods:
            dates.extend((start, end))
        return "{} → {}".format(min(dates).isoformat(), max(dates).isoformat())


@dataclass(frozen=True)
class RealDataReadiness:
    """Result of a preflight, safe to inspect before any Kernel write."""

    report: dict[str, str]
    family_errors: dict[str, tuple[str, ...]]
    temporal_errors: tuple[str, ...]

    @property
    def ready(self) -> bool:
        return self.report["READY_FOR_REAL_RUN"] == "YES"

    def render(self) -> str:
        return "\n".join("{}: {}".format(field, self.report[field]) for field in REPORT_FIELDS) + "\n"


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _parse_dateish(value: Any) -> date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    timestamp = _parse_timestamp(value)
    if timestamp is not None:
        return timestamp.date()
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _walk_values(value: Any) -> Iterable[tuple[str | None, Any]]:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            yield str(key), nested
            yield from _walk_values(nested)
    elif isinstance(value, list):
        for nested in value:
            yield None, nested
            yield from _walk_values(nested)


def contains_secret(value: Any) -> bool:
    """Conservatively flag likely credentials without ever returning them."""
    for key, nested in _walk_values(value):
        if key and _SENSITIVE_KEY.search(key):
            return True
        if isinstance(nested, str):
            if _SECRET_VALUE.search(nested):
                return True
            if nested.startswith(("http://", "https://")):
                try:
                    query = parse_qsl(urlparse(nested).query, keep_blank_values=True)
                except ValueError:
                    query = []
                if any(name.lower() in _SENSITIVE_QUERY_NAMES for name, _ in query):
                    return True
    return False


def _add_error(result: FamilyValidation, index: int, code: str) -> None:
    # Codes contain no external values, so a malformed row cannot reflect a
    # secret into a terminal or readiness report.
    result.errors.append("{}[{}]:{}".format(result.family, index, code))


def _validate_metric(row: dict[str, Any], index: int, result: FamilyValidation) -> dict[str, Any] | None:
    metric = row.get("observable_metric")
    if not isinstance(metric, dict):
        _add_error(result, index, "MISSING_OBSERVABLE_METRIC")
        return None
    value = metric.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _add_error(result, index, "METRIC_VALUE_NOT_NUMERIC")
    elif value < 0:
        _add_error(result, index, "METRIC_VALUE_NEGATIVE")
    if not _nonempty_string(metric.get("unit")):
        _add_error(result, index, "METRIC_UNIT_MISSING")
    if not _nonempty_string(metric.get("method")):
        _add_error(result, index, "METRIC_METHOD_MISSING")
    if metric.get("directness") not in DIRECTNESS:
        _add_error(result, index, "METRIC_DIRECTNESS_INVALID")
    period = metric.get("period")
    if not isinstance(period, dict):
        _add_error(result, index, "METRIC_PERIOD_MISSING")
        return metric
    start = _parse_dateish(period.get("start"))
    end = _parse_dateish(period.get("end"))
    if start is None or end is None:
        _add_error(result, index, "METRIC_PERIOD_INVALID")
    elif start > end:
        _add_error(result, index, "METRIC_PERIOD_UNORDERED")
    else:
        result.periods.append((start, end))
    return metric


def _validate_common(row: Any, index: int, result: FamilyValidation, pilot: MarketPilot) -> dict[str, Any] | None:
    if not isinstance(row, dict):
        _add_error(result, index, "ROW_NOT_OBJECT")
        return None
    if contains_secret(row):
        result.secret_found = True
        _add_error(result, index, "SECRET_PATTERN_DETECTED")
    classification = row.get("data_classification")
    if classification in SYNTHETIC_CLASSIFICATIONS:
        result.synthetic_found = True
        _add_error(result, index, "SYNTHETIC_OR_FIXTURE_CLASSIFICATION")
    elif classification not in REAL_CLASSIFICATIONS:
        _add_error(result, index, "REAL_CLASSIFICATION_REQUIRED")
    for field in ("locator", "content", "captured_at", "platform"):
        if not _nonempty_string(row.get(field)):
            _add_error(result, index, "{}_MISSING".format(field.upper()))
    if _nonempty_string(row.get("locator")):
        parsed = urlparse(row["locator"])
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            _add_error(result, index, "LOCATOR_NOT_HTTP_URL")
    captured_at = _parse_timestamp(row.get("captured_at"))
    if captured_at is None:
        _add_error(result, index, "CAPTURED_AT_NOT_AWARE_ISO8601")
    else:
        result.dates.append(captured_at.date())
    if "published_at" in row and row.get("published_at") is not None:
        published_at = _parse_timestamp(row.get("published_at"))
        if published_at is None:
            _add_error(result, index, "PUBLISHED_AT_NOT_AWARE_ISO8601")
        else:
            result.dates.append(published_at.date())
    if "primary_authenticated" in row and not isinstance(row["primary_authenticated"], bool):
        _add_error(result, index, "PRIMARY_AUTHENTICATED_NOT_BOOLEAN")
    provenance = row.get("provenance")
    if not isinstance(provenance, dict) or not provenance:
        _add_error(result, index, "PROVENANCE_MISSING")
        return row
    for field, expected in pilot.as_provenance().items():
        if provenance.get(field) != expected:
            _add_error(result, index, "PROVENANCE_{}_MISMATCH".format(field.upper()))
    for field in ("source", "acquisition_method", "source_record_id"):
        if not _nonempty_string(provenance.get(field)):
            _add_error(result, index, "PROVENANCE_{}_MISSING".format(field.upper()))
    return row


def _validate_search(row: dict[str, Any], index: int, result: FamilyValidation) -> None:
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        return
    for field in ("query", "series_id", "reference_query", "comparison_group"):
        if not _nonempty_string(provenance.get(field)):
            _add_error(result, index, "SEARCH_{}_MISSING".format(field.upper()))
    if provenance.get("geo") != "FR":
        _add_error(result, index, "SEARCH_GEO_NOT_FR")
    metric = _validate_metric(row, index, result)
    if not isinstance(metric, dict):
        return
    if metric.get("directness") != "DEMAND_PROXY":
        _add_error(result, index, "SEARCH_DIRECTNESS_NOT_DEMAND_PROXY")
    unit = metric.get("unit")
    if not isinstance(unit, str) or unit != "google_trends_index_0_100":
        _add_error(result, index, "SEARCH_UNIT_NOT_TRENDS_INDEX")
    value = metric.get("value")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and not 0 <= value <= 100:
        _add_error(result, index, "SEARCH_INDEX_OUT_OF_RANGE")
    if not _nonempty_string(row.get("published_at")):
        _add_error(result, index, "SEARCH_PUBLISHED_AT_MISSING")


def _validate_marketplace(row: dict[str, Any], index: int, result: FamilyValidation, listing_ids: set[str]) -> None:
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        return
    if provenance.get("marketplace_id") != "EBAY_FR":
        _add_error(result, index, "MARKETPLACE_ID_NOT_EBAY_FR")
    if provenance.get("target_geo") != "FR":
        _add_error(result, index, "MARKETPLACE_TARGET_GEO_NOT_FR")
    record_type = provenance.get("record_type")
    if record_type not in {"listing", "search_snapshot", "created_listing_count"}:
        _add_error(result, index, "MARKETPLACE_RECORD_TYPE_INVALID")
    metric = _validate_metric(row, index, result)
    if not isinstance(metric, dict):
        return
    if record_type in {"search_snapshot", "created_listing_count"} and metric.get("directness") != "SUPPLY_PROXY":
        _add_error(result, index, "MARKETPLACE_COUNT_NOT_SUPPLY_PROXY")
    if record_type == "created_listing_count":
        # Legacy exports are still valid real observations, but these three age
        # buckets are explicitly never treated as a historical supply series.
        if metric.get("time_series_eligible") not in {None, False}:
            _add_error(result, index, "MARKETPLACE_AGE_BUCKET_MUST_NOT_BE_TIME_SERIES")
        role = metric.get("temporal_role")
        if role not in {None, "CROSS_SECTIONAL_LISTING_AGE_BUCKET"}:
            _add_error(result, index, "MARKETPLACE_AGE_BUCKET_TEMPORAL_ROLE_INVALID")
    if record_type == "listing":
        listing_id = provenance.get("listing_id")
        if not _nonempty_string(listing_id):
            _add_error(result, index, "LISTING_ID_MISSING")
        elif listing_id in listing_ids:
            _add_error(result, index, "DUPLICATE_LISTING_ID")
        else:
            listing_ids.add(listing_id)
        if not _nonempty_string(row.get("published_at")):
            _add_error(result, index, "LISTING_CREATION_DATE_MISSING")
        if metric.get("name") == "observed_price":
            if metric.get("directness") != "DIRECT":
                _add_error(result, index, "PRICE_NOT_DIRECT")
            if not _nonempty_string(metric.get("currency")):
                _add_error(result, index, "PRICE_CURRENCY_MISSING")


def _validate_community(row: dict[str, Any], index: int, result: FamilyValidation, comment_ids: set[str]) -> None:
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        return
    for field in ("video_id", "comment_thread_id", "comment_id"):
        if not _nonempty_string(provenance.get(field)):
            _add_error(result, index, "COMMUNITY_{}_MISSING".format(field.upper()))
    origin_queries = provenance.get("origin_queries")
    if not isinstance(origin_queries, list) or not origin_queries or not all(_nonempty_string(item) for item in origin_queries):
        _add_error(result, index, "COMMUNITY_ORIGIN_QUERIES_MISSING")
    if provenance.get("region_code") != "FR":
        _add_error(result, index, "COMMUNITY_REGION_NOT_FR")
    if provenance.get("relevance_language") != "fr":
        _add_error(result, index, "COMMUNITY_LANGUAGE_NOT_FR")
    author_fingerprint = provenance.get("author_fingerprint_sha256")
    if author_fingerprint is not None:
        if not isinstance(author_fingerprint, str) or re.fullmatch(r"[0-9a-f]{64}", author_fingerprint) is None:
            _add_error(result, index, "COMMUNITY_AUTHOR_FINGERPRINT_INVALID")
    comment_id = provenance.get("comment_id")
    if _nonempty_string(comment_id):
        if comment_id in comment_ids:
            _add_error(result, index, "DUPLICATE_COMMENT_ID")
        else:
            comment_ids.add(comment_id)
    if not _nonempty_string(row.get("published_at")):
        _add_error(result, index, "COMMUNITY_PUBLISHED_AT_MISSING")


def _load_family(path: str | Path, family: str, pilot: MarketPilot) -> FamilyValidation:
    result = FamilyValidation(family=family, path=Path(path))
    if not result.path.exists():
        result.errors.append("{}:FILE_MISSING".format(family))
        return result
    try:
        payload = json.loads(result.path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        result.errors.append("{}:INVALID_JSON".format(family))
        return result
    if not isinstance(payload, list):
        result.errors.append("{}:ROOT_NOT_LIST".format(family))
        return result
    result.rows = payload
    if not payload:
        result.errors.append("{}:EMPTY_EXPORT".format(family))
        return result
    listing_ids: set[str] = set()
    comment_ids: set[str] = set()
    source_record_ids: set[str] = set()
    for index, raw_row in enumerate(payload):
        row = _validate_common(raw_row, index, result, pilot)
        if not isinstance(row, dict):
            continue
        provenance = row.get("provenance")
        if isinstance(provenance, dict) and _nonempty_string(provenance.get("source_record_id")):
            record_id = provenance["source_record_id"]
            if record_id in source_record_ids:
                _add_error(result, index, "DUPLICATE_SOURCE_RECORD_ID")
            source_record_ids.add(record_id)
        if family == "SEARCH_TREND":
            _validate_search(row, index, result)
        elif family == "MARKETPLACE_COMMERCE":
            _validate_marketplace(row, index, result, listing_ids)
        else:
            _validate_community(row, index, result, comment_ids)
    return result


def _temporal_errors(families: Mapping[str, FamilyValidation], pilot: MarketPilot) -> list[str]:
    if not all(families[family].valid for family in REQUIRED_FAMILIES):
        return ["TEMPORAL_NOT_EVALUABLE_UNTIL_SCHEMA_VALID"]
    errors: list[str] = []
    search_rows = families["SEARCH_TREND"].rows
    groups: dict[tuple[str, str, str], dict[str, list[tuple[date, date]]]] = {}
    for row in search_rows:
        provenance = row["provenance"]
        metric = row["observable_metric"]
        period = metric["period"]
        start = _parse_dateish(period["start"])
        end = _parse_dateish(period["end"])
        if start is None or end is None:
            continue
        key = (provenance["series_id"], provenance["reference_query"], provenance["comparison_group"])
        groups.setdefault(key, {}).setdefault(provenance["query"], []).append((start, end))
    if len(groups) != 1:
        errors.append("SEARCH_COMMON_REFERENCE_SERIES_REQUIRED")
    for query_periods in groups.values():
        for query, periods in query_periods.items():
            start = min(item[0] for item in periods)
            end = max(item[1] for item in periods)
            if start > pilot.total.start or end < pilot.total.end:
                errors.append("SEARCH_SERIES_DOES_NOT_COVER_TOTAL:{}".format(query))
    for family in ("MARKETPLACE_COMMERCE", "COMMUNITY_CONVERSATION"):
        dates = families[family].dates
        if not dates or not any(pilot.total.start <= item <= pilot.total.end for item in dates):
            errors.append("{}_NO_DATE_IN_TOTAL_PERIOD".format(family))
    # ``captured_at`` describes when the authorised API was queried, not when
    # a public conversation occurred.  A collection made the day after a
    # closed reference window must remain valid when every source comment was
    # actually published inside that window.  The old check mixed both fields
    # through FamilyValidation.dates and therefore rejected valid real data.
    community_dates = []
    for row in families["COMMUNITY_CONVERSATION"].rows:
        published = _parse_dateish(row.get("published_at")) if isinstance(row, dict) else None
        if published is not None:
            community_dates.append(published)
    if any(item < pilot.total.start or item > pilot.total.end for item in community_dates):
        errors.append("COMMUNITY_DATE_OUTSIDE_TOTAL_PERIOD")
    return errors


def _credential_presence() -> dict[str, bool]:
    """Load local .env if present, returning booleans only -- never values."""
    try:
        from agents.collectors.env import load_dotenv

        load_dotenv()
    except (ImportError, OSError):
        # The absence of a convenience loader must not become a way to bypass
        # the import gate.  Environment variables can still be used directly.
        pass
    return {
        "EBAY_CLIENT_ID": bool(os.environ.get("EBAY_CLIENT_ID")),
        "EBAY_CLIENT_SECRET": bool(os.environ.get("EBAY_CLIENT_SECRET")),
        "YOUTUBE_API_KEY": bool(os.environ.get("YOUTUBE_API_KEY")),
    }


def _status(family: str, result: FamilyValidation, credentials: Mapping[str, bool]) -> str:
    if result.valid:
        return "READY"
    missing = any(error.endswith("FILE_MISSING") or error.endswith("EMPTY_EXPORT") for error in result.errors)
    if family == "SEARCH_TREND" and missing:
        return "MISSING_MANUAL_CSV"
    if family == "MARKETPLACE_COMMERCE" and missing:
        if not credentials.get("EBAY_CLIENT_ID") or not credentials.get("EBAY_CLIENT_SECRET"):
            return "BLOCKED_MISSING_EBAY_CREDENTIALS"
        return "MISSING_EBAY_EXPORT"
    if family == "COMMUNITY_CONVERSATION" and missing:
        if not credentials.get("YOUTUBE_API_KEY"):
            return "BLOCKED_MISSING_YOUTUBE_API_KEY"
        return "MISSING_YOUTUBE_EXPORT"
    return "INVALID"


def _human_actions(
    families: Mapping[str, FamilyValidation],
    credentials: Mapping[str, bool],
    secrets_exposed: bool,
    pilot: MarketPilot,
) -> tuple[list[str], list[str]]:
    actions: list[str] = []
    missing_credentials: list[str] = []
    if not families["SEARCH_TREND"].valid:
        actions.append(
            "Google Trends: export a {} CSV for {} to {} using one declared common reference series, then run the trends converter".format(
                pilot.territory, pilot.total.start.isoformat(), pilot.total.end.isoformat()
            )
        )
    if not families["MARKETPLACE_COMMERCE"].valid:
        ebay_missing = [name for name in ("EBAY_CLIENT_ID", "EBAY_CLIENT_SECRET") if not credentials.get(name)]
        if ebay_missing:
            missing_credentials.extend(ebay_missing)
            actions.append(
                "eBay: create or open an eBay Developer application, place its Client ID and Client Secret only in local .env as EBAY_CLIENT_ID and EBAY_CLIENT_SECRET; the exporter mints its application access token in memory"
            )
        else:
            actions.append("eBay: run the official Browse API exporter to create opportunity_imports/marketplace.json")
    if not families["COMMUNITY_CONVERSATION"].valid:
        if not credentials.get("YOUTUBE_API_KEY"):
            missing_credentials.append("YOUTUBE_API_KEY")
            actions.append(
                "YouTube: enable YouTube Data API v3 in Google Cloud, create a restricted API key, and place it only in local .env as YOUTUBE_API_KEY"
            )
        else:
            actions.append("YouTube: run the official Data API exporter to create opportunity_imports/community.json")
    if secrets_exposed:
        actions.append("Remove the detected secret from every import file and regenerate the affected export")
    return missing_credentials, actions


def validate_real_imports(
    *,
    search_path: str | Path,
    marketplace_path: str | Path,
    community_path: str | Path,
    pilot: MarketPilot = DEFAULT_MARKET_PILOT,
    credentials: Mapping[str, bool] | None = None,
) -> RealDataReadiness:
    """Validate all three files atomically, without creating a Kernel or data run."""
    credential_state = dict(credentials) if credentials is not None else _credential_presence()
    families = {
        "SEARCH_TREND": _load_family(search_path, "SEARCH_TREND", pilot),
        "MARKETPLACE_COMMERCE": _load_family(marketplace_path, "MARKETPLACE_COMMERCE", pilot),
        "COMMUNITY_CONVERSATION": _load_family(community_path, "COMMUNITY_CONVERSATION", pilot),
    }
    temporal_errors = _temporal_errors(families, pilot)
    secrets_exposed = any(item.secret_found for item in families.values())
    synthetic_present = any(item.synthetic_found for item in families.values())
    schema_valid = all(item.valid for item in families.values())
    missing_credentials, actions = _human_actions(families, credential_state, secrets_exposed, pilot)
    temporal = "NOT_EVALUABLE" if not schema_valid else ("YES" if not temporal_errors else "NO")
    ready = schema_valid and not secrets_exposed and not synthetic_present and temporal == "YES"
    report = {
        "MARKET": pilot.market_id,
        "SEARCH_TREND_STATUS": _status("SEARCH_TREND", families["SEARCH_TREND"], credential_state),
        "MARKETPLACE_STATUS": _status("MARKETPLACE_COMMERCE", families["MARKETPLACE_COMMERCE"], credential_state),
        "COMMUNITY_STATUS": _status("COMMUNITY_CONVERSATION", families["COMMUNITY_CONVERSATION"], credential_state),
        "SEARCH_ROWS": str(len(families["SEARCH_TREND"].rows)),
        "MARKETPLACE_ROWS": str(len(families["MARKETPLACE_COMMERCE"].rows)),
        "COMMUNITY_ROWS": str(len(families["COMMUNITY_CONVERSATION"].rows)),
        "DATE_RANGE_SEARCH": families["SEARCH_TREND"].date_range,
        "DATE_RANGE_MARKETPLACE": families["MARKETPLACE_COMMERCE"].date_range,
        "DATE_RANGE_COMMUNITY": families["COMMUNITY_CONVERSATION"].date_range,
        "SCHEMA_VALID": "YES" if schema_valid else "NO",
        "SECRETS_EXPOSED": "YES" if secrets_exposed else "NO",
        "SYNTHETIC_DATA_PRESENT": "YES" if synthetic_present else "NO",
        "TEMPORAL_COMPARABILITY": temporal,
        "MARKETPLACE_TEMPORAL_MODE": "CROSS_SECTIONAL_ONLY",
        "MISSING_CREDENTIALS": ", ".join(missing_credentials) if missing_credentials else "NONE",
        "MISSING_HUMAN_ACTIONS": " | ".join(actions) if actions else "NONE",
        "READY_FOR_REAL_RUN": "YES" if ready else "NO",
    }
    return RealDataReadiness(
        report=report,
        family_errors={family: tuple(item.errors) for family, item in families.items()},
        temporal_errors=tuple(temporal_errors),
    )


def write_readiness_report(readiness: RealDataReadiness, path: str | Path) -> None:
    """Persist precisely the required report fields, and nothing confidential."""
    Path(path).write_text(readiness.render(), encoding="utf-8")
