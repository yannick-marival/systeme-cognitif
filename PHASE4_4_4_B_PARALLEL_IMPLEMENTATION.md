# PHASE 4.4.4-B — Parallel Decoupled Implementation

This phase implements the frozen Phase 4.4.4 architecture in parallel.

Created modules:

- `opportunity_engine/demand_boundary.py`
- `opportunity_engine/demand_boundary_openai.py`
- `opportunity_engine/ontology_mapping.py`
- `opportunity_engine/decoupled_semantic_pipeline.py`

The legacy `semantic_provider.py` and `semantic_provider_openai.py` are not
modified.

## Core invariant

Stage A decides explicit demand without receiving market/domain ontology.

Stage B may return `MAPPED`, `PARTIALLY_MAPPED`, or `UNMAPPED`, but it cannot
change the Stage-A `PROPOSAL` / `NO_PROPOSAL` decision.

Deterministic validation may mark a source span or mapping invalid, but it
cannot rewrite an explicit-demand decision.

Everything remains SHADOW_ONLY.

## Scope of 4.4.4-B

Offline implementation and tests only. No provider execution is authorized by
this phase. A live adapter and a fresh unseen holdout require later explicit
phases.
