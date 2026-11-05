# Intentional change manifests

The reliability gate never updates baselines automatically.

A future intentional change must be recorded separately before a new baseline is created. A manifest should contain at least:

- `change_id`
- `date`
- `component`
- `reason`
- `expected_paths_changed`
- `old_behavior`
- `new_behavior`
- `affected_baselines`
- `tests_proving_new_behavior`
- `approval_status`

The existing baseline is never overwritten. Baseline creation/update is deliberately **not implemented** by `run_reliability_gate.py`; this prevents a red regression from becoming green by silently accepting itself.
