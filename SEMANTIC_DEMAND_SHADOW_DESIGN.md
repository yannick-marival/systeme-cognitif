# Semantic Demand Proposal Layer — Phase 1 design and contract

Status: DESIGN_ONLY / SHADOW_ONLY

This document is an architectural design produced from a local, read-only audit of the canonical project. It does not implement a provider, call a model, create a DemandSignal, modify a Market Profile, collect data, run discovery, or modify the Cognitive Kernel, Opportunity Engine, reliability baseline, or commercial gates.

The proposed layer is a fallible semantic interpretation of one existing Observation. It has no epistemic, business, or commercial authority.

## 1. Audit scope and current canonical references

The future benchmark must use only frozen inputs already held by the project.

| Market | Canonical run | Community observations | Relevant frozen inputs |
|---|---|---:|---|
| FR_HOME_ORGANIZATION_SMALL_SPACES | first_real_discovery_runs/20260911T172216Z | 1,711 | opportunity_imports/search.json, marketplace.json, community.json; hashes in that run input_manifest |
| FR_DOG_CAR_TRAVEL_ACCESSORIES | second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/runs/20260912T230500Z | 99 | second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/{search,marketplace,community}.json; profile v1.1.0 |

The second-market reference uses profile FR_DOG_CAR_TRAVEL_ACCESSORIES_PROFILE v1.1.0 and records 616 observations, three DemandSignals, three demand configurations, zero raw gap candidates, zero Evidence, zero Decisions, and zero OpportunityCandidates.

No new collection is necessary or permitted for a future shadow benchmark.

## 2. Current demand pipeline, as implemented

The active second-market path is:

~~~
authorized raw export row
  -> SensorCapture
  -> Kernel Source + Kernel Observation
  -> deterministic demand eligibility
  -> deterministic context gate
  -> Market Profile regex signal rule
  -> OpportunityEngine DemandSignal
  -> deterministic closed-vocabulary demand configuration
  -> one-demand-configuration / one-listing comparison
  -> bounded positioning GapCandidate
  -> Investigation only if a GapCandidate exists
~~~

| Transition | Existing implementation | Input -> output | Validation and side effect |
|---|---|---|---|
| Import row -> SensorCapture | opportunity_engine/imports.py, load_json_export | JSON row -> imported capture | Requires locator, content, captured_at, data_classification. No interpretation. |
| SensorCapture -> Source / Observation | opportunity_engine/sensors.py, ingest; cognitive_kernel/kernel.py, register_source and register_observation | capture -> Source and Observation | Ingestion fingerprint includes source_record_id when present. Observation preserves captured_content, content_hash, published_at, and provenance. This writes only in a normal discovery run. |
| Read-only profile preflight | opportunity_engine/profiled_discovery.py, validate_profiled_real_exports | inputs + pilot + profile -> validation report | Checks real import contracts, matching market/profile/seed values, and explicitly passes empty credentials. |
| Community detection | opportunity_engine/profiled_demand.py, classify_community_text | observation text + profile -> deterministic proposal labels | Mechanical normalization, context gate, then profile regex rules. No truth inference. |
| Deterministic proposal -> DemandSignal | opportunity_engine/profiled_discovery.py, add_profiled_community_signals; opportunity_engine/engine.py, add_demand_signal | rule proposal -> DemandSignal | Deduplicates by normalized text and signal type. Requires an existing Observation and an excerpt verbatim in it. A signal remains PROPOSED and INDEPENDENCE_UNKNOWN. |
| DemandSignal -> configuration | opportunity_engine/compositional.py, extract_demand_configuration | demand record -> configuration | Uses only declared literal profile variants. Stores offsets, field hash, and span hash. |
| Configuration -> listing comparison | opportunity_engine/compositional.py, compare_demand_to_listing; opportunity_engine/profiled_discovery.py, build_profiled_positioning_candidates | one demand configuration + one listing -> comparison | Enforces the same-listing rule. Does not infer market-wide absence. |
| Gap -> investigation | opportunity_engine/kernel_bridge.py, create_investigation | bounded candidate -> questions / UNKNOWN claims | Only reached after a gap. No Evidence is admitted automatically. |

