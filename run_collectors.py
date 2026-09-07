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
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

from agents.collectors import (
    github_collector, hackernews_collector, meta_ad_library_collector, reddit_collector,
    youtube_collector,
)
from agents.collectors.base import CollectorError
from agents.collectors.env import load_dotenv

ROOT = Path(__file__).parent
MEMORY = ROOT / "memory"
COLLECTED_FILE = MEMORY / "collected_articles.json"

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("collectors")

load_dotenv()

# Each entry: (name, collect_fn, kwargs). Adding a new source means adding
# one line here and one small collector module -- nothing else changes.
# meta_ad_library needs META_AD_LIBRARY_TOKEN in .env (see README) -- until
# it's set, it fails cleanly and every other source still runs.
SOURCES = [
    ("hackernews", hackernews_collector.collect, {
        "query": "spend hours manually spreadsheet",
        "limit": 15,
    }),
    ("github", github_collector.collect, {
        "query": 'is:issue "by hand" OR "manually" OR "so much time" in:title,body',
        "limit": 15,
    }),
    ("reddit", reddit_collector.collect, {"subreddit": "smallbusiness", "limit": 15}),
    ("youtube", youtube_collector.collect, {
        "query": "manual process time consuming small business",
        "region_code": "FR",
        "limit": 15,
    }),
    ("meta_ad_library", meta_ad_library_collector.collect, {
        "search_terms": "gadget",
        "countries": ["FR"],
        "limit": 15,
    }),
]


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

    for name, collect_fn, kwargs in sources:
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
            if article["id"] not in existing:
                existing[article["id"]] = article
                added += 1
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
        run_sources = [(name, fn, {**kwargs, "limit": args.limit}) for name, fn, kwargs in SOURCES]

    run(run_sources)
