# Phase 4.6 Lexical Enrichment Path Preregistration

**Status:** FROZEN_BEFORE_COLLECTION
**Parent Protocol:** PHASE4_6_NATURAL_COMMUNITY_VALIDATION_V1
**Parent SHA-256:** `7839ac73386ceabf220ace6bb5dee45eb81771961abafd649bfb995a5ca1ef5e`
**Collection Plan:** PHASE4_6_B2_NATURAL_COLLECTION_QUERY_PLAN_V1
**Collection Plan SHA-256:** `996703cc9879914e8133a6badb51f06b0df222b15db2ff7080051f537caa0351`
**Date:** 2026-11-05

---

## Purpose

This document preregisters the lexical enrichment path before any data collection begins. The enrichment path is a fallback mechanism to ensure sufficient statistical power for positive cases if the primary neutral-query corpus yields low prevalence of explicit demand.

---

## Trigger Condition

The lexical enrichment path is activated **if and only if** the blinded human gold-labeling of the primary 120-record corpus contains **fewer than 20 positive (PROPOSAL) cases**.

If the primary corpus contains ≥20 positive cases, the enrichment path remains frozen and unused.

---

## Budget & Composition

**Maximum records:** 60
**Platform distribution:** 20 records per platform (HackerNews, GitHub, Reddit)
**Platform cap enforcement:** Hard limit, no platform may exceed 20 records

---

## Lexical Filtering Terms

Records in the enrichment corpus are selected from the same platforms using **lexical demand keywords** that were explicitly excluded from the primary neutral-query path.

**Approved lexical terms (demand-signaling keywords):**

- "need"
- "want"
- "looking for"
- "request"
- "wish"
- "would like"
- "missing"
- "lack"
- "require"
- "hope for"
- "search for"
- "try to find"

**Query construction:**

Each platform collector executes searches combining the primary neutral terms (email, calendar, browser, music, shopping, maps) with lexical demand keywords. For example:
- "need email client"
- "looking for calendar app"
- "want better browser"

**Selection method:**

After lexical filtering, eligible records are ordered by deterministic SHA-256 hash of a canonical record key (platform, record_id, timestamp). The first 20 records per platform in SHA-256 order are selected.

**No semantic scoring:** No LLM, no embedding similarity, no relevance ranking. Pure lexical match + deterministic ordering.

---

## Metric Isolation

**Critical constraint:** Enrichment records are reported separately and **NEVER** combined with primary corpus metrics.

**Separate evaluation:**

1. Primary corpus (120 records): confusion matrix, precision, recall, specificity, accuracy evaluated independently
2. Enrichment corpus (up to 60 records): confusion matrix, precision, recall, specificity, accuracy evaluated independently
3. Combined analysis: qualitative comparison only, no merged statistics

**Gate evaluation:**

SCIENTIFIC_GATE and OPERATIONAL_GATE thresholds (defined in PHASE4_6_DUAL_THRESHOLD_ADDENDUM.md SHA-256 `96284fc5415d2f81b0c6a179994d44ca10b44b3661a4c1274169bd359f8fafd0`) are evaluated **only** on the primary 120-record corpus.

Enrichment corpus provides supplementary evidence but does not contribute to pass/fail gate decisions.

---

## Execution Protocol

**If triggered (primary gold <20 positive):**

1. Execute lexical searches on frozen collector interfaces (PHASE4_6_B3 SHA-256 `bf4cc789a0d22cbdca421544650c68ef7713e0c76c37a518c4e06548cc258ecd`)
2. Apply lexical filtering with approved terms
3. Deduplicate against primary corpus (no record appears in both)
4. Deterministic SHA-256 selection (20/platform, 60 total max)
5. Freeze enrichment corpus by SHA-256
6. Create separate manifest: `PHASE4_6_LEXICAL_ENRICHMENT_MANIFEST.json`
7. Human gold-labeling (blinded, same protocol as primary)
8. Provider execution on enrichment corpus (same budget caps, same protocol)
9. Separate confusion matrix and metrics
10. Comparative error analysis (primary vs enrichment)

**If not triggered (primary gold ≥20 positive):**

Enrichment path remains frozen and unused. No lexical searches executed. No enrichment corpus created.

---

## Known Confounds

**Selection bias:** The enrichment corpus is lexically biased toward explicit demand keywords. Prevalence, precision, and recall on enrichment corpus are NOT comparable to primary corpus or real-world deployment.

**Purpose:** The enrichment corpus exists to provide additional signal diversity for error analysis and pattern identification, NOT to inflate gate metrics or bypass primary corpus performance requirements.

---

## Relationship to Primary Corpus

The primary 120-record neutral-query corpus is the authoritative evaluation set. Enrichment is supplementary only.

**Primary corpus advantages:**
- Unbiased neutral queries
- Representative of real-world deployment on natural text
- No lexical pre-filtering
- Gate evaluation authority

**Enrichment corpus limitations:**
- Lexically biased sample
- Higher expected prevalence (non-representative)
- No gate evaluation authority
- Supplementary analysis only

---

## Finality

This enrichment path specification is FROZEN as of 2026-11-05, before any Phase 4.6 data collection. Trigger condition, budget, lexical terms, selection method, and metric isolation rules are immutable.