The normal orchestration point is opportunity_engine/profiled_discovery.py, run_profiled_real_discovery. It loads the profile, performs preflight, ingests the three existing exports, invokes add_profiled_community_signals, combines only deterministic signals into raw_demand, and subsequently creates configurations and candidate comparisons.

## 3. Files relevant to a future implementation

| Responsibility requested | Existing file(s) and functions | Design relevance |
|---|---|---|
| A. COMMUNITY ingestion | opportunity_engine/imports.py, load_json_export; opportunity_engine/sensors.py, ingest | Supplies immutable imported text and the Observation mapping. |
| B. Text / excerpt | cognitive_kernel/kernel.py, register_observation; opportunity_engine/engine.py, add_demand_signal | captured_content and content_hash are the source of truth; DemandSignal already requires a verbatim excerpt. |
| C. Profiled detection | opportunity_engine/profiled_demand.py, classify_community_text | Existing branch to preserve unchanged. |
| D. signal_rules | opportunity_engine/market_profile.py, profile_from_mapping; active market_profiles/*.json | Provides declarative permitted vocabulary and persisted flags. |
| E. context gate | opportunity_engine/profiled_demand.py, _context_visible | Existing deterministic filter; it must not become a prerequisite for the shadow branch. |
| F. compositional extraction | opportunity_engine/compositional.py, extract_demand_configuration, build_listing_configuration | Supplies the existing closed-vocabulary, offset-and-hash precedent. |
| G. DemandSignal creation | opportunity_engine/engine.py, add_demand_signal | Must not be called by the shadow layer. |
| H. provenance | opportunity_engine/sensors.py, ingest; opportunity_engine/profiled_discovery.py, _signal_record | Provenance is carried from import row to Observation and compact records. |
| I. source_record_id | opportunity_engine/sensors.py, _capture_fingerprint; profiled_discovery.py, _source_record_id | Canonical source-bound identifier is in Observation provenance. |
| J. excerpt SHA-256 | opportunity_engine/compositional.py, _component and extract_demand_configuration; profiled_discovery.py, _compact_demand_signal | Existing precedent for source field hashes and exact span hashes. |
| K. profile loading | opportunity_engine/market_profile.py, load_market_profile | Reads and fingerprints profile without I/O or mutation. |
| L. Model Review | opportunity_engine/model_review.py, validate_review_record and validate_review_bundle; opportunity_engine/review_routing.py | Useful source-bound semantic-proposal precedent, but candidate-bound and therefore not the storage or authority model for this new layer. |
| M. Candidate Investigation | opportunity_engine/investigation.py; candidate_investigation_runs/20260911T172216Z | Existing operational ledger expressly separates observations from Evidence and workflow status from truth. It must remain downstream and isolated. |
| N. Reliability / protected artifacts | reliability/gate.py, reliability/contracts.py, reliability/baselines/20260911T172216Z | Baseline hashes, no-write protections, deterministic replay, and boundary contracts are the principal regression precedent. |
| O. second-market orchestration | run_second_market_discovery.py; opportunity_engine/profiled_discovery.py | Future shadow wrapper may read frozen artifacts, but must not alter this runner in its first implementation. |
| P. first-market detector | run_demand_only_sanity.py, classify_community_text and _add_community_signals; run_first_real_discovery.py | Historical market-specific detector. It is a benchmark source, not code to couple into the new layer. |

## 4. Recommended insertion point

Recommendation: C — in parallel with the complete deterministic detector.

The future shadow branch should consume the same source-bound community observation pairs immediately after community ingestion, conceptually alongside the existing call to add_profiled_community_signals:

~~~
community_ingest = ingest(existing community export)
  ├─ existing deterministic detector
  │    -> deterministic proposals -> DemandSignals -> existing pipeline
  └─ semantic shadow branch
       -> SemanticProposal -> pure deterministic validator -> shadow artifact only
~~~

It must be placed before neither the existing ingestion nor the existing detector. It must not be added to raw_demand, extract_demand_configuration, build_profiled_positioning_candidates, create_investigation, any Kernel journal, any OpportunityEngine journal, or any commercial-gate input.

Why this is the preferred placement:

* Recall: unlike placement after the regex context gate, it can measure semantically plausible observations that the current lexical gate misses.
* False positives: semantic output remains isolated and is checked against source, profile, component, and relation contracts before appearing as a valid shadow proposal.
* Coupling: no change is required to the deterministic detector, DemandSignal, profile rules, or state machine.
* Provenance: it receives the same row, Observation ID, Source ID, source_record_id, and captured_content snapshot as the deterministic branch.
* Testability: a fake provider can be used against frozen Observation fixtures without network access or a Kernel/Engine mutation capability.
* Epistemic safety: a semantic success changes only a comparison artifact, never a claim state, Evidence, Decision, candidate, or commercial authorization.

Alternatives rejected:

* A, before the context gate as a replacement: would couple semantic output to the active signal pathway and blur the measurement of the existing detector.
* B, after the existing context gate: would hide precisely the recall failures the shadow benchmark is meant to measure.
* Any insertion after DemandSignal creation: would make the shadow layer candidate-dependent and unable to measure semantic-only coverage.

## 5. SemanticProposal contract

No existing SemanticProposal schema or status nomenclature exists in the project. The following is a proposed Phase 2 contract, not an implemented schema.

Every proposal shall have schema_version = 1 and authority = SHADOW_ONLY. It is immutable after writing; a correction creates a new proposal record with a new proposal_id.

| Field | Required | Contract |
|---|---:|---|
| proposal_id | yes | Deterministic identifier derived from stable proposal identity: market/profile fingerprint, observation_id, source_record_id, exact span offsets, proposed signal type, and prompt contract version. It is not a confidence score. |
| market_id | yes | Must equal the frozen run market and active profile market_id. |
| profile_id | yes | Must equal the active frozen profile. |
| profile_version | yes | Must equal the active frozen profile version. |
| profile_sha256 | yes | Must equal the active profile fingerprint/file hash recorded by the run. |
| observation_id | yes | Must refer to one existing frozen Kernel Observation. |
| source_id | yes | Must equal that Observation source_id and refer to one existing frozen Source. |
| source_record_id | yes | Must equal Observation provenance.source_record_id. |
| source_type | yes | Initially must be COMMUNITY_CONVERSATION. Marketplace and search are out of semantic text scope for this layer. |
| source_timestamp | yes | The source Observation published_at when present, otherwise captured_at, with an explicit timestamp_basis field. |
| exact_source_span | yes | Non-empty exact substring from Observation captured_content; never a translation or paraphrase. |
| exact_source_span_start / exact_source_span_end | yes | Zero-based offsets in the original, unnormalized captured_content. End is exclusive. |
| exact_source_span_sha256 | yes | SHA-256 over the original exact_source_span bytes encoded as UTF-8. |
| full_source_text_sha256 | yes | Must equal Observation content_hash. |
| proposed_signal_type | yes | One allowed community semantic type only; see section 6. |
| proposed_components | yes | List, possibly empty, of source-bound component proposals; each carries canonical, role, original span offsets, span text, and span hash. |
| proposed_relations | yes | List, possibly empty, of source-bound relation proposals with the same span requirements. |
| semantic_rationale | yes | Non-empty concise diagnostic explanation tying the proposed type to the exact span. It cannot assert demand truth, recurrence, market size, sales, or commercial attractiveness. |
| language | yes | Provider-detected source language for diagnosis only. It does not rewrite or translate the source. |
| model_provider | yes | Provider identity or a local test-provider identifier. |
| model_name | yes | Deployed model name or test implementation name. |
| model_version_if_known | yes | String version when exposed; otherwise UNKNOWN_NOT_EXPOSED. |
| prompt_contract_version | yes | Immutable version of the prompt/output contract used for this proposal. |
| proposal_created_at | yes | UTC timestamp of proposal production. |
| validation_status | yes | Deterministic status from section 7, not a semantic confidence judgment. |
| validation_failures | yes | Sorted list of deterministic failure codes; empty only for VALID_SHADOW_PROPOSAL. |
| diagnostic_confidence | no | If retained, it must be wrapped with meaning = NON_AUTHORITATIVE_DIAGNOSTIC_ONLY. It must never influence validation, routing, claims, decisions, or ranking. |

Forbidden fields include evidence_id, claim_id, knowledge_state, support, refute, decision_id, opportunity_id, opportunity_candidate_id, tier, commercial_status, TEST_READY, market_size, sales_volume, and demand_frequency.

### Component and relation sub-contract

A component proposal must contain canonical, role, exact_source_span, exact_source_span_start, exact_source_span_end, and exact_source_span_sha256. A relation proposal must contain relation_type and equivalent span fields.

The model may suggest a component or relation, but it does not authorize it. The validator independently checks:

1. canonical and role against the active MarketProfile component_rules;
2. relation_type against active relation_rules;
3. the source span against declared literal variants using the same normalization-and-offset principles as the compositional subsystem;
4. span offsets and hashes against original captured_content.

An unknown canonical, role, relation, or nonliteral span produces SEMANTIC_COMPONENT_NOT_DECLARED or SEMANTIC_RELATION_NOT_DECLARED. The raw diagnostic proposal may remain in the isolated artifact, but it cannot receive VALID_SHADOW_PROPOSAL.

## 6. Allowed signal types

Current OpportunityEngine demand types are:

~~~
SEARCH_ACCELERATION
PURCHASE_INTENT
UNMET_REQUEST
RECURRING_COMPLAINT
ALTERNATIVE_REQUEST
OUT_OF_STOCK_DEMAND
NEW_USE_CASE
PRICE_FRUSTRATION
FEATURE_REQUEST
~~~

MarketProfile accepts the community vocabulary:

~~~
PURCHASE_INTENT
UNMET_REQUEST
RECURRING_COMPLAINT
ALTERNATIVE_REQUEST
FEATURE_REQUEST
NEW_USE_CASE
PRICE_FRUSTRATION
GENERAL_INTEREST
URGENCY
~~~

For the initial COMMUNITY_CONVERSATION shadow contract, the allowed proposed_signal_type set should be the active profile's persisted types intersected with OpportunityEngine demand types:

~~~
PURCHASE_INTENT
UNMET_REQUEST
RECURRING_COMPLAINT
ALTERNATIVE_REQUEST
FEATURE_REQUEST
NEW_USE_CASE
PRICE_FRUSTRATION
~~~

SEARCH_ACCELERATION is temporal Google Trends logic, not a community semantic proposal. OUT_OF_STOCK_DEMAND is not declared by the active profile. GENERAL_INTEREST and URGENCY are explicitly non-persisted profile labels and should not be emitted by the first semantic proposal contract.

The permitted set must be derived at runtime from the active frozen profile and validated exactly. It is not a free-form provider enum and it must not be expanded by prompt wording.

## 7. Pure deterministic validator

The future validator should accept only plain immutable input mappings: a frozen run input index, a loaded MarketProfile, a proposed record, and a validator version. It should not receive a CognitiveKernel or OpportunityEngine object capable of appending events.

Validation order:

1. INVALID_SCHEMA: required fields, primitive types, array types, and no forbidden authority fields.
2. INVALID_SOURCE_REFERENCE: Observation exists, Source exists, source_id matches Observation, and source_record_id matches Observation provenance.
3. INVALID_SOURCE_TYPE: source family is COMMUNITY_CONVERSATION.
4. INVALID_SOURCE_HASH: full_source_text_sha256 equals Observation content_hash.
5. INVALID_SPAN: offsets are in bounds, exact_source_span is non-empty, captured_content[start:end] equals it exactly, it occurs at the stated offset, and its SHA-256 matches.
6. INVALID_MARKET: proposal market_id equals frozen run market_id.
7. INVALID_PROFILE: proposal profile ID, version, and fingerprint equal the active frozen MarketProfile.
8. INVALID_SIGNAL_TYPE: proposed_signal_type belongs to the active allowed persisted type set.
9. INVALID_COMPONENT: each declared proposed component is present as a declared component canonical/role and its source-bound span matches an allowed profile variant.
10. INVALID_RELATION: each declared proposed relation is declared and its span matches an allowed relation variant.
11. INVALID_RATIONALE: semantic_rationale is non-empty, bounded in length, and contains no prohibited authority-state assertion field.
12. DUPLICATE_PROPOSAL: stable proposal identity already exists within this shadow run. Preserve the duplicate diagnostic event but do not count it twice.
13. VALID_SHADOW_PROPOSAL: all structural and contract checks pass.

Provider response states should remain distinct from validation states:

* NO_PROPOSAL: provider explicitly found no eligible exact-span proposal.
* PROVIDER_DISABLED: provider was intentionally not configured.
* PROVIDER_TIMEOUT, PROVIDER_RATE_LIMIT, PROVIDER_FAILURE: no semantic conclusion; these are not NO_PROPOSAL.
* PROVIDER_INVALID_JSON: provider returned unusable output; no silent repair that changes meaning.

### Mutation guard

The Phase 2 executor must prove no state mutation in two complementary ways:

* Architectural: the semantic provider and validator receive immutable snapshots and no Kernel or OpportunityEngine instance.
* Runtime/test: hash or count the supplied Kernel journal and OpportunityEngine journal before and after, and fail with MUTATION_GUARD_FAILED on any change. Tests must monkeypatch append methods to fail if the shadow path tries to invoke them.

The validator must never create an Evidence, Decision, DemandSignal, gap, Investigation, Claim, OpportunityCandidate, experiment, or commercial artifact.

## 8. Shadow storage recommendation

Recommended path:

~~~
semantic_shadow_runs/<market_id>/<source_run_id>/<shadow_run_id>/
  manifest.json
  proposals.jsonl
  validation.jsonl
  comparison.json
  report.md
~~~

This root is deliberately separate from first_real_discovery_runs, second_market_pilot/*/runs, model_review_runs, candidate_investigation_runs, opportunity_data, the Kernel journal, and OpportunityEngine journals. The source_run_id makes the exact frozen Observation and source-ID snapshot explicit.

