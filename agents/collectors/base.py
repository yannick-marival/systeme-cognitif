"""Common contract for collector agents (brief Phase 6 / section 21).

A collector's only job is to fetch raw items from one external source and
normalize them into the article shape the rest of the chain already
understands: {id, source, platform, title, url, date, text}. Collectors
know nothing about opportunities, evidence or scoring -- that separation
is what lets a new source be added by writing one small module, without
touching anything downstream.

Every collector must raise CollectorError (never let a raw urllib/json
exception escape) so the orchestrator can log a clear per-source failure
and keep going -- one unreachable source must never crash a collection
run (brief section 27: errors must be explicit, and the system must
degrade gracefully).
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import urllib.request
from datetime import datetime, timezone
from typing import Optional
from urllib.error import URLError

DEFAULT_USER_AGENT = "systeme-cognitif-collector/0.1 (+educational project; contact: n/a)"

# --- Content status ----------------------------------------------------------
# A search result is not a document. Some APIs return only a truncated
# preview, and treating that preview as the article's content silently
# starves every downstream stage. Collectors say which one they produced.
CONTENT_FULL = "FULL"          # the source's complete text was retrieved
CONTENT_PREVIEW = "PREVIEW"    # only a search snippet / truncated description

_BLOCK_END = re.compile(r"<br\s*/?>|</p>|</div>|</li>|</tr>|</h[1-6]>", re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")
_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_SPACES = re.compile(r"[ \t ]+")


def strip_html(text: str) -> str:
    """Turn source markup into readable text, at the normalization boundary.

    Measured in Phase 22: eight Hacker News posts carried 75 `<p>`, 13
    `href`, 10 `nofollow` and 10 `rel=`, and FOUR of them had `href`,
    `http`, `nofollow`, `rel` counted as CONTENT WORDS. Two unrelated posts
    -- an iOS release tool and an AI agent framework -- were then judged
    relevant to each other on that markup alone.

    Cleaning belongs here and nowhere else: every collector passes through
    this function, so no downstream engine has to know that HTML ever
    existed, and none of them has to be modified. Entities are unescaped
    AFTER tags are removed, so a literal "&lt;p&gt;" written by an author
    never turns into a tag we then strip.
    """
    if not text:
        return ""
    cleaned = _BLOCK_END.sub(" ", text)
    cleaned = _TAG.sub(" ", cleaned)
    cleaned = html.unescape(cleaned)
    # Bare links are references, not subject matter. Left in place they
    # contribute `http`, `www` and `com` as content words -- measured on
    # 19 of 38 collected articles -- so any two documents that merely cite
    # a link share vocabulary. The article's own URL is kept in its own
    # field, so nothing traceable is lost here.
    cleaned = _URL.sub(" ", cleaned)
    cleaned = _SPACES.sub(" ", cleaned)
    return cleaned.strip()


class CollectorError(RuntimeError):
    """A collector failed to reach or parse its source."""


def fetch_json(url: str, *, headers: Optional[dict] = None, timeout: float = 10.0):
    """Shared HTTP+JSON fetch used by every collector. Stdlib only -- no
    extra dependency is worth it for a GET-and-parse-JSON call."""
    request = urllib.request.Request(url, headers=headers or {"User-Agent": DEFAULT_USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        raise CollectorError(f"request to {url} failed: {exc}") from exc


def make_article_id(platform: str, external_id: str) -> str:
    """Deterministic id so the same external item always maps to the same
    article id -- this is what lets run_collectors.py deduplicate across
    repeated runs without keeping any other state."""
    digest = hashlib.sha1(f"{platform}:{external_id}".encode("utf-8")).hexdigest()[:12]
    return f"{platform}_{digest}"


# --- Collection provenance ---------------------------------------------------
# Phase 37 measured the loss: the query is a live local variable at the exact
# moment the document is built, and normalize_article() had no parameter to
# receive it. Nothing downstream destroyed anything -- run_collectors
# serializes the whole dict and run_pipeline never rewrites an article. The
# fix therefore belongs here, and only here.
#
# The six fields are the minimum that makes the chain reconstructible:
#   intent_id         the search INTENT, shared across platforms. Without it
#                     a query only ever groups documents from one platform,
#                     and a query is platform-specific by nature.
#   query_id          stable id of the declared query
#   query             the string ACTUALLY sent (GitHub sends sub-queries)
#   platform          repeated here on purpose: provenance must be readable
#                     on its own, without the article around it
#   collection_run_id one execution (D38-11: stable intent/query, new run id)
#   collected_at      when, as opposed to when the document was published
PROVENANCE_FIELDS = (
    "intent_id", "query_id", "query", "platform", "collection_run_id", "collected_at",
)


def build_provenance(*, intent_id: str, query_id: str, query: str, platform: str,
                     collection_run_id: str, collected_at: str) -> dict:
    """Build one provenance entry, refusing an incomplete one.

    A partial provenance is worse than none: it looks reconstructible and
    is not. So this raises rather than filling a blank -- the caller that
    cannot say which intent it is collecting for has no business writing
    provenance at all.
    """
    entry = {
        "intent_id": intent_id,
        "query_id": query_id,
        "query": query,
        "platform": platform,
        "collection_run_id": collection_run_id,
        "collected_at": collected_at,
    }
    missing = [field for field in PROVENANCE_FIELDS if not entry[field]]
    if missing:
        raise ValueError(f"incomplete provenance, missing or empty: {', '.join(missing)}")
    return entry


def merge_provenance(existing, incoming) -> list:
    """Combine two provenance lists, keeping every distinct collection event.

    One document can honestly answer several queries. Phase 37 found two
    places where the second answer was thrown away in silence:
    `merged.setdefault(...)` in the GitHub collector and the "already
    known, skip" branch of run_collectors. Both were invisible, and both
    would have made an intent look narrower than it was.

    Only STRICTLY identical entries collapse -- same run, same query, same
    everything. Order is first-seen and preserved, so two runs over the
    same plan produce the same list in the same order.
    """
    merged: list = []
    seen: set = set()
    for entry in list(existing or []) + list(incoming or []):
        key = json.dumps(entry, sort_keys=True, default=str)
        if key in seen:
            continue
        seen.add(key)
        merged.append(entry)
    return merged


def normalize_article(*, platform: str, external_id: str, title: str, url: str,
                       text: str = "", date: Optional[str] = None,
                       timestamp: Optional[float] = None, source: Optional[str] = None,
                       origin: Optional[str] = None,
                       content_status: Optional[str] = None,
                       provenance: Optional[dict] = None) -> dict:
    """Build the article shape the Opportunity Engine expects.

    `date` (an explicit "YYYY-MM-DD" string) takes precedence over
    `timestamp` (a unix epoch, converted to UTC) -- collectors use
    whichever their API gives them.

    `origin` is the specific publisher WITHIN a platform (a GitHub repo,
    a YouTube channel, a subreddit). It matters for evidence
    independence: five issues from the same repo, or five videos from the
    same channel, are one voice repeating itself, not five independent
    corroborations (brief section 9). Collectors should always set it
    when their API exposes it.

    `provenance` is ONE collection event: which intent, which query, which
    run brought this document in. It is stored as a LIST because the same
    document can legitimately be returned by several queries, and the
    second answer must not silently overwrite the first -- that collapse
    is exactly what Phase 37 measured (audit section 9). A single call
    witnesses a single event, so it passes one entry and the list holds
    one item; `merge_provenance` is what grows it.
    """
    if date is None:
        if timestamp is not None:
            date = datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%d")
        else:
            date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    article = {
        "id": make_article_id(platform, external_id),
        "source": source or platform,
        "platform": platform,
        # Markup is stripped HERE so that every downstream stage -- relevance,
        # clustering, verbatim extraction -- works on the same clean text.
        "title": strip_html(title),
        "url": url or "",
        "date": date,
        "text": strip_html(text),
    }
    if origin:
        article["origin"] = origin
    if content_status:
        article["content_status"] = content_status
    # Absent means absent: a document collected before provenance existed
    # carries no key at all, never a null standing in for one (Phase 38,
    # decision D38-12).
    if provenance:
        article["provenance"] = [provenance]
    return article
