# Install — Evidence Accumulation Phase 3.2 cumulative patch

Canonical target:

`C:\Users\travail\systeme-cognitif`

This package is cumulative from the validated second-market profile v1.1.0
base. It contains Semantic Shadow Phase 2, Evidence Accumulation Phase 3,
Phase 3.1 Provenance Readiness, and Phase 3.2 Controlled Recollection.

## Integration safety

- Back up the canonical project first.
- Do not print, copy, or replace `.env`.
- Do not overwrite the historical second-market run or canonical import files.
- The Phase 3.2 runner writes only under `controlled_recollection_runs/`.
- `community.json` is hash-guarded during candidate collection and exit control.
- There is no automatic promotion command in this patch.

## Validate the installation

```powershell
cd C:\Users\travail\systeme-cognitif
$py = 'C:\Users\travail\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $py -m pytest -q
& $py .\run_reliability_gate.py --baseline 20260911T172216Z
```

Reference result for this package:

- `764 passed`
- `GLOBAL_RELIABILITY_GATE = PASS`
- `PROTECTED_FILES_CHANGED = 0`
- `UNEXPECTED_DIFFERENCES_COUNT = 0`
- `NETWORK_USED = false`
- `CREDENTIAL_ACCESS = false`

## Run the controlled recollection locally

The real collection is intentionally not executed during offline patch
validation. It requires the local `YOUTUBE_API_KEY` already configured on the
canonical machine and an explicit network confirmation.

```powershell
cd C:\Users\travail\systeme-cognitif
$py = 'C:\Users\travail\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
$run = Get-Date -Format 'yyyyMMddTHHmmssZ'
& $py .\run_controlled_evidence_recollection.py collect --confirm-network --run-id $run
& $py .\run_controlled_evidence_recollection.py exit-control --collection-run ".\controlled_recollection_runs\FR_DOG_CAR_TRAVEL_ACCESSORIES\$run"
```

Default network bounds are 5 videos per seed query, one comment page per video,
and replies disabled. The exit control never promotes the candidate.

## Required exit status

Continue only if the exit artifact says:

`PASS_ADMISSIBLE_FOR_EXPLICIT_PROMOTION_REVIEW`

and its Provenance Readiness says:

`PROVENANCE_CAPABLE`

A PASS is technical/provenance admissibility only. It is not Evidence, is not
`INVESTIGATION_READY`, and does not create any Decision or OpportunityCandidate.
