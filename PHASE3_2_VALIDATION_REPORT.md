# Phase 3.2 — Controlled Recollection Validation Report

## Scope

Phase 3.2 adds an isolated, bounded YouTube community recollection candidate
path and a deterministic exit control. It exists only to repair future author
provenance availability for Evidence Accumulation.

## Frozen default collection bounds

- 5 seed topics from the existing pilot
- 5 videos per query
- 1 comment page per video
- replies disabled
- official YouTube Data API v3 only
- same frozen publication window from the pilot

## Privacy/provenance rule

When the public API exposes `authorChannelId.value`, the candidate stores only a
one-way SHA-256 fingerprint namespaced with `youtube-author-channel-id-v1:`.
Raw author channel ID, display name, profile URL, channel URL and profile image
are not persisted.

## Exit-control rule

A candidate is admissible for a later explicit promotion review only if:

- non-empty candidate;
- >= 4 distinct author fingerprints;
- >= 3 distinct video containers;
- zero duplicate comment IDs;
- all author fingerprints are valid lowercase SHA-256 values;
- zero forbidden raw author identity fields persisted;
- complete three-family real-import validation is READY;
- canonical community import hash is unchanged;
- isolated profile-aware reconstruction completes;
- Provenance Readiness becomes `PROVENANCE_CAPABLE`;
- isolated reconstruction creates zero Evidence, Decision, OpportunityCandidate.

There is no automatic promotion path.

## Validation results

- Focused Evidence/Semantic/real-import/recollection suite: `79 passed`
- Complete project suite: `764 passed`
- Global Reliability Gate: `PASS`
- Protected files changed: `0`
- Unexpected semantic differences: `0`
- Network used during validation: `false`
- Credential access during validation: `false`
- Explicit no-network guard: attempting collection without `--confirm-network`
  returns `CONTROLLED_RECOLLECTION_NETWORK_CONFIRMATION_REQUIRED` before an
  output run is created.
- Offline injected-client end-to-end fixture: 5 distinct author fingerprints,
  5 distinct video containers, isolated reconstruction, `PROVENANCE_CAPABLE`,
  and 0 Evidence / 0 Decision / 0 OpportunityCandidate.

## Important limitation

The actual live YouTube recollection was not executed in the validation
environment because the user's local API credential is not available there and
must never be copied or displayed. The patch is ready for the explicit local
collection command on the canonical machine.
