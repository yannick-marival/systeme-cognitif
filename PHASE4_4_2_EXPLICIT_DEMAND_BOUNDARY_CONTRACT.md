# PHASE 4.4.2 — EXPLICIT-DEMAND BOUNDARY CONTRACT

Status: FROZEN BEFORE IMPLEMENTATION  
Contract version: `PHASE4_4_2_EXPLICIT_DEMAND_BOUNDARY_V1`  
Scope: semantic provider decision boundary only.

## 1. Objective

Phase 4.4.2 hardens the boundary between an explicit source-bound demand signal
and text that merely describes, recommends, explains, advertises, reports, or
implies a possible need.

This phase does **not** expand the taxonomy. It keeps the existing provider
decisions `PROPOSAL` / `NO_PROPOSAL` and the existing signal types
`FEATURE_REQUEST` / `UNMET_REQUEST`.

## 2. Authority invariants

The following invariants remain frozen:

- SHADOW_ONLY
- NO_KERNEL_MUTATION
- NO_EVIDENCE_CREATION
- NO_DECISION_CREATION
- NO_OPPORTUNITY_CREATION
- NO_AUTOMATIC_PROMOTION
- human review before any full-corpus run

A provider result remains a proposal only. Deterministic validation remains
authoritative at the existing boundary.

## 3. Normative decision rule

Return `PROPOSAL` **only if the observation itself explicitly attributes to the
speaker/author at least one of the following**:

1. a request for a feature, product, capability, compatibility, option, or
   planned offering;
2. a stated desire or preference for a concrete outcome;
3. an unresolved problem/inability belonging to the speaker together with a
   clear desired outcome or active search for a solution.

The demand must be source-bound and attributable to the author/speaker. It must
not be inferred merely because a product, safety issue, pain point, or possible
solution is mentioned.

### Positive forms include

- direct requests: “je veux…”, “j’aimerais…”, “il me faudrait…”
- active search: “je cherche une solution…”
- capability/availability questions: “peut-on… ?”, “est-ce qu’il existe… ?”
- explicit unresolved need: “je n’arrive pas à X, je cherche/veux Y”

Interrogative grammar is **not sufficient by itself**: an informational
question that asks for an explanation or fact is not automatically demand.

## 4. Mandatory NO_PROPOSAL boundary

Return `NO_PROPOSAL` when the observation contains only one or more of:

- advice, recommendation, instruction, obligation, or prescription;
- descriptive/factual assertion;
- generic safety claim;
- description or endorsement of an existing solution;
- product review/listing/advertisement/promotional call-to-action;
- search metric or other metric-only observation;
- reported speech about what another person recommends or needs;
- third-person need not attributed to the author;
- pain/problem description without an explicit desired outcome or active search;
- informational question asking why/how a fact works rather than asking for an
  offering, capability, compatibility, or solution.

Words such as “besoin”, “solution”, “sécurité”, “problème”, “il faut” or a
product name do **not** by themselves establish explicit demand.

## 5. Boundary examples

### Positive

`Je cherche une solution pour sécuriser mon chien sans bloquer la fenêtre.`

Reason: the speaker explicitly owns the problem and is actively seeking a
solution.

### Negative

`Pour le sécuriser, il faut le mettre dans une cage de transport.`

Reason: this is a recommendation/prescription. A possible need may be inferred,
but the speaker does not explicitly request or seek anything.

### Positive

`Mon chien a peur de la cage, je cherche une alternative.`

Reason: explicit pain + explicit active search.

### Negative

`Mon chien a peur de la cage.`

Reason: pain only. Under the current frozen taxonomy this may be interesting for
a future pain-signal protocol, but it is not an explicit demand proposal.

## 6. Signal-type guidance

When the decision is `PROPOSAL`:

- `FEATURE_REQUEST`: explicit request/question/desire for a feature, offering,
  capability, compatibility, or option.
- `UNMET_REQUEST`: explicit unresolved inability/problem coupled to a desired
  outcome or an active search for a solution.

Where both are defensible, the decision `PROPOSAL` is more important than
forcing an artificial distinction. Regression cases may therefore permit more
than one acceptable signal type.

## 7. Abstention guidance

For boundary negatives that are otherwise conversational, use
`NO_EXPLICIT_DEMAND` unless a more specific frozen abstention reason clearly
applies (`METRIC_ONLY`, `LISTING_ONLY`, `PROMOTIONAL`, etc.).

## 8. Historical Phase 4.4 anchors

The regression suite freezes three reviewed Phase 4.4 cases:

1. rear-window compatibility question -> `PROPOSAL`
2. “something planned for cats?” -> `PROPOSAL`
3. transport-cage recommendation -> `NO_PROPOSAL`

The third case is the motivating false positive for Phase 4.4.2.

Historical Phase 4.4 artifacts must not be rewritten.

## 9. Acceptance criteria for the next implementation step

Before any full-corpus run, the hardened provider behavior must:

- classify every frozen regression case according to its expected decision;
- preserve both historical true positives;
- flip the historical cage-recommendation false positive to `NO_PROPOSAL`;
- preserve specific abstention reasons for metric/listing/promotional controls;
- introduce no provider/schema error;
- preserve all authority invariants;
- pass the full test suite and Reliability Gate.

The regression suite is frozen **before** provider prompt/behavior changes.
