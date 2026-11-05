# Reliability & Regression Safety Layer — Implementation Report

## Status

`GLOBAL_RELIABILITY_GATE = PASS`

Reference baseline: `first_real_discovery_runs/20260911T172216Z/`.

This phase added an offline, read-only reliability layer. It did not modify the discovery engine, compositional engine, Cognitive Kernel semantics, triage business logic, real datasets, historical run artifacts, or the previous semantic-context no-go decision.

## Architecture added

New package:

- `reliability/baseline.py` — baseline manifest loading and SHA-256 integrity checks.
- `reliability/fingerprint.py` — semantic normalization, component fingerprints and machine-readable diffs.
- `reliability/contracts.py` — Kernel, discovery, marketplace, compositional, triage and future-investigation contracts.
- `reliability/guards.py` — network kill switch and sensitive-credential access guard.
- `reliability/replay.py` — isolated offline replay from the three existing authorised real exports.
- `reliability/gate.py` — global orchestration and GO/NO-GO result.
- `run_reliability_gate.py` — central CLI entry point.

Baseline metadata:

- `reliability/baselines/20260911T172216Z/manifest.json`
- `reliability/baselines/20260911T172216Z/semantic_fingerprints.json`
- `reliability/baselines/20260911T172216Z/contracts.json`
- `reliability/baselines/20260911T172216Z/README.md`

Intentional-change safety documentation:

- `reliability/intentional_changes/README.md`

## Protected baseline

The baseline manifest protects 12 immutable files by SHA-256:

- the three real exports (`search.json`, `marketplace.json`, `community.json`);
- the five-seed pilot config;
- the historical `analysis.json`, Kernel journal, Opportunity Engine journal and report;
- the three historical candidate-triage artifacts;
- `TRIAGE_CONTEXT_GATE_NO_GO_REPORT.md`.

`opportunity_data/kernel-journal.json` is additionally guarded as a no-write file during every replay: its value may evolve in another authorised workflow, but this reliability replay must never mutate it.

No real dataset is copied into the versionable reliability baseline.

## Semantic fingerprint policy

Byte hashes protect immutable source/history files. Semantic fingerprints protect replay behaviour.

Excluded as replay-opaque only:

- runtime object/event UUID references;
- local `created_at`, `retrieved_at`, and `updated_at` fields;
- opaque IDs embedded in generated claim text.

Retained as semantic:

- `source_record_id`;
- marketplace `listing_id`;
- source-side timestamps and publication/capture times;
- content/span hashes;
- provenance;
- demand/supply signal semantics;
- components, roles, constraints, contexts and relations;
- same-listing comparison outcomes;
- counts, guards, limitations and epistemic/business boundaries.

Baseline aggregate semantic fingerprint:

`01ac182baeb4c1273a44536e913ee029a18e9c5528da37c1f5f2180cdbcd2780`

The final offline replay produced the same aggregate fingerprint.

## Protected contracts

### Kernel

- append-only event identity;
- positive rationale required for `INDEPENDENT_CONFIRMED`;
- operational states cannot be treated as Kernel knowledge states.

### Discovery / marketplace

- no network or credentials;
- production Kernel remains unchanged;
- only permitted gap types;
- no automatic business selection;
- `CROSS_SECTIONAL_ONLY` remains mandatory;
- no `itemCreationDate` supply history;
- no `SUPPLY_VELOCITY`, `OFFER_GROWTH`, `TIMING_GAP`, `MARKET_SHARE`, reconstructed history, or API total as market volume.

### Compositional

- every comparison enforces the same-listing rule;
- `FULL_CONFIGURATION_VISIBLE` must be demonstrated inside one comparison/listing;
- generic overlap cannot become a full configuration;
- context, constraint and use-case roles stay distinct.

### Triage

- raw discovery candidates are unchanged;
- deduplication retains raw-candidate provenance;
- tiers remain operational routing, not business opportunity or Evidence.

### Investigation

The separate Candidate Investigation Layer is not present in this project snapshot, so historical replay is `NOT_APPLICABLE`. Its intended semantic separation is already covered by synthetic contract tests:

