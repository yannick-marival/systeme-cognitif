# PHASE 4.4.4-C — Stage-A Live Adapter

This phase adds an OpenAI Responses adapter for the ontology-free Demand
Boundary Stage A.

The adapter is parallel to the legacy semantic provider and does not modify it.

Properties:

- provider-visible payload has no market/domain ontology
- output schema has no components or relations
- structured output only
- `store=false`
- no tools, web search, or conversation state
- API key is supplied explicitly at runtime and never written to payload/artifacts
- transport/schema failures return non-authoritative ERROR
- no Evidence, Decision, Opportunity, automatic promotion, or Kernel mutation

Phase 4.4.4-C installation and tests are OFFLINE ONLY. A controlled live replay
requires a separate explicit execution step.
