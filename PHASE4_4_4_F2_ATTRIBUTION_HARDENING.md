# PHASE 4.4.4-F2 — Attribution Hardening

Scientific role: targeted prompt hardening after a frozen regression baseline.

Frozen baseline:
- 20 attribution cases
- TP=10
- FN=0
- TN=6
- FP=4
- accuracy=0.80
- recall=1.00
- specificity=0.60

Observed defect class: `THIRD_PERSON_ONLY`.

This phase changes exactly one semantic area in Stage A: the provider instruction
now requires a mandatory attribution gate before `PROPOSAL`.

It does not:
- change the Stage-A structured-output schema
- change the live adapter
- change ontology mapping
- change the decoupled pipeline
- change the legacy semantic provider
- add examples or observed benchmark names to the prompt

A new live comparison is required after this offline patch. No generalization
claim is permitted from the targeted attribution regression.
