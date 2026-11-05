# Install — Semantic Shadow Phase 2 + Evidence Accumulation Layer

Target canonical project:

`C:\Users\travail\systeme-cognitif`

This patch is cumulative from the already validated second-market profile
v1.1.0 state. It includes the Semantic Shadow Phase 2 dependency because the
handoff states that Phase 2 had been prepared but was not yet guaranteed to be
integrated into the Windows canonical project.

## Safe integration

1. Back up the canonical project.
2. Inspect `git status` and untracked files first.
3. Do **not** read, copy, print, or replace `.env`.
4. Compare the patch files with local files before overwrite.
5. New files can be added directly.
6. `reliability/contracts.py` is additive relative to the validated snapshot;
   if local drift exists, merge the two additive validators instead of
   discarding newer work.
7. Do not replace historical real-data inputs or the baseline run
   `20260911T172216Z`.
8. Verify file SHA-256 values against `SHA256SUMS.txt`.
9. Run the full suite and the reliability gate.

Reference validation on the reconstructed snapshot:

```powershell
cd C:\Users\travail\systeme-cognitif
$py = 'C:\Users\travail\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $py -m pytest -q
& $py .\run_reliability_gate.py --baseline 20260911T172216Z
```

Expected reference results:

- `753 passed`
- `GLOBAL_RELIABILITY_GATE: PASS`
- `PROTECTED_FILES_CHANGED: 0`
- `UNEXPECTED_DIFFERENCES_COUNT: 0`

## Evidence Accumulation runner

The runner is offline and requires an existing semantic shadow run plus its
source discovery run:

```powershell
& $py .\run_evidence_accumulation.py `
  --semantic-run <path-to-semantic-shadow-run> `
  --source-run <path-to-source-run>
```

Optional deterministic contradiction sidecar:

```powershell
& $py .\run_evidence_accumulation.py `
  --semantic-run <path-to-semantic-shadow-run> `
  --source-run <path-to-source-run> `
  --contradictions <path-to-contradictions.json>
```

Do not interpret `INVESTIGATION_READY` as Evidence or an Opportunity. It only
permits an `InvestigationQuestionProposal`.
