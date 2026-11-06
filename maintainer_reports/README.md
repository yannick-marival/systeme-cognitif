# Maintainer Reports Tool

Generate feature request reports for public GitHub repositories using an automated demand boundary detector.

## Purpose

Analyze recent issues from a GitHub repository and extract explicit feature requests grouped by requested capability. Designed to help maintainers identify recurring user demands.

## Architecture

**SHADOW_ONLY**: No Kernel writes, no Evidence, no Decision, no OpportunityCandidate records.

**Two-stage pipeline**:
1. **Classification**: Uses `demand_boundary_openai_live.py` (hash `db0e4e98...`) with contract unchanged byte-for-byte
2. **Labeling** (non-validated): Separate auxiliary call to extract `requested_capability` for grouping

**Budget**: Hard cap at 1 USD, journalized to `out/budget_log.jsonl`

## Usage

```bash
cd maintainer_reports
python generate_report.py owner/repo --api-key YOUR_OPENAI_KEY
```

### Options

```
--output-dir PATH     Output directory (default: ./out/)
--budget-limit FLOAT  Budget in USD (default: 1.00)
--days-back INT       How many days back (default: 180)
--max-issues INT      Max issues to fetch (default: 100)
```

### Example

```bash
python generate_report.py anthropics/anthropic-sdk-python --api-key sk-...
```

## Output

- **Report**: `out/owner_repo_YYYY-MM-DD.md`
- **Budget log**: `out/budget_log.jsonl` (append-only)

## Exclusions

- Bot accounts (username ends with `[bot]`)
- Repository owner (their requests are not user demand)

## Domain Extension Notes

**Measured domain**: Synthetic French single sentences

**Current domain**: Natural English paragraphs from GitHub issues

The detector has NOT been validated on natural English text. Issues are split into paragraphs as an approximation. The report explicitly documents this limitation.

## Modules

- `generate_report.py` - Main CLI orchestrator
- `github_issues_adapter.py` - GitHub API adapter (extracts `user.login` without modifying frozen collectors)
- `paragraph_splitter.py` - Split issues into paragraphs
- `capability_labeler.py` - Non-validated auxiliary call for grouping
- `grouping.py` - Group by capability, count distinct authors
- `budget_tracker.py` - Track and enforce budget limit

## Frozen Code Dependencies

This tool reuses:
- `opportunity_engine/demand_boundary_openai_live.py` (hash `db0e4e98...`)
- `opportunity_engine/demand_boundary.py` (ontology-free boundary types)

It does **NOT** modify:
- `agents/collectors/base.py` (frozen in Phase 4.6-B3, hash `92b60f9f...`)
- `agents/collectors/github_collector.py` (frozen in Phase 4.6-B3, hash `c52a9247...`)

Author extraction is handled by a separate adapter calling GitHub API directly.
