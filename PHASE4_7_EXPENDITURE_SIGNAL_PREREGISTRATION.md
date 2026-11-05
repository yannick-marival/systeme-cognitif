# Phase 4.7: Expenditure Signal Preregistration

**Status**: FROZEN
**Version**: 1.0
**Date**: 2026-11-05
**Authority**: This specification MUST be frozen before any annotation or measurement begins.

---

## 1. Motivation

The Phase 4.4.2 explicit demand boundary (PROPOSAL / NO_PROPOSAL) detects first-person requests. However, **expressing a wish costs nothing**. A user who writes "I wish X existed" has invested only seconds of typing.

The **strong signal** is **expenditure already incurred**—in money or time. This signal appears frequently in what the current detector classifies as NO_PROPOSAL, because the author is not requesting anything: they have already acted.

This document defines three expenditure signal classes, all characterized by:
- **Past tense**: expenditure already incurred, not hypothetical
- **First person**: author describes their own actions, not third-party observations
- **Observable cost**: money paid, time invested, solution built, migration completed

---

## 2. Signal Classes

### 2.1 PAID_DISSATISFACTION

**Definition**: The author indicates they are paying for or using a named existing solution, and explicitly names what it does not do or what dissatisfies them.

**Positive Examples** — SYNTHETIC (invented for specification, not observed):

1. "We're on Zendesk Enterprise but it has no way to bulk-reassign tickets across teams, so we export to CSV and re-import every week."
2. "I pay $49/month for Notion and love it, except the mobile app can't work offline—I lose all my meeting notes on the subway."
3. "Our team uses Jira Cloud. The reporting is awful. We can't filter by custom fields in dashboards, so I built a Python script to scrape the API."
4. "We use GitHub Enterprise and I can't customize the notification settings—stuck with their defaults." (Paid edition named)

**Negative Examples** — SYNTHETIC (invented for specification, not observed):

1. "Zendesk is expensive." (No specific gap named)
2. "I heard Notion doesn't work offline." (Hearsay, not first-person experience)
3. "If I were paying for Jira, I'd want better reports." (Hypothetical)
4. "We use Slack at work and there's no way to search older than 90 days." (Free tier possible, no expenditure established)

**Exclusions**:
- Hypothetical: "If I used X, I'd want Y"
- Third-party: "My client uses X and complains about Y"
- Promotional: "Unlike X, our product does Y"
- General advice: "X is bad, use Y instead"
- Future intent: "I'm thinking of switching to X"

---

### 2.2 BUILT_WORKAROUND

**Definition**: The author describes a workaround they have built themselves or execute manually on a regular basis.

**Boundary**: The author provides repeated effort because the product does not do the thing. Normal tool usage without a named gap is excluded.

**Positive Examples** — SYNTHETIC (invented for specification, not observed):

1. "I wrote a Tampermonkey script to add a 'mark all read' button to Gmail because Google won't add it."
2. "Every Monday I copy our sprint velocity from Jira into a Google Sheet and calculate the 4-week rolling average by hand."
3. "I use AutoHotkey to remap Ctrl+Shift+T in Slack because it conflicts with Chrome's 'reopen tab' and there's no way to customize Slack shortcuts."
4. "I run a Python script every night to export our invoices from Stripe because they don't offer batch CSV export."
5. "I manually refresh the Salesforce dashboard 6 times a day because real-time sync doesn't work for custom objects."

**Negative Examples** — SYNTHETIC (invented for specification, not observed):

1. "You could write a script to automate this." (Advice, not describing own action)
2. "Someone on Reddit posted a Tampermonkey fix." (Third-party)
3. "I should really automate this someday." (Future intent, not built)
4. "I use AutoHotkey for my shortcuts." (Normal tool usage, no named gap)
5. "I have a Python script that processes data." (No indication of repeated effort or product gap)

**Exclusions**:
- Hypothetical: "I could write a script for that"
- Third-party: "A colleague built a workaround"
- Promotional: "Our tool eliminates the need for scripts"
- General advice: "Use AutoHotkey for this"
- Future intent: "I plan to automate this"

---

### 2.3 MOTIVATED_MIGRATION

**Definition**: The author describes a change of solution already completed, with the reason for the change.

**Critical boundary**: The gap or dissatisfaction must be attributed to the **abandoned product** (origin), not the adopted product (destination). The "named existing solution" field contains the product that was **left behind**.

**Positive Examples** — SYNTHETIC (invented for specification, not observed):

1. "We migrated from Intercom to Help Scout last quarter because Intercom's pricing jumped 3x when we hit 10k users."
   - **Named solution**: Intercom (abandoned)
   - **Gap**: pricing jumped 3x at scale
   - **Migration**: to Help Scout (destination)

2. "I switched from Evernote to Obsidian after the offline sync broke for the third time and support ghosted me for two weeks."
   - **Named solution**: Evernote (abandoned)
   - **Gap**: offline sync broke repeatedly, poor support
   - **Migration**: to Obsidian (destination)

3. "Moved our docs from Confluence to Notion because nobody could find anything—Confluence search is useless with more than 500 pages."
   - **Named solution**: Confluence (abandoned)
   - **Gap**: search useless at scale
   - **Migration**: to Notion (destination)

