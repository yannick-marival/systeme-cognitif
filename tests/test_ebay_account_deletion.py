import base64
import hashlib
import json

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from api import ebay_account_deletion as webhook
from api.main import app


PATH = "/webhooks/ebay/marketplace-account-deletion"
TEST_TOKEN = "test_deletion_token_123456789012345"
TEST_ENDPOINT = "https://webhook.example.test/webhooks/ebay/marketplace-account-deletion"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(webhook, "MARKETPLACE_IMPORTS_DIR", tmp_path)
    monkeypatch.setattr(webhook, "AUDIT_LOG", tmp_path / "logs" / "ebay_account_deletion_audit.log")
    monkeypatch.setattr(webhook, "load_dotenv", lambda: None)
    monkeypatch.setenv("EBAY_MARKETPLACE_DELETION_VERIFICATION_TOKEN", TEST_TOKEN)
    monkeypatch.setenv("EBAY_MARKETPLACE_DELETION_ENDPOINT", TEST_ENDPOINT)
    webhook._PUBLIC_KEY_CACHE.clear()
    webhook._PUBLIC_KEY_FETCH_TIMES.clear()
    return TestClient(app)


def _notification(notification_id="notice-1", *, username="seller-to-delete", data=None):
    return {
        "metadata": {"topic": "MARKETPLACE_ACCOUNT_DELETION", "schemaVersion": "1.0"},
        "notification": {
            "notificationId": notification_id,
            "eventDate": "2026-09-10T10:00:00Z",
            "publishDate": "2026-09-10T10:00:01Z",
            "data": data if data is not None else {"username": username, "userId": "user-immutable-1", "eiasToken": "eias-token-1"},
        },
    }


def _signed_request(monkeypatch, payload):
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    monkeypatch.setattr(webhook, "_fetch_ebay_public_key", lambda key_id: public_key)
    raw_body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    signature = private_key.sign(raw_body, ec.ECDSA(hashes.SHA1()))
    signature_envelope = {
        "kid": "test-key",
        "signature": base64.b64encode(signature).decode("ascii"),
    }
    header = base64.b64encode(
        json.dumps(signature_envelope, separators=(",", ":")).encode("ascii")
    ).decode("ascii")
    return raw_body, {"Content-Type": "application/json", "X-EBAY-SIGNATURE": header}


def _audit_entries():
    if not webhook.AUDIT_LOG.exists():
        return []
    return [json.loads(line) for line in webhook.AUDIT_LOG.read_text(encoding="utf-8").splitlines() if line]


def test_get_challenge_returns_exact_sha256_json(client):
    challenge_code = "challenge-code-from-ebay"
    response = client.get(PATH, params={"challenge_code": challenge_code})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    expected = hashlib.sha256((challenge_code + TEST_TOKEN + TEST_ENDPOINT).encode("utf-8")).hexdigest()
    assert response.json() == {"challengeResponse": expected}
    assert TEST_TOKEN not in response.text


def test_get_challenge_without_configuration_is_generic(client, monkeypatch):
    monkeypatch.delenv("EBAY_MARKETPLACE_DELETION_VERIFICATION_TOKEN")
    response = client.get(PATH, params={"challenge_code": "challenge"})

    assert response.status_code == 503
    assert TEST_TOKEN not in response.text


@pytest.mark.parametrize("params", [{}, {"challenge_code": ""}])
def test_get_challenge_rejects_missing_or_empty_code(client, params):
    response = client.get(PATH, params=params)
    assert response.status_code == 400


def test_post_accepts_a_valid_signed_notification(client, monkeypatch):
    raw_body, headers = _signed_request(monkeypatch, _notification("notice-accepted"))
    response = client.post(PATH, content=raw_body, headers=headers)

    assert response.status_code == 204
    assert response.content == b""
    entries = _audit_entries()
    assert len(entries) == 1
    assert entries[0]["notification_id"] == "notice-accepted"
    assert "seller-to-delete" not in webhook.AUDIT_LOG.read_text(encoding="utf-8")
    assert TEST_TOKEN not in webhook.AUDIT_LOG.read_text(encoding="utf-8")


def test_post_rejects_missing_signature_without_an_audit(client):
    response = client.post(PATH, json=_notification())
    assert response.status_code == 412
    assert not webhook.AUDIT_LOG.exists()


def test_post_rejects_a_non_deletion_topic_without_an_audit(client):
    payload = _notification()
    payload["metadata"]["topic"] = "UNRELATED_TOPIC"

    response = client.post(PATH, json=payload)

    assert response.status_code == 400
    assert not webhook.AUDIT_LOG.exists()


