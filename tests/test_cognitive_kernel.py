import pytest

from cognitive_kernel import CognitiveKernel, KernelError


def primary_kernel():
    kernel = CognitiveKernel()
    kernel.register_policy("primary", "1", "PRIMARY_FACT", rationale="bounded primary fact")
    return kernel


def primary_claim(kernel):
    return kernel.create_claim(
        "Vendor A lists plan X at price Y.",
        {"subject": "Vendor A plan X", "time": "2026-09-09"},
        "PRIMARY_FACT", "primary", "1",
    )


def admitted(kernel, claim, content, *, stance="SUPPORTS", primary=True):
    source = kernel.register_source(
        "https://vendor.example/pricing", publisher="Vendor A",
        primary_authenticated=primary,
    )
    observation = kernel.register_observation(
        content, source["id"], provenance={"intent_id": "pricing-check", "run": "r1"},
    )
    evidence = kernel.candidate_evidence(
        claim["id"], observation["id"], content, "Context: " + content, stance,
    )
    return kernel.admit_evidence(evidence["id"])


def test_primary_fact_with_verbatim_authenticated_source_is_supported():
    kernel = primary_kernel()
    claim = primary_claim(kernel)
    evidence = admitted(kernel, claim, "Plan X costs 20 EUR per month.")

    decision = kernel.evaluate_claim(claim["id"])

    assert evidence["status"] == "ADMITTED"
    assert decision["result"] == "SUPPORTED"
    assert decision["used_evidence_ids"] == [evidence["id"]]
    assert decision["policy_version"] == "1"


def test_llm_cannot_create_a_persistent_claim():
    kernel = primary_kernel()

    with pytest.raises(KernelError, match="LLM"):
        kernel.create_claim("A fact", {"subject": "A"}, "PRIMARY_FACT", "primary", "1",
                            created_by="llm")


def test_invented_excerpt_is_rejected_and_never_supports():
    kernel = primary_kernel()
    claim = primary_claim(kernel)
    source = kernel.register_source("https://vendor.example/pricing", primary_authenticated=True)
    observation = kernel.register_observation("Plan X costs 20 EUR.", source["id"])
    evidence = kernel.candidate_evidence(
        claim["id"], observation["id"], "Plan X costs 99 EUR.",
        "Context: Plan X costs 99 EUR.", "SUPPORTS",
    )

    rejected = kernel.admit_evidence(evidence["id"])
    decision = kernel.evaluate_claim(claim["id"])

    assert rejected["status"] == "REJECTED"
    assert "EVIDENCE_NOT_VERIFIABLE" in rejected["admission_reasons"]
    assert decision["result"] == "UNKNOWN"


def test_claim_without_research_is_unknown_not_refuted():
    kernel = primary_kernel()
    claim = primary_claim(kernel)

    decision = kernel.evaluate_claim(claim["id"])

    assert decision["result"] == "UNKNOWN"
    assert set(decision["conditions_failed"]) == {
        "ADMITTED_EVIDENCE", "PRIMARY_DIRECT_AUTHENTICATED",
    }


def test_support_and_refutation_stay_unknown():
    kernel = primary_kernel()
    claim = primary_claim(kernel)
    admitted(kernel, claim, "Plan X costs 20 EUR.", stance="SUPPORTS")
    admitted(kernel, claim, "Plan X has no listed price.", stance="REFUTES")

    decision = kernel.evaluate_claim(claim["id"])

    assert decision["result"] == "UNKNOWN"
    assert decision["contradiction_relation_ids"]
    diagnostics = [kernel.get("diagnostics", item)["code"] for item in decision["diagnostic_ids"]]
    assert "CONTRADICTION_UNRESOLVED" in diagnostics


def test_relation_cannot_confirm_independence_without_positive_justification():
    kernel = primary_kernel()
    claim = primary_claim(kernel)
    first = admitted(kernel, claim, "Plan X costs 20 EUR.")
    second = admitted(kernel, claim, "Plan X costs 20 EUR.")

    relation = kernel.propose_relation(first["id"], second["id"], "INDEPENDENT_CONFIRMED", "different urls")

    with pytest.raises(KernelError, match="positive independence"):
        kernel.confirm_relation(relation["id"], "different domains")


