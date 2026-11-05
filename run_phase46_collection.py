"""Phase 4.6 Natural Community Collection Runner

Executes the frozen collection plan (PHASE4_6_B2_NATURAL_COLLECTION_QUERY_PLAN_V1
SHA-256: 996703cc9879914e8133a6badb51f06b0df222b15db2ff7080051f537caa0351)
using frozen collector interfaces (PHASE4_6_B3 manifest SHA-256:
bf4cc789a0d22cbdca421544650c68ef7713e0c76c37a518c4e06548cc258ecd).

Collects 120 primary records (neutral queries, deterministic SHA-256 selection,
60-record platform cap) and 60 lexical enrichment records (20-record platform
cap, lexical demand keywords).

No gold-labeling or provider execution happens here -- this is raw collection only.
"""

import hashlib
import json
import logging
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

from agents.collectors import github_collector, hackernews_collector, reddit_collector
from agents.collectors.base import CollectorError

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "phase46_natural_validation"

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("phase46_collection")

# Frozen queries from PHASE4_6_B2
PRIMARY_QUERIES = ["email", "calendar", "browser", "music", "shopping", "maps"]

# Lexical enrichment terms from PHASE4_6_ENRICHMENT_PATH_PREREGISTRATION
# SHA-256: 9d09ba6b104b6b3709ae97138b521516379b13794082eb8488e874606a18cb55
LEXICAL_TERMS = [
    "need", "want", "looking for", "request", "wish", "would like",
    "missing", "lack", "require", "hope for", "search for", "try to find"
]

# Reddit requires subreddit mapping (not topical query)
# Neutral subreddits likely to discuss tools in these categories
REDDIT_SUBREDDIT_MAP = {
    "email": "selfhosted",
    "calendar": "productivity",
    "browser": "browsers",
    "music": "software",
    "shopping": "technology",
    "maps": "opensource"
}


def make_record_key(article: dict) -> str:
    """Canonical key for deterministic SHA-256 ordering."""
    return f"{article['platform']}:{article['id']}:{article.get('date', '')}"


