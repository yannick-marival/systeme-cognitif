# PHASE 4.4.5 — Fresh Unseen Holdout V2 Freeze

Suite: `PHASE4_4_5_UNSEEN_HOLDOUT_V2`

Fixture SHA-256: `9f4de3c9773e50dcebb8f7e77c977145dd63da255c7f8887419ca8128bbeaf66`

Scientific role: **fresh unseen holdout**.

This suite is frozen only after:
- ontology/demand decoupling;
- attribution hardening;
- 20/20 targeted attribution regression;
- 58/58 hardened controlled replay.

Composition:
- 40 cases;
- 20 PROPOSAL / 20 NO_PROPOSAL;
- 10 domains not used by the prior Phase 4.4.3 cross-domain holdout;
- 4 cases per domain, balanced 2 positive / 2 negative;
- author-owned demand, third-party attribution, active search, capability
  questions, descriptive statements, information questions, advice,
  listings, promotions, and metric-only controls.

Strict abstention-reason scoring is limited to the predefined surface controls:
2 METRIC_ONLY, 2 LISTING_ONLY, 2 PROMOTIONAL.

Signal subtype remains diagnostic only.

No provider execution is authorized by this freeze.
