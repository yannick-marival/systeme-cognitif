# Synthetic second-market imports (FR_DOG_CAR_TRAVEL_ACCESSORIES)

Synthetic `search.json`, `marketplace.json` and `community.json`, generated once from the
contract builders in `tests/test_profiled_second_market_discovery.py`
(`_search_rows`, `_marketplace_rows`, `_community_rows`). No real data: record IDs, channels,
sellers and texts are invented contract values (`"source": "contract export"`).

They replace `second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/*.json`
(git-ignored, lost on 2026-11-21, see `docs/incident-2026-11-21.md`) as raw material for
`tests/test_controlled_evidence_promotion.py` and `tests/test_controlled_evidence_recollection.py`.
