# Phase 4.2 — Real Semantic Provider SHADOW Smoke

## Purpose

Phase 4.2 connects the vendor-neutral Phase 4.1 contract to a real OpenAI Responses API provider while preserving all authority boundaries.

The first live execution is intentionally limited to **3 requests**, selected round-robin from the frozen Phase 4.1 sample:

- 1 `SEARCH_TREND`
- 1 `MARKETPLACE_COMMERCE`
- 1 `COMMUNITY_CONVERSATION`

Search and marketplace records are deliberate negative controls: the provider must return `NO_PROPOSAL` unless the observation text itself explicitly expresses demand meaning.

## Provider boundary

The OpenAI adapter uses:

- Responses API (`POST /v1/responses`)
- strict JSON Schema structured output
- `store=false`
- no tools
- no web search
- no file search
- no conversation state
- explicit `truncation=disabled`
- process-environment API key only

The model is always supplied explicitly at runtime. No model is hardcoded into the architecture.

## Authority invariants

The run is SHADOW_ONLY and cannot:

- mutate the Cognitive Kernel;
- create Evidence;
- create Decision;
- create Opportunity;
- automatically promote a semantic proposal.

Authority-guard hashes are captured before and after the live run and must be unchanged.

## Credential rule

`OPENAI_API_KEY` is read only from the current process environment after `--confirm-network` is supplied.

The key is never written to run artifacts, never printed by the runner, and never loaded from `.env` by this code.

## Live artifacts

Artifacts are written only under:

`semantic_provider_live_runs/<market>/<run_id>/`

with:

- `manifest.json`
- `records.json`

Raw provider response bodies are not persisted. Only `raw_response_sha256`, structured proposal data, usage, latency, status and validation results are retained.

## Smoke gate

Phase 4.2 is admissible for Phase 4.3 review only if:

- exactly 3 provider requests were attempted;
- provider errors are inspected explicitly;
- any `PROPOSAL` passes the deterministic exact-span/schema validator;
- authority guard hashes remain unchanged;
- Reliability Gate remains PASS after the live run.

No result in Phase 4.2 grants authority to Evidence Accumulation.
