# Low-Cost Commercial Interest Test v2

## Purpose

This is a **pre-registered behavioral-interest protocol**, not an automatic sales engine. Its first job is to falsify weak commercial hypotheses cheaply and safely. A valid protocol does not authorize publication or spend; execution still requires a separate explicit external authorization after the candidate passes every business and reliability gate.

## Entry conditions

A candidate may only become eligible when all of the following are true:

- operational status is `READY_FOR_FURTHER_RESEARCH`;
- the demand claim is `SUPPORTED` under the Cognitive Kernel policy;
- the gap hypothesis is `SUPPORTED` under the Cognitive Kernel policy;
- fulfillment is `FEASIBLE`;
- unit economics are `CALCULATED` under an explicit scenario;
- the Global Reliability Gate is `PASS` immediately before preparation;
- the complete v2 experiment specification validates successfully.

Failure of any condition means `NO_GO`. No condition may be manually waived inside this protocol.

## First-test design

The first live test is interest-only. Allowed channels are a landing page, waitlist form, or availability-request flow. The permitted behavioral metrics are `WAITLIST_SIGNUP`, `AVAILABILITY_REQUEST`, or `QUALIFIED_CONTACT`.

The asset must describe the proposed configuration truthfully. It must not claim stock, scarcity, delivery capability, certification, or performance that has not been established. Payment and preorder collection are disabled in v2.

The protocol cap is **30 days** and **100 EUR/CHF maximum spend**. A lower candidate-specific cap should normally be pre-registered. The system itself never spends or publishes; those actions belong to a separately authorized external execution channel.

## Pre-registration

Before launch, freeze:

- one falsifiable hypothesis;
- one primary behavioral metric;
- duration and maximum cost;
- channel and exact test asset;
- stop conditions, including safety stop;
- success condition with a minimum eligible-session count;
- observation plan;
- known risks and confounders;
- truthfulness safeguards;
- privacy/data-minimization settings.

Changing the success threshold after seeing results invalidates that test version. A new version must be registered instead.

## Measurement boundary

Impressions and clicks are channel observations, not demand proof. The primary metric must be a user action closer to intent. Returned test data enters the Cognitive Kernel as an **Observation first**, never direct Evidence or truth.

A positive result supports only the tested proposition/channel/asset under the observed conditions. It does not prove total market size, market-wide demand, product-market fit, future sales, or profitability.

A negative result is likewise local to the test design. It should not automatically refute the original discovery claim; it creates a new observation about the proposition, traffic, channel, asset, and conditions tested.

## Privacy and commercial safety

The first test may collect no contact information, or optional email only with a privacy notice and explicit retention period. It must not collect payment-card data or unnecessary sensitive data. Payment, preorder, automatic publication, and automatic spend must all remain `false` in the v2 specification.

## Execution sequence

```text
RELIABILITY PASS
  ↓
BUSINESS READINESS = TEST_READY
  ↓
V2 PROTOCOL VALID
  ↓
EXPLICIT EXTERNAL EXECUTION AUTHORIZATION
  ↓
GO (authorization state only)
  ↓
EXTERNAL LAUNCH
  ↓
OBSERVATIONS CAPTURED
  ↓
ANALYSIS / KERNEL ADMISSION POLICY
```

`GO` from the software gate never means the system itself executed the test.
