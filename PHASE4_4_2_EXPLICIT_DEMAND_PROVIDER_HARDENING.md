# PHASE 4.4.2-B — EXPLICIT-DEMAND PROVIDER HARDENING

## Purpose

Implement the already-frozen
`PHASE4_4_2_EXPLICIT_DEMAND_BOUNDARY_V1` contract at the OpenAI provider
prompt boundary.

## Change surface

Only `opportunity_engine/semantic_provider_openai.py` is changed at runtime:

- add an explicit boundary-contract version identifier;
- clarify positive explicit-demand forms;
- clarify mandatory negative boundary forms;
- include the boundary version in the provider input payload.

No JSON schema, provider parser, deterministic validator, authority policy,
batch plan, Evidence, Decision, Opportunity, Kernel, or historical artifact is
changed.

## Positive boundary

A PROPOSAL requires author/speaker-attributed explicit demand, including a
direct request, active search, explicit preference, capability/availability/
compatibility question, or unresolved problem coupled to a desired outcome or
active search.

## Negative boundary

Advice, recommendation, instruction, obligation, prescription, pain alone,
generic assertion, existing-solution description, purely informational
question, reported advice, or third-person need is not explicit demand.

When a demand would have to be inferred rather than read from the source,
return NO_PROPOSAL.

## Next gate

After offline tests and Reliability Gate pass, execute only the frozen 22-case
Phase 4.4.2 regression suite. Do not run Batch100 or full corpus.
