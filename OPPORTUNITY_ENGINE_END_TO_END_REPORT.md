# Opportunity Engine end-to-end report

Date: 2026-09-09

## What has been exercised

The automated, synthetic contract path is complete:

```text
authorized-import contract
  → SensorCapture → Kernel Source/Observation
  → proposed Demand/Supply signals
  → temporal normalization → GapCandidate
  → Questions/Claims → bounded research directive
  → Decision-capable Kernel path
  → fulfillment hypothesis / feasibility / economics
  → BusinessEvaluation / draft-only ExperimentPlan
```

Tests cover a purchase-language proposal, an unmet-request proposal, positive
interest that is *not* upgraded to purchase intent, repeated content,
declining demand, temporary availability, missing economics, impossible
fulfillment, LLM-only fulfillment proposals and an attempted pre-`TEST_READY`
experiment. Test data is labelled `SYNTHETIC_TEST` or fixture data and is not a
commercial conclusion.

Regression result: `538 passed` in an isolated copy of the workspace. Two
FastAPI/Starlette dependency deprecation warnings were reported; neither is a
test failure. The isolated copy prevents legacy tests that regenerate
`memory/*.json` from modifying shared working data.

## Real-data status

No authorized e-commerce export is currently present in `opportunity_imports/`.
The existing `memory/articles.json` contains obvious `.example` fixture URLs;
it is not eligible. `memory/collected_articles.json` is a legacy, unclassified
collection with a non-e-commerce investigation scope and was not silently
relabelled or imported. Therefore there are currently:

```text
LIVE cases: 0
IMPORTED_REAL e-commerce cases: 0
PROMISING cases: 0
DROPPED cases: 0
UNKNOWN cases: 0
TEST_READY cases: 0
```

This is an intentionally honest absence, not a failed or fabricated result.
It prevents the required 3–5 actual cases, second-order real case, shadow-mode
comparison, public API/dashboard and first commercial-test dry-run from being
claimed complete.

## Gates

```text
GATE_4_SPECIFICATION = PASS
GATE_5_DATA_MODEL = PASS
GATE_6_TO_23_APPLICATION_CONTRACTS = PASS
GATE_24_REAL_DATA_MVP = BLOCKED
GATE_25_TO_33_REAL_CASES_AND_DRY_RUN = BLOCKED
GATE_27_LEGACY_SHADOW_MODE = NOT_STARTED (correctly sequenced after real pipeline)
GATE_28_TO_29_API_DASHBOARD = NOT_STARTED (correctly sequenced after real pipeline)
GATE_31_TO_32_PERFORMANCE = NOT_STARTED (no real workload)
GATE_37_LEGACY_AUDIT = PASS
GATE_38_REGRESSION = PASS (538 passed, 2 warnings)
```

### Blocking cause

There is no supplied, authorized e-commerce dataset or chosen initial market
scope. Selecting products, suppliers, prices, costs or demand data ourselves
would create the exact unobserved facts the system is designed to reject.

### Safest next input

Provide three authorized exports—one search/trend, one marketplace/commerce,
one community/conversation—for a named market and comparable windows, using
the import contract. With that input, the system can run 3–5 labelled real
cases and may legitimately output `PROMISING`, `DROP`, `UNKNOWN` or, only if
the conditions actually hold, `TEST_READY`.
