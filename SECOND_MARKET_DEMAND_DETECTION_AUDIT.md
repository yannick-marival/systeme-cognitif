# SECOND MARKET — DEMAND DETECTION AUDIT

**Mode:** read-only audit of the uploaded local project snapshot  
**Market:** `FR_DOG_CAR_TRAVEL_ACCESSORIES`  
**Profile:** `FR_DOG_CAR_TRAVEL_ACCESSORIES_PROFILE` v`1.0.0`  
**Audited run:** `second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/runs/20260912T203033Z`  
**Code/data modified:** **NO**

## Executive verdict

**AUDIT_STATUS: COMPLETE**  
**PRIMARY_DIAGNOSIS: PROFILE_COVERAGE_FAILURE**

The zero-demand result is **not** evidence that the market has no demand. All 265 Google Trends observations and all 99 YouTube observations reached the demand-side code path. The search path evaluated all five declared series and rejected them under the pre-registered short-window acceleration rule. The community path examined all 99 comments, but **none of the nine declared signal rules matched even once**.

This is not a source-routing failure and no active first-market storage hardcode was found in the profiled demand path. The decisive failure is that the v1.0.0 declarative profile does not cover the language/forms actually present in the real YouTube sample. In particular, the sample contains many English user comments expressing mobility constraints, slipping/grip problems, lifting burden, or missing product features, while the profile's context and demand-pattern vocabulary is almost entirely narrow French lexical regex.

A second source-quality limitation amplifies this: many collected comments are promotional/affiliate material, and the `relevance_language = fr` provenance field is not a content-language guarantee. This is a collection-quality issue, but it is not a routing failure.

## 1. Input integrity

The three real exports in the uploaded snapshot match the hashes reported for the run:

- `search.json`: `d2605825cde253ad44bbca024509ea868a644d540e877d57cb55d1020d7b86fb`
- `marketplace.json`: `355362abc21c5eb1b20f474bc889a6773fce029c294143cf25714fc967ca29b9`
- `community.json`: `0a38653c2954ac924a99b96bfdfe85b269aa6b3a79f97dd4f7b9b2a4eeb47dae`

No network call, credential read, run rewrite, baseline update, or project-file modification was performed by this audit.

## 2. Observation routing

| Family | Observations | Demand-side treatment |
|---|---:|---|
| `SEARCH_TREND` | 265 | All 265 grouped into five declared time series and analyzed |
| `COMMUNITY_CONVERSATION` | 99 | All 99 passed to `classify_community_text()` |
| `MARKETPLACE_COMMERCE` | 252 | Supply-side only by architecture; not a demand source |
| **TOTAL** | **616** | **364 demand-routed observations + 252 supply-only observations** |

**DEMAND_ELIGIBLE_OBSERVATIONS: 364**

There is therefore **no SOURCE_ROUTING_FAILURE**. Search and community data reached the intended demand mechanisms.

## 3. Demand funnel

### Search funnel

`265 weekly observations`  
→ `5 declared query series`  
→ `5 short-window rule evaluations`  
→ `0 SEARCH_ACCELERATION proposals`

Every series had at least four SHORT points. All five failed because final acceleration was not positive; two also had non-positive final velocity; two were zero-dense in the SHORT window.

### Community funnel

`99 YouTube observations`  
→ `99 classifier calls`  
→ `54 rows with declared textual context visible`  
→ `0 rows matching any declared signal regex`  
→ `0 persisted proposals`  
→ `0 non-persisted proposals`

The remaining **45** comments failed the profile's content-context gate before any signal could be proposed.

### Combined

**PROFILE_MATCHES: 0 signal-rule matches**  
**SIGNAL_CANDIDATES_BEFORE_FILTERS: 5 search-series rule candidates; 0 community signal-rule candidates**  
**SIGNAL_CANDIDATES_AFTER_FILTERS: 0**  
**FINAL_DEMAND_SIGNALS: 0**

Important nuance: although signal-rule matches are zero, an independent literal scan using the **compositional vocabulary from the same profile** finds at least one declared component in **51/99** community rows. Of these, 47 contain at least one non-optional profile component, 36 contain a required component, and 19 contain a declared constraint. Thus the sample is not semantically empty; the bottleneck occurs specifically at the demand-language classification layer.

## 4. Rejection histogram

Community reasons are mutually exclusive here because no signal regex matched at all:

- `NO_DECLARED_CONTEXT_VISIBLE`: **45 observations**
- `CONTEXT_VISIBLE_BUT_NO_SIGNAL_PATTERN`: **54 observations**

Search reasons are series-level and multi-label:

- `SHORT_FINAL_ACCELERATION_NOT_POSITIVE`: **5/5 series**
- `SHORT_FINAL_VELOCITY_NOT_POSITIVE`: **2/5 series**
- `SHORT_ZERO_DENSE`: **2/5 series**
- `SHORT_LOW_AMPLITUDE`: **0/5 series**
- `SHORT_INSUFFICIENT_WEEKLY_POINTS`: **0/5 series**

## 5. Google Trends audit

Google Trends is **used by the detector**. It was not ignored.

| Query | Points | Min | Max | Mean | Median | Non-zero | Zero % | SHORT values | Final velocity | Final acceleration | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|
| siège voiture chien | 53 | 0 | 72 | 2.25 | 0 | 4 | 92.45% | 0, 4, 20, 23 | +0.4286/day | -1.8571/day² | rejected |
| protection coffre chien | 53 | 0 | 94 | 5.87 | 0 | 6 | 88.68% | 0, 6, 33, 34 | +0.1429/day | -3.7143/day² | rejected |
| rampe voiture chien | 53 | 0 | 66 | 4.64 | 0 | 6 | 88.68% | 0, 5, 28, 25 | -0.4286/day | -3.7143/day² | rejected |
| barrière voiture chien | 53 | 0 | 6 | 0.11 | 0 | 1 | 98.11% | 0, 0, 6, 0 | -0.8571/day | -1.7143/day² | rejected |
| ceinture chien voiture | 53 | 0 | 100 | 5.09 | 0 | 5 | 90.57% | 0, 0, 18, 22 | +0.5714/day | -2.0000/day² | rejected |

First/last non-zero examples:

- siège: first `2026-03-29=72`; last `2026-09-06=23`
- protection coffre: first `2025-10-19=66`; last `2026-09-06=34`
- rampe: first `2025-10-19=62`; last `2026-09-06=25`
- barrière: only `2026-08-30=6`
- ceinture: first `2026-02-22=67`; last `2026-09-06=22`

**GOOGLE_TRENDS_USED_BY_DETECTOR: YES**  
**GOOGLE_TRENDS_MATCH_COUNT: 0 accepted SEARCH_ACCELERATION signals**  
**GOOGLE_TRENDS_REJECTION_COUNT: 5/5 series**

The current result is internally consistent with the frozen rule: the latest weekly rate is decelerating for all five series. This audit does **not** establish that the threshold is miscalibrated.

## 6. Community audit

**COMMUNITY_USED_BY_DETECTOR: YES**  
**COMMUNITY_MATCH_COUNT: 0 signal-rule matches**  
**COMMUNITY_REJECTION_COUNT: 99 observations**

Profile signal rules tested: **9**  
Rules with ≥1 match: **0**  
Rules with zero matches: **9**

A deterministic promotional-content heuristic (`URL`, Amazon/affiliate wording, “guide complet”, or “avis complet”) flags **57/99** rows. This is diagnostic only; it is not used by the engine and is not a truth label.

The sample spans **37 unique videos** and **20 unique channels**. One channel contributes 32 comments. The source is therefore not equivalent to 99 independent buyers.

### Representative unrecognized source observations

The following records are preserved real observations. They are **not Evidence** and the audit does not promote them to DemandSignals; they demonstrate only that semantically relevant forms exist outside the current lexical rules.

1. `youtube-comment:UgxkhV_xf1j1pY_vVox4AaABAg` — “Peut-on ouvrir les vitres arrières malgré les attaches à leur niveau ?”  
   - Query provenance: protection coffre / siège voiture chien  
   - Current result: no signal  
   - Coverage issue: product-compatibility question relies on source context and wording not represented in the signal rules.

2. `youtube-comment:Ugyn_aagzR-3MmWGNLl4AaABAg` — “We have to pick Thor up to get him in the truck”  
   - Current result: no signal  
   - Observed semantic form: mobility/lifting burden; English wording absent from the French rules.

3. `youtube-comment:UgzxAGxhhwBe6SjFXNR4AaABAg` — “... uncertain with slipping on the ramp ... great grip for his claws ...”  
   - Current result: no signal  
   - Existing profile concepts potentially relevant: `RAMP`, `NON_SLIP`, `SENIOR_DOG`; English lexical variants are missing.

4. `youtube-comment:Ugwm-p1VLiEkCwU7Y-V4AaABAg` — “Ive got one but it doesn’t have the adjustable lip ...”  
   - Current result: no signal  
   - Existing profile concept potentially relevant: `ADJUSTABLE`; feature-deficit wording not covered.