def sha256_hash(key: str) -> str:
    """SHA-256 hash for deterministic ordering."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def collect_primary_raw_pool() -> list[dict]:
    """Collect raw pool for primary corpus (up to 30 per query per platform)."""
    log.info("[PRIMARY] Starting primary raw pool collection...")
    pool = []

    for query in PRIMARY_QUERIES:
        log.info(f"[PRIMARY] Collecting for query: {query}")

        # HackerNews
        try:
            items = hackernews_collector.collect(query=query, limit=30)
            log.info(f"[PRIMARY] HackerNews/{query}: {len(items)} items")
            pool.extend(items)
        except CollectorError as exc:
            log.warning(f"[PRIMARY] HackerNews/{query} failed: {exc}")

        # GitHub
        try:
            items = github_collector.collect(query=query, limit=30)
            log.info(f"[PRIMARY] GitHub/{query}: {len(items)} items")
            pool.extend(items)
        except CollectorError as exc:
            log.warning(f"[PRIMARY] GitHub/{query} failed: {exc}")

        # Reddit (map to subreddit)
        subreddit = REDDIT_SUBREDDIT_MAP.get(query)
        if subreddit:
            try:
                items = reddit_collector.collect(subreddit=subreddit, limit=30)
                log.info(f"[PRIMARY] Reddit/{subreddit} (query:{query}): {len(items)} items")
                pool.extend(items)
            except CollectorError as exc:
                log.warning(f"[PRIMARY] Reddit/{subreddit} failed: {exc}")

    log.info(f"[PRIMARY] Raw pool collected: {len(pool)} items before deduplication")
    return pool


def collect_enrichment_raw_pool() -> list[dict]:
    """Collect raw pool for lexical enrichment corpus."""
    log.info("[ENRICHMENT] Starting lexical enrichment raw pool collection...")
    pool = []

    for query in PRIMARY_QUERIES:
        for term in LEXICAL_TERMS[:3]:  # Limit to avoid query explosion
            enriched_query = f"{term} {query}"
            log.info(f"[ENRICHMENT] Collecting for: {enriched_query}")

            # HackerNews
            try:
                items = hackernews_collector.collect(query=enriched_query, limit=10)
                log.info(f"[ENRICHMENT] HackerNews/{enriched_query}: {len(items)} items")
                pool.extend(items)
            except CollectorError as exc:
                log.warning(f"[ENRICHMENT] HackerNews/{enriched_query} failed: {exc}")

            # GitHub
            try:
                items = github_collector.collect(query=enriched_query, limit=10)
                log.info(f"[ENRICHMENT] GitHub/{enriched_query}: {len(items)} items")
                pool.extend(items)
            except CollectorError as exc:
                log.warning(f"[ENRICHMENT] GitHub/{enriched_query} failed: {exc}")

    log.info(f"[ENRICHMENT] Raw pool collected: {len(pool)} items before deduplication")
    return pool


def deduplicate_pool(pool: list[dict]) -> list[dict]:
    """Deduplicate by article ID."""
    seen = set()
    unique = []
    for article in pool:
        if article["id"] not in seen:
            seen.add(article["id"])
            unique.append(article)
    return unique


def select_primary_corpus(pool: list[dict], size: int = 120, platform_cap: int = 60) -> list[dict]:
    """Deterministic SHA-256 selection with platform cap."""
    log.info(f"[PRIMARY] Selecting {size} records with {platform_cap} platform cap...")

    # Order by SHA-256 of canonical key
    sorted_pool = sorted(pool, key=lambda a: sha256_hash(make_record_key(a)))

    # Apply platform cap
    selected = []
    platform_counts = defaultdict(int)

    for article in sorted_pool:
        platform = article["platform"]
        if platform_counts[platform] < platform_cap and len(selected) < size:
            selected.append(article)
            platform_counts[platform] += 1

    log.info(f"[PRIMARY] Selected {len(selected)} records: {dict(platform_counts)}")
    return selected


def select_enrichment_corpus(pool: list[dict], primary_ids: set,
                             size: int = 60, platform_cap: int = 20) -> list[dict]:
    """Deterministic SHA-256 selection for enrichment, excluding primary corpus."""
    log.info(f"[ENRICHMENT] Selecting {size} records with {platform_cap} platform cap...")

    # Exclude primary corpus
    eligible = [a for a in pool if a["id"] not in primary_ids]
    log.info(f"[ENRICHMENT] Eligible after primary exclusion: {len(eligible)}")

    # Order by SHA-256
    sorted_pool = sorted(eligible, key=lambda a: sha256_hash(make_record_key(a)))

    # Apply platform cap
    selected = []
    platform_counts = defaultdict(int)

    for article in sorted_pool:
        platform = article["platform"]
        if platform_counts[platform] < platform_cap and len(selected) < size:
            selected.append(article)
            platform_counts[platform] += 1

    log.info(f"[ENRICHMENT] Selected {len(selected)} records: {dict(platform_counts)}")
    return selected


def write_corpus(corpus: list[dict], filename: str) -> str:
    """Write corpus to JSONL and return SHA-256."""
    filepath = OUTPUT_DIR / filename

    with open(filepath, "w", encoding="utf-8") as f:
        for article in corpus:
            f.write(json.dumps(article, ensure_ascii=False, sort_keys=True) + "\n")

    # Calculate SHA-256
    content = filepath.read_bytes()
    corpus_hash = hashlib.sha256(content).hexdigest()

    log.info(f"[CORPUS] Written: {filename} (SHA-256: {corpus_hash})")
    return corpus_hash


def create_manifest(corpus_id: str, corpus_hash: str, record_count: int,
                   platform_distribution: dict, corpus_type: str) -> dict:
    """Create corpus manifest with known_confounds."""
    manifest = {
        "corpus_id": corpus_id,
        "corpus_sha256": corpus_hash,
        "collection_plan": "PHASE4_6_B2_NATURAL_COLLECTION_QUERY_PLAN_V1",
        "collection_plan_sha256": "996703cc9879914e8133a6badb51f06b0df222b15db2ff7080051f537caa0351",
        "collector_manifest": "PHASE4_6_B3_EXACT_COLLECTOR_EXECUTION_INTERFACES",
        "collector_manifest_sha256": "bf4cc789a0d22cbdca421544650c68ef7713e0c76c37a518c4e06548cc258ecd",
        "record_count": record_count,
        "platforms": platform_distribution,
        "queries": PRIMARY_QUERIES,
        "selection_method": "deterministic_sha256_ordering",
        "collected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "collection_run_id": f"phase46-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}",
        "known_confounds": {
            "language_shift": "Holdout 4.4.5 was French synthetic; corpus 4.6 is predominantly English natural",
            "data_source_shift": "Holdout 4.4.5 was hand-crafted synthetic; corpus 4.6 is real community text"
        }
    }

    if corpus_type == "enrichment":
        manifest["known_confounds"]["selection_bias"] = (
            "Enrichment corpus is lexically biased toward explicit demand keywords; "
            "prevalence and metrics are not representative of neutral queries"
        )
        manifest["lexical_terms"] = LEXICAL_TERMS
        manifest["enrichment_path_spec"] = "PHASE4_6_ENRICHMENT_PATH_PREREGISTRATION"
        manifest["enrichment_path_sha256"] = "9d09ba6b104b6b3709ae97138b521516379b13794082eb8488e874606a18cb55"

    return manifest


def write_manifest(manifest: dict, filename: str) -> str:
    """Write manifest JSON and return SHA-256."""
    filepath = OUTPUT_DIR / filename

    content = json.dumps(manifest, indent=2, ensure_ascii=False)
    filepath.write_text(content, encoding="utf-8")

    # Calculate SHA-256
    manifest_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

    log.info(f"[MANIFEST] Written: {filename} (SHA-256: {manifest_hash})")
    return manifest_hash


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    # Collect primary pool
    primary_pool = collect_primary_raw_pool()
    primary_pool = deduplicate_pool(primary_pool)
    log.info(f"[PRIMARY] Pool after deduplication: {len(primary_pool)} records")

    # Select primary corpus (120 records, 60/platform cap)
    primary_corpus = select_primary_corpus(primary_pool, size=120, platform_cap=60)
    primary_ids = {a["id"] for a in primary_corpus}

    # Platform distribution
    primary_dist = defaultdict(int)
    for article in primary_corpus:
        primary_dist[article["platform"]] += 1

    # Write primary corpus
    primary_hash = write_corpus(primary_corpus, "phase46_primary_corpus_120.jsonl")

    # Create and write primary manifest
    primary_manifest = create_manifest(
        corpus_id="PHASE4_6_PRIMARY_NATURAL_COMMUNITY_V1",
        corpus_hash=primary_hash,
        record_count=len(primary_corpus),
        platform_distribution=dict(primary_dist),
        corpus_type="primary"
    )
    primary_manifest_hash = write_manifest(primary_manifest, "PHASE4_6_PRIMARY_CORPUS_MANIFEST.json")

    # Collect enrichment pool
    enrichment_pool = collect_enrichment_raw_pool()
    enrichment_pool = deduplicate_pool(enrichment_pool)
    log.info(f"[ENRICHMENT] Pool after deduplication: {len(enrichment_pool)} records")

    # Select enrichment corpus (60 records, 20/platform cap, excluding primary)
    enrichment_corpus = select_enrichment_corpus(enrichment_pool, primary_ids, size=60, platform_cap=20)

    # Platform distribution
    enrichment_dist = defaultdict(int)
    for article in enrichment_corpus:
        enrichment_dist[article["platform"]] += 1

    # Write enrichment corpus
    enrichment_hash = write_corpus(enrichment_corpus, "phase46_enrichment_corpus_60.jsonl")

    # Create and write enrichment manifest
    enrichment_manifest = create_manifest(
        corpus_id="PHASE4_6_LEXICAL_ENRICHMENT_V1",
        corpus_hash=enrichment_hash,
        record_count=len(enrichment_corpus),
        platform_distribution=dict(enrichment_dist),
        corpus_type="enrichment"
    )
    enrichment_manifest_hash = write_manifest(enrichment_manifest, "PHASE4_6_LEXICAL_ENRICHMENT_MANIFEST.json")

    # Summary
    log.info("\n" + "=" * 70)
    log.info("PHASE 4.6 COLLECTION COMPLETE")
    log.info("=" * 70)
    log.info(f"Primary corpus: {len(primary_corpus)} records")
    log.info(f"  Distribution: {dict(primary_dist)}")
    log.info(f"  SHA-256: {primary_hash}")
    log.info(f"  Manifest SHA-256: {primary_manifest_hash}")
    log.info(f"\nEnrichment corpus: {len(enrichment_corpus)} records")
    log.info(f"  Distribution: {dict(enrichment_dist)}")
    log.info(f"  SHA-256: {enrichment_hash}")
    log.info(f"  Manifest SHA-256: {enrichment_manifest_hash}")
    log.info("=" * 70)

    # Write hashes for SHA256SUMS.txt
    hash_file = OUTPUT_DIR / "CORPUS_HASHES.txt"
    hash_file.write_text(
        f"{primary_hash}  ./phase46_natural_validation/phase46_primary_corpus_120.jsonl\n"
        f"{primary_manifest_hash}  ./phase46_natural_validation/PHASE4_6_PRIMARY_CORPUS_MANIFEST.json\n"
        f"{enrichment_hash}  ./phase46_natural_validation/phase46_enrichment_corpus_60.jsonl\n"
        f"{enrichment_manifest_hash}  ./phase46_natural_validation/PHASE4_6_LEXICAL_ENRICHMENT_MANIFEST.json\n",
        encoding="utf-8"
    )
    log.info(f"\nHashes written to: {hash_file}")


if __name__ == "__main__":
    main()
