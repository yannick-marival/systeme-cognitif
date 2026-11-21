"""Tests pour agents/collectors/adapters/github_adapter.py (Phase 42).

Vérifie la transformation GitHub → Item schema.
"""
from __future__ import annotations

from unittest.mock import patch

import pytest

from agents.collectors.adapters import github_adapter
from schemas.item import Item


@pytest.fixture(autouse=True)
def no_github_network():
    """No test in this file may reach api.github.com.

    collect() enriches each issue with fetch_json(); unmocked, these tests made
    real HTTP calls on every suite run (and consumed the API rate limit).
    Enrichment is simulated as unavailable unless a test patches it itself.
    """
    from agents.collectors.base import CollectorError

    def _blocked(url, headers=None):
        raise CollectorError(f"network blocked in tests: {url}")

    with patch.object(github_adapter, "fetch_json", side_effect=_blocked) as mock:
        yield mock


@pytest.fixture
def mock_lingua_detector():
    """Mock le détecteur de langue pour des tests déterministes."""
    with patch.object(github_adapter, "_DETECTOR") as mock:
        # Par défaut, retourne anglais avec confiance 0.95
        from lingua import Language
        from unittest.mock import MagicMock

        confidence_value = MagicMock()
        confidence_value.language = Language.ENGLISH
        confidence_value.value = 0.95
        mock.compute_language_confidence_values.return_value = [confidence_value]
        yield mock


def test_strip_github_template():
    """Test le nettoyage des templates GitHub."""
    text = """### Description
This is my issue.

**Steps to reproduce**:
1. Do this
2. Do that

<!--- This is a comment --->

Some more text."""

    result = github_adapter._strip_github_template(text)

    # Les headers "### Description" et les balises doivent être retirés
    assert "### Description" not in result
    assert "<!---" not in result
    assert "This is my issue." in result
    assert "Some more text." in result


def test_detect_language_english(mock_lingua_detector):
    """Test la détection de langue pour texte anglais."""
    text = "This is a test issue in English."

    lang, confidence = github_adapter._detect_language(text)

    assert lang == "en"
    assert confidence == 0.95


def test_detect_language_short_text(mock_lingua_detector):
    """Test que les textes courts retournent 'und'."""
    text = "Hi"

    lang, confidence = github_adapter._detect_language(text)

    assert lang == "und"
    assert confidence == 0.0


def test_detect_language_low_confidence(mock_lingua_detector):
    """Test que confiance < 0.7 retourne 'und'."""
    from lingua import Language
    from unittest.mock import MagicMock

    confidence_value = MagicMock()
    confidence_value.language = Language.ENGLISH
    confidence_value.value = 0.5
    mock_lingua_detector.compute_language_confidence_values.return_value = [confidence_value]

    text = "Some ambiguous text that is long enough"  # > 20 chars

    lang, confidence = github_adapter._detect_language(text)

    assert lang == "und"
    assert confidence == 0.5


def test_determine_author_role_owner():
    """Test détection rôle 'team' pour OWNER."""
    author_data = {"author_association": "OWNER"}

    role = github_adapter._determine_author_role(author_data)

    assert role == "team"


def test_determine_author_role_member():
    """Test détection rôle 'team' pour MEMBER."""
    author_data = {"author_association": "MEMBER"}

    role = github_adapter._determine_author_role(author_data)

    assert role == "team"


def test_determine_author_role_bot():
    """Test détection rôle 'bot' pour utilisateur bot."""
    author_data = {
        "author_association": "NONE",
        "user": {"type": "Bot", "login": "dependabot[bot]"},
    }

    role = github_adapter._determine_author_role(author_data)

    assert role == "bot"


def test_determine_author_role_bot_by_login():
    """Test détection rôle 'bot' par login se terminant par [bot]."""
    author_data = {
        "author_association": "NONE",
        "user": {"type": "User", "login": "github-actions[bot]"},
    }

    role = github_adapter._determine_author_role(author_data)

    assert role == "bot"


def test_determine_author_role_user():
    """Test détection rôle 'user' pour utilisateur normal."""
    author_data = {
        "author_association": "NONE",
        "user": {"type": "User", "login": "johndoe"},
    }

    role = github_adapter._determine_author_role(author_data)

    assert role == "user"


def test_determine_author_role_unknown():
    """Test détection rôle 'unknown' quand pas d'info."""
    author_data = {"author_association": "NONE"}

    role = github_adapter._determine_author_role(author_data)

    assert role == "unknown"


def test_hash_author():
    """Test le hash d'auteur."""
    result = github_adapter._hash_author("user123", salt="test-salt")

    # Hash doit être déterministe
    assert result == github_adapter._hash_author("user123", salt="test-salt")
    # Hash doit faire 16 caractères (tronqué)
    assert len(result) == 16
    # Hash doit changer avec sel différent
    assert result != github_adapter._hash_author("user123", salt="other-salt")


