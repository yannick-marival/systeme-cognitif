"""Funnel Metrics - Commercial ROI Measurement

Track the complete pipeline from raw repository texts to final grouped proposals.

This is the PRIMARY COMMERCIAL ARGUMENT for the system.

Reports:
  1. Input texts (raw count)
  2. Pre-filter retention (count + reduction rate)
  3. Adjudicated occurrences (by class: PROPOSAL, NO_PROPOSAL)
  4. Groups with >= 3 distinct authors (community validation signal)
  5. Total cost (USD)
  6. Human reading time saved (estimated)

Usage:
  python run_funnel_metrics.py --source <corpus_jsonl> [--provider-results <path>]

If --provider-results is not provided, will run live provider (requires OPENAI_API_KEY).
"""

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

ROOT = Path(__file__).parent


# === PRE-FILTER CONFIGURATION ===
# Deterministic pre-filter rules (can be customized per deployment)

MIN_TEXT_LENGTH = 50  # Characters
MAX_TEXT_LENGTH = 5000  # Characters

# Negative keywords (obvious non-demand signals)
NEGATIVE_KEYWORDS = {
    "advertisement", "sponsored", "buy now", "click here", "subscribe",
    "unsubscribe", "terms of service", "privacy policy"
}


def prefilter_text(text: str) -> tuple[bool, str | None]:
    """
    Deterministic pre-filter.

    Returns: (should_process, rejection_reason)
    """
    if not text or not isinstance(text, str):
        return False, "empty_text"

    text_lower = text.lower().strip()

    # Length check
    if len(text) < MIN_TEXT_LENGTH:
        return False, "too_short"
    if len(text) > MAX_TEXT_LENGTH:
        return False, "too_long"

    # Negative keyword check
    for keyword in NEGATIVE_KEYWORDS:
        if keyword in text_lower:
            return False, f"negative_keyword:{keyword}"

    return True, None


# === TIME ESTIMATION ===

WORDS_PER_MINUTE_READING = 200  # Average adult reading speed
CHARS_PER_WORD = 5  # Average characters per word


def estimate_reading_time_minutes(text: str) -> float:
    """Estimate human reading time in minutes."""
    if not text:
        return 0.0

    word_count = len(text) / CHARS_PER_WORD
    return word_count / WORDS_PER_MINUTE_READING


# === AUTHOR GROUPING ===

def extract_author_id(record: dict) -> str | None:
    """Extract author identifier from record."""
    # Try common author fields
    for field in ["author", "user", "username", "user_id", "author_id"]:
        author = record.get(field)
        if author and isinstance(author, str):
            return author.strip()

    return None


def group_by_content_similarity(proposals: list[dict]) -> list[list[dict]]:
    """
    Simple grouping by exact text match (placeholder for semantic grouping).

    In production, this would use semantic similarity or topic modeling.
    """
    groups = defaultdict(list)

    for proposal in proposals:
        # Use exact_source_span as grouping key (placeholder)
        span = proposal.get("exact_source_span", "")
        if not span:
            continue

        # Normalize for grouping
        normalized = span.lower().strip()[:100]  # First 100 chars
        groups[normalized].append(proposal)

    return list(groups.values())


def count_distinct_authors(group: list[dict]) -> int:
    """Count distinct authors in a group."""
    authors = set()

    for proposal in group:
        author_id = extract_author_id(proposal.get("source_record", {}))
        if author_id:
            authors.add(author_id)

    return len(authors)


# === FUNNEL PIPELINE ===

