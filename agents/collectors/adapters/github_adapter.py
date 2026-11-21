"""Adaptateur GitHub : transforme github_collector vers schemas/item.py

Enveloppe github_collector.collect() sans modifier le fichier gelé.
Applique les règles Brief Phase 42 section 3 :
- Hash salé de l'auteur
- Détection de langue automatique (lingua)
- Métriques d'engagement
- Exclusion des pull requests
- Nettoyage des templates GitHub
"""
from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime, timezone
from typing import Optional

from lingua import Language, LanguageDetectorBuilder

from agents.collectors import github_collector
from agents.collectors.base import fetch_json, CollectorError
from agents.collectors.env import load_dotenv
from schemas.item import Engagement, Item

# Charger .env pour GITHUB_TOKEN et AUTHOR_HASH_SALT
load_dotenv()

# Détecteur de langue initialisé une fois (Brief Phase 43)
_DETECTOR = LanguageDetectorBuilder.from_all_languages().build()

# Mapping Lingua → ISO 639-1
_LINGUA_TO_ISO = {
    Language.ENGLISH: "en",
    Language.FRENCH: "fr",
    Language.GERMAN: "de",
    Language.SPANISH: "es",
    Language.ITALIAN: "it",
    Language.PORTUGUESE: "pt",
    Language.DUTCH: "nl",
    Language.RUSSIAN: "ru",
    Language.CHINESE: "zh",
    Language.JAPANESE: "ja",
    Language.KOREAN: "ko",
    Language.ARABIC: "ar",
    Language.HINDI: "hi",
    Language.TURKISH: "tr",
    Language.POLISH: "pl",
    Language.SWEDISH: "sv",
    Language.BOKMAL: "no",  # Norwegian Bokmål
    Language.DANISH: "da",
    Language.FINNISH: "fi",
    Language.GREEK: "el",
    Language.CZECH: "cs",
    Language.HUNGARIAN: "hu",
    Language.ROMANIAN: "ro",
    Language.VIETNAMESE: "vi",
    Language.THAI: "th",
    Language.HEBREW: "he",
    Language.INDONESIAN: "id",
    Language.MALAY: "ms",
    Language.UKRAINIAN: "uk",
}

# author_hash when the author is not known: a fixed marker, never a fake
# distinct hash (which would inflate distinct-author counts).
UNKNOWN_AUTHOR_HASH = "unknown"

# Templates GitHub à retirer du texte (Brief Phase 42)
# Issue-form field labels ("### What is the issue?") at the start of a line.
# Anchored: a "###" in the middle of a line is content, not a template label.
_TEMPLATE_HEADER_RE = re.compile(r"^###[^\n]*(?:\n|$)", re.MULTILINE)
_TEMPLATE_BOLD_RE = re.compile(r"\*\*\w+\*\*:")  # **Description**:
_TEMPLATE_COMMENT_RE = re.compile(r"<!---.*?--->", re.DOTALL)  # Commentaires HTML (peuvent être multi-lignes)
# Issue forms write "_No response_" for every optional field left empty.
_TEMPLATE_NO_RESPONSE_RE = re.compile(r"^[ \t]*_No response_[ \t]*$", re.MULTILINE)
# Issue forms render an empty "logs" field as a fenced block with nothing in it.
_FENCE_OPEN_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})")
_BLANK_RUN_RE = re.compile(r"\n{3,}")


def _drop_empty_fenced_blocks(text: str) -> str:
    """Remove fenced code blocks whose content is blank, and only those.

    Fences are matched by walking the lines (CommonMark: a block closes on a
    line of the same fence character, at least as long, with no info
    string). A regex over the raw text cannot tell an empty block from the
    end of one block followed by the start of the next, and would strip
    the markers of two real blocks. An unclosed fence is left untouched.
    """
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        match = _FENCE_OPEN_RE.match(lines[i])
        if not match:
            out.append(lines[i])
            i += 1
            continue
        marker = match.group(1)
        closing = re.compile(r"^[ \t]*" + re.escape(marker[0]) + "{" + str(len(marker)) + r",}[ \t]*$")
        j = i + 1
        while j < len(lines) and not closing.match(lines[j]):
            j += 1
        if j == len(lines):  # unclosed: not ours to judge
            out.extend(lines[i:])
            break
        if any(line.strip() for line in lines[i + 1:j]):
            out.extend(lines[i:j + 1])
        i = j + 1
    return "\n".join(out)


