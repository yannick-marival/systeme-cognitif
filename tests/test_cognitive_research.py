from cognitive_kernel import CognitiveKernel, KernelError
from cognitive_kernel.research import run_research


def setup_kernel():
    kernel = CognitiveKernel()
    kernel.register_policy("primary", "1", "PRIMARY_FACT", rationale="fact")
    question = kernel.open_question(
        "Verify the published plan price.", reason="INSUFFICIENT_EVIDENCE",
        plan={"max_results": 2, "max_iterations": 1},
    )
    claim = kernel.create_claim(
        "Vendor price is published.", {"vendor": "A"}, "PRIMARY_FACT", "primary", "1",
        question_id=question["id"],
    )
    return kernel, question, claim


def test_research_creates_observations_and_candidates_but_no_decision():
    kernel, question, claim = setup_kernel()

    result = run_research(
        kernel, question["id"], claim["id"],
        lambda plan: [{"url": "https://vendor.example/p", "content": "Plan costs 20 EUR.",
                       "primary_authenticated": True, "provenance": {"query": "price"}}],
        lambda claim, observation: [{
            "excerpt": "Plan costs 20 EUR.", "context": "Plan costs 20 EUR.",
            "stance": "SUPPORTS",
        }],
    )

    assert len(result.observations) == len(result.candidate_evidences) == 1
    assert kernel.get("evidences", result.candidate_evidences[0])["status"] == "CANDIDATE"
    assert kernel.decisions_for_claim(claim["id"]) == []


def test_research_rejects_a_question_not_targeting_the_claim():
    kernel, question, claim = setup_kernel()
    other = kernel.create_claim(
        "Different fact.", {"vendor": "B"}, "PRIMARY_FACT", "primary", "1",
    )

    try:
        run_research(kernel, question["id"], other["id"], lambda plan: [], lambda c, o: [])
    except KernelError as error:
        assert "does not target" in str(error)
    else:
        raise AssertionError("research must be bounded to its Question target")

