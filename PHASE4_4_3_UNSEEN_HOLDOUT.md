# PHASE 4.4.3 — UNSEEN CROSS-DOMAIN HOLDOUT

Status: FROZEN BEFORE PROVIDER EXECUTION

Protocol: `PHASE4_4_3_UNSEEN_HOLDOUT_LIVE_V1`

## Purpose

Test whether the explicit-demand boundary hardened in Phase 4.4.2 generalizes
to previously unseen wording and domains without any further prompt tuning.

## Holdout composition

36 frozen observations:

- 18 expected `PROPOSAL`
- 18 expected `NO_PROPOSAL`
- 9 domains
- 3 low-signal surface controls (`METRIC_ONLY`, `LISTING_ONLY`, `PROMOTIONAL`)

Domains are intentionally outside the dog/car benchmark used in Phase 4.4.2.

## Primary gates

- provider SHA unchanged since holdout freeze
- fixture SHA unchanged
- zero provider errors
- 36/36 decision matches
- 18/18 positive spans source-bound after the already-established unique-verbatim
  offset canonicalization rule
- 3/3 low-signal control reasons preserved
- authority guard hashes unchanged

Signal subtype (`FEATURE_REQUEST` vs `UNMET_REQUEST`) is diagnostic only in this
holdout and cannot fail the primary boundary test.

## Scientific constraint

Expected labels are never included in provider-visible prompt content.
No provider prompt modification is allowed after holdout freeze.

## Mandatory stop

Even a perfect holdout requires human review before any Community collection
expansion, Batch100 rerun, or full corpus execution.
