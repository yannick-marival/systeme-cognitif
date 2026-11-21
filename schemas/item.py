"""Schéma commun pour tous les éléments collectés (Brief Phase 42).

Ce schéma unifie tous les collecteurs pour que le pipeline cognitif ne
dépende jamais du format natif d'une source. Chaque adaptateur de source
transforme son format natif vers ce schéma.

Différences avec le schéma legacy (agents/collectors/base.py normalize_article) :
- Ajout de author_hash, author_role (hash salé, rôle de l'auteur)
- Ajout de lang, lang_confidence (détection automatique de langue)
- Ajout de engagement (structure avec votes, reactions_plus1, replies, views)
- item_id remplace l'ancien id composite
- created_at remplace date (plus explicite)

Les adaptateurs enveloppent les collecteurs gelés sans les modifier.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Engagement:
    """Métriques d'engagement par plateforme.

    Tous les champs sont optionnels car toutes les plateformes n'exposent
    pas toutes les métriques. null = métrique non disponible pour cette
    source, pas "métrique à zéro".
    """
    votes: Optional[int] = None           # Reddit, HN (upvotes)
    reactions_plus1: Optional[int] = None # GitHub (+1), YouTube (likes)
    replies: Optional[int] = None         # Commentaires/réponses
    views: Optional[int] = None           # Vues (YouTube, certains forums)


@dataclass
class Item:
    """Format unifié d'un élément collecté.

    Brief Phase 42 section 3 : tous les collecteurs produisent ce format,
    le pipeline ne voit jamais le format natif des sources.
    """
    # Identité
    source: str              # "github" | "hackernews" | "youtube" | "reddit" | ...
    item_id: str             # identifiant interne stable "<source>_<12 hex>" (sha1 de
                             # "<source>:<id natif>", base.make_article_id) ; ce N'EST PAS
                             # l'identifiant natif, voir native_id
    url: str
    created_at: str          # ISO 8601 : "YYYY-MM-DDTHH:MM:SSZ". Précision réelle selon la
                             # source : pour GitHub, le collecteur gelé ne garde que le jour,
                             # l'heure vaut alors "T00:00:00Z" (valeur de remplissage).

    # Auteur (hash salé pour nLPD, Brief section 1.5)
    author_hash: str         # SHA256(salt + author_id), salt local non versionné
    author_role: str         # "user" | "team" | "bot" | "unknown"

    # Langue (Brief Phase 43)
    lang: str                # ISO 639-1 ("en", "fr", "de", etc.) ou "und" si < 0.7 confiance
    lang_confidence: float   # 0.0 à 1.0

    # Contenu
    text: str                # texte brut nettoyé (HTML stripped, URLs retirées)

    # Métadonnées de collecte
    collected_at: str        # ISO 8601 : quand cet élément a été collecté

    # Engagement (Brief Phase 42)
    engagement: Engagement = field(default_factory=Engagement)

    # Identifiant natif lisible de la source, ex. GitHub "ollama/ollama#19777".
    # None = la source ou l'adaptateur ne le fournit pas (pas une valeur inventée).
    native_id: Optional[str] = None

    # Optionnels (hérités du schéma legacy)
    title: Optional[str] = None
    origin: Optional[str] = None  # repo/channel/subreddit
    content_status: Optional[str] = None  # "FULL" | "PREVIEW"
    provenance: Optional[list] = None  # schéma de provenance Phase 37-38

    def to_dict(self) -> dict:
        """Sérialisation en dict pour JSON."""
        return {
            "source": self.source,
            "item_id": self.item_id,
            "native_id": self.native_id,
            "url": self.url,
            "created_at": self.created_at,
            "author_hash": self.author_hash,
            "author_role": self.author_role,
            "lang": self.lang,
            "lang_confidence": self.lang_confidence,
            "text": self.text,
            "engagement": {
                "votes": self.engagement.votes,
                "reactions_plus1": self.engagement.reactions_plus1,
                "replies": self.engagement.replies,
                "views": self.engagement.views,
            },
            "collected_at": self.collected_at,
            **({"title": self.title} if self.title else {}),
            **({"origin": self.origin} if self.origin else {}),
            **({"content_status": self.content_status} if self.content_status else {}),
            **({"provenance": self.provenance} if self.provenance else {}),
        }

    @staticmethod
    def from_legacy_article(article: dict, author_id: str = "unknown",
                           salt: str = "default-salt") -> Item:
        """Convertit un article du format legacy (base.normalize_article)
        vers le nouveau schéma Item.

        Cette fonction permet la compatibilité avec le code existant pendant
        la transition. Les champs manquants reçoivent des valeurs par défaut.

        Args:
            article: dict au format legacy (id, source, platform, title, url, date, text)
            author_id: identifiant natif de l'auteur (si disponible)
            salt: sel pour le hash auteur (lu depuis .env en production)
        """
        import hashlib
        from datetime import datetime, timezone

        # Detection langue par défaut (sera remplacée par lingua en Phase 43)
        lang = "und"  # undetermined
        lang_confidence = 0.0

        # Author hash (nLPD Brief section 1.5)
        author_hash = hashlib.sha256(f"{salt}:{author_id}".encode()).hexdigest()[:16]

        # Date conversion
        created_at = article.get("date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
        if "T" not in created_at:
            created_at = f"{created_at}T00:00:00Z"

        collected_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        return Item(
            source=article.get("source", article.get("platform", "unknown")),
            item_id=article.get("id", "unknown"),
            url=article.get("url", ""),
            created_at=created_at,
            author_hash=author_hash,
            author_role="unknown",
            lang=lang,
            lang_confidence=lang_confidence,
            text=article.get("text", ""),
            engagement=Engagement(),
            collected_at=collected_at,
            title=article.get("title"),
            origin=article.get("origin"),
            content_status=article.get("content_status"),
            provenance=article.get("provenance"),
        )
