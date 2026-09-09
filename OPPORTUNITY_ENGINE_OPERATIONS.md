# Opportunity Engine operations

## 1. Prepare authorized data

Create one JSON export per family under `opportunity_imports/`, using the
contract in [opportunity_imports/README.md](opportunity_imports/README.md).
Do not place test fixtures there; label live and manually imported data
honestly. Do not use this repository to bypass access controls, paywalls,
authentication, anti-bot systems or source terms.

## 2. Ingest raw observations

```powershell
& 'C:\Users\travail\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' `
  run_opportunity_engine.py `
  --kernel-journal .\opportunity_data\kernel-journal.json `
  --search-export .\opportunity_imports\search.json `
  --marketplace-export .\opportunity_imports\marketplace.json `
  --community-export .\opportunity_imports\community.json
```

The command creates only `Source` and `Observation` records. It does not start
external collection, decide a Claim, score an opportunity, make a purchase or
publish anything.

## 3. Extract and inspect signals

Use `ImportedSensor`/`ingest`, then call `register_proposed_signal` for a
community Observation and `OpportunityEngine.add_supply_signal` for a supply
Observation. Preserve the source excerpt, context, timestamp, proxy type and
metric descriptor. Inspect a proposal against the original Observation before
treating it as a useful signal.

## 4. Normalize time and detect candidate gaps

Use `temporal.summarize` with business-chosen short/medium/baseline windows.
Use `detect_timing_gap`, `detect_quality_gap` or `detect_positioning_gap` only
with explicit trigger reasons and a comparison basis where required. A returned
`GapCandidate` is an investigation trigger, not a knowledge state.

## 5. Run the Kernel loop

Call `kernel_bridge.create_investigation` to generate Questions and atomic
Claims. Research remains bounded by a Question. `adaptive.plan_research` turns
diagnostics into a directive with a query/source/time/cost budget. Admit an
Evidence only through `CognitiveKernel.admit_evidence`, evaluate through
`evaluate_claim`, then inspect the replayable Decision and diagnostics.

## 6. Fulfillment, economics and test preparation

Use `fulfillment.propose_second_order` or
`OpportunityEngine.create_fulfillment_hypothesis` to record alternatives as
hypotheses. Add feasibility and economics only from observed values. Missing
costs yield `MARGIN_UNKNOWN`. `business.evaluate_business` can return
`CANDIDATE`, `INVESTIGATE`, `TEST_READY` or `DROP`; it never returns a Kernel
state. Only `TEST_READY` can receive a draft experiment plan.

## 7. Stop boundary

`ExperimentPlan.execution_status` is always `DRAFT_ONLY`. A human must
separately authorize any purchase, supplier contact, ad spend, listing,
publication, account change or money transfer. Results of an authorized test
return as a labelled Observation via `record_experiment_observation`.