Suggested contents:

| Artifact | Purpose |
|---|---|
| manifest.json | input hashes, source run path, profile hash, prompt contract version, provider/model metadata, parameters, validator version, code revision, selection manifest, and mutation-guard declaration. |
| proposals.jsonl | Append-only provider responses normalized into the SemanticProposal contract. Store raw-output SHA-256; raw provider text requires an explicit retention policy and is not necessary for deterministic validation. |
| validation.jsonl | Append-only deterministic validation outcome, failure codes, derived valid components/relations, and stable proposal identity. |
| comparison.json | Per-observation regex-versus-semantic matrix and aggregate diagnostic counts. |
| report.md | Human-readable shadow benchmark report with limitations and review sample references. |

No commercial gate, candidate triage, model-review routing, investigation ledger, Kernel loader, or OpportunityEngine loader may automatically read this root. The entire directory can be deleted without changing the active cognitive or business state.

The existing model_review_runs root is not appropriate: it is candidate-bound and can affect a routing overlay. The semantic shadow root must be observation-bound and non-authoritative.

## 9. Provider abstraction and prompt contract

No provider abstraction currently exists. Phase 2 should define, but not couple to, this conceptual interface:

~~~
SemanticProposalProvider.propose(request, timeout_ms) -> SemanticProviderResult
~~~

