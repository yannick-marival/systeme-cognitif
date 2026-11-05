"""eBay Marketplace Account Deletion/Closure webhook.

This module is deliberately separate from the opportunity API and Cognitive
Kernel.  It only validates eBay's notification, redacts the local eBay import
records that match the notified account, and writes a minimal, non-personal
audit trail for idempotence.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import ipaddress
import json
import os
import re
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request as UrlRequest
from urllib.request import urlopen

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from agents.collectors.env import load_dotenv
from opportunity_engine.real_data_exports import (
    ApiCollectionError,
    CredentialRequiredError,
    EbayBrowseClient,
)
from opportunity_engine.marketplace_storage import (
    MarketplaceStorageBusy,
    marketplace_write_lock,
    write_json_atomically,
)


ROOT = Path(__file__).parent.parent
MARKETPLACE_IMPORTS_DIR = ROOT / "opportunity_imports"
# The .log extension is covered by the repository's existing logs/*.log ignore
# rule.  Every line is JSON, but intentionally contains no account identifier.
AUDIT_LOG = ROOT / "logs" / "ebay_account_deletion_audit.log"

WEBHOOK_PATH = "/webhooks/ebay/marketplace-account-deletion"
EBAY_NOTIFICATION_PUBLIC_KEY_BASE = "https://api.ebay.com/commerce/notification/v1/public_key/"
PUBLIC_KEY_CACHE_SECONDS = 60 * 60
MAX_PUBLIC_KEY_CACHE_ENTRIES = 128
PUBLIC_KEY_FETCH_WINDOW_SECONDS = 60
MAX_PUBLIC_KEY_FETCHES_PER_WINDOW = 30
MAX_NOTIFICATION_BYTES = 1_000_000
_VERIFICATION_TOKEN = "EBAY_MARKETPLACE_DELETION_VERIFICATION_TOKEN"
_ENDPOINT = "EBAY_MARKETPLACE_DELETION_ENDPOINT"
_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{32,80}")
_IDENTIFIER_KEYS = {
    "username": "username",
    "userid": "userId",
    "eiastoken": "eiasToken",
    # eBay Browse exports also persist the observable seller username in the
    # normalised publisher field.  These aliases are compared exactly, never
    # via a free-text replacement.
    "publisher": "username",
    "sellerusername": "username",
    "selleruserid": "userId",
    "sellereiastoken": "eiasToken",
}

_MUTATION_LOCK = Lock()
_PUBLIC_KEY_LOCK = Lock()
_PUBLIC_KEY_CACHE: dict[str, tuple[str, float]] = {}
_PUBLIC_KEY_FETCH_TIMES: deque[float] = deque()

router = APIRouter()


class WebhookConfigurationError(RuntimeError):
    """The local webhook configuration is absent or unsuitable for eBay."""


class InvalidNotificationError(ValueError):
    """The request does not satisfy the minimal account-deletion contract."""


class SignatureVerificationUnavailable(RuntimeError):
    """A verified notification cannot currently be checked safely."""


@dataclass(frozen=True)
class WebhookSettings:
    verification_token: str
    endpoint: str


@dataclass(frozen=True)
class DeletionNotice:
    notification_id: str
    identifiers: Mapping[str, frozenset[str]]


@dataclass
class RedactionStats:
    files_touched: int = 0
    records_removed: int = 0
    fields_anonymized: int = 0
    nested_records_removed: int = 0


def _is_public_https_endpoint(endpoint: str) -> bool:
    parsed = urlparse(endpoint)
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.casefold()
    if host == "localhost" or host.endswith(".localhost"):
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return True
    return not (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_unspecified
        or address.is_reserved
    )


def get_webhook_settings() -> WebhookSettings:
    """Load only the two compliance settings, never reflecting their values."""
    load_dotenv()
    token = os.environ.get(_VERIFICATION_TOKEN)
    endpoint = os.environ.get(_ENDPOINT)
    if not isinstance(token, str) or not isinstance(endpoint, str):
        raise WebhookConfigurationError("eBay deletion webhook is not configured")
    if not _TOKEN_PATTERN.fullmatch(token) or not _is_public_https_endpoint(endpoint):
        raise WebhookConfigurationError("eBay deletion webhook configuration is invalid")
    return WebhookSettings(verification_token=token, endpoint=endpoint)


def challenge_response(challenge_code: str, settings: WebhookSettings) -> str:
    if not isinstance(challenge_code, str) or not challenge_code:
        raise InvalidNotificationError("challenge code is missing")
    value = (challenge_code + settings.verification_token + settings.endpoint).encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def _canonical_identifier_key(key: object) -> str | None:
    if not isinstance(key, str):
        return None
    return _IDENTIFIER_KEYS.get(key.replace("_", "").casefold())


def _normalise_identifiers(data: Mapping[str, Any]) -> Mapping[str, frozenset[str]]:
    values: dict[str, set[str]] = {name: set() for name in _IDENTIFIER_KEYS.values()}
    for raw_key, raw_value in data.items():
        key = _canonical_identifier_key(raw_key)
        if key is not None and isinstance(raw_value, str) and raw_value:
            values[key].add(raw_value)
    result = {name: frozenset(items) for name, items in values.items() if items}
    if not result:
        raise InvalidNotificationError("notification contains no account identifier")
    return result


def parse_deletion_notification(raw_body: bytes) -> DeletionNotice:
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidNotificationError("notification body is not JSON") from exc
    if not isinstance(payload, Mapping):
        raise InvalidNotificationError("notification root is invalid")
    metadata = payload.get("metadata")
    notification = payload.get("notification")
    if not isinstance(metadata, Mapping) or metadata.get("topic") != "MARKETPLACE_ACCOUNT_DELETION":
        raise InvalidNotificationError("notification topic is invalid")
    if not isinstance(notification, Mapping):
        raise InvalidNotificationError("notification envelope is invalid")
    notification_id = notification.get("notificationId")
    data = notification.get("data")
    if not isinstance(notification_id, str) or not notification_id or not isinstance(data, Mapping):
        raise InvalidNotificationError("notification fields are invalid")
    return DeletionNotice(notification_id=notification_id, identifiers=_normalise_identifiers(data))


def _decode_signature_header(signature_header: str) -> tuple[str, bytes]:
    try:
        decoded = base64.b64decode(signature_header, validate=True)
        envelope = json.loads(decoded.decode("ascii"))
        key_id = envelope.get("kid") if isinstance(envelope, Mapping) else None
        signature = envelope.get("signature") if isinstance(envelope, Mapping) else None
        if not isinstance(key_id, str) or not key_id or len(key_id) > 200:
            raise ValueError("invalid key id")
        if not isinstance(signature, str) or not signature:
            raise ValueError("missing signature")
        return key_id, base64.b64decode(signature, validate=True)
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError, binascii.Error) as exc:
        raise InvalidNotificationError("eBay signature header is invalid") from exc


def _fetch_ebay_public_key(key_id: str) -> str:
    """Retrieve and cache the eBay signing key without logging credentials."""
    # POST handling does not need the challenge settings, so load the local
    # .env here before asking the existing OAuth client for its app token.
    load_dotenv()
    now = monotonic()
    with _PUBLIC_KEY_LOCK:
        for expired_key, (_, expires_at) in tuple(_PUBLIC_KEY_CACHE.items()):
            if expires_at <= now:
                del _PUBLIC_KEY_CACHE[expired_key]
        cached = _PUBLIC_KEY_CACHE.get(key_id)
        if cached is not None and cached[1] > now:
            return cached[0]
        cutoff = now - PUBLIC_KEY_FETCH_WINDOW_SECONDS
        while _PUBLIC_KEY_FETCH_TIMES and _PUBLIC_KEY_FETCH_TIMES[0] <= cutoff:
            _PUBLIC_KEY_FETCH_TIMES.popleft()
        if len(_PUBLIC_KEY_FETCH_TIMES) >= MAX_PUBLIC_KEY_FETCHES_PER_WINDOW:
            raise SignatureVerificationUnavailable("eBay public key is unavailable")
        _PUBLIC_KEY_FETCH_TIMES.append(now)

    try:
        client = EbayBrowseClient()
        access_token = client.application_access_token()
        request = UrlRequest(
            EBAY_NOTIFICATION_PUBLIC_KEY_BASE + quote(key_id, safe=""),
            headers={
                "Accept": "application/json",
                "Authorization": "Bearer " + access_token,
            },
            method="GET",
        )
        with urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (CredentialRequiredError, ApiCollectionError, HTTPError, URLError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SignatureVerificationUnavailable("eBay public key is unavailable") from exc

    key = payload.get("key") if isinstance(payload, Mapping) else None
    if not isinstance(key, str) or not key:
        raise SignatureVerificationUnavailable("eBay public key is unavailable")
    with _PUBLIC_KEY_LOCK:
        while len(_PUBLIC_KEY_CACHE) >= MAX_PUBLIC_KEY_CACHE_ENTRIES:
            _PUBLIC_KEY_CACHE.pop(next(iter(_PUBLIC_KEY_CACHE)))
        _PUBLIC_KEY_CACHE[key_id] = (key, now + PUBLIC_KEY_CACHE_SECONDS)
    return key


def _load_ebay_public_key(key: str):
    """Accept eBay's compact PEM value and its possible DER/base64 equivalent."""
    try:
        if "-----BEGIN PUBLIC KEY-----" in key:
            body = key.replace("-----BEGIN PUBLIC KEY-----", "").replace("-----END PUBLIC KEY-----", "")
            formatted = "-----BEGIN PUBLIC KEY-----\n{}\n-----END PUBLIC KEY-----\n".format(
                "".join(body.split())
            )
            return serialization.load_pem_public_key(formatted.encode("ascii"))
        return serialization.load_der_public_key(base64.b64decode(key, validate=True))
    except (ValueError, TypeError, UnicodeEncodeError, binascii.Error) as exc:
        raise SignatureVerificationUnavailable("eBay public key is invalid") from exc


