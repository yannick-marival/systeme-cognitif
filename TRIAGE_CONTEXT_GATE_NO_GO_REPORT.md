# Triage Context Gates — No-Go Report

## Decision

No deterministic implementation is added for
SOURCE_SELF_COUNTEREVIDENCE plus LOCAL_CONTEXT_REQUEST.

The requested behaviour cannot be implemented generically and defensibly from
the current source text alone without either semantic overreach or rules that
overfit this market and its five known examples. The proposed change therefore
stops before modifying discovery, compositional representation, the Cognitive
Kernel, the Opportunity Engine, the existing triage artifact, or the real
datasets.

## Read-only baseline audited

Reference run:

~~~text
first_real_discovery_runs/20260911T172216Z/
~~~

The read-only audit established:

| Baseline item | Value |
| --- | ---: |
| Raw POSITIONING_GAP candidates | 13 |
| Canonical scopes after strict deduplication | 11 |
| Configuration families | 10 |
| Current Tier A / B / C | 5 / 5 / 1 |
| Strict duplicate merges | 2 |

Relevant source hashes:

~~~text
analysis.json              a27b129b51743ffea30e19d0acd5a02e6ed1e54d6f641df02b8c9060f04d3844
kernel-journal.json        74c5fa4833e8ea974c8b612a606af93dff520e8e7eb26490e0f255b1ad580dd5
opportunity-journal.json   cd1fff09f6a8c2bf625fb086f064d86f6efc0a49ed1a3f63c0a2dca2ed0ca603
~~~

The current triage is an artifact, not a reusable source-code layer:

~~~text
first_real_discovery_runs/20260911T172216Z/candidate_triage/
~~~

It records the existing Tier policy, the two duplicate merges, and source
hashes. It does not provide an implementation point at which to safely add
semantic context gates.

The discovery output itself is produced by
run_first_real_discovery.py::_build_positioning_candidates(). Its
compositional comparison functions are in opportunity_engine/compositional.py.
They were read only and are out of scope for this change.

## Traceability is available

The original source text can be located without copying it into a new artifact:

~~~text
analysis.json gap_candidates.positioning
  -> demand configuration / demand signal
  -> observation_id + source_record_id
  -> kernel-journal.json event with kind = observations
  -> record.captured_content
~~~

The corresponding composition, relations, supply comparisons, listing
configuration IDs, and marketplace observation IDs are already traceable in
analysis.json and candidate_triage.json.

## Why a complete deterministic extractor is not defensible

### SOURCE_SELF_COUNTEREVIDENCE — STRONG

A narrow, generic high-precision detector is possible for direct affirmative
availability or acquisition language, with explicit negation and conditional
guards. It can recognise statements structurally equivalent to “can find”,
“is sold”, or “I bought”, without encoding a retailer, a seed, a candidate ID,
or a product category.

That narrow detector is not enough to satisfy the requested phase on its own.
It is only an advisory lexical cue and cannot determine whether the referenced
offer covers the complete compositional configuration.

### SOURCE_SELF_COUNTEREVIDENCE — MODERATE

The required distinction depends on semantic coreference: a previously owned,
known, or adaptable object must be related to the candidate configuration,
while not being asserted as a complete existing offer. Generic regular
expressions cannot establish that relationship. A rule designed around the
current “previously owned column” example would encode the current market and
would violate the anti-overfitting constraint.

### LOCAL_CONTEXT_REQUEST

The bare syntax of a request such as “il faudrait …” cannot distinguish a
specific local-layout suggestion from a market-wide unmet demand. A narrow rule
requiring explicit first-person, possessive, or spatial anchors would miss the
current behavioural fixture. A broad rule that classifies every “il faudrait”
as local would overfit and generate false local-context labels.

## Consequence

Implementing either a broad lexical rule or candidate-specific exceptions
would risk exactly the forbidden semantic collapses:

~~~text
SOURCE_SELF_COUNTEREVIDENCE -> REFUTED
LOCAL_CONTEXT_REQUEST       -> REFUTED
KNOWN_SUPPLY_MENTION        -> FULL_CONFIGURATION_VISIBLE
~~~

None of those conversions is valid. No new context descriptor, routing change,
Tier change, or replay artifact has therefore been written.

## Recommended architecture for a future authorised phase

Use a separate upstream MODEL_REVIEW stage to produce constrained,
source-bound labels. The model review must not create Kernel knowledge,
Evidence, a Decision, a GapCandidate, or an OpportunityCandidate.

Suggested review record:

~~~json
{
  "review_method": "MODEL_REVIEW",
  "review_schema_version": 1,
  "source_record_id": "source record ID",
  "observation_id": "observation ID",
  "content_hash": "hash of the reviewed source text",
  "source_self_counterevidence": {
    "status": false,
    "strength": null,
    "rationale": "bounded reviewer rationale",
    "traceable_excerpt_or_locator": {
      "field": "captured_content",
      "field_sha256": "source text hash",
      "span": {"start": 0, "end": 0},
      "span_sha256": "excerpt hash"
    },
    "matched_basis": []
  },
  "local_context_request": {
    "status": false,
    "rationale": "bounded reviewer rationale"
  }
}
~~~

Then add a pure deterministic consumer with the following boundaries:

1. Validate source IDs, observation IDs, content hashes, locator hashes,
   schema version, and allowed descriptor values.
2. Reject untraceable or stale review records rather than inferring values.
3. Route only validated labels:
   - strong counterevidence cannot be Tier A unless a distinct, explicitly
     unmet supporting source is present;
   - moderate counterevidence is placed behind otherwise equivalent candidates;
   - local context alone cannot justify Tier A;
   - local context plus a specific explicit unmet/frustration/purchase/workaround
     signal may remain investigable.
4. Keep the descriptor separate from REFUTED,
   FULL_CONFIGURATION_VISIBLE, Kernel knowledge, and Evidence.
5. Replay only the triage against a fixture frozen from the source run, writing
   a separate candidate_triage_context_v2 artifact.

The future regression fixture should freeze the 13 raw candidate IDs, their
gap types, demand configurations, source/observation IDs, seeds, composition
and relation data, the 11 canonical scopes, deduplication mapping, input
manifest, and source hashes. It must deliberately exclude current Tier values
as a truth baseline.

## Actions not performed

- No discovery run
- No collector, import, API request, or network call
- No change to run_first_real_discovery.py
- No change to opportunity_engine/compositional.py
- No change to the Cognitive Kernel or Opportunity Engine
- No change to the 13 candidates, their composition, provenance, or source
  artifacts
- No fixture, context replay, or context-v2 artifact, because the feature
  implementation was stopped at the no-go gate
