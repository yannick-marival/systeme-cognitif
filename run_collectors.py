"""Runs the configured collector agents and merges their output into
memory/collected_articles.json.

Each source is independent: a failure in one is logged and skipped, the
others still run (brief section 27: every step observable, no source
allowed to crash the whole run). Deduplication is by article id, which
is a deterministic hash of (platform, external_id) -- running this
repeatedly only ever adds genuinely new items.

This script does NOT touch memory/articles.json (the curated, tested
fixture the pipeline's test suite depends on) and does NOT run the
pipeline itself. Feed the collected articles through the chain with:

    python run_pipeline.py --input memory/collected_articles.json

Usage:
    python run_collectors.py
    python run_collectors.py --limit 10
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, NamedTuple, Optional

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

from agents.collectors import (
    github_collector, hackernews_collector, meta_ad_library_collector, reddit_collector,
    youtube_collector,
)
from agents.collectors.base import CollectorError, build_provenance, merge_provenance
from agents.collectors.env import load_dotenv

ROOT = Path(__file__).parent
MEMORY = ROOT / "memory"
COLLECTED_FILE = MEMORY / "collected_articles.json"

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("collectors")

load_dotenv()

class Source(NamedTuple):
    """One line of the collection plan.

    `intent_id` is what a query cannot be: an INTENT is shared across
    platforms, a query is written for one. Phase 37 measured why that
    distinction decides everything downstream -- grouping documents by
    query alone can only ever produce single-platform families, which is
    precisely what the inter-source question rules out.

    `intent_id` and `query_id` are STABLE across runs; the run id is not
    (decision D38-11). A source without them keeps the historical
    behaviour and collects with no provenance -- that is how the Reddit
    listing and any bare 3-tuple caller still work.
    """
    name: str
    collect: Callable
    kwargs: dict
    intent_id: Optional[str] = None
    query_id: Optional[str] = None


# The query string is read from `kwargs` rather than repeated in the plan:
# one place to change it, so the recorded provenance cannot drift away
# from the request actually sent.
_QUERY_KWARGS = ("query", "search_terms")


# Adding a new source means adding one line here and one small collector
# module -- nothing else changes. meta_ad_library needs
# META_AD_LIBRARY_TOKEN in .env (see README) -- until it's set, it fails
# cleanly and every other source still runs.
#
# The queries below are UNCHANGED from before Phase 38. Only intent and
# query ids were attached. Designing a finer plan (Phase 37 concluded that
# 3 intents for a whole corpus is far too coarse) is the business of the
# benchmark phase, not of this carrier.
SOURCES = [
    Source("hackernews", hackernews_collector.collect, {
        "query": "spend hours manually spreadsheet",
        "limit": 15,
    }, intent_id="INT-MANUAL-WORK", query_id="Q-HN-MANUAL-01"),
    Source("github", github_collector.collect, {
        "query": 'is:issue "by hand" OR "manually" OR "so much time" in:title,body',
        "limit": 15,
    }, intent_id="INT-MANUAL-WORK", query_id="Q-GH-MANUAL-01"),
    # Reddit collects by community listing, not by topical query. Decision
    # D38-15: a subreddit is a venue, not a subject, and recording it as a
    # `query` would fake a symmetry with the sources above. It therefore
    # carries no intent and no query provenance in this phase.
    Source("reddit", reddit_collector.collect, {"subreddit": "smallbusiness", "limit": 15}),
    Source("youtube", youtube_collector.collect, {
        "query": "manual process time consuming small business",
        "region_code": "FR",
        "limit": 15,
    }, intent_id="INT-MANUAL-WORK", query_id="Q-YT-MANUAL-01"),
    Source("meta_ad_library", meta_ad_library_collector.collect, {
        "search_terms": "gadget",
        "countries": ["FR"],
        "limit": 15,
    }, intent_id="INT-GADGET-ADS", query_id="Q-META-GADGET-01"),
]


def new_run_id() -> str:
    """One id per EXECUTION (D38-11). Two runs of the same plan share
    their intent and query ids and differ only here, which is what makes
    'collected twice' distinguishable from 'collected once'."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"run-{stamp}-{uuid.uuid4().hex[:8]}"


