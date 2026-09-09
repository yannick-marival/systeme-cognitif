"""Hacker News collector -- two official, key-free APIs.

- collect(query=...) searches HN via the Algolia API (the same search
  that powers hn.algolia.com). This is the useful mode: the firehose
  below is random by construction, so it almost never corroborates a
  specific problem, which starved the Quality Gate of a second platform.
- collect() with no query falls back to the Firebase feed
  (newstories/topstories/beststories) -- kept for a raw, unfiltered view.

API docs: https://hn.algolia.com/api and https://github.com/HackerNews/API
"""
from __future__ import annotations

import urllib.parse
from typing import Optional

from agents.collectors.base import fetch_json, normalize_article

FIREBASE_BASE = "https://hacker-news.firebaseio.com/v0"
SEARCH_BASE = "https://hn.algolia.com/api/v1/search"


def _origin(url: Optional[str], author: Optional[str]) -> str:
    """Two HN posts pointing at the same site, or by the same author, are
    one voice -- not two independent corroborations (brief section 9)."""
    if url:
        host = urllib.parse.urlparse(url).netloc.lower()
        if host and "news.ycombinator.com" not in host:
            return f"domain:{host.removeprefix('www.')}"
    return f"hn_author:{author}" if author else ""


def collect(query: Optional[str] = None, limit: int = 15, feed: str = "newstories",
            provenance: Optional[dict] = None) -> list[dict]:
    if query:
        return _search(query, limit, provenance)
    # The firehose has no query: it selects by recency, not by subject.
    # Recording it as if it answered a topical query would be the same
    # false symmetry that decision D38-15 rejected for Reddit, so the feed
    # mode stays outside primary query provenance.
    return _feed(feed, limit)


def _search(query: str, limit: int, provenance: Optional[dict] = None) -> list[dict]:
    params = urllib.parse.urlencode({
        "query": query,
        "tags": "story",
        "hitsPerPage": min(limit, 100),
    })
    payload = fetch_json(f"{SEARCH_BASE}?{params}")

    articles = []
    for hit in payload.get("hits", [])[:limit]:
        story_id = hit.get("objectID")
        if not story_id:
            continue
        articles.append(normalize_article(
            platform="hackernews",
            external_id=str(story_id),
            title=hit.get("title") or hit.get("story_title") or "",
            url=hit.get("url") or f"https://news.ycombinator.com/item?id={story_id}",
            text=hit.get("story_text") or hit.get("comment_text") or "",
            date=(hit.get("created_at") or "")[:10] or None,
            origin=_origin(hit.get("url"), hit.get("author")),
            provenance=provenance,
        ))
    return articles


def _feed(feed: str, limit: int) -> list[dict]:
    ids = fetch_json(f"{FIREBASE_BASE}/{feed}.json")

    articles = []
    for item_id in ids[:limit]:
        item = fetch_json(f"{FIREBASE_BASE}/item/{item_id}.json")
        if not item or item.get("type") != "story" or item.get("dead") or item.get("deleted"):
            continue
        articles.append(normalize_article(
            platform="hackernews",
            external_id=str(item_id),
            title=item.get("title", ""),
            url=item.get("url") or f"https://news.ycombinator.com/item?id={item_id}",
            text=item.get("text", ""),
            timestamp=item.get("time"),
            origin=_origin(item.get("url"), item.get("by")),
        ))
    return articles
