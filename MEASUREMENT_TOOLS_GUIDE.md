# Measurement Tools Guide

**WARNING: These tools are a measurement harness NOT YET pointed at a defined signal.**

The three expenditure signal classes (`PAID_DISSATISFACTION`, `BUILT_WORKAROUND`, `MOTIVATED_MIGRATION`) are not yet specified. Do not use these tools for annotation until `PHASE4_7_EXPENDITURE_SIGNAL_PREREGISTRATION.md` exists and is frozen.

This document describes the measurement infrastructure built to validate classification quality, once a signal is defined.

---

## 1. CALIBRATION: Operational Validation

### Purpose
Measure precision and recall per class on a corpus DISTINCT from Phase 4.6, with an operational threshold (precision >= 0.60) suitable for human-in-the-loop workflows.

### Distinctness from Phase 4.6
The calibration corpus is intentionally DISTINCT from Phase 4.6 to avoid overfitting:

| Dimension | Phase 4.6 | Calibration |
|-----------|-----------|-------------|
| **Platforms** | HackerNews (60) + GitHub (60) | GitHub + HackerNews (Reddit returned 403) |
| **Queries** | Neutral: email, calendar, browser, music, shopping, maps | Payment/billing: invoice, billing, payment, subscription, pricing, checkout |
| **Selection** | SHA-256 deterministic | SHA-256 deterministic with different salt |
| **Size** | 120 primary + 60 enrichment | 100 total |
| **Threshold** | Scientific (>= 0.90 precision) | Operational (>= 0.60 precision) |
| **Use case** | Autonomous Evidence creation | Human-in-loop suggestions |

### Workflow

#### Step 1: Collect corpus
```bash
python run_calibration_collection.py
```

**Output**:
- `calibration_validation/calibration_corpus_100.jsonl` - 100 records from GitHub/HN
- `calibration_validation/CALIBRATION_CORPUS_MANIFEST.json` - Metadata with queries and salt
- `calibration_validation/CALIBRATION_HASHES.txt` - SHA-256 for verification

**Note**: Queries are DIFFERENT from Phase 4.6 and are logged in the manifest.

#### Step 2: Blind annotation
```bash
python run_calibration_annotation.py
```

**Interactive workflow**:
- Display raw text only (blinded, no provider suggestions)
- Labels: `PROPOSAL`, `NO_PROPOSAL`, `LOW_CONFIDENCE` (or classes TBD in PHASE4_7)
- Auto-stop at 40 examples per class (or corpus exhaustion)
- Incremental save after each annotation
- Final arbitration of `LOW_CONFIDENCE` cases

**Output**:
- `calibration_validation/calibration_gold_standard.jsonl` - Frozen gold labels
- `calibration_validation/calibration_annotation_progress.json` - Progress state

#### Step 3: Compute metrics
```bash
python run_calibration_metrics.py --provider-results <path_to_provider_results.jsonl>
```

**Expected format for `--provider-results`** (JSONL):
```json
{"record_id": "github_abc123", "decision": "PROPOSAL", ...}
{"record_id": "hn_xyz789", "decision": "NO_PROPOSAL", ...}
```

**Report generated**:
- Confusion matrix per class (TP, FP, FN, TN)
- Precision, recall, F1, specificity per class
- **Operational verdict**: PASS if precision >= 0.60 for all classes
- Label distribution (gold vs predictions)

**Output**:
- `calibration_validation/calibration_metrics.json` - Complete metrics
- Terminal: formatted report with PASS/FAIL verdict

### Interpretation
- **PASS**: Provider ready for human-in-loop suggestion workflow
- **FAIL**: Improve provider quality before deployment

---

## 2. FUNNEL: Commercial Argument

### Purpose
**This is the ONLY metric that matters commercially.** The funnel measures end-to-end system efficiency on a real repository.

### Metrics Reported

The commercial table contains EXACTLY these rows:

