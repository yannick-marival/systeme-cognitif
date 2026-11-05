"""Calibration Corpus Collection

Collect a DISTINCT corpus from Phase 4.6 for operational calibration measurement.

Distinctness strategy:
- Platform: GitHub/HackerNews (Reddit returned 403 during Phase 4.6 collection)
- Queries: DIFFERENT from Phase 4.6 (payment/billing domain vs neutral tools)
- Selection: SHA-256 deterministic with different salt (vs Phase 4.6 salt)
- Size: 100 records (vs 120 primary)
- Purpose: Operational calibration (precision >= 0.60), not scientific validation

WARNING: This is a MEASUREMENT HARNESS not yet pointed at a defined signal.
The three expenditure signal classes (PAID_DISSATISFACTION, BUILT_WORKAROUND,
MOTIVATED_MIGRATION) are not yet specified. Do not use this for annotation
until PHASE4_7_EXPENDITURE_SIGNAL_PREREGISTRATION.md exists and is frozen.
"""

import hashlib
import json
import logging
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

from agents.collectors import hackernews_collector, github_collector
from agents.collectors.base import CollectorError

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "calibration_validation"

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("calibration_collection")

# DIFFERENT queries from Phase 4.6 (which used: email, calendar, browser, music, shopping, maps)
# Focus on payment/billing/subscription domain for future expenditure signal work
CALIBRATION_QUERIES = ["invoice", "billing", "payment", "subscription", "pricing", "checkout"]

TARGET_CORPUS_SIZE = 100
DETERMINISTIC_SALT = "CALIBRATION_CORPUS_V1_20261105"  # Different from Phase 4.6


def make_record_key(article: dict) -> str:
    """Canonical key for deterministic SHA-256 ordering."""
    return f"{article['platform']}:{article['id']}:{article.get('date', '')}"


def sha256_hash_with_salt(key: str, salt: str) -> str:
    """SHA-256 hash with salt for deterministic ordering."""
    salted = f"{salt}:{key}"
    return hashlib.sha256(salted.encode("utf-8")).hexdigest()


def collect_raw_pool() -> list[dict]:
    """Collect raw pool from GitHub and HackerNews (Reddit returned 403)."""
    log.info("[CALIBRATION] Starting calibration raw pool collection...")
    log.info(f"[CALIBRATION] Queries (DIFFERENT from Phase 4.6): {CALIBRATION_QUERIES}")
    pool = []

    # GitHub and HackerNews only (Reddit returned 403 during Phase 4.6 collection)
    for query in CALIBRATION_QUERIES:
        try:
            items = hackernews_collector.collect(query=query, limit=20)
            log.info(f"[CALIBRATION] HackerNews/{query}: {len(items)} items")
            pool.extend(items)
        except CollectorError as exc:
            log.warning(f"[CALIBRATION] HackerNews/{query} failed: {exc}")

        try:
            items = github_collector.collect(query=query, limit=20)
            log.info(f"[CALIBRATION] GitHub/{query}: {len(items)} items")
            pool.extend(items)
        except CollectorError as exc:
            log.warning(f"[CALIBRATION] GitHub/{query} failed: {exc}")

    log.info(f"[CALIBRATION] Raw pool collected: {len(pool)} items before deduplication")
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


def select_calibration_corpus(pool: list[dict], size: int = 100, salt: str = DETERMINISTIC_SALT) -> list[dict]:
    """Deterministic SHA-256 selection with salt (different salt from Phase 4.6)."""
    log.info(f"[CALIBRATION] Selecting {size} records via SHA-256 deterministic ordering...")
    log.info(f"[CALIBRATION] Salt: {salt}")

    # Order by SHA-256 hash of canonical key with salt
    sorted_pool = sorted(pool, key=lambda a: sha256_hash_with_salt(make_record_key(a), salt))

    # Take first N records (no platform cap for calibration corpus)
    selected = sorted_pool[:size]

    # Platform distribution
    platform_counts = defaultdict(int)
    for article in selected:
        platform_counts[article["platform"]] += 1

    log.info(f"[CALIBRATION] Selected {len(selected)} records: {dict(platform_counts)}")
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


