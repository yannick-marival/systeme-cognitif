"""Apify collector -- Apify as an interchangeable DATA PROVIDER.

Apify is a sensor, never the brain. This module talks to an Apify Actor,
normalizes whatever it returns into the project's existing article
contract, and stops there. It performs no scoring, no clustering, no
relevance judgement, no claim of truth: a collected page is an
OBSERVATION, and the cognitive chain decides what it is worth.

    Apify Actor -> raw items -> normalizer -> normalize_article() -> pipeline

Nothing downstream knows the data came from Apify. Swapping this module
for an RSS or Search-API collector requires no change anywhere else --
that decoupling is the whole point of this integration.

SCOPE, deliberately narrow: public web pages (specialised forums, blogs,
public sites). Not social platforms, not comment harvesting, not personal
data of identifiable individuals.

VERIFIED / UNVERIFIED. The Actor's existence and public status were
checked against the Apify API. Its exact OUTPUT schema could not be
verified without a paid run, so `_normalize_item()` is written tolerantly:
it tries several plausible field names per target and returns None when a
field is absent. It never fabricates a value to fill a gap -- an invented
title would enter the chain as if it were observed text.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import List, Optional
from urllib.parse import urlparse

from agents.collectors.base import CollectorError, merge_provenance, normalize_article

# Reuses CollectorError rather than adding a class per failure mode; the
# code prefix keeps the failures distinguishable and greppable.
APIFY_CONFIG_ERROR = "APIFY_CONFIG_ERROR"
APIFY_AUTH_ERROR = "APIFY_AUTH_ERROR"
APIFY_RATE_LIMIT = "APIFY_RATE_LIMIT"
APIFY_ACTOR_ERROR = "APIFY_ACTOR_ERROR"
APIFY_NETWORK_ERROR = "APIFY_NETWORK_ERROR"
APIFY_INVALID_RESPONSE = "APIFY_INVALID_RESPONSE"

API_BASE = "https://api.apify.com/v2"

# Simplest Actor that fits the target: extracts readable text from public
# web pages. Chosen over web-scraper/cheerio-scraper because it needs no
# page function -- the goal is to prove the architecture, not to build the
# most capable crawler.
DEFAULT_ACTOR_ID = "apify/website-content-crawler"

DEFAULT_TIMEOUT = 120.0

# Candidate field names per target, tried in order. Actors differ; this
# tolerance is why the collector is not coupled to a single Actor.
_TITLE_KEYS = ("title", "pageTitle", "name", "headline")
_TEXT_KEYS = ("text", "content", "markdown", "body", "description")
_URL_KEYS = ("url", "loadedUrl", "pageUrl", "link", "canonicalUrl")
_DATE_KEYS = ("publishedAt", "datePublished", "date", "published_at", "createdAt")
_AUTHOR_KEYS = ("author", "authorName", "byline")


def _require_token(token: Optional[str]) -> str:
    resolved = token or os.environ.get("APIFY_API_TOKEN")
    if not resolved:
        raise CollectorError(
            "{}: no Apify token -- set APIFY_API_TOKEN or pass token explicitly "
            "(see README)".format(APIFY_CONFIG_ERROR)
        )
    return resolved


class ApifyClient:
    """Thin HTTP client. Injectable so tests never touch the network.

    The token travels in the Authorization header, never in the URL: query
    strings end up in logs and proxies, headers do not.
    """

    def __init__(self, token: Optional[str] = None, timeout: float = DEFAULT_TIMEOUT):
        self._token = _require_token(token)
        self.timeout = timeout

    def run_actor(self, actor_id: str, actor_input: dict, limit: int = 25) -> List[dict]:
        """Run an Actor and return its dataset items, in one call."""
        path = actor_id.replace("/", "~")
        params = urllib.parse.urlencode({"limit": max(1, limit)})
        url = "{}/acts/{}/run-sync-get-dataset-items?{}".format(API_BASE, path, params)

        request = urllib.request.Request(
            url,
            data=json.dumps(actor_input or {}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer {}".format(self._token),
                "User-Agent": "systeme-cognitif-collector/0.1",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise CollectorError(_http_error_message(exc)) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise CollectorError("{}: {}".format(APIFY_NETWORK_ERROR, exc)) from exc

        try:
            items = json.loads(payload)
        except (json.JSONDecodeError, ValueError) as exc:
            raise CollectorError(
                "{}: Apify returned a body that is not JSON".format(APIFY_INVALID_RESPONSE)
            ) from exc

        if not isinstance(items, list):
            raise CollectorError(
                "{}: expected a list of dataset items, got {}".format(
                    APIFY_INVALID_RESPONSE, type(items).__name__)
            )
        return items


def _http_error_message(exc) -> str:
    """Map HTTP status to an explicit, greppable failure. The token is never
    echoed back into the message."""
    if exc.code in (401, 403):
        return "{}: Apify refused the credentials (HTTP {})".format(APIFY_AUTH_ERROR, exc.code)
    if exc.code == 429:
        return "{}: Apify rate limit reached (HTTP 429)".format(APIFY_RATE_LIMIT)
    if exc.code == 404:
        return "{}: Actor or dataset not found (HTTP 404)".format(APIFY_ACTOR_ERROR)
    if exc.code >= 500:
        return "{}: Actor run failed (HTTP {})".format(APIFY_ACTOR_ERROR, exc.code)
    return "{}: unexpected HTTP {}".format(APIFY_ACTOR_ERROR, exc.code)


def _first(item: dict, keys) -> Optional[str]:
    for key in keys:
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _flatten(item: dict) -> dict:
    """Merge the nested `metadata` block Actors often use, without letting it
    override a value already present at top level."""
    merged = dict(item)
    metadata = item.get("metadata")
    if isinstance(metadata, dict):
        for key, value in metadata.items():
            merged.setdefault(key, value)
    return merged


def _origin(url: Optional[str]) -> str:
    """The real publisher, not the collection tool.

    origin must be the site the content came FROM: Apify is how we fetched
    it, not who published it. Getting this wrong would make every page
    collected through Apify look like one single source and destroy the
    evidence-independence mechanism.
    """
    if not url:
        return ""
    host = urlparse(url).netloc.lower()
    if not host:
        return ""
    return "domain:{}".format(host[4:] if host.startswith("www.") else host)


def _normalize_item(item: dict, actor_id: str, actor_input: Optional[dict] = None,
                    provenance: Optional[dict] = None) -> Optional[dict]:
    """Turn one Actor item into the project's article contract.

    Returns None when the item carries neither a URL nor any text: an
    article with no provenance and no content is not an observation.
    """
    if not isinstance(item, dict):
        return None

    flat = _flatten(item)
    url = _first(flat, _URL_KEYS)
    text = _first(flat, _TEXT_KEYS)
    title = _first(flat, _TITLE_KEYS)
    date = _first(flat, _DATE_KEYS)

    if not url and not text:
        return None

    article = normalize_article(
        platform="web",
        external_id=str(flat.get("id") or url or (text or "")[:120]),
        title=title or "",          # absent title stays empty, never invented from the body
        url=url or "",
        text=text or "",
        date=date[:10] if date else None,
        source="apify",
        origin=_origin(url),
        provenance=provenance,
    )
    # Additive provenance: extra keys are ignored by every downstream
    # consumer, so the shared article contract in base.py is left untouched.
    #
    # This entry describes the ACTOR RUN -- which Actor, with which input.
    # It stays a separate entry from the plan's {intent_id, query_id,
    # query, ...}: `actor_input` is a structured dict, not a query string,
    # and flattening it into `query` would dress a mechanism up as a topical
    # search -- the false symmetry decision D38-15 rejected for Reddit.
    execution = {
        "collected_via": "apify",
        "actor_id": actor_id,
        "actor_input": actor_input if actor_input else None,
        "author": _first(flat, _AUTHOR_KEYS),
        "language": flat.get("languageCode") or flat.get("language"),
    }
    article["provenance"] = merge_provenance(article.get("provenance"), [execution])
    return article


def collect(actor_id: Optional[str] = None, actor_input: Optional[dict] = None,
            limit: int = 25, client: Optional[ApifyClient] = None,
            token: Optional[str] = None, provenance: Optional[dict] = None) -> List[dict]:
    """Collect public web pages through a configurable Apify Actor.

    `client` is injectable so tests run with no token, no network and no
    Apify account.
    """
    resolved_actor = actor_id or os.environ.get("APIFY_ACTOR_ID") or DEFAULT_ACTOR_ID
    if client is None:
        client = ApifyClient(token=token)

    items = client.run_actor(resolved_actor, actor_input or {}, limit=limit)

    articles = []
    seen_ids = set()
    for item in items[:limit]:
        article = _normalize_item(item, resolved_actor, actor_input, provenance)
        if article is None:
            continue
        # Deduplication reuses make_article_id() via normalize_article():
        # identical id means the same item, never merely similar text.
        if article["id"] in seen_ids:
            continue
        seen_ids.add(article["id"])
        articles.append(article)
    return articles