def _strip_github_template(text: str) -> str:
    """Retire les marqueurs de template GitHub du texte.

    Seuls les résidus de formulaire sont retirés ; les titres écrits par
    l'auteur (« ## Steps to reproduce ») sont du contenu et restent.
    """
    # Issue forms often arrive with Windows line endings; "$" would not match
    # before "\r", so every line-anchored rule below would silently miss.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Appliquer chaque pattern séparément pour éviter les interactions
    text = _TEMPLATE_HEADER_RE.sub("", text)
    text = _TEMPLATE_BOLD_RE.sub("", text)
    text = _TEMPLATE_COMMENT_RE.sub("", text)
    text = _TEMPLATE_NO_RESPONSE_RE.sub("", text)
    text = _drop_empty_fenced_blocks(text)
    text = _BLANK_RUN_RE.sub("\n\n", text)
    return text.strip()


def _compose_text(title: str, body: str) -> str:
    """text = titre + corps : le titre porte souvent tout le besoin, et une
    issue sans corps garde ainsi un texte qualifiable."""
    return "\n\n".join(part for part in (title.strip(), body) if part)


def _native_id(url: str) -> Optional[str]:
    """Identifiant natif GitHub d'une issue : "owner/repo#number"."""
    parsed = _parse_github_url(url)
    if not parsed:
        return None
    owner, repo, number = parsed
    return f"{owner}/{repo}#{number}"


def _detect_language(text: str) -> tuple[str, float]:
    """Détecte la langue du texte avec lingua.

    Returns:
        (iso_code, confidence) où iso_code = "und" si confiance < 0.7
    """
    if not text or len(text.strip()) < 20:
        return ("und", 0.0)

    result = _DETECTOR.compute_language_confidence_values(text)
    if not result:
        return ("und", 0.0)

    # Result est une liste de ConfidenceValue triée par confiance
    top_result = result[0]
    top_lang = top_result.language
    confidence = top_result.value

    if confidence < 0.7:
        return ("und", confidence)

    return (_LINGUA_TO_ISO.get(top_lang, "und"), confidence)


def _determine_author_role(author_data: dict) -> str:
    """Détermine le rôle de l'auteur (Brief Phase 42).

    Args:
        author_data: dict brut de l'API GitHub (user, author_association)

    Returns:
        "team" | "bot" | "user" | "unknown"
    """
    # The API can return author_association: null; never crash on it.
    association = (author_data.get("author_association") or "").upper()
    if association in {"OWNER", "MEMBER", "COLLABORATOR"}:
        return "team"

    user = author_data.get("user") or {}
    user_type = user.get("type", "")
    login = user.get("login", "")

    if user_type == "Bot" or login.endswith("[bot]"):
        return "bot"

    if login:
        return "user"

    return "unknown"


class MissingAuthorSaltError(RuntimeError):
    """AUTHOR_HASH_SALT is absent: refuse to hash rather than use a public salt.

    Deliberately NOT a CollectorError, so a caller that tolerates collection
    errors cannot silently swallow it.
    """


# Salts that are public (in the code or the docs): hashing with them is
# reversible for sequential numeric GitHub user ids (nLPD Brief section 1.5).
_PUBLIC_SALTS = {"default-salt"}


def _require_salt() -> str:
    salt = os.getenv("AUTHOR_HASH_SALT", "").strip()
    if not salt or salt in _PUBLIC_SALTS:
        raise MissingAuthorSaltError(
            "AUTHOR_HASH_SALT is missing or public; set a secret salt in .env "
            "before collecting (author hashes would otherwise be reversible)."
        )
    return salt


def _hash_author(author_id: str, salt: Optional[str] = None) -> str:
    """Hash salé de l'auteur (nLPD Brief section 1.5).

    Without an explicit salt, AUTHOR_HASH_SALT is required: no fallback.
    """
    if salt is None:
        salt = _require_salt()

    return hashlib.sha256(f"{salt}:{author_id}".encode()).hexdigest()[:16]


def _parse_github_url(url: str) -> Optional[tuple[str, str, str]]:
    """Parse une URL GitHub issue pour extraire owner/repo/number.

    Returns:
        (owner, repo, number) ou None si l'URL n'est pas valide
    """
    # https://github.com/owner/repo/issues/123
    parts = url.split("/")
    if len(parts) >= 7 and "github.com" in url and "issues" in parts:
        try:
            owner = parts[3]
            repo = parts[4]
            number = parts[6]
            return (owner, repo, number)
        except (IndexError, ValueError):
            return None
    return None


