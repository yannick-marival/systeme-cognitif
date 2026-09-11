# Cognitive Kernel conformance audit

Date: 2026-09-09
Scope: `cognitive_kernel/` and its isolated contract tests only. Legacy
collectors, the historic opportunity pipeline, API and dashboard are not a
source of cognitive authority and are not covered by this gate.

## Method

The audit inspected the implementation, the target/state-machine documents,
and the tests below. The initial isolated suite passed (19 tests). Missing
contracts were then added and the hardened suite passed with 30 tests:

```text
python -m pytest -q tests/test_cognitive_kernel.py \
  tests/test_cognitive_kernel_contracts.py \
  tests/test_cognitive_kernel_red_team.py \
  tests/test_cognitive_research.py tests/test_cognitive_business.py \
  tests/test_cognitive_adapters.py
30 passed
```

## Invariants I01–I18

| ID | Invariant | Implementation | Contract test | Status |
|---|---|---|---|---|
| I01 | Observation and Decision are immutable through public reads; revisions append events. | `CognitiveKernel.get`, `data`, `_append` and `history` in `cognitive_kernel/kernel.py`; no mutation API. | `test_i01_public_readers_cannot_rewrite_an_observation_or_decision` | PASS |
| I02 | An Evidence always references an existing Observation. | `candidate_evidence` loads the Observation before journaling. | `test_i02_i04_evidence_requires_existing_observation_and_claim` | PASS |
| I03 | Evidence excerpt and context must be verbatim-verifiable. | `admit_evidence` checks excerpt against captured content and context, then appends an admission record. | `test_invented_excerpt_is_rejected_and_never_supports`; `test_i03_modified_excerpt_is_rejected_with_an_explained_admission_record` | PASS |
| I04 | An Evidence always references an existing Claim. | `candidate_evidence` loads the Claim before journaling. | `test_i02_i04_evidence_requires_existing_observation_and_claim` | PASS |
| I05 | A Decision is bound to the active Claim version and matching, versioned Policy. | `create_claim`, `revise_claim_policy`, `evaluate_claim`. | `test_i11_i05_new_policy_creates_new_claim_version_and_keeps_old_decision` | PASS |
| I06 | Provenance traverses Observation → Evidence → Decision audit path. | Observation provenance, Evidence `provenance_snapshot`, Decision input Evidence IDs. | `test_i06_decision_audit_path_keeps_provenance_admission_excerpt_and_source` | PASS |
| I07 | Technical differences never establish independence. | `_status` returns `INDEPENDENCE_UNKNOWN` without a confirmed relation. | `test_domain_attack_stays_unknown_without_positive_independence` | PASS |
| I08 | Dependent copies do not count as independent support. | `_status` recognizes same Source and confirmed syndication/common-primary relations; evaluator counts confirmed independence only. | `test_i07_i08_two_syndicated_copies_or_domains_with_same_primary_do_not_corrobate`; `test_many_copies_of_one_source_do_not_create_generalized_support` | PASS |
| I09 | Unresolved support/refutation is not averaged. | `_contradiction_relations` plus `evaluate_claim` yield `UNKNOWN` and `CONTRADICTION_UNRESOLVED`. | `test_support_and_refutation_stay_unknown` | PASS |
| I10 | Missing evidence is not refutation. | `evaluate_claim` produces `UNKNOWN` and `RESEARCH_NOT_EXECUTED`. | `test_claim_without_research_is_unknown_not_refuted` | PASS |
| I11 | Decisions and Claim Policy revisions are historized. | Append-only events, Decision `supersedes`, Claim versions and `history`. | `test_new_decision_supersedes_previous_without_erasing_it`; `test_i11_i05_new_policy_creates_new_claim_version_and_keeps_old_decision` | PASS |
| I12 | LLM outputs remain proposals, never Decision authority. | Persistent Claim creation/revision/split reject `created_by="llm"`; LLM Evidence remains `CANDIDATE`; evaluator is the sole Decision writer. | `test_llm_cannot_create_a_persistent_claim`; `test_i12_i14_llm_proposal_and_legacy_scores_have_no_decision_authority` | PASS |
| I13 | Business projection reads but does not change cognition. | `opportunity_view` has no mutation path. | `test_business_view_reads_decisions_without_creating_a_score_or_state` | PASS |
| I14 | Scores and legacy confidence fields have no cognitive authority. | Evaluator never accepts score/ranking/reputation inputs; legacy adapter ignores them. | `test_lexical_or_score_like_input_has_no_decision_api`; `test_i12_i14_llm_proposal_and_legacy_scores_have_no_decision_authority` | PASS |
| I15 | An Observation is not Evidence and may serve zero or multiple Claims. | Registration is independent of Claim; Evidence is explicit and Claim-scoped. | `test_i15_an_observation_can_exist_without_claim_or_decision`; `test_i15_one_observation_can_yield_distinct_evidence_for_two_claims` | PASS |
| I16 | Multiple Evidence records from one Source remain dependent. | `_status` compares source IDs before any relation. | `test_i16_multiple_evidence_from_one_source_are_not_independent_units` | PASS |
| I17 | Rejected Evidence carries an explanation and remains historized. | `admit_evidence` appends `REJECTED` with `EVIDENCE_NOT_VERIFIABLE` and `supersedes`. | `test_i03_modified_excerpt_is_rejected_with_an_explained_admission_record` | PASS |
| I18 | Captured snapshots persist after a source later becomes inaccessible. | Journal stores Source, Observation content/hash, Evidence and Decision; `replay_decision` works offline. | `test_observation_snapshot_remains_after_source_would_be_unavailable`; `test_decision_replay_after_reload_is_stable_at_the_same_evaluation_time` | PASS |

## Explicit checks requested by the gate

- Append-only: PASS — all writes are journal events; public reads are defensive copies.
- Immutable Decision: PASS — no Decision mutation interface; later decisions supersede.
- Verbatim Evidence: PASS — admission rejects invented and modified excerpts.
- Claim versioning: PASS — policy revisions and splits append a version; previous decisions remain addressable.
- Provenance: PASS — absence is retained, never invented; present provenance is traceable.
- Supersession: PASS — Decision and admission/relation revisions carry explicit links.
- Contradiction: PASS — persisted relation + diagnostic, result remains `UNKNOWN`.
- Independence: PASS — only a positively justified, confirmed relation can contribute.
- LLM boundary: PASS — proposals are candidates; persistent cognitive authority is deterministic/human-gated.
- Business read-only: PASS — view creates neither Decision nor score.
- Legacy boundary: PASS — legacy import emits Source and Observation only.
- Inaccessible source: PASS — captured snapshot and reload replay do not require a live URL.
- Reproducibility: PASS — a Decision records its inputs, relation set, Policy version and evaluation time; offline replay checks them without creating an event.

## Gate results

```text
GATE_1 = PASS
GATE_2 = PASS
GATE_3 = PASS
```

No critical invariant is failing. The next implementation stage may use the
Kernel only through its public append/read APIs.
