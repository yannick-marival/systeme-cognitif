# PATCH MANIFEST — Phase 4.2.1

Patch: Abstention Auditability + Deterministic Content Qualification
Date: 2026-09-14

## Modified files

- `opportunity_engine/semantic_provider.py`
- `opportunity_engine/semantic_provider_openai.py`
- `opportunity_engine/semantic_live_shadow.py`
- `tests/test_semantic_provider_contract.py`
- `tests/test_semantic_provider_openai.py`
- `tests/test_semantic_live_shadow.py`

## New files

- `opportunity_engine/semantic_abstention_audit.py`
- `tests/test_semantic_abstention_audit.py`
- `PHASE4_2_1_ABSTENTION_AUDITABILITY.md`

## Explicit non-changes

- no Kernel file
- no Evidence authority
- no Decision authority
- no Opportunity authority
- no baseline regeneration
- no market corpus mutation
- no `requirements.txt` change
- no Dockerfile/Compose change
- no credential persistence

The patch is source-only and is intended to be validated inside the existing Docker canonical runtime.
