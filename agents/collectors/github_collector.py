"""GitHub collector -- public Search Issues API, no authentication
required (rate-limited to 60 requests/hour without a token, which is
enough for periodic, small collections).

API docs: https://docs.github.com/en/rest/search/search#search-issues-and-pull-requests
"""
from __future__ import annotations

import re
import urllib.parse

from typing import Optional

from agents.collectors.base import (CollectorError, fetch_json, merge_provenance,
                                    normalize_article)

_QUALIFIER = re.compile(r"^[A-Za-z_]+:\S+$")
_TOKEN = re.compile(r'"[^"]*"|\S+')


def _expand_or_query(query: str) -> list[str]:
    """Split an OR query into one simple query per term, qualifiers kept.

    GitHub's search backend answers a single-term query in under a second
    but returns HTTP 504 Gateway Timeout on several quoted OR terms
    combined with qualifiers. Measured in Phase 22 on the query this
    project actually ships:

        is:issue "by hand" OR "manually" OR "so much time" in:title,body   -> 504
        manual spreadsheet                                                 -> 5 results

    GitHub was reachable the whole time; the QUERY was the failure. So we
    decompose rather than truncate: no term is dropped, each is asked for
    on its own, and the results are merged. A query without OR is returned
    unchanged, so existing callers behave exactly as before.
    """
    tokens = _TOKEN.findall(query)
    qualifiers = [t for t in tokens if _QUALIFIER.match(t)]
    terms = [t for t in tokens if not _QUALIFIER.match(t)]

    groups: list[list[str]] = []
    current: list[str] = []
    for token in terms:
        if token.upper() == "OR":
            if current:
                groups.append(current)
            current = []
        else:
            current.append(token)
    if current:
        groups.append(current)

    if len(groups) <= 1:
        return [query]
    return [" ".join(qualifiers + group) for group in groups]


def collect(query: str, limit: int = 15, provenance: Optional[dict] = None) -> list[dict]:
    """Search GitHub issues for `query` (any GitHub search-issues query
    string, e.g. 'manual process automation in:title,body').

    An OR query is issued as several simple queries and the results are
    merged, de-duplicated by issue id. A query that fails is skipped, not
    invented around; if every query fails the error is raised so the
    caller can tell "source unreachable" from "nothing found".

    Provenance records the SUB-QUERY, not the caller's query. The caller's
    OR string is never sent to GitHub -- `_expand_or_query` decomposes it
    and each part is asked for on its own -- so recording the caller's
    string would attribute a result to a request that was never made.
    """
    queries = _expand_or_query(query)
    merged: dict[str, dict] = {}
    failures: list[str] = []

    for sub_query in queries:
        params = urllib.parse.urlencode({
            "q": sub_query,
            "sort": "created",
            "order": "desc",
            "per_page": min(limit, 100),
        })
        try:
            payload = fetch_json(
                f"https://api.github.com/search/issues?{params}",
                headers={
                    "User-Agent": "systeme-cognitif-collector/0.1",
                    "Accept": "application/vnd.github+json",
                },
            )
        except CollectorError as exc:
            # one fragile term must not cost the whole collection
            failures.append("{}: {}".format(sub_query, exc))
            continue

        sub_provenance = dict(provenance, query=sub_query) if provenance else None

        for item in payload.get("items", []):
            created_at = item.get("created_at") or ""  # e.g. "2026-08-01T12:00:00Z"
            article = normalize_article(
                platform="github",
                external_id=str(item.get("id")),
                title=item.get("title", ""),
                url=item.get("html_url", ""),
                text=item.get("body") or "",
                date=created_at[:10] or None,
                origin=_repo_from_url(item.get("html_url", "")),
                provenance=sub_provenance,
            )
            known = merged.get(article["id"])
            if known is None:
                merged[article["id"]] = article
            elif sub_provenance:
                # The same issue answering two sub-queries is a fact about
                # the intent, not a duplicate to drop. `setdefault` used to
                # discard the second answer without a trace.
                known["provenance"] = merge_provenance(
                    known.get("provenance"), article.get("provenance"))

    if failures and not merged:
        raise CollectorError(
            "every GitHub query failed ({} of {}): {}".format(
                len(failures), len(queries), failures[0]))
    return list(merged.values())[:limit]


def _repo_from_url(html_url: str) -> str:
    """"https://github.com/owner/repo/issues/12" -> "github:owner/repo".

    Many issues in one repo are one voice, not many corroborations.
    """
    parts = html_url.split("/")
    if len(parts) >= 5 and "github.com" in html_url:
        return f"github:{parts[3]}/{parts[4]}"
    return ""
