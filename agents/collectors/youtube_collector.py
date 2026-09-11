"""YouTube Data API collector -- official, free-tier API (10 000 unites/jour),
needs only a Google Cloud API key, no OAuth, no phone verification for the
key itself.

Two modes:
- collect(query=...) searches videos by keyword (search.list) -- same
  pattern as the other collectors, useful for pain/product-language search.
- collect() with no query pulls the current trending videos for a region
  (videos.list?chart=mostPopular) -- YouTube's own curation already IS an
  attention signal here, so this mode needs no keyword filtering at all.
  Not wired into run_collectors.SOURCES by default (it would flood the
  Opportunity Engine's pain-keyword scoring with irrelevant candidates,
  since trending videos aren't complaint posts) -- kept available for a
  future velocity/attention-based candidate-detection variant.

Docs: https://developers.google.com/youtube/v3/docs
"""
from __future__ import annotations

import os
import urllib.parse
from typing import Optional

from agents.collectors.base import (CONTENT_FULL, CONTENT_PREVIEW, CollectorError,
                                    fetch_json, normalize_article)

BASE_URL = "https://www.googleapis.com/youtube/v3"


def _require_key(api_key: Optional[str]) -> str:
    key = api_key or os.environ.get("YOUTUBE_API_KEY")
    if not key:
        raise CollectorError(
            "no YouTube Data API key -- set YOUTUBE_API_KEY or pass api_key explicitly (see README)"
        )
    return key


def _check_error(payload: dict) -> None:
    if "error" in payload:
        raise CollectorError(f"YouTube Data API error: {payload['error'].get('message', payload['error'])}")


def _to_article(video_id: str, snippet: dict, content_status: str = CONTENT_PREVIEW,
                provenance: Optional[dict] = None) -> dict:
    """The single place a YouTube video becomes an article.

    Both branches of `_search` (truncated search snippet, and the full
    description fetched by `_full_snippets`) go through here, so
    provenance is threaded in one spot rather than duplicated per branch.
    """
    channel = snippet.get("channelTitle") or snippet.get("channelId") or ""
    return normalize_article(
        platform="youtube",
        external_id=video_id,
        title=snippet.get("title", ""),
        url=f"https://www.youtube.com/watch?v={video_id}",
        text=snippet.get("description", ""),
        date=(snippet.get("publishedAt") or "")[:10] or None,
        origin=f"youtube:{channel}" if channel else "",
        content_status=content_status,
        provenance=provenance,
    )


def _full_snippets(video_ids: list[str], key: str) -> dict:
    """Fetch the COMPLETE description of each video via videos.list.

    search.list truncates `snippet.description`. Measured in Phase 22: a
    median of 124 characters and 10 content words per result, one of them
    cut mid-sentence ("...AI automation for SMEs refers to using "), and
    one empty. Those items entered the pipeline carrying nothing.

    videos.list returns the untruncated description for the same videos,
    up to 50 ids per call, at a cost of 1 quota unit. This is the official
    second step, not a scrape: a search result becomes a document.
    """
    full: dict[str, dict] = {}
    for start in range(0, len(video_ids), 50):
        batch = video_ids[start:start + 50]
        params = urllib.parse.urlencode({
            "part": "snippet", "id": ",".join(batch), "key": key,
        })
        payload = fetch_json(f"{BASE_URL}/videos?{params}")
        _check_error(payload)
        for item in payload.get("items", []):
            # videos.list returns a string id; anything else means the
            # response is not the one we asked for, and a malformed payload
            # must never be mistaken for content.
            video_id = item.get("id")
            if isinstance(video_id, str) and video_id:
                full[video_id] = item.get("snippet", {})
    return full


def collect(query: Optional[str] = None, region_code: str = "FR", limit: int = 15,
            api_key: Optional[str] = None, provenance: Optional[dict] = None) -> list[dict]:
    key = _require_key(api_key)
    if query:
        return _search(query, region_code, limit, key, provenance)
    # Trending selects by audience, not by subject -- same reason the HN
    # firehose and Reddit listings stay out of query provenance (D38-15).
    return _trending(region_code, limit, key)


def _search(query: str, region_code: str, limit: int, key: str,
            provenance: Optional[dict] = None) -> list[dict]:
    params = urllib.parse.urlencode({
        "part": "snippet",
        "q": query,
        "type": "video",
        "maxResults": min(limit, 50),
        "regionCode": region_code,
        "order": "relevance",
        "key": key,
    })
    payload = fetch_json(f"{BASE_URL}/search?{params}")
    _check_error(payload)

    found = []
    for item in payload.get("items", [])[:limit]:
        video_id = item.get("id", {}).get("videoId")
        if video_id:
            found.append((video_id, item.get("snippet", {})))

    # Upgrade the truncated search snippets into real descriptions. A
    # failure here degrades honestly: the preview is kept and labelled as
    # such, never padded out with invented text.
    try:
        full = _full_snippets([vid for vid, _ in found], key)
    except CollectorError:
        full = {}

    articles = []
    for video_id, snippet in found:
        complete = full.get(video_id)
        if complete:
            articles.append(_to_article(video_id, complete, CONTENT_FULL, provenance))
        else:
            articles.append(_to_article(video_id, snippet, CONTENT_PREVIEW, provenance))
    return articles


def _trending(region_code: str, limit: int, key: str) -> list[dict]:
    params = urllib.parse.urlencode({
        "part": "snippet",
        "chart": "mostPopular",
        "regionCode": region_code,
        "maxResults": min(limit, 50),
        "key": key,
    })
    payload = fetch_json(f"{BASE_URL}/videos?{params}")
    _check_error(payload)

    articles = []
    for item in payload.get("items", [])[:limit]:
        video_id = item.get("id")
        if not video_id:
            continue
        # videos.list already returns the untruncated description
        articles.append(_to_article(video_id, item.get("snippet", {}), CONTENT_FULL))
    return articles
