# Evidence Accumulation Phase 3.1 — Provenance Readiness

## Objective

Repair a structural mismatch discovered after Phase 3: the frozen gate requires
at least four distinct authors, while the validated 616-observation second-market
run persisted no commenter identity.

Phase 3.1 does not relax any gate threshold. It improves future provenance
capture and adds an offline readiness audit.

## Change 1 — author fingerprint, not author profile

For future YouTube comment imports, if `authorChannelId.value` is present, the
importer computes:

`SHA256("youtube-author-channel-id-v1:" + authorChannelId.value)`

and stores only:

`provenance.author_fingerprint_sha256`

The importer continues to omit `authorDisplayName` and the raw commenter channel
ID. The fingerprint is used only as a deterministic diversity identity. It does
not assert that two accounts are two independent humans, does not establish
truth, and grants no authority.

Historical records remain unchanged. Missing identity stays unknown.

## Change 2 — source-run provenance readiness audit

Runner:

`run_evidence_provenance_readiness.py`

The audit is offline and read-only. It reports whether the source run is
structurally capable of satisfying the provenance portion of the frozen
Evidence Accumulation gate.

Possible statuses:

- `PROVENANCE_CAPABLE`
- `PROVENANCE_BLOCKED`

`PROVENANCE_CAPABLE` is necessary but not sufficient for
`INVESTIGATION_READY`.

The audit never evaluates:

- valid SemanticProposal count;
- same-configuration semantic convergence;
- contradiction resolution;
- Evidence truth state;
- Decision or Opportunity status.

## Real second-market result

Run: `20260912T230500Z`

- observations: 616
- explicit authors: 0
- explicit containers: 281
- source families: 3
- source-family distribution:
  - SEARCH_TREND: 265
  - MARKETPLACE_COMMERCE: 252
  - COMMUNITY_CONVERSATION: 99
- status: `PROVENANCE_BLOCKED`
- blocker: `min_distinct_authors`

Therefore the current historical run cannot produce an
`INVESTIGATION_READY` cluster under the frozen gate. This is a provenance fact,
not a negative market verdict.

## Safety boundary

Unchanged:

- SHADOW_ONLY
- NO_KERNEL_MUTATION
- NO_DEMAND_SIGNAL_CREATION
- NO_EVIDENCE_CREATION
- NO_DECISION_CREATION
- NO_OPPORTUNITY_CREATION
- NO_NETWORK in accumulation/readiness execution
- NO_REAL_LLM
- no truth score
- no majority vote

## Validation

- Phase 3 baseline after cumulative patch: 753 passed
- Phase 3.1 focused tests: 46 passed
- Full suite after Phase 3.1: 759 passed
- Global Reliability Gate: PASS
- Protected files changed: 0
- Unexpected differences: 0
