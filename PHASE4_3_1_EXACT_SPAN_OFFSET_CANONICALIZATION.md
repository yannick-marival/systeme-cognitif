# Phase 4.3.1 — Exact-span offset canonicalization

## Motivation

The real Phase 4.3 dry-run produced two COMMUNITY_CONVERSATION proposals. One was rejected only because the provider copied the exact source span correctly but supplied incorrect character offsets. For the observed record, the verbatim span was unique in the source and the correct Python Unicode offsets were 10..80, while the provider returned 11..78.

## Rule

Provider text remains non-authoritative. The exact quoted span is still required verbatim.

Before validation:

- if the supplied offsets already select the exact span, keep them unchanged;
- if they do not, and the exact quoted span occurs exactly once in the source, derive start/end locally and record `CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS`;
- if the span is absent, do not repair it;
- if the span occurs more than once and the provider offsets do not disambiguate a valid occurrence, do not repair it.

This changes only transport metadata. It does not infer or alter semantic content, signal type, components, relations, Evidence, Decision, or Opportunity.

## Offline revalidation

`run_semantic_provider_revalidate_dry_run.py` revalidates a completed Phase 4.3 run from its stored provider results with:

- zero provider requests;
- network access `NONE`;
- no credential access;
- original run artifacts left unchanged;
- output written under `semantic_provider_revalidations/`;
- mandatory human review preserved.

## Authority invariants

- SHADOW_ONLY
- no Kernel mutation
- no Evidence creation
- no Decision creation
- no Opportunity creation
- no automatic progression to batch 100 or full corpus
