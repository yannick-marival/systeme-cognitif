# Phase 4.2.1 — Structured Output Schema Compatibility Fix

## Cause
The live smoke reached OpenAI but all three requests returned HTTP 400 before token generation.
The Phase 4.2 strict Structured Outputs schema used JSON Schema keywords not supported by the OpenAI Structured Outputs subset (`uniqueItems`, and string `minLength`).

## Fix
- remove unsupported provider-side keywords from the OpenAI JSON Schema;
- keep the same constraints in the existing deterministic local parser/validator;
- expose a bounded, secret-free API error diagnostic for future HTTP failures;
- preserve SHADOW_ONLY and all authority guards.

## Authority invariants
- kernel mutation: false
- evidence creation: false
- decision creation: false
- opportunity creation: false
- automatic promotion: false

## Validation performed
- targeted Phase 4.1/4.2/4.2.1 tests: 30 passed
- Reliability tests: 20 passed
- Reliability Gate: PASS
- protected files changed by Reliability Gate: 0
- unexpected differences: 0

The full project suite should be re-run in the canonical Docker Linux runtime after installation.