5. `youtube-comment:UgwU8G83o9fntDVuhAJ4AaABAg` — “... anti slip products ... waterproof and durable.”  
   - Current result: no signal  
   - Existing profile concepts potentially relevant: `NON_SLIP`, `WATERPROOF`; English variants absent.

6. `youtube-comment:UgzW878iPcs9WC_qs2N4AaABAg` — “... she couldn't get in the car on her own ... have to lift her in ... ramp does look a bit slippery ...”  
   - Current result: no signal  
   - Strong example of an unmet-use/pain form that v1.0.0 cannot lexically represent.

7. `youtube-comment:UgwJRheBugjU31ugO2F4AaABAg` — “Les laisses ou autres harnais ne sont absolument pas securs pour eux.”  
   - Current result: no signal  
   - This is better treated as a safety/counter-signal candidate than automatically as demand; the current profile has no such descriptor.

These examples show why `TRUE_NO_SIGNAL` would be too strong: the observed sample contains user-problem and product-feature language, but the current profile cannot express it under its demand signal regexes.

## 7. Profile coverage

**PROFILE_RULES_TOTAL: 9**  
**PROFILE_RULES_WITH_MATCHES: 0**  
**PROFILE_RULES_WITH_ZERO_MATCHES: 9**

Current `community.signal_rules` are narrow French constructions such as “je ne trouve pas”, “il faudrait”, “je voudrais”, “trop cher”, “glisse”, etc. The real YouTube sample includes substantial English-language discussion and implicit conversational forms.

The compositional vocabulary is also predominantly French. This matters downstream: even if English demand-language patterns were added, English comments such as “ramp”, “slipping”, “older dog”, “truck”, or “adjustable lip” would often still fail configuration extraction unless the profile's component variants were extended too.

## 8. Comparison with the first market

The first real market produced **26 demand signals**:

- PURCHASE_INTENT: 7
- ALTERNATIVE_REQUEST: 5
- FEATURE_REQUEST: 4
- UNMET_REQUEST: 4
- NEW_USE_CASE: 3
- PRICE_FRUSTRATION: 2
- RECURRING_COMPLAINT: 1

Critically, the first market produced **zero SEARCH_ACCELERATION proposals as well**. Its demand signals came from community lexical rules. Therefore the second market's zero-demand result cannot be explained merely by the Trends threshold; the decisive difference is the community-language/rule coverage.

The active profiled path contains **no first-market storage vocabulary or `EXPECTED_SEEDS` hardcode**. One preflight file contains a literal check for the legacy first-market constant solely to detect/isolate legacy code; it does not participate in demand classification.

**FIRST_MARKET_HARDCODES_FOUND: 0 active hardcodes in the profiled demand path**

## 9. Diagnosis classification

### A. TRUE_NO_SIGNAL — rejected

Not supportable. Relevant problem/feature language is visible in the community sample, but the current profile cannot classify it.

### B. PROFILE_COVERAGE_FAILURE — **selected**

Supported by all of the following:

1. 99/99 comments reached the classifier.
2. 54/99 had declared textual market context visible.
3. 0/9 signal rules matched even once.
4. 51/99 comments nevertheless contain at least one compositional profile component.
5. Real user comments contain unmodeled English/implicit pain and feature language.
6. The controlled fixture produces demand signals because it is written directly in the profile's expected lexical forms.

### C. DETECTOR_GENERALIZATION_FAILURE — not primary

No first-market semantic hardcode was found in the active profiled classifier. The detector delegates market vocabulary to the profile as designed.

### D. THRESHOLD_FAILURE — not established

All Trends series were evaluated. Their final acceleration is negative under the frozen rule. The same search rule produced zero signals in the first market too, so this audit cannot justify relaxing it.

### E. SOURCE_ROUTING_FAILURE — rejected

Search and community inputs both reached their intended demand functions.

### F. MIXED_FAILURE — not selected as primary

There is a secondary **source-quality/language mismatch** (promotional material and English comments despite `relevance_language=fr`), but the deterministic routing itself is intact. The direct software bottleneck remains profile coverage.

## 10. Recommended minimal fix

**RECOMMENDED_MINIMAL_FIX:** version the declarative second-market profile and extend its observed-language coverage; do not change Kernel, eBay rules, Trends thresholds, candidate gates, or truth-state logic.

Safe scope for the next phase:

1. Create a reviewed profile version `1.1.0` rather than silently mutating the semantics of v1.0.0.
2. Add conservative multilingual **context terms** and **signal patterns** justified by the real source forms (for example English mobility, slipping/grip, missing-feature, and lifting-burden constructions).
3. Extend compositional component variants for the same observed English forms (`ramp`, `car/truck`, `slip/slipping`, `adjustable`, `older/senior dog`, etc.) so that a newly proposed signal can produce a traceable configuration.
4. Preserve exact source spans and provenance; do not translate or rewrite source text before traceability checks.
5. Add tests with paraphrases distinct from the exact audited sentences to reduce overfitting.
6. Re-run the **same frozen three inputs** into a new run directory and compare v1.0.0 vs v1.1.0.
7. Reliability must remain PASS; no old run or baseline may be rewritten.

