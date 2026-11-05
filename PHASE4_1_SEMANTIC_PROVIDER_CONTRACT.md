# Phase 4.1 — Semantic Provider Contract + Offline Dry-Run Planner

## Status

Phase 4.1 freezes the vendor-neutral provider boundary before any real model call.
It does **not** enable network access and does **not** read credentials.

## Authority boundary

The provider may return only a source-bound semantic proposal draft or `NO_PROPOSAL`.
It cannot create or promote:

- DemandSignal
- Evidence / EvidenceCluster
- Claim truth
- Decision
- Opportunity / OpportunityCandidate
- TEST_READY
- commercial authorization

All provider output must still pass the existing deterministic `SemanticProposalDraft`
parser and deterministic proposal validator.

## Contract

`SemanticProposalContext -> SemanticRequest -> SemanticProviderClient -> ProviderResult`

`SemanticRequest` is deterministic and includes:

- market/profile identity;
- observation/source-record identity;
- exact observation text + SHA-256;
- frozen prompt contract;
- allowed signal types/components/relations.

`ProviderResult` contains:

- provider/model identity;
- status: `PROPOSAL`, `NO_PROPOSAL`, or `ERROR`;
- proposal object only for `PROPOSAL`;
- response hash;
- token/cost diagnostics;
- latency diagnostics.

The contract is vendor-neutral. No provider SDK or HTTP transport is included in
Phase 4.1.

## Execution policy

Frozen Phase 4.1 defaults:

- `network_allowed = false`
- `credential_access_allowed = false`
- `shadow_only = true`
- `automatic_promotion_allowed = false`
- `evidence_creation_allowed = false`
- `decision_creation_allowed = false`
- `opportunity_creation_allowed = false`

## Budget guard

The provider boundary includes a deterministic ledger with hard limits on:

- requests;
- input characters;
- output characters;
- total tokens (optional until a real provider is selected);
- estimated cost (optional until a real provider is selected).

The default first real batch ceiling is 30 requests.

## Dry-run planner

`run_semantic_provider_dry_run.py` inventories the current three imported source
families and creates a deterministic, stratified plan without making provider
calls.

Default first batch:

- 30 total observations;
- balanced 10/10/10 when all three families have enough rows;
- deterministic redistribution if a family has insufficient rows;
- 5 selected observations frozen for later replay-stability measurement.

The corpus total is detected dynamically. No count is hardcoded: if the local
corpus contains 639 observations, the plan reports 639 and selects the first
controlled 30 from that exact population.

Proposed sequence after explicit human review:

`30 -> 100 -> FULL_CORPUS_AFTER_EXPLICIT_REVIEW`

## Explicit non-goals

Phase 4.1 does not:

- call OpenAI/Anthropic/another real model;
- read `.env`;
- read an API key;
- enable Docker network access;
- modify the Kernel;
- create Evidence/Decision/Opportunity;
- promote semantic proposals.
