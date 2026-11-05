# Phase 4.6-B1 — Collection Capability Audit

Audit: `PHASE4_6_B1_COLLECTION_CAPABILITY_AUDIT_V1`

## Frozen inputs

- Protocol SHA-256: `7839ac73386ceabf220ace6bb5dee45eb81771961abafd649bfb995a5ca1ef5e`
- Protocol-freeze SHA-256: `3d729c52a67c7b4d5d2620a4b6cd4d81cf4bbc449a98c5571e2e70ccc444ab59`
- Stage-A SHA-256: `456b5d1fea22176ee33ad91583e2f6563bef4591ea0663fc25b2fb4a534ea4c1`

## Platform evidence

| Platform | Status | Code files | Network code | Callable code | Tests |
|---|---|---:|---:|---:|---:|
| HACKER_NEWS | IMPLEMENTATION_EVIDENCE | 8 | 1 | 5 | 15 |
| GITHUB | IMPLEMENTATION_EVIDENCE | 9 | 1 | 5 | 17 |
| YOUTUBE | IMPLEMENTATION_EVIDENCE | 12 | 2 | 10 | 21 |
| REDDIT | IMPLEMENTATION_EVIDENCE | 7 | 1 | 5 | 15 |
| APIFY | IMPLEMENTATION_EVIDENCE | 3 | 1 | 2 | 3 |
| GOOGLE_TRENDS | IMPLEMENTATION_EVIDENCE | 7 | 1 | 7 | 6 |
| STACK_OVERFLOW | CODE_REFERENCE_ONLY | 1 | 0 | 0 | 11 |

## Candidate implemented-platform evidence

- `HACKER_NEWS`
- `GITHUB`
- `YOUTUBE`
- `REDDIT`
- `APIFY`
- `GOOGLE_TRENDS`

## Provenance

Required fields: `intent_id`, `query_id`, `query`, `platform`, `collection_run_id`, `collected_at`

Files containing all required provenance field names:
- `agents/collectors/base.py`
- `benchmark/phase38_provenance_implementation.md`
- `benchmark/phase39_h3_benchmark.md`
- `run_collectors.py`
- `tests/test_provenance.py`

## Docker / network separation evidence

- `compose.yaml`: cognitive=True, cognitive-net=True, network_mode:none=True, networks=False

## Read-only guarantees

- Network used: `False`
- Collectors executed: `False`
- Provider calls: `0`
- Production code modified: `False`

## Mandatory stop

`FREEZE_COLLECTION_AND_QUERY_PLAN_BEFORE_ANY_NETWORK_COLLECTION`

The next step must freeze the exact collection platform set and query plan before any collector is executed.