@dataclass
class FunnelMetrics:
    """Complete funnel metrics for commercial reporting."""

    # Stage 1: Input
    input_total: int = 0

    # Stage 2: Pre-filter
    prefilter_passed: int = 0
    prefilter_rejected: int = 0
    prefilter_rejection_reasons: dict[str, int] = None

    # Stage 3: Provider adjudication
    provider_processed: int = 0
    provider_errors: int = 0
    adjudicated_proposal: int = 0
    adjudicated_no_proposal: int = 0

    # Stage 4: Grouping
    total_groups: int = 0
    groups_with_3plus_authors: int = 0

    # Cost tracking
    total_cost_usd: float = 0.0
    total_tokens: int = 0

    # Time estimation
    total_reading_time_minutes: float = 0.0
    filtered_reading_time_minutes: float = 0.0

    def __post_init__(self):
        if self.prefilter_rejection_reasons is None:
            self.prefilter_rejection_reasons = {}

    @property
    def prefilter_reduction_rate(self) -> float:
        """Reduction rate: percentage of texts filtered out."""
        if self.input_total == 0:
            return 0.0
        return self.prefilter_rejected / self.input_total

    @property
    def reading_time_saved_minutes(self) -> float:
        """Human reading time saved by pre-filter."""
        return self.total_reading_time_minutes - self.filtered_reading_time_minutes

    @property
    def reading_time_saved_hours(self) -> float:
        """Human reading time saved in hours."""
        return self.reading_time_saved_minutes / 60

    def to_dict(self) -> dict[str, Any]:
        """Export as dict for JSON serialization."""
        return {
            "input": {
                "total_texts": self.input_total,
                "total_reading_time_minutes": round(self.total_reading_time_minutes, 2),
                "total_reading_time_hours": round(self.total_reading_time_minutes / 60, 2)
            },
            "prefilter": {
                "passed": self.prefilter_passed,
                "rejected": self.prefilter_rejected,
                "reduction_rate": round(self.prefilter_reduction_rate, 4),
                "rejection_reasons": dict(self.prefilter_rejection_reasons),
                "filtered_reading_time_minutes": round(self.filtered_reading_time_minutes, 2)
            },
            "adjudication": {
                "processed": self.provider_processed,
                "errors": self.provider_errors,
                "PROPOSAL": self.adjudicated_proposal,
                "NO_PROPOSAL": self.adjudicated_no_proposal,
                "proposal_rate": round(self.adjudicated_proposal / self.provider_processed, 4) if self.provider_processed > 0 else 0.0
            },
            "grouping": {
                "total_groups": self.total_groups,
                "groups_with_3plus_authors": self.groups_with_3plus_authors,
                "community_validation_rate": round(self.groups_with_3plus_authors / self.total_groups, 4) if self.total_groups > 0 else 0.0
            },
            "cost": {
                "total_usd": round(self.total_cost_usd, 4),
                "total_tokens": self.total_tokens,
                "cost_per_proposal": round(self.total_cost_usd / self.adjudicated_proposal, 4) if self.adjudicated_proposal > 0 else 0.0
            },
            "roi_estimated": {
                "WARNING": "These are ESTIMATES based on assumed reading speed, not actual measurements",
                "reading_time_saved_minutes_estimated": round(self.reading_time_saved_minutes, 2),
                "reading_time_saved_hours_estimated": round(self.reading_time_saved_hours, 2),
                "cost_per_hour_saved_estimated": round(self.total_cost_usd / self.reading_time_saved_hours, 2) if self.reading_time_saved_hours > 0 else 0.0,
                "estimation_method": {
                    "reading_speed_wpm": WORDS_PER_MINUTE_READING,
                    "chars_per_word": CHARS_PER_WORD,
                    "formula": "reading_time_minutes = (text_length_chars / chars_per_word) / reading_speed_wpm"
                }
            }
        }


def load_corpus(corpus_path: Path) -> list[dict]:
    """Load corpus from JSONL."""
    if not corpus_path.exists():
        print(f"ERROR: Corpus not found: {corpus_path}")
        sys.exit(1)

    records = []
    with open(corpus_path, "r", encoding="utf-8") as f:
        for line in f:
            records.append(json.loads(line))

    return records


def run_prefilter_stage(records: list[dict]) -> tuple[list[dict], FunnelMetrics]:
    """Stage 2: Pre-filter raw texts."""
    print("\n" + "=" * 80)
    print("STAGE 1: INPUT ANALYSIS")
    print("=" * 80)

    metrics = FunnelMetrics()
    metrics.input_total = len(records)

    # Estimate total reading time
    for record in records:
        text = record.get("text", "") or record.get("title", "")
        metrics.total_reading_time_minutes += estimate_reading_time_minutes(text)

    print(f"Total input texts: {metrics.input_total}")
    print(f"Estimated reading time: {metrics.total_reading_time_minutes:.1f} minutes ({metrics.total_reading_time_minutes/60:.1f} hours)")

    print("\n" + "=" * 80)
    print("STAGE 2: PRE-FILTER")
    print("=" * 80)

    passed = []
    rejection_reasons = Counter()

    for record in records:
        text = record.get("text", "") or record.get("title", "")
        should_process, reason = prefilter_text(text)

        if should_process:
            passed.append(record)
            metrics.filtered_reading_time_minutes += estimate_reading_time_minutes(text)
        else:
            rejection_reasons[reason or "unknown"] += 1

    metrics.prefilter_passed = len(passed)
    metrics.prefilter_rejected = metrics.input_total - metrics.prefilter_passed
    metrics.prefilter_rejection_reasons = dict(rejection_reasons)

    print(f"Passed pre-filter: {metrics.prefilter_passed}")
    print(f"Rejected: {metrics.prefilter_rejected}")
    print(f"Reduction rate: {metrics.prefilter_reduction_rate:.2%}")
    print(f"\nRejection reasons:")
    for reason, count in rejection_reasons.most_common():
        print(f"  {reason:30s} {count:5d}")

    print(f"\nReading time after filter: {metrics.filtered_reading_time_minutes:.1f} minutes")
    print(f"Reading time saved: {metrics.reading_time_saved_minutes:.1f} minutes ({metrics.reading_time_saved_hours:.1f} hours)")

    return passed, metrics


