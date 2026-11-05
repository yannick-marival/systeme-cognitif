# PHASE 4.4.1 — PROVIDER SCHEMA COMPATIBILITY

## Trigger

The Phase 4.4 batch run `20260914T004105Z` returned HTTP 400 for all provider
requests. A one-call diagnostic exposed the exact provider error:

- type: `invalid_request_error`
- code: `invalid_json_schema`
- param: `text.format.schema`
- unsupported keyword: `uniqueItems`

## Change

Remove exactly the two `uniqueItems: True` keywords from the OpenAI Structured
Output schema for:

- `proposed_components`
- `proposed_relations`

No protocol authority, frozen plan, batch size, gate, prompt rule, enum,
validator, Kernel, Evidence, Decision, Opportunity, or historical artifact is
changed.

## Validation policy

1. targeted provider/schema tests
2. full pytest suite
3. Reliability Gate
4. one provider smoke call only
5. no Phase 4.4 batch retry until the smoke call succeeds
