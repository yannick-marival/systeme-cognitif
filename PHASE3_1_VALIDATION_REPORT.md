# Phase 3.1 — Validation report

Date: 2026-09-13

Validated on a clean reconstruction of the second-market profile v1.1.0 base with the cumulative Semantic Shadow Phase 2 + Evidence Accumulation Phase 3 patch, then Phase 3.1 applied.

## Tests

- Focused Evidence/Readiness/real-import tests: `46 passed`
- Full project suite: `759 passed`

## Global Reliability Gate

- `GLOBAL_RELIABILITY_GATE = PASS`
- `SOURCE_INTEGRITY = PASS`
- `KERNEL_CONTRACT = PASS`
- `DISCOVERY_REGRESSION = PASS`
- `COMPOSITIONAL_REGRESSION = PASS`
- `TRIAGE_REGRESSION = PASS_STATIC_BASELINE`
- `DETERMINISM = PASS`
- `PROTECTED_FILES_CHANGED = 0`
- `UNEXPECTED_DIFFERENCES_COUNT = 0`
- `NETWORK_USED = false`
- `CREDENTIAL_ACCESS = false`

## Real second-market provenance audit

Source run: `second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/runs/20260912T230500Z`

- observations: 616
- distinct explicit authors: 0
- distinct explicit containers: 281
- independent source families: 3
- observation span: 3095.0700462962964 days
- status: `PROVENANCE_BLOCKED`
- sole blocker: `min_distinct_authors`

No historical author identity was inferred or backfilled.