def load_or_create_provider_results(filtered_records: list[dict], provider_results_path: Path | None) -> list[dict]:
    """Load provider results or run live provider."""
    if provider_results_path and provider_results_path.exists():
        print("\nLoading pre-computed provider results...")
        results = []
        with open(provider_results_path, "r", encoding="utf-8") as f:
            for line in f:
                results.append(json.loads(line))
        return results

    print("\nERROR: Live provider execution not yet implemented in this script.")
    print("Please provide --provider-results with pre-computed results.")
    print("\nProvider results format (JSONL):")
    print('  {"record_id": "...", "decision": "PROPOSAL|NO_PROPOSAL", "cost_usd": 0.001, "tokens": 500, ...}')
    sys.exit(1)


def run_adjudication_stage(filtered_records: list[dict], provider_results: list[dict], metrics: FunnelMetrics) -> list[dict]:
    """Stage 3: Provider adjudication."""
    print("\n" + "=" * 80)
    print("STAGE 3: SEMANTIC ADJUDICATION")
    print("=" * 80)

    # Index results by record_id
    results_by_id = {r["record_id"]: r for r in provider_results}

    proposals = []

    for record in filtered_records:
        record_id = record.get("id") or record.get("record_id")
        result = results_by_id.get(record_id)

        if not result:
            print(f"WARNING: Missing provider result for {record_id}")
            continue

        metrics.provider_processed += 1

        # Track cost
        cost = result.get("cost_usd", 0.0)
        tokens = result.get("tokens", 0)
        metrics.total_cost_usd += cost
        metrics.total_tokens += tokens

        # Track decision
        decision = result.get("decision")
        if decision == "PROPOSAL":
            metrics.adjudicated_proposal += 1
            proposals.append({
                "record_id": record_id,
                "source_record": record,
                "provider_result": result,
                "exact_source_span": result.get("exact_source_span", "")
            })
        elif decision == "NO_PROPOSAL":
            metrics.adjudicated_no_proposal += 1
        else:
            metrics.provider_errors += 1
            print(f"WARNING: Invalid decision '{decision}' for {record_id}")

    print(f"Processed: {metrics.provider_processed}")
    print(f"PROPOSAL: {metrics.adjudicated_proposal}")
    print(f"NO_PROPOSAL: {metrics.adjudicated_no_proposal}")
    print(f"Errors: {metrics.provider_errors}")
    print(f"\nTotal cost: ${metrics.total_cost_usd:.4f} USD")
    print(f"Total tokens: {metrics.total_tokens:,}")
    if metrics.adjudicated_proposal > 0:
        print(f"Cost per proposal: ${metrics.total_cost_usd / metrics.adjudicated_proposal:.4f} USD")

    return proposals


def run_grouping_stage(proposals: list[dict], metrics: FunnelMetrics) -> list[list[dict]]:
    """Stage 4: Group proposals and count distinct authors."""
    print("\n" + "=" * 80)
    print("STAGE 4: GROUPING & COMMUNITY VALIDATION")
    print("=" * 80)

    groups = group_by_content_similarity(proposals)
    metrics.total_groups = len(groups)

    groups_with_3plus = 0
    for group in groups:
        distinct_authors = count_distinct_authors(group)
        if distinct_authors >= 3:
            groups_with_3plus += 1

    metrics.groups_with_3plus_authors = groups_with_3plus

    print(f"Total groups: {metrics.total_groups}")
    print(f"Groups with >= 3 distinct authors: {metrics.groups_with_3plus_authors}")
    if metrics.total_groups > 0:
        print(f"Community validation rate: {metrics.groups_with_3plus_authors / metrics.total_groups:.2%}")

    return groups


