# Evidence Accumulation Layer — implementation report

Date: 2026-09-13

## Scope

This layer implements the handoff protocol:

`Observation -> SemanticProposal -> EvidenceCluster -> InvestigationQuestionProposal`

It deliberately stops before Evidence, Decision, OpportunityCandidate, commercial
validation, or any Kernel truth transition.

## Frozen versions

- `EVIDENCE_CLUSTER_SCHEMA_VERSION = 1.0.0`
- `FUSION_PROTOCOL_VERSION = 1.0.0`
- `INVESTIGATION_QUESTION_PROPOSAL_SCHEMA_VERSION = 1.0.0`

## Authority boundary

The layer is `SHADOW_ONLY`.

It performs:

- no network access;
- no credential I/O;
- no real LLM invocation;
- no DemandSignal creation;
- no Evidence creation;
- no Claim/Decision creation;
- no OpportunityCandidate creation;
- no TEST_READY/commercial authorization;
- no global truth score;
- no majority vote.

An `EvidenceCluster` is an accumulation object only. Its authority label is
`NON_EVIDENCE_ACCUMULATION_ONLY`.

The only downstream object that may be emitted is an
`InvestigationQuestionProposal`, and only after the frozen gate passes.

## Deterministic canonical signature

The canonical configuration consists only of:

- `proposed_signal_type`;
- sorted unique `proposed_components`;
- sorted unique `proposed_relations`.

The signature is SHA-256 over canonical JSON and is independent of source order.
Proposals with different canonical signatures are never fused by v1.0.0.

## Strict deduplication

A validated semantic proposal is rejected as duplicate if any of the following
was already accepted:

1. the same `proposal_id`;
2. the same `(source_record_id, exact_source_span_sha256, configuration_signature)`;
3. the same `(exact_source_span_sha256, configuration_signature)` even if it was
   copied to another source record.

Rule 3 is intentionally conservative against syndication/copying.

Invalid semantic proposals are never accumulated.

## Source independence

No identity is inferred from platform names or display names.

### Author

Only explicit ID-like provenance fields count (`author_id`, `user_id`, etc.).
A missing author remains unknown and contributes zero to author diversity.

The existing YouTube importer intentionally strips commenter profile data, so
historical YouTube comments without an explicit stable author ID do **not** gain
one in this layer.

### Container

Only explicit parent/container IDs count (for example `video_id`, `post_id`,
`story_id`, `issue_id`, `repository_id`, `listing_id`, `thread_id`).

`comment_thread_id` is deliberately not used as a fallback container because a
YouTube top-level comment thread can be comment-specific and would inflate
container diversity.

### Source family

The validated semantic proposal `source_type` must match the observation
`provenance.sensor_family`. Distinct explicit families are counted; missing or
mismatched lineage is rejected rather than repaired.

## Temporal rule

Only parseable timezone-aware source timestamps count. The observation span is
computed between the earliest and latest accepted proposal source timestamps.

## Contradictions

The layer accepts an optional deterministic contradiction sidecar. A critical,
unresolved contradiction blocks readiness when it is independently tied to a
source record outside the cluster. If a critical unresolved contradiction lacks
enough lineage to establish independence, it blocks conservatively instead of
being silently ignored.

A contradiction tied to the same supporting source record is retained in the
lineage but is not classified as independent.

## Frozen investigation gate

A cluster is `INVESTIGATION_READY` only when **all** conditions are true:

- at least 5 validated, strictly deduplicated semantic proposals;
- at least 4 distinct explicit authors;
- at least 3 distinct explicit containers;
- at least 2 independent source families;
- at least 4 proposals on the same canonical configuration;
- at least 7 days between first and last accepted observation;
- 0 unresolved critical independent (or independence-unknown) contradictions.

Otherwise it remains `ACCUMULATING`.

## Storage

Run artifacts are isolated under:

`evidence_accumulation_runs/<market>/<semantic_run>/<accumulation_run>/`

Artifacts:

- `manifest.json`
- `clusters.json`
- `investigation_question_proposals.json`
- `fusion_audit.json`
- `report.md`

Source-run and semantic-run hashes are checked before/after execution. Existing
Kernel/Engine authority counts and project authority-guard hashes must remain
unchanged.

## Offline fixture result

Input semantic run:

`semantic_shadow_runs/GENERIC_PHASE2_FIXTURE_MARKET/phase2_demo_source_run/phase2_offline_demo_20260913T002000Z`

Evidence accumulation run:

`phase3_offline_demo_20260913T013113Z`

Result:

- 1 cluster;
- 2 valid accumulated proposals;
- 0 explicit authors;
- 0 explicit containers;
- 1 source family;
- 0-day span;
- status `ACCUMULATING`;
- 0 `InvestigationQuestionProposal`.

This is the intended conservative behavior.

## Validation

On the reconstructed validated project snapshot (second-market v1.1.0 + Semantic
Shadow Phase 2):

- baseline before this layer: `729 passed`;
- Evidence Accumulation tests: `24 passed`;
- full suite after implementation: `753 passed`;
- Global Reliability Gate: `PASS`;
- `PROTECTED_FILES_CHANGED = 0`;
- `UNEXPECTED_DIFFERENCES_COUNT = 0`;
- network used by reliability gate: `false`;
- credential access: `false`.

## Phase 3.1 — provenance readiness hardening

The frozen Evidence Accumulation gate is unchanged. Phase 3.1 adds two strictly
supporting capabilities so the gate is not silently impossible to satisfy.

### Privacy-preserving author lineage

Future YouTube community imports may retain only
`provenance.author_fingerprint_sha256`, a deterministic SHA-256 fingerprint of
the public commenter channel ID. The raw commenter channel ID and display name
are not persisted by the importer.

The Evidence Accumulation Layer accepts that fingerprint as an explicit author
identity for diversity counting. Historical rows are never backfilled or
inferred when that fingerprint was not captured at ingestion time.

### Provenance readiness audit

`run_evidence_provenance_readiness.py` audits a source run before semantic
accumulation. It checks only the necessary provenance-side preconditions:

- >= 4 distinct explicit authors;
- >= 3 distinct explicit containers;
- >= 2 source families (`sensor_family` contract);
- >= 7 days source-observation span.

It deliberately does **not** assess semantic proposal count, same canonical
configuration convergence, contradictions, truth, Evidence, or Opportunity.
`PROVENANCE_CAPABLE` therefore means "not structurally blocked by provenance",
not `INVESTIGATION_READY`.

### Real second-market audit

Source run:

`second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/runs/20260912T230500Z`

Observed corpus capability:

- 616 observations;
- 0 distinct explicit authors;
- 281 distinct explicit containers;
- 3 source families;
- source-family observations: 265 SEARCH_TREND, 252 MARKETPLACE_COMMERCE,
  99 COMMUNITY_CONVERSATION;
- provenance status: `PROVENANCE_BLOCKED`;
- sole blocker: `min_distinct_authors`.

No attempt was made to reconstruct missing historical commenter identity.
A future community recollection is required to populate author fingerprints.

### Phase 3.1 validation

On the clean second-market v1.1.0 base with the cumulative Phase 2 + Phase 3 +
Phase 3.1 patch applied:

- full suite: `759 passed`;
- Global Reliability Gate: `PASS`;
- `PROTECTED_FILES_CHANGED = 0`;
- `UNEXPECTED_DIFFERENCES_COUNT = 0`;
- network used by reliability gate: `false`;
- credential access: `false`.
