# SECOND MARKET — PROFILE v1.1.0 FROZEN INPUT COMPARISON

**Market:** `FR_DOG_CAR_TRAVEL_ACCESSORIES`  
**Profile ID:** `FR_DOG_CAR_TRAVEL_ACCESSORIES_PROFILE`  
**Baseline profile:** `1.0.0`  
**Candidate profile:** `1.1.0`  
**Old run:** `second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/runs/20260912T203033Z`  
**New frozen-input run:** `second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/runs/20260912T230500Z`

## Verdict

**PROFILE_COVERAGE_FIX_VERDICT: PASS_CONSERVATIVE_COVERAGE_IMPROVEMENT**

The v1.1.0 profile fixes the demonstrated language-coverage failure without changing the Kernel, Trends thresholds, eBay inference rules, candidate gates, truth states, or commercial gates. The second-market CLI wrapper now selects v1.1.0 by default while keeping `--market-profile` available for explicit rollback/replay of v1.0.0. On the exact same three real inputs, v1.0.0 produced no DemandSignals; v1.1.0 produced three source-traceable `RECURRING_COMPLAINT` proposals from three real YouTube comments. Manual bounded review classified all three as `VALID_MATCH`, with zero false positives among the newly emitted real signals.

This is not a commercial finding. No GapCandidate, Evidence, Decision, OpportunityCandidate, business evaluation, experiment plan, publication, spend, or external action was created.

## Frozen input integrity

- `INPUT_HASH_SEARCH`: `D2605825CDE253AD44BBCA024509EA868A644D540E877D57CB55D1020D7B86FB`
- `INPUT_HASH_MARKETPLACE`: `355362ABC21C5EB1B20F474BC889A6773FCE029C294143CF25714FC967CA29B9`
- `INPUT_HASH_COMMUNITY`: `0A38653C2954AC924A99B96BFDFE85B269AA6B3A79F97DD4F7B9B2A4EEB47DAE`

The hashes are identical to the v1.0.0 run. The new run recorded `network_access = NONE` and `credential_io = NOT_PERFORMED`.

## Profile version integrity

- `PROFILE_V1_0_SHA256`: `010D35C0FE39EAF7471E339ED0C2599AD67D428643A5FD7BA1FAC2199C2EFF63`
- `PROFILE_V1_1_SHA256`: `9D882E47F4A17385ECCF4A53861F01CF95591A0703433E2C8E524B52D356DD63`
- v1.0.0 remains byte-identical and is still stored at `market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES.json`.
- v1.1.0 is explicit and separate at `market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES_v1.1.0.json`.

## Declarative changes only

### Rules added: 3

1. `DOG_CAR_EN_MOBILITY_ACCESS` → `RECURRING_COMPLAINT`
   - English inability/access/lifting pain around a dog and vehicle.
   - Recurrence explicitly remains unproven.
2. `DOG_CAR_EN_USE_FAILURE` → `RECURRING_COMPLAINT`
   - English slipping or lifting-related use pain in declared market context.
   - Recurrence explicitly remains unproven.
3. `DOG_CAR_EN_FEATURE_DEFICIT` → `FEATURE_REQUEST`
   - English missing/desired adjustability or traction features.

### Context terms added: 15

`dog`, `dogs`, `puppy`, `puppies`, `vehicle`, `vehicles`, `truck`, `trucks`, `suv`, `dog ramp`, `pet ramp`, `into the car`, `in the car`, `out of the car`, `getting into the car`.

Bare `car` and bare `ramp` were deliberately **not** added to the context gate. The current gate is substring-based; avoiding those bare terms prevents obvious false context such as `carpet` or an unrelated construction ramp. Their English forms are still available in the compositional layer, whose literal matcher is boundary-aware.

### Component variants added: 25

English variants were added only to existing concepts relevant to the audit: `CAR`, `RAMP`, `MAT`, `NON_SLIP`, `WATERPROOF`, `ADJUSTABLE`, `LARGE_DOG`, `SENIOR_DOG`, and `PUPPY`.

No new component concept, truth state, signal type, threshold, or imperative dog-specific engine branch was introduced. The only existing-code modification is the market-specific runner default path so subsequent second-market runs use the reviewed v1.1.0 profile unless an explicit profile path is supplied.

## Regression tests

A new file `tests/test_second_market_profile_v1_1.py` adds 7 tests covering:

- v1.0.0 byte preservation;
- explicit v1.1.0 versioning;
- paraphrased English mobility/access pain;
- paraphrased slipping and feature-deficit language;
- negative cases for construction ramps, generic cars, generic product praise, carpet, and unrelated adjustable platforms;
- source span and SHA-256 traceability in English compositional extraction;
- preservation of existing v1.0.0 French behavior.

Final suite result: **701 passed**.

## Reliability

Final post-run reliability result:

- `GLOBAL_RELIABILITY_GATE = PASS`
- `PROTECTED_FILES_CHANGED = 0`
- `UNEXPECTED_DIFFERENCES_COUNT = 0`
- `NETWORK_USED = false`
- `CREDENTIAL_ACCESS = false`
- `DISCOVERY_REGRESSION = PASS`
- `COMPOSITIONAL_REGRESSION = PASS`
- `KERNEL_CONTRACT = PASS`

## v1.0.0 vs v1.1.0

| Metric | v1.0.0 | v1.1.0 |
|---|---:|---:|
| Observations | 616 | 616 |
| Search rows | 265 | 265 |
| Community rows | 99 | 99 |
| Marketplace rows | 252 | 252 |
| Community rows emitting a persisted demand proposal | 0 | 3 |
| DemandSignals | 0 | 3 |
| DemandSignals — `RECURRING_COMPLAINT` | 0 | 3 |
| Demand configurations | 0 | 3 |
| Extracted configurations | 0 | 2 |
| Insufficient configurations | 0 | 1 |
| Compositional comparisons | 0 | 100 |
| `FULL_CONFIGURATION_VISIBLE` | 0 | 73 |
| `GENERIC_TRAIT_ONLY_VISIBLE` | 0 | 27 |
| Raw positioning GapCandidates | 0 | 0 |
| Claims | 0 | 0 |
| Evidence | 0 | 0 |
| Decisions | 0 | 0 |
| OpportunityCandidates | 0 | 0 |

Google Trends remained unchanged and produced zero `SEARCH_ACCELERATION` signals under the frozen rule.

## Bounded review of the three new real signals

### 1. `dms_86f043767e0c4ef9aabf06789cdd6e8f`

- `SOURCE_RECORD_ID`: `youtube-comment:Ugyn_aagzR-3MmWGNLl4AaABAg`
- `SIGNAL_TYPE`: `RECURRING_COMPLAINT`
- `MATCHED_RULE_ID`: `DOG_CAR_EN_MOBILITY_ACCESS`
- `MATCHED_SOURCE_SPAN`: `have to pick Thor up to get him in the truck`
- `PROFILE_COMPONENTS`: `CAR` (from `truck`)
- `CONFIGURATION_STATUS`: `INSUFFICIENT_CONFIGURATION`
- `REVIEW`: `VALID_MATCH`
- Reason: direct lifting/access burden into a truck; the signal is valid as a problem proposal, but the closed vocabulary yields only one required configuration key, so comparison is correctly blocked.

### 2. `dms_0258703b97c340e799dbf201a3863c41`

- `SOURCE_RECORD_ID`: `youtube-comment:UgwhYhp2yLh62Y9QD2p4AaABAg`
- `SIGNAL_TYPE`: `RECURRING_COMPLAINT`
- `MATCHED_RULE_ID`: `DOG_CAR_EN_USE_FAILURE`
- `MATCHED_SOURCE_SPAN`: `issues lifting`
- `PROFILE_COMPONENTS`: `RAMP`, `CAR`
- `CONFIGURATION_STATUS`: `EXTRACTED`
- `REVIEW`: `VALID_MATCH`
- Reason: explicit lifting burden in truck context plus a directly mentioned ramp.

### 3. `dms_2bbd0238f2254591bbc05204e6b2a3da`

- `SOURCE_RECORD_ID`: `youtube-comment:UgzW878iPcs9WC_qs2N4AaABAg`
- `SIGNAL_TYPE`: `RECURRING_COMPLAINT`
- `MATCHED_RULE_ID`: `DOG_CAR_EN_MOBILITY_ACCESS`
- `MATCHED_SOURCE_SPAN`: `couldn't get in the car`
- `PROFILE_COMPONENTS`: `RAMP`, `NON_SLIP`, `CAR`
- `CONFIGURATION_STATUS`: `EXTRACTED`
- `REVIEW`: `VALID_MATCH`
- Reason: explicit inability to enter the car independently; the same observation also contains a ramp and traction/grip language. Only one `RECURRING_COMPLAINT` proposal is persisted for that observation because the classifier prevents duplicate same-type proposals.

