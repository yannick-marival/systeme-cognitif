# Usage Guide

## Quick Start

```bash
cd maintainer_reports
python3 generate_report.py owner/repo --api-key sk-...
```

## Example: Analyzing a small repository

```bash
# Example with a test repository (adjust to your needs)
python3 generate_report.py requests/requests \
  --api-key sk-... \
  --max-issues 50 \
  --days-back 90 \
  --budget-limit 0.50
```

Expected output:
```
Generating feature requests report for: requests/requests
Period: 90 days, max 50 open issues
Budget limit: $0.50 USD

Fetching issues from GitHub...
Fetched 50 issues
Excluded 2 issues (bots, repo owner)
Processing 48 issues

Split into 234 paragraphs
Paragraph length stats: min=15, median=87, max=1024, p95=456

Classifying paragraphs (validated demand boundary detector)...
  10/234 - Budget: $0.0234 / $0.50 USD (10 API calls)
  20/234 - Budget: $0.0456 / $0.50 USD (20 API calls)
  ...

Classification complete: 23 PROPOSAL paragraphs
Budget: $0.1234 / $0.50 USD (234 API calls)

Labeling requested capabilities (non-validated grouping aid)...
  5/23
  10/23
  ...

Labeled 23 proposals

Report saved: out/requests_requests_2026-11-06.md
Budget log appended: out/budget_log.jsonl
```

## Output Format

### Report Structure

The markdown report contains:

1. **Header**: Repository, date, period analyzed
2. **Methodology**: Explicit documentation of validated vs. non-validated components
3. **Recurring Requests** (3+ authors): Grouped by capability, sorted by popularity
4. **Less Frequent Requests** (1-2 authors): All other detected requests
5. **Footer**: Budget spent, exclusions applied

### Example Report Section

```markdown
## Recurring Requests (3+ authors)

### rerun only failed tests
**5 distinct authors**

> "would be great to have a way to rerun just the failing tests without running the entire suite"
- Issue #1234 by @alice ([link](https://github.com/...))

> "I want to retry only failed specs when debugging"
- Issue #1456 by @bob ([link](https://github.com/...))

...
```

## Budget Log

The budget log (`out/budget_log.jsonl`) is append-only JSONL:

```json
{
  "timestamp": "2026-11-06T14:23:45.123456Z",
  "repo": "requests/requests",
  "total_cost_usd": 0.1234,
  "limit_usd": 0.5,
  "call_count": 234,
  "executions": [
    {
      "request_id": "dbreq_...",
      "status": "PROPOSAL",
      "input_tokens": 456,
      "output_tokens": 123,
      "estimated_cost": 0.0005,
      "latency_ms": 1234
    },
    ...
  ]
}
```

## Interpretation Guidelines

### Classification Accuracy

The PROPOSAL/NO_PROPOSAL classification uses an automated demand boundary detector. However:

- **Measured domain**: Synthetic French single sentences
- **Current domain**: Natural English paragraphs (NOT validated)

The detector has NOT been validated on natural English text. Treat all results as candidates requiring manual verification, not findings.

### Grouping Approximation

The `requested_capability` grouping is **model-assisted and approximate**. It is not a validated measurement.

**Use it to**:
- Identify recurring themes
- Prioritize triage effort
- Spot unexpected clusters

**Do not use it for**:
- Precise duplicate detection
- Statistical claims about request frequency
- Automated decision-making

### Author Counting

The report counts **distinct GitHub logins** per capability group.

**Excluded**:
- Bot accounts (`[bot]` suffix)
- Repository owner
- Issues with missing author metadata

**Limitation**: One user filing multiple issues for the same capability counts once. This is a feature (measures breadth of demand) but may undercount total issue volume.

## Troubleshooting

### "Budget limit exceeded"

Reduce `--max-issues` or increase `--budget-limit`. Estimated costs:

- 50 issues → ~100-200 paragraphs → $0.05-$0.10
- 100 issues → ~300-600 paragraphs → $0.10-$0.20

### "GitHub API request failed: 403"

GitHub Search API rate limit (60 requests/hour without authentication). Wait or provide a GitHub token in a future version.

### "No feature requests detected"

Either:
- The repository genuinely has no explicit feature requests in recent issues
- Issues are not phrased as explicit demands (e.g., only bug reports)
- The time period is too short (`--days-back 180` is recommended)

## Advanced Usage

### Analyzing Private Repositories

Not supported. The tool uses the unauthenticated GitHub Search API which only accesses public repositories.

### Custom Classification Thresholds

Not exposed. The boundary detector has a fixed contract frozen from Phase 4.4.

### Exporting Structured Data

The tool outputs markdown only. For structured analysis, parse `out/budget_log.jsonl` which contains all execution metadata including `request_id`, `status`, and token counts.
