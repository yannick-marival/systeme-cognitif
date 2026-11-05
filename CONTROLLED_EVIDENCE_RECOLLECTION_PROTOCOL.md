# Controlled Evidence Recollection Protocol — Phase 3.2

## Purpose

Recollect only the `COMMUNITY_CONVERSATION` source required to make author provenance measurable for the Evidence Accumulation gate. The operation is a candidate collection and never an automatic replacement of the canonical second-market import.

## Frozen scope

- Market: `FR_DOG_CAR_TRAVEL_ACCESSORIES`
- Seeds: exactly those in `pilot_dog_car_travel_5_seeds.json`
- Source: official YouTube Data API v3 only
- Default bound: 5 videos/query, 1 comment page/video, replies disabled
- Publication window: inherited from the pilot (`2025-09-12` through `2026-09-12`)
- Comment text remains public source content.
- Commenter display name, channel URL, profile image and raw author channel ID are not persisted.
- When `authorChannelId.value` exists, only `SHA-256("youtube-author-channel-id-v1:" + value)` is persisted as `author_fingerprint_sha256`.

## Isolation

The candidate is written under:

`controlled_recollection_runs/FR_DOG_CAR_TRAVEL_ACCESSORIES/<run_id>/community_candidate.json`

The canonical file:

`second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/opportunity_imports/community.json`

is hash-guarded and is never written by the recollection or exit-control runner.

## Exit control

A candidate is `PASS_ADMISSIBLE_FOR_EXPLICIT_PROMOTION_REVIEW` only when all checks pass:

1. candidate is non-empty;
2. at least 4 distinct `author_fingerprint_sha256` values;
3. at least 3 distinct YouTube video containers;
4. zero duplicate comment IDs;
5. every persisted author fingerprint is a lowercase 64-hex SHA-256;
6. zero raw commenter identity keys (`authorChannelId`, `authorChannelUrl`, `authorDisplayName`, `authorProfileImageUrl`);
7. the full three-family real-import contract is READY when the candidate replaces community **only inside the validation call**;
8. canonical `community.json` hash is unchanged;
9. an isolated profile-aware discovery reconstruction completes;
10. Provenance Readiness on that isolated run is `PROVENANCE_CAPABLE`;
11. isolated reconstruction creates 0 Evidence, 0 Decision and 0 OpportunityCandidate.

A PASS is **not** Evidence, is **not** `INVESTIGATION_READY`, and does not promote the candidate. Promotion requires a later explicit reviewed step.
