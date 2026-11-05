# Phase 3.3.1 — Windows test-path portability correction

Date: 2026-09-13

## Trigger

On the canonical Windows project, Phase 3.3 installed correctly but the six new
`tests/test_controlled_evidence_promotion.py` tests failed before the review step with
`WinError 206` because pytest's temporary root plus the Evidence Readiness shadow path
exceeded the classic Windows path-length limit.

The runtime promotion implementation did not fail. The pre-existing 764 tests passed.
No promotion or review packet was created because the install script stopped on the
failed test gate.

## Correction

Only the Phase 3.3 test harness is changed:

- temporary fixture project directory: `project` -> `p`;
- synthetic collection run id: `fixture_collection` -> `c`;
- synthetic review/promotion ids shortened;
- the protocol-owned `exit_control` directory name is intentionally unchanged.

No production/runtime module is changed by Phase 3.3.1.

## Validation in build environment

- focused Phase 3.3 promotion tests: `6 passed`;
- Global Reliability Gate: `PASS`;
- `PROTECTED_FILES_CHANGED = 0`;
- `UNEXPECTED_DIFFERENCES_COUNT = 0`;
- `NETWORK_USED = false`;
- `CREDENTIAL_ACCESS = false`.

The remaining 764 tests are byte-for-byte the same tests/runtime that already passed on
the user's Windows canonical project immediately before the six path-length failures.
The Windows full-suite confirmation is intentionally left to the canonical machine.

## Safety

No canonical data is promoted by installing this correction. Explicit review and
explicit promotion remain separate actions.