def _canonical_json_bytes(raw_body: bytes) -> bytes | None:
    try:
        parsed = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return json.dumps(parsed, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def verify_ebay_signature(raw_body: bytes, signature_header: str) -> bool:
    """Validate the ECC/SHA-1 signature contract documented by eBay.

    eBay's own SDK serializes the parsed JSON before verification.  We try the
    raw body first (the least transformed representation) and then that compact
    JSON representation for SDK compatibility.  Both still require a valid
    signature from eBay's cached public key.
    """
    key_id, signature = _decode_signature_header(signature_header)
    public_key = _load_ebay_public_key(_fetch_ebay_public_key(key_id))
    candidates = [raw_body]
    canonical = _canonical_json_bytes(raw_body)
    if canonical is not None and canonical != raw_body:
        candidates.append(canonical)
    for candidate in candidates:
        try:
            public_key.verify(signature, candidate, ec.ECDSA(hashes.SHA1()))
            return True
        except InvalidSignature:
            continue
        except (TypeError, ValueError) as exc:
            raise SignatureVerificationUnavailable("eBay signature cannot be verified") from exc
    return False


def _matches_identifier(key: str, value: object, identifiers: Mapping[str, frozenset[str]]) -> bool:
    if not isinstance(value, str):
        return False
    candidates = identifiers.get(key, frozenset())
    if key == "username":
        return value.casefold() in {item.casefold() for item in candidates}
    return value in candidates


def _parse_embedded_json(value: str) -> Any | None:
    stripped = value.lstrip()
    if not stripped.startswith(("{", "[")):
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return None


def _contains_identifier(value: Any, identifiers: Mapping[str, frozenset[str]]) -> bool:
    if isinstance(value, Mapping):
        for raw_key, item in value.items():
            key = _canonical_identifier_key(raw_key)
            if key is not None and _matches_identifier(key, item, identifiers):
                return True
            if _contains_identifier(item, identifiers):
                return True
        return False
    if isinstance(value, list):
        return any(_contains_identifier(item, identifiers) for item in value)
    if isinstance(value, str):
        parsed = _parse_embedded_json(value)
        return parsed is not None and _contains_identifier(parsed, identifiers)
    return False


def _scrub_value(value: Any, identifiers: Mapping[str, frozenset[str]]) -> tuple[Any, int, int, bool]:
    """Redact only structured identity fields, retaining non-personal evidence."""
    if isinstance(value, str):
        parsed = _parse_embedded_json(value)
        if parsed is None:
            return value, 0, 0, False
        cleaned, fields, nested, changed = _scrub_value(parsed, identifiers)
        if not changed:
            return value, fields, nested, False
        return json.dumps(cleaned, ensure_ascii=False, separators=(",", ":")), fields, nested, True
    if isinstance(value, list):
        cleaned_list: list[Any] = []
        fields = nested = 0
        changed = False
        for item in value:
            cleaned, item_fields, item_nested, item_changed = _scrub_value(item, identifiers)
            cleaned_list.append(cleaned)
            fields += item_fields
            nested += item_nested
            changed = changed or item_changed
        return cleaned_list, fields, nested, changed
    if isinstance(value, Mapping):
        cleaned_dict: dict[str, Any] = {}
        fields = nested = 0
        changed = False
        matched_identity_scope = any(
            (key := _canonical_identifier_key(raw_key)) is not None
            and _matches_identifier(key, item, identifiers)
            for raw_key, item in value.items()
        )
        for raw_key, item in value.items():
            key = _canonical_identifier_key(raw_key)
            if key is not None and (matched_identity_scope or _matches_identifier(key, item, identifiers)):
                fields += 1
                changed = True
                continue
            cleaned, item_fields, item_nested, item_changed = _scrub_value(item, identifiers)
            cleaned_dict[str(raw_key)] = cleaned
            fields += item_fields
            nested += item_nested
            changed = changed or item_changed
        return cleaned_dict, fields, nested, changed
    return value, 0, 0, False


def _remove_all_identity_fields(value: Any) -> tuple[Any, int, bool]:
    """Remove all sibling account identifiers from one already-matched listing."""
    if isinstance(value, str):
        parsed = _parse_embedded_json(value)
        if parsed is None:
            return value, 0, False
        cleaned, fields, changed = _remove_all_identity_fields(parsed)
        if not changed:
            return value, fields, False
        return json.dumps(cleaned, ensure_ascii=False, separators=(",", ":")), fields, True
    if isinstance(value, list):
        cleaned_list: list[Any] = []
        fields = 0
        changed = False
        for item in value:
            cleaned, item_fields, item_changed = _remove_all_identity_fields(item)
            cleaned_list.append(cleaned)
            fields += item_fields
            changed = changed or item_changed
        return cleaned_list, fields, changed
    if isinstance(value, Mapping):
        cleaned_dict: dict[str, Any] = {}
        fields = 0
        changed = False
        for raw_key, item in value.items():
            if _canonical_identifier_key(raw_key) is not None:
                fields += 1
                changed = True
                continue
            cleaned, item_fields, item_changed = _remove_all_identity_fields(item)
            cleaned_dict[str(raw_key)] = cleaned
            fields += item_fields
            changed = changed or item_changed
        return cleaned_dict, fields, changed
    return value, 0, False


def _is_ebay_record(record: Mapping[str, Any]) -> bool:
    platform = record.get("platform")
    if isinstance(platform, str) and platform.casefold() == "ebay":
        return True
    origin = record.get("origin")
    if isinstance(origin, str) and origin.casefold().startswith("ebay:"):
        return True
    provenance = record.get("provenance")
    if not isinstance(provenance, Mapping):
        return False
    source = provenance.get("source")
    marketplace_id = provenance.get("marketplace_id")
    return (
        isinstance(source, str)
        and source.casefold() == "ebay browse api"
    ) or (
        isinstance(marketplace_id, str)
        and re.fullmatch(r"EBAY_[A-Z]{2,3}", marketplace_id) is not None
    )


def _record_type(record: Mapping[str, Any]) -> str | None:
    direct = record.get("record_type")
    if isinstance(direct, str):
        return direct
    provenance = record.get("provenance")
    nested = provenance.get("record_type") if isinstance(provenance, Mapping) else None
    return nested if isinstance(nested, str) else None


def redact_marketplace_payload(payload: Any, identifiers: Mapping[str, frozenset[str]]) -> tuple[Any, RedactionStats, bool]:
    """Return a redacted marketplace export without changing unrelated rows."""
    stats = RedactionStats()
    if not isinstance(payload, list):
        return payload, stats, False
    cleaned_records: list[Any] = []
    changed = False
    for record in payload:
        if not isinstance(record, Mapping) or not _is_ebay_record(record):
            cleaned_records.append(record)
            continue
        matched_listing = _record_type(record) == "listing" and _contains_identifier(record, identifiers)
        cleaned, fields, nested, record_changed = _scrub_value(record, identifiers)
        if matched_listing:
            cleaned, sibling_fields, sibling_changed = _remove_all_identity_fields(cleaned)
            fields += sibling_fields
            record_changed = record_changed or sibling_changed
        cleaned_records.append(cleaned)
        stats.fields_anonymized += fields
        stats.nested_records_removed += nested
        changed = changed or record_changed
    return cleaned_records, stats, changed


def _marketplace_dataset_paths() -> list[Path]:
    """Find every JSON import so eBay rows are found by provenance, not name."""
    if not MARKETPLACE_IMPORTS_DIR.exists():
        return []
    return sorted(path for path in MARKETPLACE_IMPORTS_DIR.rglob("*.json") if path.is_file())


def _path_may_contain_ebay_data(path: Path) -> bool:
    """Recognise declared eBay destinations even if their JSON is unreadable."""
    try:
        relative_parts = path.relative_to(MARKETPLACE_IMPORTS_DIR).parts
    except ValueError:
        relative_parts = path.parts
    return (
        "marketplace" in path.stem.casefold()
        or any(part.casefold() == "ebay" for part in relative_parts)
    )


def _payload_contains_ebay_record(value: Any) -> bool:
    """Detect an unsupported eBay-shaped JSON root and fail closed."""
    if isinstance(value, Mapping):
        return _is_ebay_record(value) or any(_payload_contains_ebay_record(item) for item in value.values())
    if isinstance(value, list):
        return any(_payload_contains_ebay_record(item) for item in value)
    if isinstance(value, str):
        parsed = _parse_embedded_json(value)
        return parsed is not None and _payload_contains_ebay_record(parsed)
    return False


def _has_unsupported_nested_ebay_record(payload: list[Any]) -> bool:
    """Refuse wrappers that could hide an eBay record from targeted redaction."""
    return any(
        not (isinstance(record, Mapping) and _is_ebay_record(record))
        and _payload_contains_ebay_record(record)
        for record in payload
    )


def _write_json_atomically(path: Path, payload: Any) -> None:
    write_json_atomically(path, payload)


def _audit_entries() -> list[dict[str, Any]]:
    if not AUDIT_LOG.exists():
        return []
    entries: list[dict[str, Any]] = []
    try:
        for line in AUDIT_LOG.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            entry = json.loads(line)
            if not isinstance(entry, dict) or not isinstance(entry.get("notification_id"), str):
                raise ValueError("invalid audit entry")
            entries.append(entry)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise SignatureVerificationUnavailable("deletion audit is unavailable") from exc
    return entries


def _append_audit(entry: Mapping[str, Any]) -> None:
    try:
        AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with AUDIT_LOG.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
    except OSError as exc:
        raise SignatureVerificationUnavailable("deletion audit is unavailable") from exc


def process_deletion_notice(notice: DeletionNotice) -> RedactionStats:
    """Redact affected eBay records once, retaining only a non-personal audit."""
    with _MUTATION_LOCK:
        try:
            with marketplace_write_lock(MARKETPLACE_IMPORTS_DIR):
                processed = {entry["notification_id"] for entry in _audit_entries()}
                if notice.notification_id in processed:
                    return RedactionStats()

                total = RedactionStats()
                for path in _marketplace_dataset_paths():
                    try:
                        payload = json.loads(path.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError) as exc:
                        if _path_may_contain_ebay_data(path):
                            raise SignatureVerificationUnavailable("marketplace data is unavailable") from exc
                        continue
                    if not isinstance(payload, list):
                        if _path_may_contain_ebay_data(path) or _payload_contains_ebay_record(payload):
                            raise SignatureVerificationUnavailable("marketplace data is unavailable")
                        continue
                    if _has_unsupported_nested_ebay_record(payload):
                        raise SignatureVerificationUnavailable("marketplace data is unavailable")
                    cleaned, stats, changed = redact_marketplace_payload(payload, notice.identifiers)
                    if changed:
                        _write_json_atomically(path, cleaned)
                        total.files_touched += 1
                    total.records_removed += stats.records_removed
                    total.fields_anonymized += stats.fields_anonymized
                    total.nested_records_removed += stats.nested_records_removed

                _append_audit({
                    "notification_id": notice.notification_id,
                    "topic": "MARKETPLACE_ACCOUNT_DELETION",
                    "processed_at": datetime.now(timezone.utc).isoformat(),
                    "files_touched": total.files_touched,
                    "records_removed": total.records_removed,
                    "fields_anonymized": total.fields_anonymized,
                    "nested_records_removed": total.nested_records_removed,
                })
                return total
        except MarketplaceStorageBusy as exc:
            raise SignatureVerificationUnavailable("marketplace data is unavailable") from exc


@router.get(WEBHOOK_PATH)
def verify_marketplace_account_deletion_endpoint(challenge_code: str | None = None):
    if not challenge_code:
        raise HTTPException(status_code=400, detail="challenge_code is required")
    try:
        response_hash = challenge_response(challenge_code, get_webhook_settings())
    except WebhookConfigurationError as exc:
        raise HTTPException(status_code=503, detail="eBay deletion webhook is not configured") from exc
    return JSONResponse(status_code=200, content={"challengeResponse": response_hash}, media_type="application/json")


@router.post(WEBHOOK_PATH)
async def receive_marketplace_account_deletion(request: Request):
    content_length = request.headers.get("content-length")
    try:
        if content_length is not None and int(content_length) > MAX_NOTIFICATION_BYTES:
            raise HTTPException(status_code=413, detail="notification body is too large")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="invalid eBay account-deletion notification") from exc

    chunks: list[bytes] = []
    body_size = 0
    async for chunk in request.stream():
        body_size += len(chunk)
        if body_size > MAX_NOTIFICATION_BYTES:
            raise HTTPException(status_code=413, detail="notification body is too large")
        chunks.append(chunk)
    raw_body = b"".join(chunks)
    if not raw_body:
        raise HTTPException(status_code=400, detail="invalid eBay account-deletion notification")
    try:
        notice = parse_deletion_notification(raw_body)
    except InvalidNotificationError as exc:
        raise HTTPException(status_code=400, detail="invalid eBay account-deletion notification") from exc

    signature = request.headers.get("X-EBAY-SIGNATURE")
    if not signature:
        raise HTTPException(status_code=412, detail="eBay signature verification failed")
    try:
        verified = await run_in_threadpool(verify_ebay_signature, raw_body, signature)
    except InvalidNotificationError as exc:
        raise HTTPException(status_code=412, detail="eBay signature verification failed") from exc
    except SignatureVerificationUnavailable as exc:
        raise HTTPException(status_code=503, detail="eBay signature verification is unavailable") from exc
    if not verified:
        raise HTTPException(status_code=412, detail="eBay signature verification failed")

    try:
        await run_in_threadpool(process_deletion_notice, notice)
    except SignatureVerificationUnavailable as exc:
        raise HTTPException(status_code=503, detail="eBay deletion processing is unavailable") from exc
    return Response(status_code=204)
