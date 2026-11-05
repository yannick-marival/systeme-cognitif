# Low-Cost Commercial Interest Test v1

This protocol is **not executed automatically**. It becomes eligible only after the business-readiness gate returns `TEST_READY` for a specific candidate.

## Preconditions

- Candidate operational status: `READY_FOR_FURTHER_RESEARCH`.
- Demand claim: `SUPPORTED` under Kernel policy.
- Gap hypothesis claim: `SUPPORTED` under Kernel policy.
- Fulfillment: `FEASIBLE`.
- Unit economics: `CALCULATED` and non-negative under an explicit scenario.
- A bounded behavioral metric, cost cap, duration, stop rule and success rule are defined.
- Reliability Gate: `PASS` immediately before experiment preparation.

## Preferred first commercial test

Use an interest-only landing page or equivalent low-risk channel. The CTA should measure a real behavior such as joining a waitlist, requesting availability, or leaving a contact address for launch notification. Do not imply stock, delivery capability, certification, scarcity or product performance that has not been established.

No payment or preorder should be collected in the first test unless fulfillment, refund handling, consumer-law requirements and delivery feasibility have been separately validated.

## Required fields

- `hypothesis`
- `behavioral_metric`
- `duration`
- `max_cost`
- `channel`
- `asset`
- `stop_condition`
- `success_condition`
- `observation_plan`
- `risks`

## Safety rules

1. Maximum spend must be explicit before launch.
2. Stop automatically at the cost cap or safety condition.
3. Report clicks/impressions only as channel metrics; do not treat them as purchases.
4. Record returned experiment data as Observations first, never direct Kernel truth.
5. Do not rewrite a failed commercial test as a discovery failure; it is a new observation about the tested proposition/channel/asset.
6. A commercial test result does not prove market-wide demand.
