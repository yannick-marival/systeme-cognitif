# Controlled Evidence Promotion Protocol — Phase 3.3

## Purpose

Promote one Phase 3.2 community recollection candidate into the canonical second-market
`community.json` only after the candidate has already passed the Phase 3.2 exit control.

This phase changes **data provenance only**. It does not create Evidence, Decision,
OpportunityCandidate, MarketHypothesis, or `INVESTIGATION_READY`.

## Preconditions

The collection run must contain:

- `community_candidate.json`;
- `collection_manifest.json`;
- `exit_control/exit_control.json`.

The exit control must be exactly:

`PASS_ADMISSIBLE_FOR_EXPLICIT_PROMOTION_REVIEW`

All exit-control checks must still be `true`, authority counts must remain zero, the
candidate SHA-256 must still match both manifests, and the canonical community SHA-256
must still match the value observed by the exit control.

## Two-step human gate

### 1. Review

`review` creates an immutable review packet under:

`controlled_promotion_runs/<market>/<review_id>/promotion_review.json`

Review performs no canonical write.

### 2. Promote

`promote` requires both:

- a previously generated review packet;
- explicit `--confirm-promotion`.

The command revalidates the candidate, canonical hash, exit control and Kernel/registry
authority guards before any write.

## Atomic replacement and rollback-on-failure

Before replacement, the canonical `community.json` is backed up inside the promotion
run directory. The candidate is copied to a temporary file, hash-checked, then installed
with an atomic filesystem replace.

Immediately after replacement, the full three-family real-import contract is rerun.
If the promoted hash, import contract, or authority guards fail, the backup is restored
automatically before the command returns an error.

## Authority boundary

Phase 3.3 performs:

- no network access;
- no credential access;
- no Kernel mutation;
- no Evidence creation;
- no Decision creation;
- no OpportunityCandidate creation;
- no automatic discovery run;
- no semantic provider invocation;
- no automatic promotion.

A successful promotion means only:

`PROMOTED_CANONICAL_COMMUNITY_IMPORT`

It does **not** mean Evidence or `INVESTIGATION_READY`.