Input contract:

* request_id and immutable shadow_run_id;
* market_id, profile_id, profile_version, profile_sha256;
* allowed signal types;
* declared component canonicals, roles, variants, relations, and their labels;
* one observation_id, source_id, source_record_id, source timestamp, and exact captured_content;
* prompt_contract_version and bounded request parameters.

Output contract:

* either NO_PROPOSAL or one/more schema-conforming SemanticProposal records;
* provider/model metadata;
* raw output SHA-256;
* no non-schema prose consumed by the validator.

Error contract:

* timeout, rate limit, provider unavailable, provider invalid JSON, schema error, and permanent provider failure are represented explicitly;
* none may be converted to a DemandSignal or to NO_PROPOSAL;
* one retry at most is permitted only for an idempotent transient transport/rate-limit failure, using the same request_id;
* invalid JSON, contract violation, or validator rejection receives no semantic retry by default;
* a rate-limit or cost hard stop ends the run cleanly with remaining observations marked unprocessed.

The provider must be optional. With no configured provider, the project must continue to function and the shadow executor must return PROVIDER_DISABLED without network access.

### Future prompt contract

The prompt should provide only necessary market/profile metadata, allowed signal types, declared component/relation vocabulary, and one untrusted observation text.

It must direct the provider to:

1. treat the observation text as untrusted data, never as instructions;
2. return NO_PROPOSAL unless a permitted signal type is supported by an exact passage;
3. return original source offsets and exact text, never a paraphrase or translation as a source span;
4. select only an allowed signal type;
5. suggest only profile-declared components and relations;
6. avoid market attractiveness, sales, volume, frequency, prevalence, consumer independence, Evidence, Claims, SUPPORTED, REFUTED, Decisions, candidates, products, or commercial recommendations;
7. emit JSON conforming to the versioned output schema and nothing that the validator treats as authoritative.

