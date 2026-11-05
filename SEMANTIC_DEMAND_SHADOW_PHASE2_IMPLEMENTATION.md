# Semantic Demand Proposal Layer — Phase 2 Implementation

## Status

`PHASE_2_STATUS: COMPLETE_IN_RECONSTRUCTED_SANDBOX`

This implementation was built against the latest project snapshot available to ChatGPT, reconstructed by applying the validated `v1.1.0` second-market patch to the uploaded pre-Phase-2 project snapshot. It does **not** modify the canonical Windows project until the patch is explicitly integrated there.

## Scope implemented

The Phase-2 infrastructure is isolated from the CognitiveKernel and OpportunityEngine authority paths. It implements:

- a strict `SemanticProposal` schema (`1.0.0`);
- prompt contract `SEMANTIC_DEMAND_PROMPT_V1`;
- deterministic validator `1.0.0`;
- `SemanticProposalProvider` interface;
- `DisabledProvider` and deterministic test-only `FakeProvider`;
- exact source-span offsets and SHA-256 validation;
- profile/market/type/component/relation validation;
- deterministic proposal deduplication;
- isolated run-scoped `semantic_shadow_runs/` storage;
- diagnostic comparison categories (`AGREEMENT_POSITIVE`, `AGREEMENT_NEGATIVE`, `SEMANTIC_ONLY`, `REGEX_ONLY`, `SEMANTIC_INVALID`);
- standalone `run_semantic_shadow.py` CLI;
- additive semantic-shadow reliability contract;
- synthetic no-network fixture and offline demonstration run.

No real LLM provider exists in Phase 2.

## Authority boundaries

The shadow layer never calls `OpportunityEngine.add_demand_signal`, never creates Kernel Evidence/Claim/Decision, never creates OpportunityCandidate or TEST_READY state, and does not write into source discovery runs.

The runner hashes the source-run `analysis.json`, `kernel-journal.json`, and `opportunity-journal.json` before/after execution and also guards the production Kernel journal plus experiment-registry files. It verifies authority counts before/after the run.

## Files created

- `opportunity_engine/semantic_shadow.py`
- `run_semantic_shadow.py`
- `tests/test_semantic_shadow.py`
- `tests/fixtures/semantic_shadow/generic_market_profile.json`
- `tests/fixtures/semantic_shadow/fake_plan.json`
- `tests/fixtures/semantic_shadow/phase2_demo_source_run/analysis.json`
- `tests/fixtures/semantic_shadow/phase2_demo_source_run/kernel-journal.json`
- `tests/fixtures/semantic_shadow/phase2_demo_source_run/opportunity-journal.json`
- `semantic_shadow_runs/GENERIC_PHASE2_FIXTURE_MARKET/phase2_demo_source_run/phase2_offline_demo_20260913T002000Z/manifest.json`
- `semantic_shadow_runs/GENERIC_PHASE2_FIXTURE_MARKET/phase2_demo_source_run/phase2_offline_demo_20260913T002000Z/proposals.json`
- `semantic_shadow_runs/GENERIC_PHASE2_FIXTURE_MARKET/phase2_demo_source_run/phase2_offline_demo_20260913T002000Z/validation.json`
- `semantic_shadow_runs/GENERIC_PHASE2_FIXTURE_MARKET/phase2_demo_source_run/phase2_offline_demo_20260913T002000Z/comparison.json`
- `semantic_shadow_runs/GENERIC_PHASE2_FIXTURE_MARKET/phase2_demo_source_run/phase2_offline_demo_20260913T002000Z/report.md`
- `SEMANTIC_DEMAND_SHADOW_PHASE2_IMPLEMENTATION.md`

## Files modified

- `reliability/contracts.py` — additive `validate_semantic_shadow_artifact()` contract only; historical reliability behavior remains unchanged.

No discovery runner, Kernel implementation, Market Profile, demand-signal creation logic, Commercial Gate, or TEST_READY logic was modified.

## Tests

New semantic-shadow tests: **28 passed**.

Full project suite after Phase 2 implementation:

`729 passed`

Baseline before Phase 2: `701 passed`.

## Reliability gate

`GLOBAL_RELIABILITY_GATE: PASS`

- `PROTECTED_FILES_CHANGED: 0`
- `UNEXPECTED_DIFFERENCES_COUNT: 0`
- `NETWORK_USED: false`
- `CREDENTIAL_ACCESS: false`
- `DETERMINISM: PASS`
- `DISCOVERY_REGRESSION: PASS`
- `COMPOSITIONAL_REGRESSION: PASS`

## Offline demonstration

Shadow run:

`phase2_offline_demo_20260913T002000Z`

Provider: `FAKE`

Community observations: `5`

Proposals: `3`

- valid: `2`
- invalid: `1`

Comparison distribution:

- `AGREEMENT_POSITIVE: 1`
- `AGREEMENT_NEGATIVE: 1`
- `SEMANTIC_ONLY: 1`
- `REGEX_ONLY: 1`
- `SEMANTIC_INVALID: 1`

The invalid proposal deliberately contains an undeclared component and is rejected deterministically.

## Mutation assertions

Before → after offline demonstration:

- DemandSignal: `2 → 2`
- Evidence: `0 → 0`
- Claim: `0 → 0`
- Decision: `0 → 0`
- Opportunity: `0 → 0`
- TEST_READY: `0 → 0`

Source-run Kernel hash: unchanged.

Source-run Opportunity journal hash: unchanged.

Project authority guard files: unchanged.

`KERNEL_MUTATED: NO`

`ENGINE_MUTATED: NO`

`NETWORK_ACCESS: NONE`

`REAL_LLM_USED: NO`

## Failure modes covered by tests

The tests cover valid proposal, `NO_PROPOSAL`, invalid span/offset/hash/source hash, invalid signal type/component/relation/market/profile/schema, duplicate proposal, disabled provider, fake-provider failure, invalid provider output, prompt-injection text as untrusted data, and controlled fixtures for negation, quoted text, sarcasm, advertising, and product-description content.

The deterministic validator intentionally does **not** claim to understand negation, sarcasm, quoted content, or advertising. Semantic interpretation remains the future provider's fallible proposal; deterministic validation only checks source binding and declared contracts.

## Known limitations

- Phase 2 contains no real provider and therefore does not establish semantic recall or precision.
- `FakeProvider` is a deterministic fixture mechanism, not a model substitute.
- Exact offsets use Python Unicode character indexing (`PYTHON_UNICODE_CHARACTER_INDEX`). A future provider adapter must preserve this contract or convert its offsets before proposal construction.
- A future real-provider phase must add explicit call/token/cost ceilings before activation.
- Shadow artifacts remain diagnostic and must never become implicit Engine input.

## Verdict

`PHASE_2_VERDICT: PASS_IN_RECONSTRUCTED_SANDBOX`

`READY_FOR_PHASE_3_REAL_PROVIDER_SHADOW_BENCHMARK: YES_AFTER_CANONICAL_INTEGRATION_AND_LOCAL_REVALIDATION`

Phase 3 must not start until this patch is merged into `C:\Users\travail\systeme-cognitif` and the local machine again reports full pytest PASS and Reliability PASS.