**Negative Examples** — SYNTHETIC (invented for specification, not observed):

1. "I'm thinking of switching from Intercom to Help Scout." (Future intent, not completed)
2. "Our competitor migrated from Evernote to Obsidian." (Third-party)
3. "Switch to Notion—Confluence search is terrible." (Advice, not describing own migration)

**Exclusions**:
- Hypothetical: "I'd switch if X happened"
- Third-party: "They migrated from X to Y"
- Promotional: "Switch to our product from X"
- General advice: "You should migrate from X to Y"
- Future intent: "We're planning to migrate"

---

### 2.4 NONE

**Definition**: Everything else, including:
- Explicit requests (Phase 4.4.2 PROPOSAL)
- Observations without expenditure
- Third-party reports
- Hypothetical scenarios
- Future intentions
- Promotional content
- General advice

---

## 3. Example Source and Contamination Control

**CRITICAL CONSTRAINT**: All examples in this document are **invented by the specification author** for the purpose of definition clarity.

**CONTAMINATION PROHIBITION**:
- No examples are extracted from the Phase 4.6 corpus (120 primary + 40 enrichment)
- No examples are extracted from the calibration corpus (100 GitHub/HackerNews records)
- Adjusting class definitions on evaluation data would invalidate measurement

**Verification**: Any annotation or measurement process MUST NOT reference this specification document during blind annotation. Gold labels must be assigned independently, then compared to provider output.

---

## 4. Independence from Phase 4.4.2 Demand Boundary

**THESE CLASSES ARE INDEPENDENT OF PROPOSAL / NO_PROPOSAL.**

A text can be:
- **BUILT_WORKAROUND + NO_PROPOSAL**: Author describes their script but requests nothing
- **PAID_DISSATISFACTION + PROPOSAL**: Author pays for X, names gap Y, and asks "Can someone recommend Z?"
- **MOTIVATED_MIGRATION + NO_PROPOSAL**: Author describes completed migration without requesting anything

**Measurement protocol**:
- Phase 4.4.2 demand boundary measures explicit requests (PROPOSAL / NO_PROPOSAL)
- Phase 4.7 expenditure signals measure incurred costs (PAID_DISSATISFACTION / BUILT_WORKAROUND / MOTIVATED_MIGRATION / NONE)
- These axes are measured **separately** and **never combined** into a single classification

**Pipeline architecture**:
- A single observation may generate multiple shadow signals
- Each signal class has independent precision/recall measurement
- Aggregation happens at the Evidence layer, not at the classification layer

---

## 5. Assumed Recall Loss

**OBJECTIVE**: Precision and throughput, not exhaustivity.

