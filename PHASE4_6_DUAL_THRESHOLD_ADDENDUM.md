# Phase 4.6 Dual Threshold Addendum

**Status:** FROZEN_BEFORE_COLLECTION
**Parent Protocol:** PHASE4_6_NATURAL_COMMUNITY_VALIDATION_V1
**Parent SHA-256:** `7839ac73386ceabf220ace6bb5dee45eb81771961abafd649bfb995a5ca1ef5e`
**Date:** 2026-11-05

---

## Purpose

This addendum preregisters TWO DISJOINT THRESHOLDS to be evaluated on the same single execution run of the Phase 4.6 natural community validation protocol. Both gates are frozen before any data collection begins.

---

## 1. SCIENTIFIC_GATE

**Purpose:** Authorize automatic assertions, Evidence creation, Decision creation, and transition to SUPPORTED status without mandatory human review.

**Thresholds (UNCHANGED from parent protocol):**

- **Precision:** ≥ 0.90
- **Recall:** ≥ 0.85
- **Specificity:** ≥ 0.90
- **Accuracy:** ≥ 0.90
- **Provider errors:** = 0
- **Source binding:** = 100% (all positive predictions must have valid source span)
- **Critical third-party false positives:** ≤ 1

**Authorization scope:**

- Provider may create Evidence entries in Cognitive Kernel
- Kernel may issue SUPPORTED or REFUTED decisions
- System may proceed to batch-100 or full-corpus expansion
- Automatic commercial opportunity evaluation permitted
- No mandatory human review for individual predictions

**Failure consequences:**

- Provider remains in SHADOW_ONLY or human-in-the-loop mode
- No automatic Evidence/Decision creation
- No transition to SUPPORTED without human review
- No parameter tuning against the same evaluation corpus

---

## 2. OPERATIONAL_GATE

**Purpose:** Authorize human-in-the-loop usage where provider proposes candidates and human qualifies each one.

**Thresholds:**

- **Precision:** ≥ 0.40
- **Recall:** ≥ 0.50

**Authorization scope (HUMAN-IN-THE-LOOP ONLY):**

- Provider may surface candidate observations to human reviewer
- Human reviews each candidate before any action
- Human makes final PROPOSAL / NO_PROPOSAL determination
- Provider output serves as suggestion only, not assertion

**Explicit prohibitions:**

- Provider may NOT create Evidence entries in Cognitive Kernel
- Kernel may NOT issue SUPPORTED or REFUTED decisions based on provider output alone
- System may NOT execute commercial experiments or incur costs
- No automatic batch expansion
- No spending authority
- No publication authority

**Failure consequences:**

- Provider remains in SHADOW_ONLY mode
- No human-in-the-loop deployment authorized
- Provider output cannot be used even as suggestions

---

## 3. Constraints & Governance

**Preregistration freeze:**

Both gates are frozen before any natural community data collection begins. No threshold modification is permitted after collection starts or after provider execution.

**Non-interchangeability:**

The two gates serve distinct purposes and are not interchangeable. Meeting OPERATIONAL_GATE does NOT authorize any SCIENTIFIC_GATE privileges. Meeting SCIENTIFIC_GATE does NOT reduce human oversight requirements if human-in-the-loop mode is explicitly chosen for other reasons.

**Post-failure protocol:**

If SCIENTIFIC_GATE fails:
- No parameter tuning against the same evaluation corpus
- No threshold adjustment post-hoc
- Provider must remain in SHADOW_ONLY or human-in-the-loop mode
- Any future validation requires fresh unseen corpus with preregistered gates

If OPERATIONAL_GATE fails:
- No human-in-the-loop deployment
- Provider remains in SHADOW_ONLY research mode only

**Single execution:**

Both gates are evaluated on the SAME single provider execution run. No multiple attempts, no parameter search, no threshold fitting.

**Evaluation order:**

1. Collect natural community corpus (120 records, deterministic selection)
2. Human gold-labeling (blinded, before provider execution)
3. Freeze gold standard by SHA-256
4. Execute provider ONCE with budget caps
5. Compute confusion matrix and all metrics
6. Evaluate SCIENTIFIC_GATE (all thresholds must pass)
7. Evaluate OPERATIONAL_GATE (both thresholds must pass)
8. Issue separate verdicts for each gate
9. Human error analysis (case-by-case FP/FN review)

---

## 4. Relationship to Parent Protocol

This addendum extends but does not replace the parent protocol (SHA-256 `7839ac73386ceabf220ace6bb5dee45eb81771961abafd649bfb995a5ca1ef5e`).

**Parent protocol remains authoritative for:**
- Corpus size and composition (120 primary, 60 backup lexical enrichment)
- Collection methodology (deterministic SHA-256 ordering, no keyword scoring)
- Platform distribution (3+ platforms, no platform >50%)
- Blinded human gold-labeling procedure
- Single provider execution with budget caps
- Confusion matrix construction
- Error analysis requirements

**This addendum adds:**
- Explicit dual-threshold evaluation framework
- Clear separation of scientific vs. operational use cases
- Formal authorization scopes for each gate
- Explicit prohibitions for OPERATIONAL_GATE
- Post-failure governance rules

---

## 5. Finality

Both thresholds are FROZEN as of 2026-11-05, before any Phase 4.6 natural community data collection. No modification permitted after this point.
