# Opportunity Engine architecture

```text
authorized public API / manual export / public snapshot
        │
        ▼
SensorCapture (family + classification + raw content + metric)
        │                           └── no conclusion
        ▼
Cognitive Kernel: Source → Observation
        │
        ▼
Opportunity application: DemandSignal / SupplySignal
        │
        ▼
Temporal normalization → GapCandidate → FulfillmentHypothesis
        │                                      │
        └─ Gap → Questions / Claims ───────────┤
                  │                             ▼
                  ▼                       Feasibility / economics
        Cognitive Kernel Decision                    │
                  │                                  ▼
                  └────────────── BusinessEvaluation → draft ExperimentPlan
```

Implementation mapping:

- `opportunity_engine/sensors.py`: three sensor-family contract and ingestion
  to Kernel Observations only.
- `opportunity_engine/imports.py`: validated JSON export contract; no network
  collection or anti-bot workaround.
- `opportunity_engine/demand.py`: conservative intent proposals.
- `opportunity_engine/temporal.py`: configurable windows and normalized series.
- `opportunity_engine/asymmetry.py`: four candidate-gap families, initially
  timing/quality/positioning helpers.
- `opportunity_engine/kernel_bridge.py`: versioned MVP policies and Gap →
  Question/Claim bridge.
- `opportunity_engine/adaptive.py`: diagnostic-driven, budgeted research
  directives; no fetch by itself.
- `opportunity_engine/business.py`, `portfolio.py`, `experiments.py`: business
  decisions, Pareto selection and draft-only test feedback.
- `opportunity_engine/engine.py`: append-only application records with explicit
  IDs and optional JSON journal persistence.

`agents/collectors/*` remain legacy sensors. They may be adapted through the
existing `cognitive_kernel.adapters.import_legacy_article` boundary, producing
only Source/Observation. `run_pipeline.py`, historic scoring, legacy evidence
and API/dashboard paths do not participate in this architecture.