def test_generalized_claim_requires_policy_specific_confirmed_independence():
    kernel = CognitiveKernel()
    kernel.register_policy(
        "general", "1", "GENERALIZED_CLAIM", rationale="declared diversity requirement",
        required_independent_units=2,
    )
    claim = kernel.create_claim(
        "The problem recurs across the scoped population.",
        {"population": "scoped population"}, "GENERALIZED_CLAIM", "general", "1",
    )
    first_source = kernel.register_source("https://one.example")
    second_source = kernel.register_source("https://two.example")
    first_observation = kernel.register_observation("People report the scoped problem.", first_source["id"])
    second_observation = kernel.register_observation("Others report the scoped problem.", second_source["id"])
    first = kernel.admit_evidence(kernel.candidate_evidence(
        claim["id"], first_observation["id"], "People report the scoped problem.",
        "Context: People report the scoped problem.", "SUPPORTS",
    )["id"])
    second = kernel.admit_evidence(kernel.candidate_evidence(
        claim["id"], second_observation["id"], "Others report the scoped problem.",
        "Context: Others report the scoped problem.", "SUPPORTS",
    )["id"])

    before = kernel.evaluate_claim(claim["id"])
    relation = kernel.propose_relation(first["id"], second["id"], "INDEPENDENT_CONFIRMED", "candidate")
    kernel.confirm_relation(relation["id"], "separate primary observations under the scoped policy",
                            positive_independence=True)
    after = kernel.evaluate_claim(claim["id"])

    assert before["result"] == "UNKNOWN"
    assert after["result"] == "SUPPORTED"
    assert set(after["used_evidence_ids"]) == {first["id"], second["id"]}


def test_observation_snapshot_remains_after_source_would_be_unavailable():
    kernel = primary_kernel()
    claim = primary_claim(kernel)
    evidence = admitted(kernel, claim, "Plan X costs 20 EUR.")
    observation = kernel.get("observations", evidence["observation_id"])

    assert observation["captured_content"] == "Plan X costs 20 EUR."
    assert observation["content_hash"]


def test_new_decision_supersedes_previous_without_erasing_it():
    kernel = primary_kernel()
    claim = primary_claim(kernel)
    first = kernel.evaluate_claim(claim["id"])
    admitted(kernel, claim, "Plan X costs 20 EUR.")
    second = kernel.evaluate_claim(claim["id"])

    assert second["supersedes"] == first["id"]
    assert len(kernel.decisions_for_claim(claim["id"])) == 2
    assert kernel.claim_knowledge_state(claim["id"]) == "SUPPORTED"


def test_claim_split_preserves_parent_and_creates_children():
    kernel = primary_kernel()
    parent = kernel.create_claim(
        "Vendor A publishes price and market demand is high.",
        {"subject": "two propositions"}, "PRIMARY_FACT", "primary", "1",
    )

    children = kernel.split_claim(parent["id"], [
        {"proposition": "Vendor A publishes price.", "scope": {"subject": "price"}},
        {"proposition": "Market demand is high.", "scope": {"subject": "demand"}},
    ], "CLAIM_SCOPE_AMBIGUOUS")

    assert kernel.get("claims", parent["id"])["lifecycle_state"] == "SPLIT"
    assert {child["parent_claim_id"] for child in children} == {parent["id"]}


def test_journal_persists_append_only_records(tmp_path):
    path = tmp_path / "journal.json"
    kernel = CognitiveKernel(path)
    kernel.register_policy("primary", "1", "PRIMARY_FACT", rationale="bounded primary fact")
    claim = primary_claim(kernel)
    admitted(kernel, claim, "Plan X costs 20 EUR.")
    original = kernel.evaluate_claim(claim["id"])

    restored = CognitiveKernel(path)
    decisions = restored.decisions_for_claim(claim["id"])

    assert len(decisions) == 1
    assert decisions[0]["id"] == original["id"]
    assert len(restored.journal()) >= 5
