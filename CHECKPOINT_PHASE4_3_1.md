# Checkpoint — Phase 4.3.1

Date: 2026-09-13

## Validation technique

- Docker Linux canonical runtime
- 808 tests passed
- Reliability Gate: PASS
- Protected files changed: 0
- Unexpected differences: 0
- Network used during reliability gate: false
- Credential access during reliability gate: false

## Semantic provider

Provider:
- OpenAI Responses API
- model: gpt-5.6-luna
- SHADOW_ONLY

Phase 4.3 real dry-run:
- 30 primary observations
- 5 replay requests
- 35 provider requests total
- provider errors: 0
- schema validity: 100%
- replay status stability: 100%
- replay semantic stability: 100%

Primary results:
- NO_PROPOSAL: 28
- PROPOSAL: 2
- VALID_SHADOW_PROPOSAL: 2

Phase 4.3.1 revalidation:
- validator acceptance rate: 100%
- missing support rate: 0%
- unsupported assertion rate: 0%
- canonicalized unique exact-source-span offsets: 1
- additional provider requests: 0

Source run:
- 20260913T200317Z

Verdict:
- DRY_RUN_PASS_REVIEW_REQUIRED

Mandatory stop:
- HUMAN_REVIEW_BEFORE_ANY_BATCH_100_OR_FULL_CORPUS_RUN

No automatic progression to batch 100 or full corpus is authorized by this checkpoint.