```
┌─────────────────────────────────────────────────────────────────────┐
│                        PROCESSING FUNNEL                            │
├─────────────────────────────────────────────────────────────────────┤
│ Input texts                          │        10,000         │
│ Post-filter (retained)               │         3,500         │
│ Filter reduction rate                │          65.0%        │
├─────────────────────────────────────────────────────────────────────┤
│                      ADJUDICATION RESULTS                           │
├─────────────────────────────────────────────────────────────────────┤
│ PROPOSAL occurrences                 │           420         │
│ NO_PROPOSAL occurrences              │         3,080         │
│ Provider errors                      │             0         │
├─────────────────────────────────────────────────────────────────────┤
│                   COMMUNITY VALIDATION                              │
├─────────────────────────────────────────────────────────────────────┤
│ Total groups formed                  │            87         │
│ Groups with >= 3 distinct authors    │            23         │
├─────────────────────────────────────────────────────────────────────┤
│                         COST ANALYSIS                               │
├─────────────────────────────────────────────────────────────────────┤
│ Total cost (USD)                     │       $12.5000        │
│ Total tokens processed               │     1,250,000         │
│ Cost per PROPOSAL (USD)              │        $0.0298        │
├─────────────────────────────────────────────────────────────────────┤
│           HUMAN TIME SAVED (ESTIMATED - NOT MEASURED)              │
├─────────────────────────────────────────────────────────────────────┤
│ Total reading time (ESTIMATED)       │          83.3 hours   │
│ Post-filter reading time (ESTIMATED) │          29.2 hours   │
│ Time saved by filter (ESTIMATED)     │          54.1 hours   │
│ Cost per hour saved (ESTIMATED)      │        $0.23          │
└─────────────────────────────────────────────────────────────────────┘

ESTIMATION METHOD FOR READING TIME:
  - Assumes 200 words per minute reading speed (average adult)
  - Assumes 5 characters per word
  - Formula: reading_time_minutes = (text_length_chars / 5) / 200

WARNING: Time savings and ROI figures are ESTIMATED, not measured.
         Validate with actual human review time in your environment.
```

### Workflow

```bash
python run_funnel_metrics.py \
    --source <corpus.jsonl> \
    --provider-results <provider_results.jsonl> \
    --output funnel_report.json
```

**Arguments**:
- `--source`: Source corpus (JSONL with `id`, `text`, `author`, etc.)
- `--provider-results`: Provider results (JSONL with `record_id`, `decision`, `cost_usd`, `tokens`)
- `--output`: Report JSON file (default: `funnel_metrics_report.json`)

**Expected format for `--provider-results`** (JSONL):
```json
{
  "record_id": "hn_123456",
  "decision": "PROPOSAL",
  "cost_usd": 0.0012,
  "tokens": 450,
  "exact_source_span": "We need a better calendar app"
}
```

### Processing Pipeline

The script executes 4 stages:

#### Stage 1: Input analysis
- Total text count
- Total estimated human reading time (200 WPM)

#### Stage 2: Deterministic pre-filter
- Rules: min/max length, negative keywords
- Reduction rate calculation
- Reading time saved by filter

#### Stage 3: Semantic adjudication
- Provider classification (PROPOSAL vs NO_PROPOSAL)
- Count by class
- Total cost and cost per PROPOSAL

#### Stage 4: Grouping and community validation
- Group by content similarity
- Count groups with >= 3 distinct authors (validation signal)

### Output

**Terminal**: Formatted commercial table (ASCII art)

