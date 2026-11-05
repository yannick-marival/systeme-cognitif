# Phase 4.2.1 — Abstention Auditability + Deterministic Content Qualification

## Objective

Make every real-provider `NO_PROPOSAL` auditable without increasing provider authority.
The phase adds two independent observations:

1. provider-side abstention metadata (`abstention_reason`, `abstention_rationale`),
2. deterministic source-surface qualification (`content_quality`).

Neither signal can create or promote Evidence, Decision, Opportunity or Kernel state.

## Frozen abstention reasons

- `NO_EXPLICIT_DEMAND`
- `METRIC_ONLY`
- `LISTING_ONLY`
- `PROMOTIONAL`
- `INSUFFICIENT_CONTEXT`
- `AMBIGUOUS`
- `OTHER`

For `NO_PROPOSAL`, the real provider must return one frozen reason and a concise rationale.
For `PROPOSAL`, both abstention fields must be null. Invalid pairings are converted to a non-authoritative provider `ERROR`.

## Deterministic content qualification

`semantic_abstention_audit.py` assigns one surface class without an LLM:

- `TRIVIAL`
- `METRIC_ONLY`
- `LISTING_ONLY`
- `PROMOTIONAL`
- `CONVERSATIONAL`
- `UNCLASSIFIED`

The classifier is deliberately conservative and source-aware. It does not decide whether a demand signal exists.

A Community item is marked `PROMOTIONAL` only when it contains both a URL and promotional/CTA lexical evidence. The observed YouTube comment beginning `Consultez le guide complet...` is covered by an explicit regression test.

## Review-only flags

Each live record receives `abstention_audit_flag`:

- `ABSTENTION_EXPECTED_SURFACE`
- `REVIEW_CONVERSATIONAL_ABSTENTION`
- `REVIEW_PROPOSAL_ON_LOW_SIGNAL_SURFACE`
- `PROVIDER_ERROR`
- `NONE`

Flags are review aids only. They never alter provider status or deterministic proposal validation.

## Live manifest additions

A Phase 4.2.1 run records:

- `content_quality_counts`
- `abstention_reason_counts`
- `abstention_audit_flag_counts`

The live protocol identifier becomes `SEMANTIC_PROVIDER_LIVE_SHADOW_V1_1`.
Previous Phase 4.2 run artifacts are left unchanged.

## Authority invariants

Still frozen:

- SHADOW_ONLY = true
- kernel mutation = false
- Evidence creation = false
- Decision creation = false
- Opportunity creation = false
- automatic promotion = false

## Docker/repository model

The Windows/WSL repository remains the source of truth and is bind-mounted into Docker as `/app`.
This phase adds no dependency and does not modify `requirements.txt`, `Dockerfile` or `compose.yaml`, so no image rebuild is required.

Offline validation runs in service `cognitive` with network disabled. Real provider calls continue to run only in `cognitive-net` with an API key injected through the process environment.