def test_post_rejects_an_invalid_signature_without_an_audit(client):
    response = client.post(
        PATH,
        json=_notification(),
        headers={"X-EBAY-SIGNATURE": "not-a-valid-ebay-signature"},
    )
    assert response.status_code == 412
    assert not webhook.AUDIT_LOG.exists()


def test_post_rejects_an_oversized_declared_body_without_reading_or_audit(client):
    response = client.post(
        PATH,
        content=b"{}",
        headers={"Content-Type": "application/json", "Content-Length": str(webhook.MAX_NOTIFICATION_BYTES + 1)},
    )
    assert response.status_code == 413
    assert not webhook.AUDIT_LOG.exists()


def test_duplicate_notification_is_idempotent(client, monkeypatch):
    raw_body, headers = _signed_request(monkeypatch, _notification("notice-duplicate"))

    assert client.post(PATH, content=raw_body, headers=headers).status_code == 204
    assert client.post(PATH, content=raw_body, headers=headers).status_code == 204

    entries = _audit_entries()
    assert [entry["notification_id"] for entry in entries] == ["notice-duplicate"]


def test_targeted_redaction_removes_only_affected_ebay_data(client, monkeypatch, tmp_path):
    archive = tmp_path / "archive"
    archive.mkdir()
    # The non-standard name proves discovery comes from eBay provenance rather
    # than an output filename convention.
    marketplace = archive / "evidence-batch.json"
    marketplace.write_text(
        json.dumps([
            {
                "platform": "ebay",
                "publisher": "seller-to-delete",
                "provenance": {"source": "eBay Browse API", "record_type": "listing"},
                "content": json.dumps({"itemId": "target-item", "seller": {"username": "seller-to-delete", "userId": "user-immutable-1"}}),
            },
            {
                "platform": "ebay",
                "publisher": "seller-to-keep",
                "provenance": {"source": "eBay Browse API", "record_type": "listing"},
                "content": json.dumps({"itemId": "keep-item", "seller": {"username": "seller-to-keep", "userId": "user-immutable-2"}}),
            },
            {
                "platform": "ebay",
                "provenance": {"source": "eBay Browse API", "record_type": "search_snapshot"},
                "content": json.dumps({"itemSummaries": [
                    {"itemId": "target-in-snapshot", "seller": {"username": "seller-to-delete"}},
                    {"itemId": "keep-in-snapshot", "seller": {"username": "seller-to-keep"}},
                ]}),
            },
            {
                "platform": "ebay",
                "publisher": "seller-to-delete",
                "provenance": {"source": "eBay Browse API", "record_type": "created_listing_count"},
                "content": "aggregate evidence without another identifier",
            },
            {
                "platform": "youtube",
                # The same string must remain outside eBay data; redaction is
                # provenance-scoped rather than a global text replacement.
                "publisher": "seller-to-delete",
                "content": "unrelated evidence",
            },
        ], ensure_ascii=False),
        encoding="utf-8",
    )
    raw_body, headers = _signed_request(monkeypatch, _notification("notice-redaction"))

    assert client.post(PATH, content=raw_body, headers=headers).status_code == 204

    saved = json.loads(marketplace.read_text(encoding="utf-8"))
    assert len(saved) == 5
    assert all(
        record.get("publisher") != "seller-to-delete"
        for record in saved
        if isinstance(record, dict) and record.get("platform") == "ebay"
    )
    assert any(record.get("publisher") == "seller-to-keep" for record in saved)
    target_listing = next(record for record in saved if json.loads(record.get("content", "{}") or "{}").get("itemId") == "target-item")
    assert "publisher" not in target_listing
    assert json.loads(target_listing["content"])["seller"] == {}
    snapshot = next(record for record in saved if record.get("provenance", {}).get("record_type") == "search_snapshot")
    item_summaries = json.loads(snapshot["content"])["itemSummaries"]
    assert item_summaries == [
        {"itemId": "target-in-snapshot", "seller": {}},
        {"itemId": "keep-in-snapshot", "seller": {"username": "seller-to-keep"}},
    ]
    assert any(
        record.get("platform") == "youtube" and record.get("publisher") == "seller-to-delete"
        for record in saved
    )

    audit_text = webhook.AUDIT_LOG.read_text(encoding="utf-8")
    assert "seller-to-delete" not in audit_text
    assert "user-immutable-1" not in audit_text
    assert "eias-token-1" not in audit_text
    assert TEST_TOKEN not in audit_text


