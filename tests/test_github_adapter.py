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
    assert item.text == "Test Issue\n\nThis is a test issue."  # titre + corps
    assert item.native_id == "owner/repo#123"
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


# --- Phase 42 corrections: template residues, title + body, native_id -------

# Shape of a real ollama issue-form body (issue 19800): one sentence of content,
# an empty "logs" fence and four "_No response_" placeholders.
ISSUE_FORM_BODY = (
    "Error relocating /usr/local/bin/ollama: fcntl64: symbol not found\n\n\n"
    "```shell\n\n```\n\n\n"
    "_No response_\n\n\n_No response_\n\n\n_No response_\n\n\n_No response_"
)


def test_strip_removes_no_response_placeholders():
    result = github_adapter._strip_github_template("Real content.\n\n_No response_\n\n_No response_")
    assert result == "Real content."


def test_strip_removes_empty_fenced_blocks():
    result = github_adapter._strip_github_template("Real content.\n\n```shell\n\n```\n\n```\n```")
    assert result == "Real content."


def test_strip_real_issue_form_body_leaves_only_content():
    result = github_adapter._strip_github_template(ISSUE_FORM_BODY)
    assert result == "Error relocating /usr/local/bin/ollama: fcntl64: symbol not found"


def test_strip_handles_windows_line_endings():
    """Real immich bodies use CRLF; residues must still be removed."""
    text = "Step 3.\r\n```\r\n\r\n\r\n\r\n_No response_\r\n\r\n\r\nNext field."
    result = github_adapter._strip_github_template(text)
    assert "_No response_" not in result
    assert "\r" not in result


def test_strip_keeps_two_adjacent_code_blocks_intact():
    """The end of one block followed by the start of another is not an empty block."""
    text = "Code:\n```\nfirst()\n```\n\n```\nsecond()\n```"
    assert github_adapter._strip_github_template(text) == text


def test_strip_removes_empty_tilde_fence_and_keeps_unclosed_fence():
    assert github_adapter._strip_github_template("A\n~~~\n\n~~~\nB") == "A\nB"
    assert github_adapter._strip_github_template("A\n```\nnot closed") == "A\n```\nnot closed"


def test_strip_keeps_author_content():
    """Author headers, non-empty code blocks and a mid-line ### are content."""
    # The mid-line "###" is followed by more lines, so an unanchored pattern
    # would eat it up to the newline.
    text = "## Steps to reproduce\n```shell\nollama run llama3\n```\nC### is not a header.\nEnd."
    result = github_adapter._strip_github_template(text)
    assert "## Steps to reproduce" in result
    assert "ollama run llama3" in result
    assert "C### is not a header." in result


def test_strip_residues_between_content_leave_one_blank_line():
    """Residues in the middle of a body must not leave a hole of blank lines."""
    text = "First part.\n\n_No response_\n\n```shell\n\n```\n\nSecond part."
    assert github_adapter._strip_github_template(text) == "First part.\n\nSecond part."


@patch("agents.collectors.adapters.github_adapter.github_collector")
def test_collect_issue_without_body_keeps_its_title(mock_collector, mock_lingua_detector):
    """Une issue sans corps n'a plus un texte vide : le titre porte le besoin."""
    mock_collector.collect.return_value = [{
        "id": "github_1", "source": "github", "title": "[Feature Request] Add X",
        "url": "https://github.com/owner/repo/issues/1", "date": "2026-11-21", "text": "",
    }]

    items = github_adapter.collect("test")

    assert items[0].text == "[Feature Request] Add X"


@patch("agents.collectors.adapters.github_adapter.github_collector")
def test_collect_issue_form_residues_never_reach_text(mock_collector, mock_lingua_detector):
    mock_collector.collect.return_value = [{
        "id": "github_1", "source": "github", "title": "Crash on Alpine",
        "url": "https://github.com/owner/repo/issues/1", "date": "2026-11-21",
        "text": ISSUE_FORM_BODY,
    }]

    text = github_adapter.collect("test")[0].text

    assert text == "Crash on Alpine\n\nError relocating /usr/local/bin/ollama: fcntl64: symbol not found"


def test_native_id_from_issue_url():
    assert github_adapter._native_id("https://github.com/ollama/ollama/issues/19777") == "ollama/ollama#19777"


def test_native_id_is_none_when_url_is_not_an_issue():
    """Pas d'identifiant natif inventé quand l'URL ne le contient pas."""
    assert github_adapter._native_id("") is None
    assert github_adapter._native_id("https://github.com/owner/repo") is None