**ACCEPTABLE LOSSES**:
- Implicit expenditure (author spent time/money but doesn't explicitly state it)
- Ambiguous cases where expenditure is unclear
- Low-confidence signals

**RATIONALE**: Three solid findings are more valuable than thirty uncertain ones. The system optimizes for **precision >= 0.60** (operational threshold) to support human-in-the-loop workflows.

**CALIBRATION TARGET**:
- Calibration measures precision/recall on a distinct corpus (100 GitHub/HackerNews records with payment/billing queries)
- If precision < 0.60 for any class, the provider is not ready for deployment
- If recall is low but precision is high, this is acceptable

---

## 6. Scope and Domain Limitations

**CALIBRATION DOMAIN**: Payment and billing discussions.

**Calibration corpus queries** (from `run_calibration_collection.py`):
- invoice
- billing
- payment
- subscription
- pricing
- checkout

**GENERALIZATION WARNING**: Results measured on payment/billing text **do not generalize** to other domains (e.g., developer tools, design, content management).

**Production deployment**:
- Each new domain requires its own calibration corpus
- Precision/recall thresholds may differ by domain
- Do not deploy a provider calibrated on payment/billing text to a non-payment domain without re-calibration

---

## 7. Annotation Criteria

### 7.1 Temporal Indicators

**PAST TENSE REQUIRED** for all three expenditure classes:
- PAID_DISSATISFACTION: "I pay", "We use", "I'm on" (present continuous describing ongoing payment)
- BUILT_WORKAROUND: "I wrote", "I use" (describing built artifact), "Every week I run"
- MOTIVATED_MIGRATION: "We migrated", "I switched", "Moved our docs"

**REJECT**:
- Future: "I will switch", "We plan to migrate"
- Conditional: "If I paid for X", "I would build"
- Hypothetical: "You could migrate", "Someone should write"

### 7.2 First-Person Indicators

**REQUIRED**:
- "I", "We", "Our", "My team"

**REJECT**:
- "They", "Users", "Many people", "Customers"
- "Someone on Reddit", "A colleague", "Our clients"

### 7.2.1 Expenditure Borne by Author

**Criterion**: Who bears the cost (money or time), not who expresses the observation.

**INCLUDED** — Author is part of the entity incurring the expenditure:

1. "Our team pays $2,000/month for Salesforce but the reports are useless." (Author's team bears the cost)
2. "We use GitHub Enterprise at work and I can't customize the notification settings at all." (Author's organization bears the cost)

**EXCLUDED** — Third party bears the expenditure:

1. "My colleague pays for ChatGPT Plus and says the voice mode is broken." (Colleague bears the cost, not author)
2. "Our clients are on Zendesk and they complain about the mobile app." (Clients bear the cost, not author)

**Rationale**: "We pay" or "We use [Enterprise Product]" includes the author in the paying entity. "My colleague pays" or "Our clients use" means the author observes but does not bear the expenditure.

### 7.3 Observable Cost Indicators

**PAID_DISSATISFACTION**:
- Named solution: "Zendesk", "Jira Cloud", "Notion Enterprise"
- Payment indicator:
  - Explicit payment: "We pay", "I'm on the $X plan", "Our account"
  - Paid-tier usage: "We use [Paid Edition]" ONLY if the named product/tier is paid by nature:
    - Paid edition named: "GitHub Enterprise", "Jira Cloud Premium", "Slack Enterprise Grid"
    - Product with no free tier: "Salesforce", "SAP"
    - EXCLUDED: "We use Slack" (free tier exists), "We use GitHub" (free tier exists)
- Named gap: "can't do X", "doesn't support Y", "no way to Z"
- **Note**: This payment requirement applies ONLY to PAID_DISSATISFACTION. BUILT_WORKAROUND measures time expenditure, not monetary cost, and requires no payment indicator.

**BUILT_WORKAROUND**:
- Artifact described: "script", "spreadsheet", "keyboard shortcut", "manual process"
- Regularity: "every week", "daily", "whenever", "each time"
- Gap filled: "because X doesn't", "since Y won't", "to work around Z"

**MOTIVATED_MIGRATION**:
- Completed change: "migrated", "switched", "moved"
- Origin solution: "from X"
- Destination solution: "to Y"
- Stated reason: "because", "after", "due to"

---

## 8. Annotation Workflow

**Blinded annotation** (run_calibration_annotation.py):
1. Display raw text only, no provider output
2. Annotator assigns label: PAID_DISSATISFACTION, BUILT_WORKAROUND, MOTIVATED_MIGRATION, or NONE
3. Auto-stop at 40 examples per class (or corpus exhaustion)
4. Arbitration of low-confidence cases
5. Freeze gold standard before measuring provider

**Provider measurement** (run_calibration_metrics.py):
1. Execute provider on same corpus (blinded to gold labels)
2. Compute confusion matrix per class
3. Report precision, recall, F1, specificity per class
4. Verdict: PASS if precision >= 0.60 for all classes, otherwise FAIL

**Funnel measurement** (run_funnel_metrics.py):
1. Execute on real prospect repository
2. Report processing funnel, cost per signal, community validation (groups with >= 3 authors)
3. Commercial argument: signals found, cost efficiency, estimated time saved

---

## 9. Measurement Protocol

### 9.1 Calibration (Operational Validation)

**Corpus**: 100 records from GitHub/HackerNews with payment/billing queries (DISTINCT from Phase 4.6)

**Threshold**: Precision >= 0.60 per class (operational, not scientific)

**Output**:
- Confusion matrix per class
- Precision, recall, F1, specificity per class
- PASS/FAIL verdict

**Use case**: Validate provider before deploying to human-in-the-loop workflow

### 9.2 Funnel (Commercial Argument)

**Input**: Real repository or prospect corpus

**Output**:
- Input texts count
- Post-filter count (deterministic pre-filter)
- PAID_DISSATISFACTION count
- BUILT_WORKAROUND count
- MOTIVATED_MIGRATION count
- NONE count
- Provider errors
- Total cost (USD)
- Cost per signal
- Groups with >= 3 distinct authors (community validation)
- Estimated reading time saved (200 WPM, 5 chars/word)

**Commercial pitch**:
> "The system processes 10,000 texts, identifies 127 expenditure signals (43 paid dissatisfaction, 68 built workarounds, 16 motivated migrations), including 31 signals validated by at least 3 distinct authors, for a cost of $0.04 per signal."

---

## 10. Provider Implementation Notes

**NOT SPECIFIED** in this document:
- Prompt design
- Model selection
- Temperature, top_p, or other inference parameters
- Token budget allocation
- Retry logic

**SPECIFIED** in this document:
- Input: observation text (string)
- Output: decision (PAID_DISSATISFACTION | BUILT_WORKAROUND | MOTIVATED_MIGRATION | NONE)
- Output: rationale (string, for diagnostic purposes)
- Output: confidence (float 0-1, for diagnostic purposes)

**Contract**: Provider must return a decision for every non-error case. Abstention is not permitted in operational mode.

---

## 11. Changelog

**2026-11-05**: Initial frozen specification (v1.0)

---

## 12. Approval and Freeze

This specification is **FROZEN** as of 2026-11-05.

No changes are permitted after annotation or measurement begins. Any modifications require:
1. Discarding all existing annotations
2. Incrementing specification version
3. Re-collecting calibration corpus (with new deterministic salt)
4. Re-annotation from scratch

**Reason**: Adjusting class definitions on evaluation data invalidates measurement. The scientific protocol requires the specification to be frozen before observing the data.
