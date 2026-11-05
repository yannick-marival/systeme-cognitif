# Install — Evidence Accumulation Phase 3.1 cumulative patch

Canonical target:

`C:\Users\travail\systeme-cognitif`

The package is cumulative from the validated second-market profile v1.1.0 base.
It contains Semantic Shadow Phase 2, Evidence Accumulation Phase 3, and the
Phase 3.1 provenance-readiness hardening.

## Safe integration

1. Back up the canonical project.
2. Inspect local `git status` / local drift first.
3. Do not read, print, copy, or replace `.env`.
4. Merge `reliability/contracts.py` additively if local work exists.
5. Do not replace historical real-data inputs or the reliability baseline run.
6. Verify the package hashes against `SHA256SUMS.txt`.
7. Run the complete tests and reliability gate.

Reference commands:

```powershell
cd C:\Users\travail\systeme-cognitif
$py = 'C:\Users\travail\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $py -m pytest -q
& $py .\run_reliability_gate.py --baseline 20260911T172216Z
```

Reference result:

- `759 passed`
- `GLOBAL_RELIABILITY_GATE: PASS`
- `PROTECTED_FILES_CHANGED: 0`
- `UNEXPECTED_DIFFERENCES_COUNT: 0`

## Audit the existing second-market run

```powershell
& $py .\run_evidence_provenance_readiness.py `
  --source-run .\second_market_pilot\FR_DOG_CAR_TRAVEL_ACCESSORIES\runs\20260912T230500Z
```

Expected historical result:

- `PROVENANCE_BLOCKED`
- blocker: `min_distinct_authors`
- explicit authors: 0
- explicit containers: 281
- source families: 3

This is expected. The old YouTube rows do not contain author identity and must
not be retroactively enriched.

## Future collection behavior

A future YouTube recollection can persist a one-way
`author_fingerprint_sha256` when the API exposes a stable public author channel
ID. The raw ID and display name are not stored.

Do not interpret the readiness status as Evidence, Decision, or Opportunity.
