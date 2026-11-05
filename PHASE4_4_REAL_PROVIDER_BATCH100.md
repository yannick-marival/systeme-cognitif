# PHASE 4.4 — REAL PROVIDER BATCH 100

Status: dedicated executor implementation. Network execution is forbidden until
offline preflight, targeted tests, full pytest, and Reliability Gate all pass.

## Frozen experiment

- Primary: 100 (39 SEARCH_TREND, 39 MARKETPLACE_COMMERCE, 22 COMMUNITY_CONVERSATION)
- Replay: 10 (3 SEARCH_TREND, 3 MARKETPLACE_COMMERCE, 4 COMMUNITY_CONVERSATION)
- Provider requests maximum: 110
- Total-token ceiling: 180000
- Estimated-cost ceiling: USD 0.05
- Model: gpt-5.6-luna
- Reasoning effort: none
- Max output tokens per request: 900

## Authority

- SHADOW_ONLY
- NO_KERNEL_MUTATION
- NO_EVIDENCE_CREATION
- NO_DECISION_CREATION
- NO_OPPORTUNITY_CREATION
- NO_AUTOMATIC_PROMOTION
- HUMAN_REVIEW_BEFORE_ANY_FULL_CORPUS_RUN

Phase 4.3 remains untouched. The Phase 4.4 CLI performs a deterministic offline
preflight before any credential or network requirement.