def test_user_id_only_anonymizes_sibling_seller_identifiers(client, monkeypatch, tmp_path):
    marketplace = tmp_path / "marketplace.json"
    marketplace.write_text(
        json.dumps([{
            "platform": "ebay",
            "publisher": "seller-known-by-username",
            "provenance": {"source": "eBay Browse API", "record_type": "listing"},
            "content": json.dumps({
                "itemId": "item-kept-as-evidence",
                "title": "proof that remains",
                "seller": {"username": "seller-known-by-username", "userId": "only-user-id", "eiasToken": "another-identifier"},
            }),
        }]),
        encoding="utf-8",
    )
    raw_body, headers = _signed_request(
        monkeypatch,
        _notification("notice-user-id-only", data={"userId": "only-user-id"}),
    )

    assert client.post(PATH, content=raw_body, headers=headers).status_code == 204

    saved = json.loads(marketplace.read_text(encoding="utf-8"))
    assert len(saved) == 1
    assert "publisher" not in saved[0]
    content = json.loads(saved[0]["content"])
    assert content["itemId"] == "item-kept-as-evidence"
    assert content["title"] == "proof that remains"
    assert content["seller"] == {}
    audit_text = webhook.AUDIT_LOG.read_text(encoding="utf-8")
    assert "only-user-id" not in audit_text
    assert "seller-known-by-username" not in audit_text


def test_post_fails_closed_for_an_invalid_declared_marketplace_dataset(client, monkeypatch, tmp_path):
    (tmp_path / "marketplace-future.json").write_text("{not-json", encoding="utf-8")
    raw_body, headers = _signed_request(monkeypatch, _notification("notice-invalid-marketplace"))

    response = client.post(PATH, content=raw_body, headers=headers)

    assert response.status_code == 503
    assert not webhook.AUDIT_LOG.exists()


def test_post_fails_closed_for_an_ebay_record_hidden_in_a_list_wrapper(client, monkeypatch, tmp_path):
    dataset = tmp_path / "arbitrary-name.json"
    dataset.write_text(
        json.dumps([{
            "batch": json.dumps([{
                "platform": "ebay",
                "publisher": "seller-to-delete",
                "provenance": {"source": "eBay Browse API", "record_type": "listing"},
                "content": json.dumps({"seller": {"username": "seller-to-delete"}}),
            }]),
        }]),
        encoding="utf-8",
    )
    raw_body, headers = _signed_request(monkeypatch, _notification("notice-nested-ebay"))

    response = client.post(PATH, content=raw_body, headers=headers)

    assert response.status_code == 503
    assert "seller-to-delete" in dataset.read_text(encoding="utf-8")
    assert not webhook.AUDIT_LOG.exists()


def test_public_key_cache_and_fetches_are_bounded(monkeypatch):
    class FakeClient:
        def application_access_token(self):
            return "test-access-token"

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"key":"test-public-key"}'

    monkeypatch.setattr(webhook, "load_dotenv", lambda: None)
    monkeypatch.setattr(webhook, "EbayBrowseClient", FakeClient)
    monkeypatch.setattr(webhook, "urlopen", lambda *_args, **_kwargs: FakeResponse())
    monkeypatch.setattr(webhook, "MAX_PUBLIC_KEY_CACHE_ENTRIES", 2)
    monkeypatch.setattr(webhook, "MAX_PUBLIC_KEY_FETCHES_PER_WINDOW", 4)
    webhook._PUBLIC_KEY_CACHE.clear()
    webhook._PUBLIC_KEY_FETCH_TIMES.clear()

    webhook._fetch_ebay_public_key("key-1")
    webhook._fetch_ebay_public_key("key-2")
    webhook._fetch_ebay_public_key("key-3")

    assert len(webhook._PUBLIC_KEY_CACHE) == 2
    assert set(webhook._PUBLIC_KEY_CACHE) == {"key-2", "key-3"}

    webhook._PUBLIC_KEY_CACHE.clear()
    webhook._PUBLIC_KEY_FETCH_TIMES.clear()
    monkeypatch.setattr(webhook, "MAX_PUBLIC_KEY_FETCHES_PER_WINDOW", 1)
    webhook._fetch_ebay_public_key("key-4")
    with pytest.raises(webhook.SignatureVerificationUnavailable):
        webhook._fetch_ebay_public_key("key-5")
    webhook._PUBLIC_KEY_CACHE.clear()
    webhook._PUBLIC_KEY_FETCH_TIMES.clear()
