# Second Market — Declarative Profile & TEST_READY Registry

Date: 2026-09-12

## Scope

This phase prepares the second market `FR_DOG_CAR_TRAVEL_ACCESSORIES` without collecting new data and without changing the historical first-market baseline `20260911T172216Z`.

No `.env` was read. No network call, spend, publication, order, Evidence, Decision, OpportunityCandidate or real TEST_READY candidate was created.

## Declarative Market Profile

Profile: `FR_DOG_CAR_TRAVEL_ACCESSORIES_PROFILE`

Version: `1.0.0`

Profile fingerprint:

`64e66c1040be879e806a437d1dc50d9f7a34897ccabe0d260279d607452c904c`

Declared seeds:

1. `siège voiture chien`
2. `protection coffre chien`
3. `rampe voiture chien`
4. `barrière voiture chien`
5. `ceinture chien voiture`

The profile contains:

- 24 compositional component rules;
- 4 relation rules;
- 9 community signal-proposal rules;
- the three authorized source families;
- `CROSS_SECTIONAL_ONLY` marketplace semantics;
- explicit governance boundaries.

The profile is configuration, not truth. It cannot create Evidence, Decisions, OpportunityCandidate, TEST_READY state or commercial authorization.

## Profile-aware adapters

Added:

- `opportunity_engine/market_profile.py`
- `opportunity_engine/profiled_demand.py`
- profile-aware optional rules in `opportunity_engine/compositional.py`

The historical no-profile behavior remains the default path. The frozen first-market runner is intentionally left unchanged.

The profile-aware compositional smoke test demonstrates that one demand configuration can be matched against one listing only; components are never merged across listings.

## Second-market preflight

Final status:

`GO_PROFILE_READY_FOR_COLLECTION`

Blocking reasons: **0**

Network used: **NO**

Credential access: **NO**

Real data modified: **NO**

This means the previous four blockers have been resolved at the profile/preflight layer without rewriting the frozen first-market discovery path.

## TEST_READY experiment registry

A market-scoped registry manifest is prepared at:

`experiment_registry/markets/FR_DOG_CAR_TRAVEL_ACCESSORIES/registry_manifest.json`

State:

- registry state: `READY_EMPTY`
- candidate count: `0`
- experiment count: `0`
- admission rule: `TEST_READY_DOSSIER_COMPLETE_ONLY`
- required Reliability status: `PASS`
- execution authority: `EXTERNAL_EXPLICIT_ONLY`
- execution authorized: `false`

The runtime JSONL ledger is deliberately ignored by Git and remains empty until a real candidate produces a complete TEST_READY dossier.

A high-level admission function rejects blocked dossiers and requires matching market/profile provenance before an experiment can be registered.

## Tests

Full test suite:

`680 passed`

New coverage includes:

- Market Profile schema/validation;
- invalid temporal mode rejection;
- invalid regex rejection;
- domain-scoped community signal proposals;
- profile-driven demand extraction;
- profile-driven listing extraction;
- same-listing comparison invariant;
- no cross-listing component merge;
- empty non-authorizing TEST_READY registry preparation;
- TEST_READY-only experiment admission;
- second-market preflight GO.

## Reliability Gate

Final result:

- SOURCE_INTEGRITY: `PASS`
- KERNEL_CONTRACT: `PASS`
- DISCOVERY_REGRESSION: `PASS`
- COMPOSITIONAL_REGRESSION: `PASS`
- TRIAGE_REGRESSION: `PASS_STATIC_BASELINE`
- INVESTIGATION_CONTRACT: `PASS`
- DETERMINISM: `PASS`
- NETWORK_USED: `false`
- CREDENTIAL_ACCESS: `false`
- PROTECTED_FILES_CHANGED: `0`
- UNEXPECTED_DIFFERENCES_COUNT: `0`
- GLOBAL_RELIABILITY_GATE: `PASS`

## Existing commercial gate

The original market remains unchanged:

- candidates evaluated: 11
- TEST_READY: 0
- Commercial GO: 0
- Commercial NO_GO: 11

The new empty second-market registry does not manufacture a candidate or alter this result.

## Next authorized step

The second market is now profile-ready for an isolated authorized collection of the three source families. After collection, the next pipeline is:

`COLLECTION -> VALIDATION -> PROFILED DISCOVERY -> TRIAGE -> MODEL REVIEW -> INVESTIGATION -> TEST_READY -> EXPERIMENT REGISTRY -> COMMERCIAL GATE`