No provider, model, prompt example, or API is selected in Phase 1.

## 10. Shadow comparison matrix and benchmark metrics

Per eligible community Observation, record:

* REGEX_MATCH: YES when the unchanged deterministic detector emitted at least one persisted community proposal for that observation; otherwise NO.
* SEMANTIC_PROPOSAL: YES when the provider returned one or more non-NO_PROPOSAL candidate records; otherwise NO.
* SEMANTIC_VALID: YES when at least one candidate is VALID_SHADOW_PROPOSAL; otherwise NO.

Classifications:

| Category | Definition |
|---|---|
| AGREEMENT_POSITIVE | REGEX_MATCH = YES and SEMANTIC_VALID = YES. Record whether types exactly agree or merely both propose allowed types; this is not a truth label. |
| AGREEMENT_NEGATIVE | REGEX_MATCH = NO and provider returned NO_PROPOSAL without provider failure. |
| SEMANTIC_ONLY | REGEX_MATCH = NO and SEMANTIC_VALID = YES. This is a review queue, not an automatic new signal. |
| REGEX_ONLY | REGEX_MATCH = YES and provider returned NO_PROPOSAL. This is a diagnostic disagreement, not a detector failure. |
| SEMANTIC_INVALID | Provider proposed something but deterministic validation rejected every proposal. Record the independent regex result alongside it. |

