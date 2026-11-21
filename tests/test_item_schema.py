"""Tests pour schemas/item.py (Phase 42).

Vérifie le schéma commun Item et la conversion depuis le format legacy.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from schemas.item import Engagement, Item


def test_engagement_creation():
    """Test la création d'un objet Engagement."""
    engagement = Engagement(
        votes=10,
        reactions_plus1=5,
        replies=3,
        views=100,
    )
    assert engagement.votes == 10
    assert engagement.reactions_plus1 == 5
    assert engagement.replies == 3
    assert engagement.views == 100


def test_engagement_partial():
    """Test qu'Engagement accepte des valeurs None."""
    engagement = Engagement(votes=10)
    assert engagement.votes == 10
    assert engagement.reactions_plus1 is None
    assert engagement.replies is None
    assert engagement.views is None


def test_item_creation():
    """Test la création d'un Item minimal."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    item = Item(
        source="github",
        item_id="123",
        url="https://github.com/owner/repo/issues/123",
        created_at=now,
        author_hash="abcd1234efgh5678",
        author_role="user",
        lang="en",
        lang_confidence=0.95,
        text="This is a test issue.",
        collected_at=now,
    )

    assert item.source == "github"
    assert item.item_id == "123"
    assert item.url == "https://github.com/owner/repo/issues/123"
    assert item.created_at == now
    assert item.author_hash == "abcd1234efgh5678"
    assert item.author_role == "user"
    assert item.lang == "en"
    assert item.lang_confidence == 0.95
    assert item.text == "This is a test issue."
    assert item.collected_at == now
    assert item.title is None
    assert item.origin is None


def test_item_to_dict():
    """Test la sérialisation Item vers dict."""
    now = "2026-11-21T12:00:00Z"
    engagement = Engagement(votes=10, replies=3)
    item = Item(
        source="github",
        item_id="123",
        url="https://github.com/owner/repo/issues/123",
        created_at=now,
        author_hash="abcd1234",
        author_role="user",
        lang="en",
        lang_confidence=0.95,
        text="Test text",
        engagement=engagement,
        collected_at=now,
        title="Test Issue",
        origin="owner/repo",
    )

    result = item.to_dict()

    assert result["source"] == "github"
    assert result["item_id"] == "123"
    assert result["author_hash"] == "abcd1234"
    assert result["author_role"] == "user"
    assert result["lang"] == "en"
    assert result["lang_confidence"] == 0.95
    assert result["text"] == "Test text"
    assert result["title"] == "Test Issue"
    assert result["origin"] == "owner/repo"
    assert result["engagement"]["votes"] == 10
    assert result["engagement"]["replies"] == 3
    assert result["engagement"]["reactions_plus1"] is None
    assert result["engagement"]["views"] is None


def test_item_to_dict_no_optionals():
    """Test que to_dict omet les champs optionnels None."""
    now = "2026-11-21T12:00:00Z"
    item = Item(
        source="github",
        item_id="123",
        url="https://example.com",
        created_at=now,
        author_hash="abcd1234",
        author_role="user",
        lang="en",
        lang_confidence=0.95,
        text="Test",
        collected_at=now,
    )

    result = item.to_dict()

    assert "title" not in result
    assert "origin" not in result
    assert "content_status" not in result
    assert "provenance" not in result


def test_from_legacy_article():
    """Test la conversion depuis le format legacy."""
    legacy_article = {
        "id": "github_123",
        "source": "github",
        "platform": "github",
        "title": "Test Issue",
        "url": "https://github.com/owner/repo/issues/123",
        "date": "2026-11-21",
        "text": "This is a test issue.",
        "origin": "owner/repo",
        "content_status": "FULL",
        "provenance": [
            {
                "intent_id": "INT-TEST",
                "query_id": "Q-TEST-01",
                "query": "test query",
                "platform": "github",
                "collection_run_id": "run-123",
                "collected_at": "2026-11-21T12:00:00Z",
            }
        ],
    }

    item = Item.from_legacy_article(
        legacy_article,
        author_id="user123",
        salt="test-salt",
    )

    assert item.source == "github"
    assert item.item_id == "github_123"
    assert item.url == "https://github.com/owner/repo/issues/123"
    assert item.created_at == "2026-11-21T00:00:00Z"  # Date convertie
    assert item.author_hash  # Hash généré
    assert len(item.author_hash) == 16
    assert item.author_role == "unknown"  # Défaut
    assert item.lang == "und"  # undetermined par défaut
    assert item.lang_confidence == 0.0
    assert item.text == "This is a test issue."
    assert item.title == "Test Issue"
    assert item.origin == "owner/repo"
    assert item.content_status == "FULL"
    assert item.provenance == legacy_article["provenance"]
    assert item.engagement.votes is None
    assert item.engagement.reactions_plus1 is None


def test_from_legacy_article_minimal():
    """Test la conversion d'un article legacy minimal."""
    legacy_article = {
        "source": "hackernews",
        "text": "Test comment",
    }

    item = Item.from_legacy_article(legacy_article)

    assert item.source == "hackernews"
    assert item.item_id == "unknown"
    assert item.url == ""
    assert item.text == "Test comment"
    assert item.author_role == "unknown"
    assert item.lang == "und"


def test_author_hash_deterministic():
    """Test que le hash auteur est déterministe."""
    article = {"source": "test", "text": "test"}

    item1 = Item.from_legacy_article(article, author_id="user123", salt="same-salt")
    item2 = Item.from_legacy_article(article, author_id="user123", salt="same-salt")

    assert item1.author_hash == item2.author_hash


def test_author_hash_different_salt():
    """Test que le hash change avec un sel différent."""
    article = {"source": "test", "text": "test"}

    item1 = Item.from_legacy_article(article, author_id="user123", salt="salt1")
    item2 = Item.from_legacy_article(article, author_id="user123", salt="salt2")

    assert item1.author_hash != item2.author_hash


def test_author_hash_different_user():
    """Test que le hash change avec un utilisateur différent."""
    article = {"source": "test", "text": "test"}

    item1 = Item.from_legacy_article(article, author_id="user123", salt="same-salt")
    item2 = Item.from_legacy_article(article, author_id="user456", salt="same-salt")

    assert item1.author_hash != item2.author_hash


def test_native_id_is_serialized_and_distinct_from_item_id():
    """native_id fait partie du contrat : toujours présent dans to_dict, null si inconnu."""
    item = Item(source="github", item_id="github_abc123def456", native_id="ollama/ollama#19777",
                url="https://github.com/ollama/ollama/issues/19777", created_at="2026-11-21T00:00:00Z",
                author_hash="h", author_role="user", lang="en", lang_confidence=1.0,
                text="t", collected_at="2026-11-21T00:00:00Z")
    data = item.to_dict()
    assert data["native_id"] == "ollama/ollama#19777"
    assert data["item_id"] == "github_abc123def456"

    unknown = Item(source="x", item_id="x_1", url="", created_at="2026-11-21T00:00:00Z",
                   author_hash="h", author_role="unknown", lang="und", lang_confidence=0.0,
                   text="", collected_at="2026-11-21T00:00:00Z")
    assert "native_id" in unknown.to_dict() and unknown.to_dict()["native_id"] is None
