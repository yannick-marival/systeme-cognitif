# Phase 4.3 — Real Provider 30+5 SHADOW Dry-Run

Phase 4.3 executes the frozen Phase 4.1 sample only:

- 30 primary observations exactly as frozen in the plan;
- 5 replay observations exactly as frozen in the replay-stability sample;
- 35 provider calls maximum and exactly 35 when execution completes;
- SHADOW_ONLY authority throughout;
- mandatory human-review stop after the report.

## Predefined metrics and gates

Metrics are frozen before the live run. Proposal rate is measured but is not a pass/fail target.

Pass/fail gates:

- provider error rate <= 5%;
- schema-valid rate >= 95%;
- validator acceptance rate >= 95% when proposals exist;
- missing exact-source support rate <= 5% when proposals exist;
- unsupported assertion rate <= 5% when proposals exist;
- replay status match rate >= 80%;
- replay semantic match rate >= 80%;
- authority guard hashes unchanged.

Replay semantic matching ignores free-form rationale and diagnostic confidence. It compares only the decision and source-bound structural semantics: exact span/offsets, signal type, components, relations, and language.

A passing result is `DRY_RUN_PASS_REVIEW_REQUIRED`, never automatic authorization for batch 100. A failing result is `DRY_RUN_FAIL_REVIEW_REQUIRED`. Both stop for human review.

## Authority boundary

The run cannot create or mutate:

- Kernel state;
- Evidence;
- Decision;
- Opportunity;
- automatic promotion state.

Credentials remain process-environment-only. Network is used only by the explicit provider service.
