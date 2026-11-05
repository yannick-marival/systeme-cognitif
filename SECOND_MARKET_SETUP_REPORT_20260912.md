# Second Market Setup — FR_DOG_CAR_TRAVEL_ACCESSORIES

## Pilot

Declared five seeds:

1. `siège voiture chien`
2. `protection coffre chien`
3. `rampe voiture chien`
4. `barrière voiture chien`
5. `ceinture chien voiture`

The pilot configuration is isolated from the first market and uses France / FR with a one-year 2025-09-12 → 2026-09-12 window.

## Offline generalization preflight

Status: `NO_GO_PROFILE_REQUIRED`.

The current first-real-discovery implementation still contains first-market-specific assumptions:

- hard-coded first-market `MARKET_ID`;
- hard-coded `EXPECTED_SEEDS`;
- storage-specific community lexical classifier;
- home-organization-specific compositional vocabulary.

This is an architecture limitation, not a market verdict. No second-market data was collected or modified, and no network was used by the preflight.

## Correct next change

Before a truthful second-market engine run, market semantics must be externalized into a pre-registered declarative Market Profile, while the historical `20260911T172216Z` baseline remains unchanged. The discovery algorithm should consume the profile without product/retailer/candidate hard-coding.

The official second-market real triplet must still be produced from:

- Google Trends manual CSV conversion;
- official eBay Browse API exporter;
- official YouTube Data API exporter.

No web-search sidecar data should be injected into these imports.
