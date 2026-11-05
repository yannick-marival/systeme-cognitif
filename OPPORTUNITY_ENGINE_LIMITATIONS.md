# Opportunity Engine limitations

- There is no connected live-data provider in the new Opportunity Engine. The
  initial operational route is an authorized API/manual export/public snapshot
  import. No collector is silently invoked by `run_opportunity_engine.py`.
- Search interest, listing counts, seller counts, availability, reviews and
  text messages are observations or proxies, not sales, demand volume, supply
  volume or consumer population estimates.
- eBay `created_listing_count` records are **cross-sectional listing-age buckets** from one current Browse API sample. They are subject to survivorship and ranking/top-K bias, are not historical supply snapshots, and are explicitly ineligible for temporal velocity or `TIMING_GAP` calculations.
- Re-importing the exact same authorised capture is idempotent at the sensor→Kernel boundary. Existing Source/Observation identifiers are reused and no duplicate journal events are appended. New captures are still append-only.
- Semantic intent and second-order demand mapping are proposals. The system
  preserves the original text and does not make an LLM an epistemic authority.
- A GapCandidate is not proof that an opportunity exists. It can be false
  because of narrow scope, incompatible windows, temporary availability,
  copied content, poor taxonomy or missing supply data.
- Independence requires a positive, persisted justification in the Kernel;
  different domains, platforms, authors and origins are insufficient.
- The MVP provides timing, quality and positioning candidate helpers. A
  demand-level comparison must be represented only after a domain-specific,
  explicit normalization basis has been declared.
- No supplier discovery, price, MOQ, shipping, tax, fees, conversion rate or
  sales figure is fabricated. Missing inputs yield `UNKNOWN` or
  `MARGIN_UNKNOWN`.
- No API endpoint or dashboard has been migrated yet. The legacy API and
  dashboard are historic paths and do not expose this new application layer.
- No real e-commerce case, live commercial test, spend, order, listing or ad
  has been run in this repository at this stage.