**Do not** lower the Trends threshold merely to force signal production.  
**Do not** create dog-specific imperative code in the engine.  
**Do not** treat `relevance_language=fr` as proof that comment content is French.  
**Do not** promote any MODEL_REVIEW output directly to Evidence or truth.

### Preferred longer-term architecture

To avoid a growing regex catalogue across markets, the stronger future design is:

`source observation → source-bound semantic proposal (allowed demand label + exact span + provenance/hash) → deterministic validator → DemandSignal proposal`

The model may propose semantics, but deterministic code must verify that the cited span exists and that the label is allowed by the Market Profile. This is consistent with the project's existing epistemic boundary and is more scalable than adding hand-written phrase variants for every new market.

## 11. Expected behavior after the minimal fix

Expected, but **not guaranteed**:

- `COMMUNITY_MATCH_COUNT > 0`
- `DEMAND_SIGNALS > 0` if validated real comments match the expanded profile
- some signals may still yield `INSUFFICIENT_CONFIGURATION`
- `RAW_GAP_CANDIDATES` may still remain zero if visible supply covers the configurations
- `TEST_READY` may still remain zero

The correct success criterion is therefore **not “produce an opportunity”**. It is: the same real comments that express declared demand forms should be represented deterministically and traceably, while irrelevant/promotional content remains filtered.

## Requested audit fields

```text
AUDIT_STATUS: COMPLETE

OBSERVATIONS_TOTAL: 616
SEARCH_TREND_OBSERVATIONS: 265
COMMUNITY_OBSERVATIONS: 99
MARKETPLACE_OBSERVATIONS: 252

DEMAND_ELIGIBLE_OBSERVATIONS: 364

PROFILE_MATCHES: 0 signal-rule matches
SIGNAL_CANDIDATES_BEFORE_FILTERS: 5 search-series evaluations; 0 community signal-rule candidates
SIGNAL_CANDIDATES_AFTER_FILTERS: 0
FINAL_DEMAND_SIGNALS: 0

TOP_REJECTION_REASONS:
  COMMUNITY_NO_DECLARED_CONTEXT_VISIBLE = 45
  COMMUNITY_CONTEXT_VISIBLE_BUT_NO_SIGNAL_PATTERN = 54
  SEARCH_SHORT_FINAL_ACCELERATION_NOT_POSITIVE = 5/5 series
  SEARCH_SHORT_FINAL_VELOCITY_NOT_POSITIVE = 2/5 series
  SEARCH_SHORT_ZERO_DENSE = 2/5 series

GOOGLE_TRENDS_USED_BY_DETECTOR: YES
GOOGLE_TRENDS_MATCH_COUNT: 0 accepted signals
GOOGLE_TRENDS_REJECTION_COUNT: 5/5 query series

COMMUNITY_USED_BY_DETECTOR: YES
COMMUNITY_MATCH_COUNT: 0
COMMUNITY_REJECTION_COUNT: 99

PROFILE_RULES_TOTAL: 9
PROFILE_RULES_WITH_MATCHES: 0
PROFILE_RULES_WITH_ZERO_MATCHES: 9

FIRST_MARKET_HARDCODES_FOUND: 0 active hardcodes in profiled demand path

PRIMARY_DIAGNOSIS: PROFILE_COVERAGE_FAILURE

EVIDENCE_FOR_DIAGNOSIS:
  - all eligible sources were routed correctly
  - 0/9 community signal rules matched
  - 51/99 community rows contain declared compositional profile vocabulary
  - real user pain/feature forms are present outside the v1.0.0 lexical rules
  - first market produced 26 community demand signals while producing 0 search-acceleration signals

RECOMMENDED_MINIMAL_FIX:
  Version the second-market declarative profile and extend multilingual signal/context/component coverage from observed source forms, without changing global detector truth rules or Trends thresholds.

FIX_SCOPE:
  Market Profile + profile tests; optionally generic rejection diagnostics. No Kernel, Reliability baseline, marketplace temporal semantics, business gate, or commercial-execution change.

EXPECTED_BEHAVIOR_AFTER_FIX:
  Demand-language observations that satisfy the reviewed profile can become traceable DemandSignal proposals; gaps and TEST_READY remain contingent and must not be forced.
```
