# Google Trends manual export — FR_DOG_CAR_TRAVEL_ACCESSORIES

This is the only manual input still required by the second-market collector.
It is not an instruction to scrape or call undocumented endpoints.

## Frozen comparison

- Geography: France (`FR`)
- Period: `2025-09-12` → `2026-09-12`
- Search type: Web Search
- Category: All categories
- Comparison terms, in one common five-term comparison:
  1. `siège voiture chien`
  2. `protection coffre chien`
  3. `rampe voiture chien`
  4. `barrière voiture chien`
  5. `ceinture chien voiture`
- Declared reference query for import: `rampe voiture chien`
- Series ID: `FR_DOG_CAR_TRAVEL_ACCESSORIES_20260912`

Export **Interest over time** as CSV from Google Trends. Do not rescale, fill,
interpolate, translate, or edit the numeric series.

Then run locally from the project root:

```powershell
python .\run_second_market_collection.py trends `
  --csv "C:\path\to\multiTimeline.csv" `
  --series-id FR_DOG_CAR_TRAVEL_ACCESSORIES_20260912 `
  --reference-query "rampe voiture chien"
```

The converter preserves the normalized 0–100 index as a `DEMAND_PROXY`; it is
never treated as search volume, sales, or market size.
