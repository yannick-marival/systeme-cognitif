# PHASE 4.4.4-E — Attribution Regression Freeze

Suite: `PHASE4_4_4_E_ATTRIBUTION_REGRESSION_V1`

Fixture SHA-256: `572146ba70c43c11da292653c30a5fb06f4c49d15ce43006a6079ecefc801b88`

Scientific role: **targeted regression, not holdout**.

This suite is frozen after observing one controlled-replay false positive:

`Julie voudrait une vue calendrier pour ses tâches.`

The failure was author attribution: the text explicitly expresses Julie's
preference, not the current author's own demand.

The suite contains 10 contrastive pairs / 20 cases:

- 10 author-attributed positives
- 10 third-person/reported-speech negatives
- one mixed case where the author separately expresses their own demand

Only `PROPOSAL` / `NO_PROPOSAL` is a strict gate. Signal subtype and descriptive
abstention reason are diagnostic only.

No provider prompt or production adapter is modified in this freeze.
