# PHASE 4.6-B2 — Natural Collection + Query Plan Freeze

Plan: `PHASE4_6_B2_NATURAL_COLLECTION_QUERY_PLAN_V1`

Plan SHA-256: `996703cc9879914e8133a6badb51f06b0df222b15db2ff7080051f537caa0351`

Selected primary platforms:
- Hacker News
- GitHub
- Reddit

These three were selected only after the Phase 4.6-B1 static repository audit
established real implementation evidence, network code, callable code, and test
coverage for all three.

The primary query set is intentionally neutral:
`email`, `calendar`, `browser`, `music`, `shopping`, `maps`.

No demand-language keyword is permitted in the primary sampling path.

Each platform attempts each query once, requesting up to 30 records per query.
The raw ceiling is therefore 180 per platform and 540 total before eligibility
filtering and deduplication.

The primary sample contains 120 records. Selection is deterministic by SHA-256
over a canonical record key with a preregistered 60-record platform cap.

A lexical enrichment path is frozen now but disabled by default. It can be
activated only if the blinded human gold on the primary 120 contains fewer than
20 positive cases. Enrichment is capped at 60 records / 20 per platform and is
reported separately.

No collection is authorized by this freeze. The next step is to build and
offline-validate a runner against the exact collector interfaces and source
hashes before any network call.