- `WATCHING != SUPPORTED`;
- `DOWNRANKED != REFUTED`;
- `STOPPED != REFUTED`;
- `InvestigationObservation != Evidence`;
- `READY_FOR_FURTHER_RESEARCH != OpportunityCandidate`.

## Replay protocol

The gate performs two fresh isolated replays using only the three existing real exports and `pilot_5_seeds.json`.

During replay it actively blocks:

- `socket.socket.connect`;
- `socket.socket.connect_ex`;
- `socket.create_connection`;
- `socket.getaddrinfo`;
- `requests.Session.request` if installed;
- `httpx.Client.request` / `AsyncClient.request` if installed.

Known sensitive environment-variable access is also blocked. `.env` is never read by the reliability layer.

Final result:

- network attempts: `0`;
- credential attempts: `0`;
- protected files changed: `0`;
- unexpected semantic differences: `0`;
- deterministic replay differences: `0`.

## Failure-injection coverage

Dedicated tests verify that the layer detects or blocks:

1. source-record provenance mutation;
2. a fake full configuration constructed without all components in one listing;
3. `WATCHING -> SUPPORTED` semantic collapse;
4. `DOWNRANKED/STOPPED -> REFUTED` semantic collapse;
5. `READY_FOR_FURTHER_RESEARCH -> OpportunityCandidate` collapse;
6. automatic `InvestigationObservation -> Evidence` conversion;
7. marketplace temporal mode changed from cross-sectional;
8. silent GapCandidate-count changes;
9. attempted socket network access;
10. attempted sensitive credential access.

## Test result

Full suite after implementation:

`623 passed`

The project had `606 passed` before this layer. No existing test was removed, skipped, or weakened to obtain the result.

## Final gate result

- `SOURCE_INTEGRITY = PASS`
- `KERNEL_CONTRACT = PASS`
- `KERNEL_REGRESSION = PASS`
- `DISCOVERY_CONTRACT = PASS`
- `DISCOVERY_REGRESSION = PASS`
- `COMPOSITIONAL_CONTRACT = PASS`
- `COMPOSITIONAL_REGRESSION = PASS`
- `TRIAGE_CONTRACT = PASS`
- `TRIAGE_REGRESSION = PASS_STATIC_BASELINE`
- `INVESTIGATION_CONTRACT = NOT_APPLICABLE`
- `OPPORTUNITY_ENGINE_REGRESSION = PASS`
- `DETERMINISM = PASS`
- `NETWORK_USED = NO`
- `CREDENTIAL_ACCESS = NO`
- `PROTECTED_FILES_CHANGED = 0`
- `UNEXPECTED_DIFFERENCES = 0`
- `GLOBAL_RELIABILITY_GATE = PASS`

## Baseline-update safety

The reliability gate contains no automatic baseline-update path. A failing replay cannot make itself pass by rewriting expected results.

A future intentional behavioural change must use a separate reviewed change manifest and create a new baseline version. The `20260911T172216Z` baseline must remain available for historical comparison.

## Git safety

`.gitignore` now excludes:

- `reliability_runs/`;
- the three real exported datasets.

The versionable reliability baseline contains hashes, fingerprints, contracts and documentation only, not raw real data or credentials.

## Operational workflow from now on

Before a significant change:

```text
python run_reliability_gate.py --baseline 20260911T172216Z
```

Require `PASS`.

After the change:

1. run targeted unit tests;
2. run full `pytest`;
3. run the Reliability Gate again;
4. any unexpected semantic diff is `NO-GO` until explained;
5. if the change is genuinely intentional, create a reviewed change manifest and a new baseline rather than overwriting this one.

## Known limitations

- Candidate triage is still a historical artifact rather than a reusable triage runner. It is therefore protected statically and by cross-reference contracts, not regenerated.
- The separate persistent Candidate Investigation Layer has not yet been implemented, so investigation replay remains `NOT_APPLICABLE`.
- The current baseline represents one real market. Additional market baselines should be added after the second-market generalisation run rather than replacing this baseline.

## Approximate replay cost

On the current working environment, the complete Reliability Gate (two full offline discovery replays plus comparison) completes in seconds to tens of seconds; the exact time will depend on the local machine. It performs no paid API calls and no network collection.
