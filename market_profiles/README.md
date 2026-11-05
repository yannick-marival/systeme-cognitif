# Declarative Market Profiles

A Market Profile externalizes domain vocabulary from the discovery engine. It is configuration, not Evidence or truth.

Each profile declares:

- immutable market identity and version;
- the five pre-registered seed topics;
- authorized source families;
- community-context terms and deterministic signal-proposal regexes;
- compositional components, roles, literal variants and relations;
- marketplace temporal mode and forbidden inference boundaries.

A profile may change only through an explicit new `profile_version`; historical profiles should remain available so runs are reproducible.

The frozen first-market baseline `20260911T172216Z` continues to use its historical code path. New markets use the profile-aware adapters. A profile never creates Evidence, Decision, OpportunityCandidate, TEST_READY status or commercial authorization.