def test_hash_author_uses_env_salt():
    """Sans sel explicite, hash_author utilise AUTHOR_HASH_SALT (fixé par conftest)."""
    result = github_adapter._hash_author("user123")

    assert len(result) == 16
    assert result == github_adapter._hash_author("user123", salt="test-salt-not-secret")


@pytest.mark.parametrize("value", [None, "", "   ", "default-salt"])
def test_hash_author_refuses_missing_or_public_salt(monkeypatch, value):
    """Sans sel secret, aucun hash : pas de repli sur un sel public."""
    if value is None:
        monkeypatch.delenv("AUTHOR_HASH_SALT", raising=False)
    else:
        monkeypatch.setenv("AUTHOR_HASH_SALT", value)

    with pytest.raises(github_adapter.MissingAuthorSaltError):
        github_adapter._hash_author("user123")


@patch("agents.collectors.adapters.github_adapter.github_collector")
def test_collect_refuses_without_salt_before_any_network_call(mock_collector, monkeypatch,
                                                              no_github_network):
    """collect() échoue avant tout appel réseau si le sel manque."""
    monkeypatch.delenv("AUTHOR_HASH_SALT", raising=False)

    with pytest.raises(github_adapter.MissingAuthorSaltError):
        github_adapter.collect("test")

    mock_collector.collect.assert_not_called()
    no_github_network.assert_not_called()


@patch("agents.collectors.adapters.github_adapter.github_collector")
def test_collect(mock_collector, mock_lingua_detector):
    """Test la fonction collect qui enveloppe le collecteur gelé."""
    # Simuler le retour du collecteur gelé
    mock_collector.collect.return_value = [
        {
            "id": "github_123",
            "source": "github",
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
                }
            ],
        }
    ]

    items = github_adapter.collect("test query", limit=15)

    # Vérifier que le collecteur gelé a été appelé
    mock_collector.collect.assert_called_once_with("test query", 15, None)

    # Vérifier qu'on a bien un Item
    assert len(items) == 1
    item = items[0]

    assert isinstance(item, Item)
    assert item.source == "github"
    assert item.item_id == "github_123"
    assert item.url == "https://github.com/owner/repo/issues/123"
    assert item.title == "Test Issue"
    assert item.text == "This is a test issue."
    assert item.lang == "en"
    assert item.lang_confidence == 0.95
    # Enrichment unavailable -> the author is unknown: no hash is fabricated
    # from the issue id (which identifies the issue, not its author).
    assert item.author_hash == github_adapter.UNKNOWN_AUTHOR_HASH
    assert item.author_role == "unknown"
    assert item.created_at == "2026-11-21T00:00:00Z"
    assert item.engagement.votes is None  # Simulé pour Phase 42


@patch("agents.collectors.adapters.github_adapter.github_collector")
def test_collect_with_provenance(mock_collector, mock_lingua_detector):
    """Test que la provenance est passée au collecteur."""
    mock_collector.collect.return_value = []

    provenance = {"intent_id": "INT-CUSTOM", "query_id": "Q-CUSTOM"}

    github_adapter.collect("test", limit=10, provenance=provenance)

    mock_collector.collect.assert_called_once_with("test", 10, provenance)


@patch("agents.collectors.adapters.github_adapter.github_collector")
def test_collect_strips_template(mock_collector, mock_lingua_detector):
    """Test que les templates GitHub sont nettoyés."""
    mock_collector.collect.return_value = [
        {
            "id": "github_123",
            "source": "github",
            "text": "### Description\nThis is my issue.\n<!--- comment --->",
            "date": "2026-11-21",
        }
    ]

    items = github_adapter.collect("test")

    # Le texte doit être nettoyé
    assert "### Description" not in items[0].text
    assert "<!---" not in items[0].text
    assert "This is my issue." in items[0].text


@patch("agents.collectors.adapters.github_adapter.github_collector")
def test_collect_empty_result(mock_collector, mock_lingua_detector):
    """Test que collect retourne une liste vide si aucun résultat."""
    mock_collector.collect.return_value = []

    items = github_adapter.collect("test")

    assert items == []


@patch("agents.collectors.adapters.github_adapter.github_collector")
def test_collect_date_conversion(mock_collector, mock_lingua_detector):
    """Test la conversion de date vers format ISO 8601."""
    mock_collector.collect.return_value = [
        {
            "id": "github_123",
            "source": "github",
            "text": "Test",
            "date": "2026-11-21",  # Date sans heure
        }
    ]

    items = github_adapter.collect("test")

    # Date doit être convertie en ISO 8601 avec heure
    assert items[0].created_at == "2026-11-21T00:00:00Z"


@patch("agents.collectors.adapters.github_adapter.github_collector")
def test_collect_preserves_iso_date(mock_collector, mock_lingua_detector):
    """Test que les dates ISO 8601 existantes sont préservées."""
    mock_collector.collect.return_value = [
        {
            "id": "github_123",
            "source": "github",
            "text": "Test",
            "date": "2026-11-21T12:30:45Z",  # Déjà au format ISO
        }
    ]

    items = github_adapter.collect("test")

    # Date doit être préservée
    assert items[0].created_at == "2026-11-21T12:30:45Z"