**JSON file**: Complete report with:
```json
{
  "report_type": "COMMERCIAL_FUNNEL_METRICS",
  "generated_at": "2026-11-05T14:32:00Z",
  "metrics": {
    "input": { ... },
    "prefilter": { ... },
    "adjudication": { ... },
    "grouping": { ... },
    "cost": { ... },
    "roi_estimated": {
      "WARNING": "These are ESTIMATES based on assumed reading speed, not actual measurements",
      "reading_time_saved_minutes_estimated": 3245.67,
      "reading_time_saved_hours_estimated": 54.1,
      "cost_per_hour_saved_estimated": 0.23,
      "estimation_method": {
        "reading_speed_wpm": 200,
        "chars_per_word": 5,
        "formula": "reading_time_minutes = (text_length_chars / chars_per_word) / reading_speed_wpm"
      }
    }
  },
  "assumptions": {
    "reading_speed_wpm": 200,
    "prefilter_rules": { ... }
  }
}
```

### Commercial Interpretation

**Critical figures**:
1. **Filter reduction rate**: % of texts eliminated before API cost
2. **PROPOSAL occurrences**: Number of demands found
3. **Groups with >= 3 authors**: Community-validated signals
4. **Cost per PROPOSAL**: Economic efficiency
5. **Time saved (ESTIMATED)**: ROI in human hours

**Sales pitch**:
> "The system processes 10,000 texts, saving an ESTIMATED 54 hours of reading time, for a cost of $0.23/hour. It identifies 420 explicit demands, including 23 signals validated by at least 3 distinct authors."

**CRITICAL**: Time savings are ESTIMATES and must be declared as such in any commercial communication.

---

## Pre-filter Configuration

The pre-filter is configurable in `run_funnel_metrics.py`:

```python
# Lengths
MIN_TEXT_LENGTH = 50  # Characters
MAX_TEXT_LENGTH = 5000

# Negative keywords (spam/promotion)
NEGATIVE_KEYWORDS = {
    "advertisement", "sponsored", "buy now", "click here",
    "subscribe", "unsubscribe", "terms of service", "privacy policy"
}
```

**Adjust for your domain** to optimize reduction rate without losing signals.

---

## Reading Time Estimation

Calculation uses:
- **200 words/minute**: average adult reading speed
- **5 characters/word**: English average

**Formula**:
```
time_minutes = (text_length_chars / 5) / 200
```

**IMPORTANT**: This estimation must be declared as **ESTIMATED** in all commercial reports. Validate with actual data from your team.

---

## Tool Summary

| Tool | Command | Key Output | Usage |
|------|---------|-----------|-------|
| **Calibration collection** | `run_calibration_collection.py` | `calibration_corpus_100.jsonl` | Corpus distinct from Phase 4.6 |
| **Calibration annotation** | `run_calibration_annotation.py` | `calibration_gold_standard.jsonl` | Blind gold labeling |
| **Calibration metrics** | `run_calibration_metrics.py` | Precision/recall report | Operational validation |
| **Commercial funnel** | `run_funnel_metrics.py` | Commercial table + JSON | **Sales argument** |

---

## Production Notes

### Calibration
- Execute **before each major deployment**
- Use distinct corpus to avoid overfitting
- Operational threshold (>= 0.60) for human-in-loop

### Funnel
- Execute on **real prospect repositories**
- Customize pre-filter for domain
- **Polish the table**: it's the ONLY commercial argument
- Declare time estimates as ESTIMATED

---

## Next Steps

1. **Collect calibration corpus** (100 records GitHub/HN)
2. **Blind annotation** until 40 examples per class
3. **Execute provider** on calibration corpus
4. **Measure precision/recall**: operational validation
5. **Execute funnel** on real prospect repository
6. **Present commercial table** to client

The funnel table is the **ONLY commercial argument** for the system. All other figures are secondary.

---

## Test Requirements (Correction 3)

Required tests (deterministic, no network, frozen fixtures):

1. **Funnel account reconciliation**: `inputs = filtered + rejected` and `processed = proposals + no_proposals + errors`
2. **Source span verification**: Any span that cannot realign byte-for-byte to source text must fail the run
3. **Budget enforcement**: Budget ceiling must actually stop provider calls (test with intentional overage)

Tests to be added to: `tests/test_measurement_tools.py` (to be created)
