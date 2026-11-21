#!/usr/bin/env python3
"""Generate feature requests report for a GitHub repository.

Usage:
    python generate_report.py owner/repo --api-key YOUR_OPENAI_KEY

Shadow-only tool using automated demand boundary detector.
Budget capped at 1 USD.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add parent to path to import from opportunity_engine
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load .env using project's env loader
from agents.collectors.env import load_dotenv
load_dotenv()

from opportunity_engine.demand_boundary import (
    build_boundary_request,
    canonicalize_unique_verbatim,
    DemandBoundaryError,
    NORMALIZATION_UNIQUE_SPAN_OFFSETS,
)
from opportunity_engine.demand_boundary_openai_live import (
    DemandBoundaryLiveConfig,
    OpenAIResponsesDemandBoundaryClient,
)

from budget_tracker import BudgetTracker, BudgetExceededError
from capability_labeler import label_requested_capability, CapabilityLabelingError
from github_issues_adapter import fetch_issues, should_exclude_author, GitHubAPIError
from grouping import group_by_capability, count_distinct_authors, sort_groups
from paragraph_splitter import split_into_paragraphs, collect_length_stats

import hashlib
import json
from collections import Counter


def sha256_text(text: str) -> str:
    """Compute SHA-256 hash of text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def generate_report(
    repo: str,
    api_key: str,
    output_dir: Path,
    budget_limit: float = 1.0,
    days_back: int = 180,
    max_issues: int = 100,
) -> None:
    """Generate feature requests report for a repository.

    Args:
        repo: Repository in "owner/repo" format
        api_key: OpenAI API key
        output_dir: Directory for output files
        budget_limit: Maximum USD to spend
        days_back: How many days back to search
        max_issues: Maximum issues to fetch
    """
    # Parse repo owner
    parts = repo.split("/")
    if len(parts) != 2:
        raise ValueError(f"Invalid repo format: {repo} (expected owner/repo)")
    repo_owner = parts[0]

    timestamp = datetime.now(timezone.utc).isoformat()
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    print(f"Generating feature requests report for: {repo}")
    print(f"Period: {days_back} days, max {max_issues} open issues")
    print(f"Budget limit: ${budget_limit:.2f} USD")
    print()

    # Initialize
    tracker = BudgetTracker(limit_usd=budget_limit)
    config = DemandBoundaryLiveConfig(
        model="gpt-4o-mini-2024-07-18",
        api_key=api_key,
        input_cost_per_million=0.150,
        output_cost_per_million=0.600,
    )
    client = OpenAIResponsesDemandBoundaryClient(config)

    # Fetch issues
    print("Fetching issues from GitHub...")
    try:
        issues = fetch_issues(repo, days_back=days_back, limit=max_issues)
    except GitHubAPIError as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)

    print(f"Fetched {len(issues)} issues")

    # Filter excluded authors
    filtered_issues = [
        issue for issue in issues
        if not should_exclude_author(issue["author"], repo_owner)
    ]
    excluded_count = len(issues) - len(filtered_issues)
    print(f"Excluded {excluded_count} issues (bots, repo owner)")
    print(f"Processing {len(filtered_issues)} issues")
    print()

    # Split into paragraphs and classify
    all_paragraphs = []
    for issue in filtered_issues:
        # Combine title + body
        full_text = f"{issue['title']}\n\n{issue['body']}"
        paragraphs = split_into_paragraphs(full_text)

        for para in paragraphs:
            all_paragraphs.append({
                "text": para,
                "issue_number": issue["number"],
                "issue_url": issue["url"],
                "author": issue["author"],
            })

    print(f"Split into {len(all_paragraphs)} paragraphs")

    # Collect length stats
    para_texts = [p["text"] for p in all_paragraphs]
    length_stats = collect_length_stats(para_texts)
    print(f"Paragraph length stats: min={length_stats['min']}, "
          f"median={length_stats['median']}, max={length_stats['max']}, "
          f"p95={length_stats['p95']}")
    print()

    # STEP 1: Classification (validated boundary detector)
    print("Classifying paragraphs (validated demand boundary detector)...")
    proposals = []
    all_records = []  # ALL classification results (for records.jsonl)
    canonicalization_count = 0

    for i, para in enumerate(all_paragraphs, start=1):
        if i % 10 == 0:
            print(f"  {i}/{len(all_paragraphs)} - {tracker.summary()}")

        # Build demand boundary request
        request = build_boundary_request(
            observation_id=f"para_{i}",
            source_record_id=f"issue_{para['issue_number']}",
            source_type="github_issue_paragraph",
            source_timestamp=None,
            observation_text=para["text"],
        )

        # Execute classification
        try:
            execution = client.execute(request)
            tracker.add_execution(execution)
        except BudgetExceededError as exc:
            print(f"\nBudget limit reached: {exc}")
            break

        # Record ALL classification results (for records.jsonl)
        all_records.append({
            "issue_number": para["issue_number"],
            "author": para["author"],
            "text_length": len(para["text"]),
            "text_sha256": sha256_text(para["text"]),
            "decision": execution.status,
            "abstention_reason": execution.abstention_reason if execution.status == "NO_PROPOSAL" else None,
            "abstention_rationale": execution.abstention_rationale if execution.status == "NO_PROPOSAL" else None,
        })

        # Collect PROPOSAL results
        if execution.status == "PROPOSAL" and execution.boundary_result:
            proposal = execution.boundary_result.proposal
            source_text = para["text"]

            # CRITICAL GUARD: Verify and canonicalize span (validated pipeline behavior)
            # Try canonicalize_unique_verbatim() first, like the validated holdout 4.4.5
            try:
                canonical_proposal, normalizations = canonicalize_unique_verbatim(
                    proposal, source_text
                )

                # Track canonicalizations (like manifest 4.4.5)
                if normalizations and NORMALIZATION_UNIQUE_SPAN_OFFSETS in normalizations:
                    canonicalization_count += 1

                # Use canonicalized span
                span = canonical_proposal.exact_source_span

            except DemandBoundaryError as exc:
                # Canonicalization failed: span is absent or non-unique
                # This is a real error - block generation
                raise ValueError(
                    f"Span verification FAILED for issue #{para['issue_number']}: {exc}. "
                    f"Span '{proposal.exact_source_span[:50]}...' is not uniquely "
                    f"present in source text. This would send a fabricated quotation "
                    f"to the maintainer."
                ) from exc

            proposals.append({
                "text": para["text"],
                "exact_source_span": span,
                "issue_number": para["issue_number"],
                "issue_url": para["issue_url"],
                "author": para["author"],
            })

    print(f"\nClassification complete: {len(proposals)} PROPOSAL paragraphs")
    print(f"Canonicalizations applied: {canonicalization_count} (offset corrections for unique spans)")
    print(tracker.summary())
    print()

    # ALWAYS persist records and manifest, even when 0 PROPOSAL detected
    output_dir.mkdir(parents=True, exist_ok=True)

    # Write records.jsonl (one line per classified paragraph)
    records_path = output_dir / f"{repo.replace('/', '_')}_{date_str}_records.jsonl"
    with open(records_path, "w", encoding="utf-8") as f:
        for record in all_records:
            f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"Records saved: {records_path} ({len(all_records)} paragraphs)")

    # Compute distributions
    decision_dist = Counter(r["decision"] for r in all_records)
    abstention_dist = Counter(
        r["abstention_reason"] for r in all_records
        if r["abstention_reason"] is not None
    )

    # Compute corpus hash (sorted SHA-256 of all paragraph hashes)
    corpus_texts = sorted(r["text_sha256"] for r in all_records)
    corpus_hash = sha256_text("".join(corpus_texts))

    # Write run manifest
    manifest = {
        "repo": repo,
        "timestamp": timestamp,
        "issues_fetched": len(issues),
        "issues_processed": len(filtered_issues),
        "paragraphs_classified": len(all_records),
        "decision_distribution": dict(decision_dist),
        "abstention_distribution": dict(abstention_dist),
        "proposals_detected": len(proposals),
        "canonicalizations": canonicalization_count,
        "total_cost_usd": round(tracker.total_cost, 4),
        "api_calls": tracker.call_count,
        "corpus_hash": corpus_hash,
    }
    manifest_path = output_dir / f"{repo.replace('/', '_')}_{date_str}_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f"Manifest saved: {manifest_path}")
    print()

    if not proposals:
        print("No feature requests detected. Report not generated.")
        return

    # STEP 2: Label capabilities (non-validated auxiliary call)
    print("Labeling requested capabilities (non-validated grouping aid)...")
    labeled_proposals = []

    for i, prop in enumerate(proposals, start=1):
        if i % 5 == 0:
            print(f"  {i}/{len(proposals)}")

        try:
            capability, usage = label_requested_capability(
                prop["text"],
                api_key=api_key,
            )
            labeled_proposals.append({
                "capability": capability,
                "exact_source_span": prop["exact_source_span"],
                "issue_number": prop["issue_number"],
                "issue_url": prop["issue_url"],
                "author": prop["author"],
            })
        except CapabilityLabelingError as exc:
            print(f"  Warning: Labeling failed for issue #{prop['issue_number']}: {exc}")
            # Skip this proposal
            continue

    print(f"Labeled {len(labeled_proposals)} proposals")
    print()

    # STEP 3: Group and sort
    groups = group_by_capability(labeled_proposals)
    counts = count_distinct_authors(groups)
    sorted_groups = sort_groups(groups, counts)

    # STEP 4: Generate markdown report
    report_lines = [
        f"# Feature Requests Report: {repo}",
        f"",
        f"**Generated**: {date_str}",
        f"**Period**: {days_back} days ({len(filtered_issues)} open issues analyzed)",
        f"**Proposals detected**: {len(labeled_proposals)} paragraphs from {len(set(p['author'] for p in labeled_proposals))} distinct authors",
        f"",
        f"## Methodology and limitations",
        f"",
        f"Each issue was split into paragraphs and each paragraph was classified by an",
        f"automated detector. This detector has NOT been validated on natural English",
        f"text: its only measured result is on synthetic French single sentences, which",
        f"does not transfer to this material. Treat every line below as a candidate,",
        f"not a finding.",
        f"",
        f"Every quotation is reproduced verbatim from its source issue and linked, so",
        f"each item can be verified in seconds against your own data. That verification",
        f"is the intended quality control.",
        f"",
        f"Grouping by requested capability comes from a separate, non-validated model",
        f"call. It is a reading aid, not a measurement.",
        f"",
        f"---",
        f"",
    ]

    # Split into recurring (3+) and less frequent (1-2)
    recurring = [(cap, props, count) for cap, props, count in sorted_groups if count >= 3]
    infrequent = [(cap, props, count) for cap, props, count in sorted_groups if count < 3]

    if recurring:
        report_lines.append("## Recurring Requests (3+ authors)")
        report_lines.append("")

        for capability, props, author_count in recurring:
            report_lines.append(f"### {capability}")
            report_lines.append(f"**{author_count} distinct authors**")
            report_lines.append("")

            for prop in props:
                # Truncate long spans
                span = prop["exact_source_span"]
                if len(span) > 150:
                    span = span[:147] + "..."

                report_lines.append(f"> \"{span}\"")
                report_lines.append(
                    f"- Issue #{prop['issue_number']} by @{prop['author']} "
                    f"([link]({prop['issue_url']}))"
                )
                report_lines.append("")

        report_lines.append("---")
        report_lines.append("")

    if infrequent:
        report_lines.append("## Less Frequent Requests (1-2 authors)")
        report_lines.append("")

        for capability, props, author_count in infrequent:
            report_lines.append(f"### {capability}")
            report_lines.append(f"**{author_count} author(s)**")
            report_lines.append("")

            for prop in props:
                span = prop["exact_source_span"]
                if len(span) > 150:
                    span = span[:147] + "..."

                report_lines.append(f"> \"{span}\"")
                report_lines.append(
                    f"- Issue #{prop['issue_number']} by @{prop['author']} "
                    f"([link]({prop['issue_url']}))"
                )
                report_lines.append("")

        report_lines.append("---")
        report_lines.append("")

    # Footer
    report_lines.append(f"**Budget**: ${tracker.total_cost:.4f} USD ({tracker.call_count} classification calls)")
    report_lines.append(f"**Excluded**: {excluded_count} issues (bots, repository owner)")

    # Write report
    report_path = output_dir / f"{repo.replace('/', '_')}_{date_str}.md"

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    print(f"Report saved: {report_path}")

    # Save budget log
    log_path = output_dir / "budget_log.jsonl"
    tracker.save_log(log_path, repo, timestamp, canonicalization_count=canonicalization_count)
    print(f"Budget log appended: {log_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate feature requests report for a GitHub repository"
    )
    parser.add_argument(
        "repo",
        help="Repository in owner/repo format (e.g., torvalds/linux)"
    )
    parser.add_argument(
        "--api-key",
        required=True,
        help="OpenAI API key"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).parent / "out",
        help="Output directory (default: maintainer_reports/out/)"
    )
    parser.add_argument(
        "--budget-limit",
        type=float,
        default=1.0,
        help="Budget limit in USD (default: 1.00)"
    )
    parser.add_argument(
        "--days-back",
        type=int,
        default=180,
        help="How many days back to search (default: 180)"
    )
    parser.add_argument(
        "--max-issues",
        type=int,
        default=100,
        help="Maximum issues to fetch (default: 100)"
    )

    args = parser.parse_args()

    try:
        generate_report(
            repo=args.repo,
            api_key=args.api_key,
            output_dir=args.output_dir,
            budget_limit=args.budget_limit,
            days_back=args.days_back,
            max_issues=args.max_issues,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