def create_manifest(corpus_hash: str, record_count: int, platform_distribution: dict) -> dict:
    """Create calibration corpus manifest."""
    manifest = {
        "corpus_id": "CALIBRATION_MEASUREMENT_HARNESS_V1",
        "corpus_sha256": corpus_hash,
        "purpose": "Measurement harness for operational calibration (NOT YET POINTED AT A DEFINED SIGNAL)",
        "warning": "Expenditure signal classes (PAID_DISSATISFACTION, BUILT_WORKAROUND, MOTIVATED_MIGRATION) not yet specified. Do not annotate until PHASE4_7_EXPENDITURE_SIGNAL_PREREGISTRATION.md is frozen.",
        "distinctness_from_phase46": {
            "platform_distribution": "GitHub/HackerNews (vs HN/GitHub in Phase 4.6; Reddit returned 403)",
            "queries": "DIFFERENT queries: payment/billing domain (vs neutral tools in Phase 4.6)",
            "selection_method": "SHA-256 deterministic with different salt (vs Phase 4.6 salt)",
            "corpus_size": f"{record_count} (vs 120 primary in Phase 4.6)",
            "threshold": "Operational (>= 0.60 precision) vs Scientific (>= 0.90)",
            "use_case": "Human-in-loop suggestion quality, not autonomous Evidence creation"
        },
        "record_count": record_count,
        "platforms": platform_distribution,
        "queries": CALIBRATION_QUERIES,
        "queries_justification": "DIFFERENT from Phase 4.6 which used: email, calendar, browser, music, shopping, maps",
        "selection_method": "sha256_deterministic_with_salt",
        "deterministic_salt": DETERMINISTIC_SALT,
        "collected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "annotation_target": "Up to 40 examples per class (classes TBD in PHASE4_7_EXPENDITURE_SIGNAL_PREREGISTRATION.md)",
        "metric_target": "Precision >= 0.60 per class"
    }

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

    # Collect raw pool
    log.info("\n" + "=" * 70)
    log.info("CALIBRATION CORPUS COLLECTION")
    log.info("=" * 70)

    raw_pool = collect_raw_pool()
    raw_pool = deduplicate_pool(raw_pool)
    log.info(f"[CALIBRATION] Pool after deduplication: {len(raw_pool)} records")

    if len(raw_pool) < TARGET_CORPUS_SIZE:
        log.warning(f"[CALIBRATION] Pool size {len(raw_pool)} < target {TARGET_CORPUS_SIZE}")
        log.warning("[CALIBRATION] Using all available records")

    # Select calibration corpus
    calibration_corpus = select_calibration_corpus(raw_pool, size=TARGET_CORPUS_SIZE, salt=DETERMINISTIC_SALT)

    # Platform distribution
    platform_dist = defaultdict(int)
    for article in calibration_corpus:
        platform_dist[article["platform"]] += 1

    # Write corpus
    corpus_hash = write_corpus(calibration_corpus, "calibration_corpus_100.jsonl")

    # Create and write manifest
    manifest = create_manifest(
        corpus_hash=corpus_hash,
        record_count=len(calibration_corpus),
        platform_distribution=dict(platform_dist)
    )
    manifest_hash = write_manifest(manifest, "CALIBRATION_CORPUS_MANIFEST.json")

    # Summary
    log.info("\n" + "=" * 70)
    log.info("CALIBRATION CORPUS COLLECTION COMPLETE")
    log.info("=" * 70)
    log.info(f"Corpus size: {len(calibration_corpus)} records")
    log.info(f"Platform distribution: {dict(platform_dist)}")
    log.info(f"Corpus SHA-256: {corpus_hash}")
    log.info(f"Manifest SHA-256: {manifest_hash}")
    log.info("\nNext steps:")
    log.info("  1. Run: python run_calibration_annotation.py")
    log.info("  2. Annotate until ~40 examples per class")
    log.info("  3. Run: python run_calibration_metrics.py")
    log.info("=" * 70)

    # Write hashes
    hash_file = OUTPUT_DIR / "CALIBRATION_HASHES.txt"
    hash_file.write_text(
        f"{corpus_hash}  ./calibration_validation/calibration_corpus_100.jsonl\n"
        f"{manifest_hash}  ./calibration_validation/CALIBRATION_CORPUS_MANIFEST.json\n",
        encoding="utf-8"
    )
    log.info(f"\nHashes written to: {hash_file}")


if __name__ == "__main__":
    main()
