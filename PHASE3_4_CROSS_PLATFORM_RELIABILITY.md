# Phase 3.4 — Cross-platform Reliability Normalization

## Problem

A Docker/Linux replay of the frozen Windows discovery baseline produced four differences in
`volatility_population_stddev`. Each difference was exactly one IEEE-754 ULP (unit in the last place).
All compositional, kernel, and opportunity-engine fingerprints remained identical.

## Resolution

- Historical baseline files remain unchanged.
- Raw computation outputs remain unchanged.
- Exact semantic fingerprints remain unchanged and continue to be reported as forensic hashes.
- Cross-platform semantic comparison now tolerates at most **2 ULPs** for float-to-float values.
- Non-float values remain exact.
- Float changes beyond the 2-ULP budget remain regressions.
- Global regression status is derived from the bounded semantic diff rather than exact hash equality.

## Validation

- Reliability targeted tests: 20 passed.
- Full top-level test suite split into two batches: 376 + 376 passed.
- Total: 772 passed.
- Global Reliability Gate: PASS.
- DISCOVERY_REGRESSION: PASS.
- DETERMINISM: PASS.
- PROTECTED_FILES_CHANGED: 0.
- UNEXPECTED_DIFFERENCES_COUNT: 0.
- NETWORK_USED: false.
- CREDENTIAL_ACCESS: false.
