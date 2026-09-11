# Demand / Supply Opportunity specification

## Purpose and boundary

The Opportunity Engine investigates a possible asymmetry:

```text
demand proxy or demand observation
  → observable supply response
  → explicit candidate gap
  → Kernel Questions and Claims
  → business investigation / low-risk experiment draft
```

It does not decide truth. `SUPPORTED`, `UNKNOWN` and `REFUTED` remain solely
Kernel outputs for individual Claims. An Opportunity has a business state, not
an epistemic state, and it never has an opportunity score.

## Records

Every application record has an ID and stores Kernel references rather than
copying Evidence.

| Record | Required references / content | Forbidden shortcut |
|---|---|---|
| `DemandSignal` | Source, Observation, verbatim excerpt/context, timestamp, proxy type, optional observable metric and window | liking → purchase intent; copies → independent consumers |
| `SupplySignal` | Source, Observation, excerpt/context, timestamp, observed-as descriptor, optional metric | seller count → supply volume; reviews → sales |
| `TrendCandidate` | DemandSignal IDs, scope, limitations | trend = validated market |
| `GapCandidate` | Demand/Supply signal IDs, period, trigger reasons, comparison basis, metrics, assumptions and limitations | gap = truth or score |
| `FulfillmentHypothesis` | Gap ID, solution type, proposer, limitations | LLM proposal = viable product |
| `OpportunityCandidate` | Gap IDs, optional Trend and fulfillment IDs | aggregate epistemic state |
| `BusinessEvaluation` | Opportunity, Claim states read from Kernel, feasibility/economics refs, reasons | `SUPPORTED` business verdict |
| `ExperimentPlan` | `TEST_READY` evaluation, hypothesis, behavioral metric, duration, maximum cost, stop/success conditions | live publication or spend |

## Signal taxonomies

Demand types: `SEARCH_ACCELERATION`, `PURCHASE_INTENT`, `UNMET_REQUEST`,
`RECURRING_COMPLAINT`, `ALTERNATIVE_REQUEST`, `OUT_OF_STOCK_DEMAND`,
`NEW_USE_CASE`, `PRICE_FRUSTRATION`, `FEATURE_REQUEST`.

Supply types: `OFFER_COUNT`, `OFFER_GROWTH`, `SELLER_COUNT`,
`PRICE_DISTRIBUTION`, `AVAILABILITY`, `DELIVERY_DELAY`, `REVIEW_QUALITY_GAP`,
`FEATURE_GAP`, `SUPPLIER_AVAILABILITY`, `COMMERCIAL_SATURATION_PROXY`.

All semantic extraction is `PROPOSED`. The original Observation is retained
and a proposal can be declined or remain unexamined.

## Temporal metrics

Windows are configured by the caller (`short_term`, `medium_term`, `baseline`),
not hard-coded to 7/30/90 days. A metric carries its numerical value, unit,
period, method, source and `DIRECT` / `DEMAND_PROXY` / `SUPPLY_PROXY` status.
The engine can derive level, velocity and, with sufficient observations,
acceleration. It rejects a series that mixes units or directness.

## Gap proposals

`DEMAND_GAP` and `TIMING_GAP` require an explicit comparison/normalization
basis. `QUALITY_GAP` requires an observable complaint paired with an observable
offer-quality signal. `POSITIONING_GAP` requires a new use case paired with a
feature or positioning gap. All results preserve triggering observations and
limitations; none are a Kernel Decision.

## Kernel bridge and policies

A Gap produces three atomic Claim roles: demand observation, supply
observation, and recurrence of the scoped gap indicators. The last is a
generalized documentation claim, not a causal forecast. Minimal external
Policies are versioned (`observable_signal`, `recurrent_experience`); they are
not universal “opportunity is true” policies. Causal predictions remain
specialized Claims and normally `UNKNOWN`.

## Business rules

Business states are `CANDIDATE`, `INVESTIGATE`, `TEST_READY`, `DROP`, `TESTED`
and `PROMISING`. Explicit DROP paths include a refuted principal demand Claim,
infeasible fulfillment and calculably negative contribution. `TEST_READY`
requires stated Claim conditions, feasible fulfillment, a low-cost test and no
blocking uncertainty. It never means `SUPPORTED`.

The selection view uses named dimensions and a Pareto front. It has no global
score. Unit economics returns `MARGIN_UNKNOWN` whenever a required input is
missing; only documented low/central/high input scenarios may yield figures.
