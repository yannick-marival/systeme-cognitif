REAL_DATA_GATE: BLOCKED
MARKET: FR_HOME_ORGANIZATION_SMALL_SPACES — observation territory only; no product or opportunity has been presupposed
TERRITORY: France (geo FR)
DOMAIN: Maison / organisation / rangement pour petits espaces
DATA_PERIOD: 2025-09-09 → 2026-09-09
BASELINE: 2025-09-09 → 2026-06-09
MEDIUM: 2026-06-10 → 2026-08-12
SHORT: 2026-08-13 → 2026-09-09
SEARCH_TREND: MISSING
MARKETPLACE_COMMERCE: MISSING
COMMUNITY_CONVERSATION: MISSING
OBSERVATIONS: 0
DEMAND_SIGNALS: 0
SUPPLY_SIGNALS: 0
TREND_CANDIDATES: 0
DEMAND_GAPS: 0
QUALITY_GAPS: 0
POSITIONING_GAPS: 0
TIMING_GAPS: 0
CLAIMS_SUPPORTED: 0
CLAIMS_UNKNOWN: 0
CLAIMS_REFUTED: 0
ADAPTIVE_RESEARCH_RUNS: 0
FULFILLMENT_HYPOTHESES: 0
SECOND_ORDER_HYPOTHESES: 0
DROP: 0
INVESTIGATE: 0
TEST_READY: 0
SELECTED_OPPORTUNITY: NONE
KNOWN_LIMITATIONS: No authorized real export is present. The historic `memory/` files are legacy/fixture or unclassified data and are excluded from this run.
DATA_MISSING: SEARCH_TREND, MARKETPLACE_COMMERCE and COMMUNITY_CONVERSATION exports, all explicitly classified LIVE or IMPORTED_REAL and compatible with the declared pilot.
PRODUCTION_SPEND: NONE
PRODUCTION_PUBLICATION: NONE
NEXT_HUMAN_ACTION: Follow `opportunity_imports/README.md` to prepare the three authorized exports, then run `run_real_data_imports.py validate`. No product, supplier, score, trend verdict or expected result is required.

## Required datasets and minimum contract

Every row must satisfy the JSON contract in `opportunity_imports/README.md`:

```text
locator
content
captured_at (ISO-8601)
data_classification = LIVE or IMPORTED_REAL
```

Useful optional fields are `published_at`, `publisher`, `origin`, `platform`,
`provenance`, and `primary_authenticated`. A source/API/manual export is
acceptable only when the operator is authorized to use it and its terms are
respected. No authentication, anti-bot control, paywall or access restriction
may be bypassed.

### SEARCH_TREND

Provide an authorized export or public snapshot containing at least two
comparable measurements per topic/territory. Each observable metric needs:

```text
value, unit, period {start, end}, method, directness = DEMAND_PROXY or DIRECT
```

The export must state the market/territory, source, query or topic, and the
configured baseline/medium/short windows. There is no hard-coded 7/30/90-day
rule; the periods must be meaningful and comparable for the chosen source.

### MARKETPLACE_COMMERCE

Provide an authorized export or public snapshot of observable offers for the
same territory and period: listing locator/content, timestamp, visible price
where available, availability, visible seller/listing identity, variant or
feature information, delivery timing and observable review text where allowed.
Label every metric as `DIRECT` or `SUPPLY_PROXY`. Do not supply or infer sales,
stock volume, revenue or market-wide supply volume when those values are not
observable.

### COMMUNITY_CONVERSATION

Provide an authorized public/manual export of individual, relevant messages for
the same territory and period: locator, original text, timestamp, publisher or
community and origin where known. Preserve each message individually so copied
posts, bots and repetitions cannot be mistaken for independent consumers.
Avoid personal data not necessary for the investigation.

## Import procedure once data exists

Save the exports, for example, as:

```text
opportunity_imports/search.json
opportunity_imports/marketplace.json
opportunity_imports/community.json
```

Then run the import-only command:

```powershell
& 'C:\Users\travail\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' `
  run_opportunity_engine.py `
  --kernel-journal .\opportunity_data\kernel-journal.json `
  --search-export .\opportunity_imports\search.json `
  --marketplace-export .\opportunity_imports\marketplace.json `
  --community-export .\opportunity_imports\community.json
```

That command imports only Source and Observation records. The next real cycle
may then create Signals, GapCandidates, Questions and Claims. It must still
stop before any purchase, advertisement, publication or other commercial
action.
