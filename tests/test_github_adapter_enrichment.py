"""Tests pour l'enrichissement des métadonnées GitHub (author_role, engagement).

Vérifie que l'adaptateur détecte correctement les roles et l'engagement.
"""
from __future__ import annotations

from unittest.mock import patch, MagicMock

import pytest

from agents.collectors.adapters import github_adapter
from schemas.item import Item


@pytest.fixture
def mock_lingua_detector():
    """Mock le détecteur de langue."""
    with patch.object(github_adapter, "_DETECTOR") as mock:
        from lingua import Language

        confidence_value = MagicMock()
        confidence_value.language = Language.ENGLISH
        confidence_value.value = 0.95
        mock.compute_language_confidence_values.return_value = [confidence_value]
        yield mock


@patch("agents.collectors.adapters.github_adapter.github_collector")
@patch("agents.collectors.adapters.github_adapter.fetch_json")
def test_collect_enriches_with_team_member(mock_fetch, mock_collector, mock_lingua_detector):
    """Test que l'adaptateur détecte correctement author_role=team pour MEMBER."""
    # Collecteur gelé retourne des données basiques
    mock_collector.collect.return_value = [
        {
            "id": "github_123",
            "source": "github",
            "title": "Add feature X",
            "url": "https://github.com/owner/repo/issues/123",
            "date": "2026-11-21",
            "text": "We should add feature X",
        }
    ]

    # L'API GitHub retourne l'enrichissement avec MEMBER
    mock_fetch.return_value = {
        "author_association": "MEMBER",
        "user": {
            "login": "maintainer123",
            "type": "User",
        },
        "reactions": {
            "+1": 5,
            "-1": 0,
            "laugh": 2,
        },
        "comments": 10,
    }

    items = github_adapter.collect("test query", limit=10)

    assert len(items) == 1
    item = items[0]

    # Vérifier author_role
    assert item.author_role == "team"

    # Vérifier engagement
    assert item.engagement.reactions_plus1 == 5
    assert item.engagement.replies == 10


@patch("agents.collectors.adapters.github_adapter.github_collector")
@patch("agents.collectors.adapters.github_adapter.fetch_json")
def test_collect_enriches_with_external_user(mock_fetch, mock_collector, mock_lingua_detector):
    """Test que l'adaptateur détecte correctement author_role=user pour NONE."""
    mock_collector.collect.return_value = [
        {
            "id": "github_456",
            "source": "github",
            "url": "https://github.com/owner/repo/issues/456",
            "text": "Bug report",
            "date": "2026-11-21",
        }
    ]

    # L'API GitHub retourne l'enrichissement avec NONE (contributeur externe)
    mock_fetch.return_value = {
        "author_association": "NONE",
        "user": {
            "login": "external_user",
            "type": "User",
        },
        "reactions": {
            "+1": 2,
        },
        "comments": 3,
    }

    items = github_adapter.collect("test", limit=10)

    assert len(items) == 1
    item = items[0]

    assert item.author_role == "user"
    assert item.engagement.reactions_plus1 == 2
    assert item.engagement.replies == 3


@patch("agents.collectors.adapters.github_adapter.github_collector")
@patch("agents.collectors.adapters.github_adapter.fetch_json")
def test_collect_enriches_with_bot(mock_fetch, mock_collector, mock_lingua_detector):
    """Test que l'adaptateur détecte correctement author_role=bot."""
    mock_collector.collect.return_value = [
        {
            "id": "github_789",
            "source": "github",
            "url": "https://github.com/owner/repo/issues/789",
            "text": "Automated issue",
            "date": "2026-11-21",
        }
    ]

    # L'API GitHub retourne un bot
    mock_fetch.return_value = {
        "author_association": "NONE",
        "user": {
            "login": "dependabot[bot]",
            "type": "Bot",
        },
        "reactions": {},
        "comments": 0,
    }

    items = github_adapter.collect("test", limit=10)

    assert len(items) == 1
    item = items[0]

    assert item.author_role == "bot"


@patch("agents.collectors.adapters.github_adapter.github_collector")
@patch("agents.collectors.adapters.github_adapter.fetch_json")
def test_collect_handles_enrichment_failure_gracefully(mock_fetch, mock_collector, mock_lingua_detector):
    """Test que si l'enrichissement échoue, on retourne author_role=unknown."""
    mock_collector.collect.return_value = [
        {
            "id": "github_999",
            "source": "github",
            "url": "https://github.com/owner/repo/issues/999",
            "text": "Test issue",
            "date": "2026-11-21",
        }
    ]

    # L'API GitHub échoue (rate limit, network error, etc.)
    from agents.collectors.base import CollectorError
    mock_fetch.side_effect = CollectorError("API rate limit")

    items = github_adapter.collect("test", limit=10)

    assert len(items) == 1
    item = items[0]

    # Si l'enrichissement échoue, on retombe sur unknown
    assert item.author_role == "unknown"
    assert item.engagement.reactions_plus1 is None
    assert item.engagement.replies is None


