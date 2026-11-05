# PHASE 4.3.2 — HUMAN AUDIT HARDENING

Status: implementation candidate; must pass targeted tests, full suite and Reliability Gate.

## Scope

This phase is deterministic and review-only.

1. Affiliate/promotion detection covers shortened Amazon links and explicit affiliate disclosures.
2. A proposal-grounding audit flags ontology components/relations more specific than lexical support in the source.

## Authority constraints

- SHADOW_ONLY
- NO_KERNEL_MUTATION
- NO_EVIDENCE_CREATION
- NO_DECISION_CREATION
- NO_OPPORTUNITY_CREATION
- NO_AUTOMATIC_PROVIDER_OUTPUT_REWRITE
- NO_AUTOMATIC_VALIDATOR_OVERRIDE
- NO_NETWORK_REQUIRED

The grounding audit can only emit PASS, REVIEW, or NOT_APPLICABLE.
REVIEW never invalidates, rewrites, or promotes a proposal.