### Review counts

- `VALID_MATCH`: **3**
- `QUESTIONABLE_MATCH`: **0**
- `FALSE_POSITIVE`: **0**

## Interpretation

The fix achieved the intended target: the second-market detector is no longer blind to all real community demand/problem language. It did so conservatively: only three of 99 community observations became persisted demand proposals, and all three survive bounded manual review.

The downstream result is equally important: **zero GapCandidates**. Once the two usable demand configurations were compared against the 244 real eBay listing configurations, the returned cross-sectional sample visibly covered the relevant configurations often enough that no positioning gap was proposed. This is a legitimate result, not a failure to force an opportunity.

## Required final fields

```text
PROFILE_V1_0_SHA256: 010D35C0FE39EAF7471E339ED0C2599AD67D428643A5FD7BA1FAC2199C2EFF63
PROFILE_V1_1_SHA256: 9D882E47F4A17385ECCF4A53861F01CF95591A0703433E2C8E524B52D356DD63

FILES_CHANGED:
- ADD market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES_v1.1.0.json
- ADD tests/test_second_market_profile_v1_1.py
- MODIFY run_second_market_discovery.py (default profile path only)
- ADD SECOND_MARKET_DEMAND_DETECTION_AUDIT.md
- ADD SECOND_MARKET_PROFILE_V1_1_COMPARISON.md
- ADD second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/runs/20260912T230500Z/*

RULES_ADDED: 3
CONTEXT_TERMS_ADDED: 15
COMPONENT_VARIANTS_ADDED: 25
TESTS_ADDED: 7

PYTEST_RESULT: PASS — 701 passed
GLOBAL_RELIABILITY_GATE: PASS
PROTECTED_FILES_CHANGED: 0
UNEXPECTED_DIFFERENCES_COUNT: 0

INPUT_HASH_SEARCH: D2605825CDE253AD44BBCA024509EA868A644D540E877D57CB55D1020D7B86FB
INPUT_HASH_MARKETPLACE: 355362ABC21C5EB1B20F474BC889A6773FCE029C294143CF25714FC967CA29B9
INPUT_HASH_COMMUNITY: 0A38653C2954AC924A99B96BFDFE85B269AA6B3A79F97DD4F7B9B2A4EEB47DAE

OLD_RUN_PATH: second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/runs/20260912T203033Z
NEW_RUN_PATH: second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/runs/20260912T230500Z

V1_0_COMMUNITY_MATCH_COUNT: 0
V1_1_COMMUNITY_MATCH_COUNT: 3

V1_0_DEMAND_SIGNALS: 0
V1_1_DEMAND_SIGNALS: 3

V1_0_DEMAND_CONFIGURATIONS: 0
V1_1_DEMAND_CONFIGURATIONS: 3

V1_0_RAW_GAP_CANDIDATES: 0
V1_1_RAW_GAP_CANDIDATES: 0

NEW_SIGNAL_REVIEW_COUNTS: VALID_MATCH=3, QUESTIONABLE_MATCH=0, FALSE_POSITIVE=0
FALSE_POSITIVE_COUNT: 0

EVIDENCE_CREATED: 0
DECISIONS_CREATED: 0
OPPORTUNITY_CANDIDATES_CREATED: 0

PROFILE_COVERAGE_FIX_VERDICT: PASS_CONSERVATIVE_COVERAGE_IMPROVEMENT
```

## Known limitations

1. The new coverage remains regex-based and therefore incomplete; it is deliberately conservative rather than exhaustive.
2. YouTube comments are not independent buyers and one source may represent commentary, advice, or creator-community interaction rather than purchase demand.
3. One of the three new signals remains `INSUFFICIENT_CONFIGURATION`, correctly preventing supply comparison.
4. The 244 eBay listings are a returned cross-sectional/top-K sample. `FULL_CONFIGURATION_VISIBLE` is not a market-share or market-wide availability claim.
5. Google Trends is still a normalized demand proxy, not search volume or sales volume.
6. No result from this phase establishes `SUPPORTED` demand, market opportunity, or commercial readiness.
7. The longer-term scalable fix remains a source-bound semantic proposal layer with exact-span/provenance validation, instead of indefinitely expanding hand-written regexes.
