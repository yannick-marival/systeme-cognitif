# Second Market Collection & Profiled Discovery Readiness — 2026-09-12

## Market

- Market ID: `FR_DOG_CAR_TRAVEL_ACCESSORIES`
- Territory: France (`FR`)
- Collection families: `SEARCH_TREND`, `MARKETPLACE_COMMERCE`, `COMMUNITY_CONVERSATION`
- Marketplace temporal mode: `CROSS_SECTIONAL_ONLY`

## What is implemented

The second market now has an isolated collection controller and a profile-aware discovery runner. The historical first-market runner and baseline remain untouched.

New runtime path:

`declared market profile -> isolated real exports -> strict real-data validation -> fresh in-memory Kernel/OpportunityEngine -> profiled demand extraction -> profiled compositional extraction -> same-listing comparisons -> bounded POSITIONING_GAP candidates -> UNKNOWN claims only`

No discovery result can directly create Evidence, a Kernel Decision, an OpportunityCandidate, a TEST_READY state, publication, or spend.

## Validation

- Full pytest: **690 passed**
- Global Reliability Gate: **PASS**
- Source integrity: **PASS**
- Discovery regression: **PASS**
- Compositional regression: **PASS**
- Triage regression: **PASS_STATIC_BASELINE**
- Investigation contract: **PASS**
- Determinism: **PASS**
- Protected historical files changed: **0**
- Unexpected semantic differences: **0**
- Reliability replay network used: **NO**
- Credential access by reliability replay: **NO**

A generalization defect in the generic readiness message was also corrected: Google Trends manual-action dates are now derived from the declared `MarketPilot` rather than the first-market hard-coded dates. The first-market default behavior is unchanged.

## Positive-path discovery test

A synthetic, test-only second-market triplet was replayed through the profiled discovery runner. It verified that the new runner can reach bounded candidates while retaining the safety contracts:

- observations: 45
- search rows: 30
- community rows: 5
- marketplace rows: 10
- demand signals: 9
- demand configurations: 4
- listing configurations: 5
- comparisons: 4
- POSITIONING_GAP candidates: 4
- Claims: 12, all `UNKNOWN`
- Evidence: 0
- Decisions: 0
- OpportunityCandidates: 0

These are fixture results only and make no market claim.

## Real collection status

Current status is **INCOMPLETE**:

- Google Trends: manual CSV not yet imported
- eBay: export not yet available
- YouTube: export not yet available
- missing credentials reported by the local project: **NONE**
- `READY_FOR_REAL_RUN`: **NO**

Live eBay and YouTube collection were attempted from the present execution environment using the official exporters. Both were blocked at the network layer:

- eBay: `EBAY_NETWORK_ERROR: request failed`
- YouTube: `YOUTUBE_NETWORK_ERROR: request failed`

No synthetic or substitute records were written into the real second-market import directory.

## Google Trends frozen manual import

The required comparison is frozen as:

1. `siège voiture chien`
2. `protection coffre chien`
3. `rampe voiture chien`
4. `barrière voiture chien`
5. `ceinture chien voiture`

France, Web Search, `2025-09-12` through `2026-09-12`, all five terms in the same comparison. Reference query: `rampe voiture chien`. Series ID: `FR_DOG_CAR_TRAVEL_ACCESSORIES_20260912`.

Google Trends remains a normalized `DEMAND_PROXY`, never search volume, sales, or market size.

## Exact next execution path

Run locally from the project root where the existing `.env` already remains private:

```powershell
python .\run_second_market_collection.py ebay --confirm-network --limit 50 --pages-per-topic 1
python .\run_second_market_collection.py youtube --confirm-network --videos-per-query 10 --comment-pages-per-video 1 --no-replies
```

Then export the frozen Google Trends comparison as described in `second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/GOOGLE_TRENDS_MANUAL_EXPORT.md`, convert it, and run:

```powershell
python .\run_second_market_collection.py validate
python .\run_second_market_discovery.py --confirm-profiled-discovery
```

Discovery must not run until validation reports `READY_FOR_REAL_RUN: YES`.

## Safety outcome

The software side of this stage is complete. The only remaining blockers are the three real second-market source exports. No market result has been fabricated to bypass those inputs.