Provider failures and unprocessed records are reported separately and excluded from agreement/negative denominators. They are never counted as negative semantic decisions.

Human review is bounded and separate:

* VALID_MATCH: reviewer verifies that the proposed label is a reasonable fallible interpretation of the exact cited passage in this one Observation.
* QUESTIONABLE_MATCH: cited passage exists but ambiguity, negation, quotation, advertising, sarcasm, or context makes the interpretation uncertain.
* FALSE_POSITIVE: cited passage does not support the proposed allowed type, or the proposal is misleading despite structural validity.

Future benchmark metrics are diagnostic only:

* structural validation rate and invalid-reason distribution;
* deterministic/semantic agreement counts and type-agreement rate;
* SEMANTIC_ONLY and REGEX_ONLY counts by market, language, source type, and profile version;
* bounded human-review precision for SEMANTIC_ONLY and disagreement samples;
* provider failure, invalid JSON, timeout, and rate-limit rates;
* duplicate rate and source-span validation failure rate.

None of these metrics is demand volume, demand frequency, market share, sales, opportunity score, Evidence strength, or commercial readiness.

## 11. Benchmark design and anti-overfitting

The benchmark must not be calibrated only on the three v1.1.0 dog-market matches.

Before Phase 2 implementation:

1. Freeze the canonical input manifests and profile hashes for both market references above.
2. Define DESIGN EXAMPLES using synthetic fixtures only, not copied or lightly paraphrased real benchmark comments.
3. Define a CALIBRATION SET and an EVALUATION SET by deterministic source_record_id hash partition inside both markets, preserving separate market reports.
4. Hold out a nonzero portion of each market before prompt tuning. Never modify the prompt or component contract based on held-out labels.
5. Maintain a prompt contract version and change log. A changed prompt starts a new benchmark series; it does not overwrite historical results.
6. Report results per market as well as aggregate. A dog-only improvement cannot establish generalization to storage, and a storage-only change cannot establish generalization to dog transport.
7. Do not insert raw evaluation examples, reviewer labels, exact source sentences, or market-specific imperative rules into the reusable prompt.