@patch("agents.collectors.adapters.github_adapter.github_collector")
@patch("agents.collectors.adapters.github_adapter.fetch_json")
def test_collect_with_owner(mock_fetch, mock_collector, mock_lingua_detector):
    """Test que OWNER est détecté comme team."""
    mock_collector.collect.return_value = [
        {
            "id": "github_111",
            "source": "github",
            "url": "https://github.com/owner/repo/issues/111",
            "text": "Roadmap update",
            "date": "2026-11-21",
        }
    ]

    mock_fetch.return_value = {
        "author_association": "OWNER",
        "user": {"login": "owner", "type": "User"},
        "reactions": {"+1": 20},
        "comments": 50,
    }

    items = github_adapter.collect("test", limit=10)

    assert items[0].author_role == "team"


@patch("agents.collectors.adapters.github_adapter.github_collector")
@patch("agents.collectors.adapters.github_adapter.fetch_json")
def test_collect_with_collaborator(mock_fetch, mock_collector, mock_lingua_detector):
    """Test que COLLABORATOR est détecté comme team."""
    mock_collector.collect.return_value = [
        {
            "id": "github_222",
            "source": "github",
            "url": "https://github.com/owner/repo/issues/222",
            "text": "Feature discussion",
            "date": "2026-11-21",
        }
    ]

    mock_fetch.return_value = {
        "author_association": "COLLABORATOR",
        "user": {"login": "collaborator", "type": "User"},
        "reactions": {},
        "comments": 5,
    }

    items = github_adapter.collect("test", limit=10)

    assert items[0].author_role == "team"


def test_parse_github_url():
    """Test du parsing d'URL GitHub."""
    # URL valide
    result = github_adapter._parse_github_url("https://github.com/ollama/ollama/issues/19815")
    assert result == ("ollama", "ollama", "19815")

    # URL invalide
    result = github_adapter._parse_github_url("https://example.com/not/github")
    assert result is None

    # URL GitHub mais pas une issue
    result = github_adapter._parse_github_url("https://github.com/owner/repo")
    assert result is None


@patch("agents.collectors.adapters.github_adapter.github_collector")
@patch("agents.collectors.adapters.github_adapter.fetch_json")
def test_author_hash_identifies_the_author_not_the_issue(mock_fetch, mock_collector, mock_lingua_detector):
    """Deux issues du même auteur ont le même author_hash ; deux auteurs, deux hash."""
    mock_collector.collect.return_value = [
        {"id": "github_1", "url": "https://github.com/o/r/issues/1", "date": "2026-11-21", "text": "first issue text here"},
        {"id": "github_2", "url": "https://github.com/o/r/issues/2", "date": "2026-11-21", "text": "second issue text here"},
        {"id": "github_3", "url": "https://github.com/o/r/issues/3", "date": "2026-11-21", "text": "third issue text here"},
    ]
    users = {"1": {"id": 42, "login": "alice", "type": "User"},
             "2": {"id": 42, "login": "alice", "type": "User"},
             "3": {"id": 7, "login": "bob", "type": "User"}}
    mock_fetch.side_effect = lambda url, headers=None: {
        "author_association": "NONE", "user": users[url.rsplit("/", 1)[1]], "reactions": {}, "comments": 0}

    items = github_adapter.collect("q", limit=10)

    assert items[0].author_hash == items[1].author_hash
    assert items[0].author_hash != items[2].author_hash
    assert items[0].author_hash == github_adapter._hash_author("42")


@patch("agents.collectors.adapters.github_adapter.github_collector")
@patch("agents.collectors.adapters.github_adapter.fetch_json")
def test_unknown_author_gets_no_fabricated_hash(mock_fetch, mock_collector, mock_lingua_detector):
    from agents.collectors.base import CollectorError
    mock_collector.collect.return_value = [
        {"id": "github_1", "url": "https://github.com/o/r/issues/1", "date": "2026-11-21", "text": "first issue text here"},
        {"id": "github_2", "url": "https://github.com/o/r/issues/2", "date": "2026-11-21", "text": "second issue text here"},
    ]
    mock_fetch.side_effect = CollectorError("enrichment unavailable")

    items = github_adapter.collect("q", limit=10)

    assert [i.author_role for i in items] == ["unknown", "unknown"]
    assert [i.author_hash for i in items] == [github_adapter.UNKNOWN_AUTHOR_HASH] * 2


def test_null_author_association_does_not_crash():
    role = github_adapter._determine_author_role(
        {"author_association": None, "user": {"login": "alice", "type": "User"}})
    assert role == "user"
