# PHASE 4.6 — Natural Community Validation Protocol

Protocol: `PHASE4_6_NATURAL_COMMUNITY_VALIDATION_V1`

Protocol SHA-256: `7839ac73386ceabf220ace6bb5dee45eb81771961abafd649bfb995a5ca1ef5e`

## Why this phase exists

Phase 4.4.5 established a clean result on a frozen synthetic holdout:
40/40 decisions across 10 new domains, with 20/20 positive source-binding and
no provider errors. The post-verdict qualitative review found no structural
review flags.

That result does **not** establish performance on natural web/community text.
Phase 4.6 prospectively evaluates that remaining claim.

## Primary sample

The primary sample is 120 natural community records collected only after this
protocol freeze. It must span at least three independent platforms, with no
platform contributing more than 50%.

Primary selection is deterministic SHA-256 ordering from the complete eligible
pool. No LLM score, semantic score, or demand keyword may affect primary
selection. This preserves natural prevalence.

If the frozen human gold contains fewer than 20 positive cases, recall is
declared inconclusive on the primary sample. A separately preregistered,
maximum-60-record lexical enrichment path may then be used, reported
separately.

## Gold before provider

All records are human-labeled before any provider execution. Provider output is
hidden during annotation. Low-confidence labels are adjudicated before the gold
file is frozen.

Only PROPOSAL / NO_PROPOSAL is gold-scored. Signal subtype and abstention reason
remain diagnostics.

## Preregistered PASS gate

- provider errors = 0
- source binding = 100%
- precision >= 0.90
- recall >= 0.85
- specificity >= 0.90
- accuracy >= 0.90
- critical third-party-attribution false positives <= 1

A failure never authorizes retuning against the same evaluation set.

## Required sequence

1. Freeze protocol.
2. Audit repository collection capabilities and freeze exact platform/query plan.
3. Collect natural corpus and freeze it by hash.
4. Produce blinded human gold and freeze it by hash.
5. Execute the provider once.
6. Perform post-verdict human error analysis.