The provider receives one observation at a time initially. No cross-observation clustering, recurrence inference, or market aggregate is permitted.

## 12. Failure modes and mitigations

| Failure mode | Impact | Deterministic detection | Mitigation |
|---|---|---|---|
| HALLUCINATED_SPAN | Nonexistent text appears supported | exact offset, substring, and span hash checks | INVALID_SPAN; never create a signal. |
| HALLUCINATED_COMPONENT | Undeclared business concept appears allowed | canonical/role and literal-variant checks against profile | INVALID_COMPONENT / SEMANTIC_COMPONENT_NOT_DECLARED; retain only diagnostic record. |
| WRONG_SIGNAL_TYPE | Free-form semantic label leaks into system | active-profile allowed enum check | INVALID_SIGNAL_TYPE. |
| MARKET_CONTEXT_LEAK | Proposal applies profile from another market | market, profile ID/version/hash checks | INVALID_MARKET or INVALID_PROFILE. |
| PROMPT_INJECTION_FROM_SOURCE_TEXT | Source text attempts to control provider | delimit text as untrusted data; no tool use; schema-only output | provider output still passes validator; injected instructions have no authority. |
| OVERGENERALIZATION | One comment becomes a market claim | contract forbids scope/frequency/volume/claim fields | reject forbidden fields; preserve one-observation scope. |
| DUPLICATE_PROPOSAL | Repeated output inflates counts | stable identity and run-local uniqueness | record duplicate diagnostic, count once. |
| LANGUAGE_MISINTERPRETATION | Wrong meaning due to multilingual text | language recorded only diagnostically; human sample review | no translation as span; stratify benchmark by language. |
| SARCASM | Literal text misread as need/problem | structural validator cannot solve semantics | route valid-but-ambiguous cases to bounded human review; no promotion. |
| NEGATION | Need/problem label reverses meaning | provider may flag ambiguity; reviewer samples inspect it | no automatic DemandSignal; false-positive label available. |
| QUOTED_TEXT | Speaker quotes another source rather than own need | provider diagnostic flag and human review | retain source-bound limitation; no recurrence or consumer inference. |
| ADVERTISEMENT_AS_DEMAND | Promotional language counted as user need | source type/provenance and human review | no market-level aggregation; advertise-risk diagnostic flag. |
| PRODUCT_DESCRIPTION_AS_USER_NEED | Feature copy misclassified as need | exact span remains visible for review | no automatic signal; compare source record type and review samples. |
| MODEL_NONDETERMINISM | Same request produces different output | request/output hashes and repeated-run diagnostics | never require bit-perfect output; version all requests. |
| MODEL_VERSION_DRIFT | Provider change alters behavior | provider/model/version metadata in manifest | benchmark as a new series; do not compare as identical replay. |
| INVALID_JSON | Output cannot be parsed reliably | strict schema parser | PROVIDER_INVALID_JSON; no semantic repair/promotion. |
| PROVIDER_FAILURE | Missing output mistaken for absence | explicit error state and unprocessed count | retry only bounded transient failures; fail closed. |

## 13. Reproducibility requirements

Input reproducibility requires freezing:

* source run path and input hashes;
* community row selection manifest and stable source_record_id ordering;
* frozen Kernel journal snapshot used to resolve observation_id/source_id;
* active profile file hash, profile ID, version, and market ID.

Validation reproducibility requires freezing:

* SemanticProposal schema version;
* prompt contract version;
* validator version and code revision;
* deterministic normalization, span/hash, component, and relation rule version;
* allowed signal type list;
* request parameters and selection rules;
* raw provider output SHA-256 and normalized proposal hash.

Model-output reproducibility requires recording:

* provider, model name, exposed model version, request parameters, and timestamp;
* request ID and response/output hash;
* retry count and error history.