def print_commercial_table(metrics: FunnelMetrics):
    """Print the commercial ROI table - THE KEY DELIVERABLE."""
    print("\n" + "=" * 80)
    print("COMMERCIAL FUNNEL METRICS - SYSTEM ROI")
    print("=" * 80)
    print()
    print("┌─────────────────────────────────────────────────────────────────────┐")
    print("│                        PROCESSING FUNNEL                            │")
    print("├─────────────────────────────────────────────────────────────────────┤")
    print(f"│ Input texts                          │ {metrics.input_total:12,d}         │")
    print(f"│ Post-filter (retained)               │ {metrics.prefilter_passed:12,d}         │")
    print(f"│ Filter reduction rate                │ {metrics.prefilter_reduction_rate:11.1%}          │")
    print("├─────────────────────────────────────────────────────────────────────┤")
    print("│                      ADJUDICATION RESULTS                           │")
    print("├─────────────────────────────────────────────────────────────────────┤")
    print(f"│ PROPOSAL occurrences                 │ {metrics.adjudicated_proposal:12,d}         │")
    print(f"│ NO_PROPOSAL occurrences              │ {metrics.adjudicated_no_proposal:12,d}         │")
    print(f"│ Provider errors                      │ {metrics.provider_errors:12,d}         │")
    print("├─────────────────────────────────────────────────────────────────────┤")
    print("│                   COMMUNITY VALIDATION                              │")
    print("├─────────────────────────────────────────────────────────────────────┤")
    print(f"│ Total groups formed                  │ {metrics.total_groups:12,d}         │")
    print(f"│ Groups with >= 3 distinct authors    │ {metrics.groups_with_3plus_authors:12,d}         │")
    print("├─────────────────────────────────────────────────────────────────────┤")
    print("│                         COST ANALYSIS                               │")
    print("├─────────────────────────────────────────────────────────────────────┤")
    print(f"│ Total cost (USD)                     │ ${metrics.total_cost_usd:11.4f}         │")
    print(f"│ Total tokens processed               │ {metrics.total_tokens:12,d}         │")
    if metrics.adjudicated_proposal > 0:
        cost_per_proposal = metrics.total_cost_usd / metrics.adjudicated_proposal
        print(f"│ Cost per PROPOSAL (USD)              │ ${cost_per_proposal:11.4f}         │")
    print("├─────────────────────────────────────────────────────────────────────┤")
    print("│           HUMAN TIME SAVED (ESTIMATED - NOT MEASURED)              │")
    print("├─────────────────────────────────────────────────────────────────────┤")
    print(f"│ Total reading time (ESTIMATED)       │ {metrics.total_reading_time_minutes/60:11.1f} hours    │")
    print(f"│ Post-filter reading time (ESTIMATED) │ {metrics.filtered_reading_time_minutes/60:11.1f} hours    │")
    print(f"│ Time saved by filter (ESTIMATED)     │ {metrics.reading_time_saved_hours:11.1f} hours    │")
    if metrics.reading_time_saved_hours > 0:
        cost_per_hour = metrics.total_cost_usd / metrics.reading_time_saved_hours
        print(f"│ Cost per hour saved (ESTIMATED)      │ ${cost_per_hour:11.2f}         │")
    print("└─────────────────────────────────────────────────────────────────────┘")
    print()
    print("ESTIMATION METHOD FOR READING TIME:")
    print(f"  - Assumes {WORDS_PER_MINUTE_READING} words per minute reading speed (average adult)")
    print(f"  - Assumes {CHARS_PER_WORD} characters per word")
    print(f"  - Formula: reading_time_minutes = (text_length_chars / {CHARS_PER_WORD}) / {WORDS_PER_MINUTE_READING}")
    print()
    print("WARNING: Time savings and ROI figures are ESTIMATED, not measured.")
    print("         Validate with actual human review time in your environment.")
    print()


def write_funnel_report(metrics: FunnelMetrics, output_path: Path):
    """Write funnel metrics to JSON."""
    report = {
        "report_type": "COMMERCIAL_FUNNEL_METRICS",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "metrics": metrics.to_dict(),
        "assumptions": {
            "reading_speed_wpm": WORDS_PER_MINUTE_READING,
            "chars_per_word": CHARS_PER_WORD,
            "prefilter_rules": {
                "min_text_length": MIN_TEXT_LENGTH,
                "max_text_length": MAX_TEXT_LENGTH,
                "negative_keywords": list(NEGATIVE_KEYWORDS)
            }
        }
    }

    content = json.dumps(report, indent=2, ensure_ascii=False)
    output_path.write_text(content, encoding="utf-8")

    report_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

    print(f"\nFunnel report written to: {output_path.name}")
    print(f"SHA-256: {report_hash}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Source corpus JSONL file"
    )
    parser.add_argument(
        "--provider-results",
        type=Path,
        help="Pre-computed provider results JSONL (optional, will run live if not provided)"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("funnel_metrics_report.json"),
        help="Output report JSON file"
    )
    args = parser.parse_args(argv)

    # Load corpus
    print("=" * 80)
    print("FUNNEL METRICS - COMMERCIAL ROI ANALYSIS")
    print("=" * 80)
    print(f"\nSource corpus: {args.source}")

    records = load_corpus(args.source)

    # Stage 1 + 2: Pre-filter
    filtered_records, metrics = run_prefilter_stage(records)

    # Stage 3: Provider adjudication
    provider_results = load_or_create_provider_results(filtered_records, args.provider_results)
    proposals = run_adjudication_stage(filtered_records, provider_results, metrics)

    # Stage 4: Grouping
    groups = run_grouping_stage(proposals, metrics)

    # Commercial table (THE KEY DELIVERABLE)
    print_commercial_table(metrics)

    # Write report
    write_funnel_report(metrics, args.output)

    return 0


if __name__ == "__main__":
    sys.exit(main())
