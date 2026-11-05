# PHASE 4.4.2-C — FROZEN LIVE REGRESSION

Protocol: `PHASE4_4_2_REGRESSION_LIVE_V1`

Purpose: test only the explicit-demand decision boundary after the Phase 4.4.2
provider hardening.

## Frozen input

The runner consumes exactly the 22-case fixture whose SHA-256 is:

`16a2d90fc93d8c9f9023481e758493a5e6a5aa20dc1fe3d13b9e706dd3d2e391`

The expected labels are never inserted into the provider-visible prompt.

## Scored gates

- 0 provider errors
- 22/22 decision matches
- 10/10 positive signal types compatible
- 10/10 positive exact spans remain source-bound
- both historical true positives remain PROPOSAL
- historical cage-recommendation false positive becomes NO_PROPOSAL
- METRIC_ONLY / LISTING_ONLY / PROMOTIONAL controls retain their specific reason
- authority guard hashes unchanged

Ontology component/relation mapping is intentionally not scored in this phase.

## Budget

Exactly 22 provider requests maximum.

- max input characters: 100,000
- max output characters: 50,000
- max total tokens: 40,000
- max estimated cost: USD 0.015

## Mandatory stop

Even a perfect regression does not authorize Batch100 or full corpus.
The next required phase is an unseen Phase 4.4.3 holdout to test
generalization and prompt overfitting.
