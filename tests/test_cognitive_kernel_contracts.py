"""Adversarial contracts for the Cognitive Kernel invariants I01–I18."""
from __future__ import annotations

import pytest

from cognitive_kernel import CognitiveKernel, KernelError
from cognitive_kernel.adapters import import_legacy_article


def primary_setup():
    kernel = CognitiveKernel()
    kernel.register_policy("primary", "1", "PRIMARY_FACT", rationale="bounded observed fact")
    claim = kernel.create_claim(
        "The primary page states a bounded fact.", {"subject": "primary page"},
        "PRIMARY_FACT", "primary", "1",
    )
    return kernel, claim


def admitted(kernel, claim, locator, content, *, stance="SUPPORTS", primary=False):
    source = kernel.register_source(locator, primary_authenticated=primary)
    observation = kernel.register_observation(
        content, source["id"], provenance={"capture": "contract", "locator": locator},
    )
    candidate = kernel.candidate_evidence(
        claim["id"], observation["id"], content, "Context: " + content, stance,
    )
    return kernel.admit_evidence(candidate["id"])


def generalized_setup():
    kernel = CognitiveKernel()
    kernel.register_policy(
        "recurrence", "1", "GENERALIZED_CLAIM", rationale="declared scoped diversity",
        required_independent_units=2,
    )
    claim = kernel.create_claim(
        "The scoped problem is recurrent.", {"population": "P", "period": "T"},
        "GENERALIZED_CLAIM", "recurrence", "1",
    )
    return kernel, claim


def test_i01_public_readers_cannot_rewrite_an_observation_or_decision():
    kernel, claim = primary_setup()
    evidence = admitted(kernel, claim, "https://primary.example", "A bounded fact.", primary=True)
    decision = kernel.evaluate_claim(claim["id"], evaluation_time="2026-01-01T00:00:00+00:00")

    observation = kernel.get("observations", evidence["observation_id"])
    observation["captured_content"] = "rewritten"
    inspection = kernel.data
    inspection["decisions"][decision["id"]]["result"] = "REFUTED"
    event_view = kernel.events
    event_view[-1]["record"]["result"] = "REFUTED"

    assert kernel.get("observations", evidence["observation_id"])["captured_content"] == "A bounded fact."
    assert kernel.get("decisions", decision["id"])["result"] == "SUPPORTED"


def test_i02_i04_evidence_requires_existing_observation_and_claim():
    kernel, claim = primary_setup()
    source = kernel.register_source("https://primary.example", primary_authenticated=True)
    observation = kernel.register_observation("A bounded fact.", source["id"])

    with pytest.raises(KernelError, match="unknown observations"):
        kernel.candidate_evidence(claim["id"], "obs_missing", "A bounded fact.", "A bounded fact.", "SUPPORTS")
    with pytest.raises(KernelError, match="unknown claims"):
        kernel.candidate_evidence("clm_missing", observation["id"], "A bounded fact.", "A bounded fact.", "SUPPORTS")


def test_i06_decision_audit_path_keeps_provenance_admission_excerpt_and_source():
    kernel, claim = primary_setup()
    evidence = admitted(kernel, claim, "https://primary.example", "A bounded fact.", primary=True)
    decision = kernel.evaluate_claim(claim["id"])
    persisted = kernel.get("evidences", evidence["id"])
    observation = kernel.get("observations", persisted["observation_id"])
    source = kernel.get("sources", persisted["source_id"])

    assert decision["input_evidence_ids"] == [evidence["id"]]
    assert persisted["candidate_evidence_id"] == persisted["supersedes"]
    assert persisted["excerpt"] in observation["captured_content"]
    assert persisted["provenance_snapshot"] == observation["provenance"]
    assert source["canonical_locator"] == "https://primary.example"


def test_i07_i08_two_syndicated_copies_or_domains_with_same_primary_do_not_corrobate():
    for relation_type in ("SYNDICATED_FROM", "SAME_PRIMARY_SOURCE"):
        kernel, claim = generalized_setup()
        first = admitted(kernel, claim, "https://one.example/post", "The scoped problem is recurrent.")
        second = admitted(kernel, claim, "https://two.example/post", "The scoped problem is recurrent.")
        relation = kernel.propose_relation(first["id"], second["id"], relation_type, "observed common origin")
        kernel.confirm_relation(relation["id"], "verified common origin")

        decision = kernel.evaluate_claim(claim["id"])

        assert decision["result"] == "UNKNOWN"
        assert set(decision["evidence_dependency_statuses"].values()) == {"DEPENDENT"}


def test_i15_an_observation_can_exist_without_claim_or_decision():
    kernel = CognitiveKernel()
    source = kernel.register_source("https://unclassified.example")
    observation = kernel.register_observation("Raw report, not yet interpreted.", source["id"])

    assert kernel.get("observations", observation["id"])["captured_content"]
    assert not [event for event in kernel.journal() if event["kind"] in {"claims", "decisions"}]