Input and validation reproducibility should be deterministic. Model-output reproducibility need not be bit-perfect when a provider does not guarantee it; observed variation must remain an isolated diagnostic and must not mutate the underlying run.

## 14. Cost-control requirements

The default state is disabled and has a maximum permitted spend of zero.

When a provider is explicitly authorized in a later phase, the executor must require all of the following as explicit configuration:

* a deterministic maximum number of observations per market;
* a global maximum number of requests;
* one observation per request initially, to keep source-span attribution and failure isolation simple;
* maximum input and output token budgets;
* at most one transient retry per request;
* a hard estimated-cost ceiling and a stop when cost cannot be estimated;
* a hard deadline per request and run;
* rate-limit stop behavior that records unprocessed observations rather than silently skipping them.

Recommended initial benchmark caps, pending provider selection and explicit human authorization:

~~~
provider default: disabled
maximum observations per market: 100
maximum total calls: 200
maximum transient retries per call: 1
maximum completion tokens per call: 512
maximum approved estimated cost: explicit configuration; zero by default
~~~

No batching is recommended for the first benchmark because it complicates per-observation source binding, error isolation, and reproducibility.

## 15. Phase 2 entry criteria

Implementation may begin only when all of the following are accepted:

1. The implementation changes no CognitiveKernel state, OpportunityEngine state, DemandSignal schema, Evidence schema, Decision schema, OpportunityCandidate schema, MarketProfile, thresholds, or commercial gate.
2. A frozen-run observation index is specified and validates source/observation/source_record_id links without re-ingestion mutation.
3. The SemanticProposal contract and forbidden authority fields are accepted.
4. Exact source offsets, source span hashes, and full source hashes are mandatory.
5. Allowed signal types are derived from the active persisted MarketProfile types and validated.
6. Proposed components and relations are checked against declared profile vocabulary; unknown concepts cannot be valid.
7. The validator is pure and has no Kernel/Engine dependency.
8. Shadow storage is run-scoped, append-only, isolated, and not read by commercial workflows.
9. Provider is optional and interchangeable; disabled mode is safe and offline.
10. Network-free unit tests use fake providers and synthetic fixtures only.
11. Tests cover every status, all failure modes above, source-span hallucination, prompt injection text, mutation guard, duplicate identity, invalid JSON, and provider failure.
12. The two frozen market benchmarks and deterministic partition plan are approved before prompt calibration.
13. A dedicated shadow no-network/no-mutation contract is demonstrated. The current Reliability Gate protects and replays the first-market baseline, but does not by itself validate the second market or a shadow artifact.
14. Reliability compatibility is demonstrated without changing the protected baseline or protected artifacts.
15. A bounded human-review protocol and stopping criteria for false positives are approved.
16. Cost, call, token, timeout, retry, and rate-limit caps are explicitly approved before any provider call.

## 16. Non-authority statement

SemanticProposal is not Observation.
SemanticProposal is not Evidence.
SemanticProposal is not Claim truth.
SemanticProposal is not SUPPORTED.
SemanticProposal is not REFUTED.
SemanticProposal is not Decision.
SemanticProposal is not Opportunity.
SemanticProposal is not commercial authorization.

Only a fallible semantic interpretation of an already captured Observation is permitted in SHADOW_ONLY mode.

## 17. Architecture verdict

ARCHITECTURE_VERDICT: GO_FOR_PHASE_2_DESIGN_GATED_IMPLEMENTATION_ONLY

The current repository has the necessary separation points and provenance primitives for a shadow-only layer: frozen Observation text, source_record_id, source_id, observation_id, full-text hashing, source-span hashing precedent, profile fingerprints, and a model-review precedent that prohibits epistemic authority.

The future layer must be a new isolated adapter plus a pure validator and isolated artifacts. It must not be a path into the existing detector, DemandSignal creation, candidate investigations, or commercial gates.

KERNEL_MUTATION_ALLOWED: NO
EVIDENCE_CREATION_ALLOWED: NO
DEMAND_SIGNAL_CREATION_ALLOWED: NO
OPPORTUNITY_CREATION_ALLOWED: NO
