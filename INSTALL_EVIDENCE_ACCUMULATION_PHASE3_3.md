# Install / operate Phase 3.3

Target project:

`C:\Users\travail\systeme-cognitif`

Phase 3.3 is cumulative over Phase 2 + Phase 3 + Phase 3.1 + Phase 3.2.

After extracting the cumulative ZIP over the project, run the full tests and Reliability
Gate. Then use the already PASSed Phase 3.2 collection run.

For the user's validated live run, the collection run id is:

`20260913T022918Z`

## Review only

```powershell
$py = 'C:\Users\travail\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
$run = '.\controlled_recollection_runs\FR_DOG_CAR_TRAVEL_ACCESSORIES\20260913T022918Z'
& $py .\run_controlled_evidence_promotion.py review --collection-run $run
```

This prints `REVIEW_PACKET=<path>` and does not mutate canonical data.

## Explicit promotion

Run only after reviewing the packet path printed above:

```powershell
& $py .\run_controlled_evidence_promotion.py promote `
  --review-packet '<REVIEW_PACKET path>' `
  --confirm-promotion
```

A successful command ends with:

`PROMOTED_CANONICAL_COMMUNITY_IMPORT`

The promotion run stores `community_before.json` and `promotion_manifest.json`.

## Windows note — Phase 3.3.1

If Phase 3.3 produced six `WinError 206` failures in
`tests/test_controlled_evidence_promotion.py`, install the Phase 3.3.1 cumulative patch
and rerun the full suite. The correction only shortens synthetic pytest fixture paths;
no promotion is performed during installation or testing.
