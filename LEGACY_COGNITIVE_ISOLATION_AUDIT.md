# Legacy isolation audit

Date: 2026-09-09. The search below covers runtime code outside `benchmark/`
and confirms that the new `cognitive_kernel/` and `opportunity_engine/` do not
import or use any of these historic mechanisms.

| Mechanism | Current locations / role | Accessible to new pipeline? | Can affect a new Kernel Decision? | Action |
|---|---|---:|---:|---|
| `O_agg` | historical benchmark/docs only | No | No | KEEP as experiment archive |
| `EPISTEMIC_STRENGTH` | `agents/evidence_quality_gate.py`, legacy memory/tests/dashboard | No | No | ISOLATE |
| `opportunity_score` / `OPPORTUNITY` | legacy opportunity objects, memory and tests | No | No | ISOLATE |
| `source_reputation` | `agents/source_reputation.py`, legacy API | No | No | ISOLATE |
| `ranking_engine` | `agents/ranking_engine.py`, `run_pipeline.py`, legacy API | No | No | ISOLATE |
| `SequenceMatcher` | `agents/evidence_engine.py` | No | No | DEPRECATE from runtime successor |
| `Jaccard` | `agents/evidence_engine.py`, historic research tests/docs | No | No | DEPRECATE from runtime successor |
| `core_coverage` | historical research/benchmark material | No | No | KEEP as diagnostic archive |
| `family_count` / `independent_families` | `agents/evidence_update.py`, `agents/opportunity_consolidation.py`, quality gate | No | No | ISOLATE |
| `confidence` | broad legacy research/business/validation/ranking paths | No | No | ISOLATE |

## Runtime boundary

`run_pipeline.py` still invokes the historic opportunity-centric chain and is
therefore explicitly **legacy**. It is not called by `run_opportunity_engine.py`.
The new import route is:

```text
authorized export / optional legacy adapter
  → Source + Observation
  → explicit Opportunity application records
  → Kernel Evidence admission + Decision
```

The only permitted legacy bridge is `cognitive_kernel.adapters.import_legacy_article`,
which emits Source/Observation and ignores confidence, ranking and score
fields. No legacy module has been deleted or rewritten; existing modified
collector files were intentionally left untouched.

## Required later removal decision

The historic path cannot be removed until the new application has completed
real, authorized cases and a replacement read API/dashboard. Until then,
`ISOLATE` is safer than a destructive rewrite.