def test_i15_one_observation_can_yield_distinct_evidence_for_two_claims():
    kernel = CognitiveKernel()
    kernel.register_policy("primary", "1", "PRIMARY_FACT", rationale="bounded fact")
    one = kernel.create_claim("The page mentions price.", {"subject": "price"}, "PRIMARY_FACT", "primary", "1")
    two = kernel.create_claim("The page mentions availability.", {"subject": "stock"}, "PRIMARY_FACT", "primary", "1")
    source = kernel.register_source("https://primary.example", primary_authenticated=True)
    observation = kernel.register_observation("Price is 20. Availability is in stock.", source["id"])
    first = kernel.admit_evidence(kernel.candidate_evidence(
        one["id"], observation["id"], "Price is 20.", "Price is 20. Availability is in stock.", "SUPPORTS",
    )["id"])
    second = kernel.admit_evidence(kernel.candidate_evidence(
        two["id"], observation["id"], "Availability is in stock.", "Price is 20. Availability is in stock.", "SUPPORTS",
    )["id"])

    assert first["observation_id"] == second["observation_id"] == observation["id"]
    assert kernel.evaluate_claim(one["id"])["result"] == "SUPPORTED"
    assert kernel.evaluate_claim(two["id"])["result"] == "SUPPORTED"


def test_i16_multiple_evidence_from_one_source_are_not_independent_units():
    kernel, claim = generalized_setup()
    source = kernel.register_source("https://single.example")
    for text in ("The scoped problem is recurrent.", "The scoped problem occurs again."):
        observation = kernel.register_observation(text, source["id"])
        kernel.admit_evidence(kernel.candidate_evidence(
            claim["id"], observation["id"], text, "Context: " + text, "SUPPORTS",
        )["id"])

    assert kernel.evaluate_claim(claim["id"])["result"] == "UNKNOWN"


def test_i11_i05_new_policy_creates_new_claim_version_and_keeps_old_decision():
    kernel, claim = primary_setup()
    first = admitted(kernel, claim, "https://primary.example", "A bounded fact.", primary=True)
    old_decision = kernel.evaluate_claim(claim["id"])
    kernel.register_policy("primary", "2", "PRIMARY_FACT", rationale="same type, revised scope rule")

    revised = kernel.revise_claim_policy(claim["id"], "primary", "2", "policy clarified")
    new_decision = kernel.evaluate_claim(claim["id"])

    assert first["claim_version"] == 1
    assert old_decision["policy_version"] == "1"
    assert kernel.get("decisions", old_decision["id"])["result"] == "SUPPORTED"
    assert revised["version"] == 2
    assert new_decision["policy_version"] == "2"
    assert new_decision["result"] == "UNKNOWN"


def test_i12_i14_llm_proposal_and_legacy_scores_have_no_decision_authority():
    kernel, claim = primary_setup()
    observation = import_legacy_article(kernel, {
        "id": "legacy-1", "title": "A bounded fact.", "text": "", "confidence": 0.99,
        "ranking": 1, "epistemic_strength": 100, "opportunity_score": 100,
    })
    candidate = kernel.candidate_evidence(
        claim["id"], observation["id"], "A bounded fact.", "A bounded fact.", "SUPPORTS",
        proposed_by="llm",
    )

    assert kernel.get("evidences", candidate["id"])["status"] == "CANDIDATE"
    assert kernel.decisions_for_claim(claim["id"]) == []
    assert not hasattr(kernel, "record_decision")
    assert kernel.evaluate_claim(claim["id"])["result"] == "UNKNOWN"


def test_i03_modified_excerpt_is_rejected_with_an_explained_admission_record():
    kernel, claim = primary_setup()
    source = kernel.register_source("https://primary.example", primary_authenticated=True)
    observation = kernel.register_observation("Price is 20 EUR.", source["id"])
    candidate = kernel.candidate_evidence(
        claim["id"], observation["id"], "Price is 20 euros.", "Price is 20 euros.", "SUPPORTS",
    )
    rejected = kernel.admit_evidence(candidate["id"])

    assert rejected["status"] == "REJECTED"
    assert rejected["supersedes"] == candidate["id"]
    assert rejected["admission_reasons"] == ["EVIDENCE_NOT_VERIFIABLE"]


def test_decision_replay_after_reload_is_stable_at_the_same_evaluation_time(tmp_path):
    path = tmp_path / "cognitive-journal.json"
    kernel = CognitiveKernel(path)
    kernel.register_policy("primary", "1", "PRIMARY_FACT", rationale="bounded fact")
    claim = kernel.create_claim("The page states a fact.", {"subject": "page"}, "PRIMARY_FACT", "primary", "1")
    admitted(kernel, claim, "https://primary.example", "A bounded fact.", primary=True)
    first = kernel.evaluate_claim(claim["id"], evaluation_time="2026-01-01T00:00:00+00:00")
    second = kernel.evaluate_claim(claim["id"], evaluation_time="2026-01-01T00:00:00+00:00")

    restored = CognitiveKernel(path)

    assert first["reproducibility_input_hash"] == second["reproducibility_input_hash"]
    assert restored.replay_decision(first["id"])["matches"] is True
    evidence = restored.get("evidences", first["input_evidence_ids"][0])
    assert restored.get("observations", evidence["observation_id"])["captured_content"] == "A bounded fact."