def _provenance_for(source: Source, run_id: str, collected_at: str) -> Optional[dict]:
    """Provenance for one planned source, or None when the plan does not
    declare an intent -- an unlabelled collection stays unlabelled rather
    than receiving an invented intent."""
    if not (source.intent_id and source.query_id):
        return None
    query = next((source.kwargs[key] for key in _QUERY_KWARGS if source.kwargs.get(key)), None)
    if not query:
        return None
    return build_provenance(
        intent_id=source.intent_id,
        query_id=source.query_id,
        query=query,
        platform=source.name,
        collection_run_id=run_id,
        collected_at=collected_at,
    )


# Source states, kept distinct on purpose (Phase 22 measured three dead
# sources reported identically as "echec", which read as "the world is empty").
SOURCE_ACTIVE = "SOURCE_ACTIVE"
SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
SOURCE_MISCONFIGURED = "SOURCE_MISCONFIGURED"

_MISCONFIGURED_MARKERS = ("token", "api key", "api_key", "credential", "not configured")


def classify_failure(exc: Exception) -> str:
    """Missing credentials is an operator problem; an HTTP error is the
    world's. The two must not look alike in the logs."""
    message = str(exc).lower()
    if any(marker in message for marker in _MISCONFIGURED_MARKERS):
        return SOURCE_MISCONFIGURED
    return SOURCE_UNAVAILABLE


def load_existing() -> dict:
    if not COLLECTED_FILE.exists():
        return {}
    items = json.loads(COLLECTED_FILE.read_text(encoding="utf-8"))
    return {a["id"]: a for a in items}


def run(sources=SOURCES) -> list[dict]:
    existing = load_existing()
    total_fetched = 0
    total_new = 0

    run_id = new_run_id()
    collected_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    collected_this_run: set = set()

    for source in sources:
        source = Source(*source)  # tolerates a bare (name, fn, kwargs) tuple
        name, collect_fn = source.name, source.collect
        provenance = _provenance_for(source, run_id, collected_at)
        kwargs = dict(source.kwargs, provenance=provenance) if provenance else source.kwargs
        try:
            items = collect_fn(**kwargs)
        except CollectorError as exc:
            # "no results" and "source down" and "source not configured" are
            # three different facts. Collapsing them into one silent failure
            # is what let three dead sources look like an empty world.
            log.info("[COLLECTOR:%s] %s: %s", name, classify_failure(exc), exc)
            continue

        if not items:
            log.info("[COLLECTOR:%s] SOURCE_ACTIVE mais 0 resultat pour cette requete", name)

        added = 0
        for article in items:
            article_id = article["id"]
            if article_id not in existing:
                existing[article_id] = article
                collected_this_run.add(article_id)
                added += 1
            elif article_id in collected_this_run:
                # Same document answering two sources IN THIS RUN: that is a
                # fact about the intent, and both provenances are kept.
                existing[article_id]["provenance"] = merge_provenance(
                    existing[article_id].get("provenance"), article.get("provenance"))
            # A document already on disk is left strictly alone -- no
            # provenance added, nothing rewritten (decision D38-13). Its
            # absence of provenance is a true statement about how it was
            # collected, and back-filling it would turn a reconstruction
            # into something that looks primary.
        total_fetched += len(items)
        total_new += added
        log.info("[COLLECTOR:%s] %d article(s) recuperes, %d nouveau(x)", name, len(items), added)

    MEMORY.mkdir(exist_ok=True)
    COLLECTED_FILE.write_text(
        json.dumps(list(existing.values()), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    log.info(
        "[COLLECTOR] %d article(s) recuperes au total, %d nouveau(x) ajoute(s) a %s (%d au total)",
        total_fetched, total_new, COLLECTED_FILE.name, len(existing),
    )
    return list(existing.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=None, help="override the per-source item limit")
    args = parser.parse_args()

    run_sources = SOURCES
    if args.limit:
        run_sources = [s._replace(kwargs={**s.kwargs, "limit": args.limit}) for s in SOURCES]

    run(run_sources)