def _enrich_issue_metadata(url: str) -> dict:
    """Enrichit les métadonnées d'une issue en appelant l'API GitHub.

    Retourne author_association, reactions, comments count, user info.
    """
    parsed = _parse_github_url(url)
    if not parsed:
        return {}

    owner, repo, number = parsed
    api_url = f"https://api.github.com/repos/{owner}/{repo}/issues/{number}"

    headers = {
        "User-Agent": "systeme-cognitif-collector/0.1",
        "Accept": "application/vnd.github+json",
    }

    # Ajouter le token GitHub si disponible (rate limit 5000/h vs 60/h)
    github_token = os.getenv("GITHUB_TOKEN")
    if github_token:
        headers["Authorization"] = f"token {github_token}"

    try:
        data = fetch_json(api_url, headers=headers)
        return {
            "author_association": data.get("author_association"),
            "user": data.get("user"),
            "reactions": data.get("reactions"),
            "comments": data.get("comments"),
        }
    except CollectorError:
        # Si l'enrichissement échoue, on retourne les données vides
        # plutôt que de bloquer toute la collecte
        return {}


def collect(query: str, limit: int = 15, provenance: Optional[dict] = None) -> list[Item]:
    """Collecte GitHub avec transformation vers Item.

    Enveloppe github_collector.collect() et applique Brief Phase 42.

    Args:
        query: requête GitHub Search Issues
        limit: nombre maximum d'éléments
        provenance: métadonnées de provenance (intent_id, query_id, etc.)

    Returns:
        Liste d'objets Item (schemas/item.py)
    """
    # Fail before any network call if author hashes cannot be made safely.
    salt = _require_salt()

    # Collecte via le collecteur gelé (ne pas modifier github_collector.py)
    legacy_articles = github_collector.collect(query, limit, provenance)

    # On doit refaire un appel API pour récupérer les métadonnées manquantes
    # (reactions, comments, author). Le collecteur gelé ne les expose pas.
    #
    # MAIS : Brief Phase 42 règle 1 interdit de modifier le gelé.
    # DONC : on fait une collecte enrichie en appelant directement l'API.

    # Pour Phase 42, on utilise les données legacy et on simule les champs manquants.
    # Phase 43 ajoutera la collecte enrichie si nécessaire.

    items = []
    collected_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for article in legacy_articles:
        # Nettoyage du corps, puis texte = titre + corps
        body = _strip_github_template(article.get("text", ""))
        text = _compose_text(article.get("title") or "", body)

        # Détection de langue
        lang, lang_confidence = _detect_language(text)

        # Enrichissement des métadonnées (author, reactions, comments)
        url = article.get("url", "")
        enriched = _enrich_issue_metadata(url)

        # Author hash et role. The author is the issue's user, not the issue:
        # article["id"] ("github_<issue id>") identifies the ISSUE, so hashing it
        # gave every issue a distinct "author". Use the stable numeric GitHub
        # user id from the enrichment; without it the author is unknown and is
        # NOT given a fabricated distinct hash.
        user = enriched.get("user") or {}
        author_id = user.get("id")
        author_hash = _hash_author(str(author_id), salt) if author_id is not None else UNKNOWN_AUTHOR_HASH
        author_role = _determine_author_role(enriched) if enriched else "unknown"

        # Engagement
        reactions = enriched.get("reactions") or {}
        engagement = Engagement(
            votes=None,  # GitHub n'a pas de votes
            reactions_plus1=reactions.get("+1"),
            replies=enriched.get("comments"),
            views=None,  # GitHub n'expose pas les vues
        )

        # Date conversion. The frozen collector keeps only the day
        # (created_at[:10]), so the time is lost upstream: "T00:00:00Z" is a
        # placeholder, not the creation time. Day precision is enough for the
        # weekly counts this feeds (deferred, documented in schemas/item.py).
        created_at = article.get("date", "")
        if created_at and "T" not in created_at:
            created_at = f"{created_at}T00:00:00Z"

        item = Item(
            source="github",
            item_id=article.get("id", "unknown"),
            native_id=_native_id(url),
            url=url,
            created_at=created_at or collected_at,
            author_hash=author_hash,
            author_role=author_role,
            lang=lang,
            lang_confidence=lang_confidence,
            text=text,
            engagement=engagement,
            collected_at=collected_at,
            title=article.get("title"),
            origin=article.get("origin"),
            content_status=article.get("content_status", "FULL"),
            provenance=article.get("provenance"),
        )

        items.append(item)

    return items
