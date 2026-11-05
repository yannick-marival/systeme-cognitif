# PHASE 4.4.4 — DECOUPLED DEMAND / ONTOLOGY ARCHITECTURE

Contract: `PHASE4_4_4_DECOUPLED_DEMAND_ONTOLOGY_ARCHITECTURE_V1`

Frozen SHA-256: `3a29e19ac9a1219b42a0682ef34753917cb74c534d5d2bd42342a8e27d50a2ad`

## Evidence for the change

The frozen cross-domain holdout scored 32/36 with four false negatives and zero
false positives. The controlled ontology ablation, on the exact same 36 cases
and unchanged explicit-demand prompt, scored 36/36 with all four false
negatives recovered and zero new regressions.

Therefore the architecture must separate explicit-demand detection from
domain-ontology mapping.

## Stage A — Demand Boundary

Stage A answers only:

> Does this observation itself contain explicit demand attributable to its
> author/speaker?

It MUST NOT receive allowed components, allowed relations, or any
market-specific ontology.

A positive Stage-A result contains only source-bound demand semantics:
exact span, offsets, signal type, rationale, language, and diagnostic
confidence.

## Stage B — Ontology Mapping

Stage B runs only after Stage A returns PROPOSAL.

It may return MAPPED, PARTIALLY_MAPPED, or UNMAPPED. An UNMAPPED result MUST
NOT erase or downgrade the Stage-A demand.

## Stage C — Deterministic Validation

Stage C validates source binding and mapping constraints. It has no semantic
authority to turn an explicit Stage-A demand into NO_PROPOSAL.

## Storage and authority

Stage-A output is stored separately from Stage-B mapping. Everything remains
SHADOW_ONLY: no Evidence, Decision, Opportunity, automatic promotion, or
Kernel mutation.

## Migration strategy

The existing SemanticProvider remains untouched while the decoupled path is
implemented and tested in parallel.

No new generalization claim is allowed from the already-seen 36-case
ablation. A fresh frozen holdout is required after implementation.
