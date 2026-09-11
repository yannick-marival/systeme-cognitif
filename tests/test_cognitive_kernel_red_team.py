from cognitive_kernel import CognitiveKernel
from cognitive_kernel.research import run_research


def generalized_kernel(required_units=2):
    kernel = CognitiveKernel()
    kernel.register_policy(
        "general", "1", "GENERALIZED_CLAIM", rationale="explicit scoped policy",
        required_independent_units=required_units,
    )
    question = kernel.open_question("Assess recurrence.", reason="INSUFFICIENT_EVIDENCE")
    claim = kernel.create_claim(
        "The scoped problem recurs.", {"population": "P"}, "GENERALIZED_CLAIM",
        "general", "1", question_id=question["id"],
    )
    return kernel, question, claim


def evidence(kernel, claim, locator, content):
    source = kernel.register_source(locator)
    observation = kernel.register_observation(content, source["id"])
    candidate = kernel.candidate_evidence(
        claim["id"], observation["id"], content, "Context: " + content, "SUPPORTS",
    )
    return kernel.admit_evidence(candidate["id"])


def test_domain_attack_stays_unknown_without_positive_independence():
    kernel, _, claim = generalized_kernel()
    evidence(kernel, claim, "https://one.example/a", "Problem recurs.")
    evidence(kernel, claim, "https://two.example/b", "Problem recurs.")

    decision = kernel.evaluate_claim(claim["id"])

    assert decision["result"] == "UNKNOWN"
    codes = [kernel.get("diagnostics", item)["code"] for item in decision["diagnostic_ids"]]
    assert "INDEPENDENCE_UNKNOWN" in codes


def test_many_copies_of_one_source_do_not_create_generalized_support():
    kernel, _, claim = generalized_kernel()
    source = kernel.register_source("https://one.example/a")
    for number in range(10):
        observation = kernel.register_observation("Problem recurs.", source["id"])
        candidate = kernel.candidate_evidence(
            claim["id"], observation["id"], "Problem recurs.", "Context: Problem recurs.",
            "SUPPORTS",
        )
        kernel.admit_evidence(candidate["id"])

    assert kernel.evaluate_claim(claim["id"])["result"] == "UNKNOWN"


def test_lexical_or_score_like_input_has_no_decision_api():
    kernel, _, claim = generalized_kernel()
    first = evidence(kernel, claim, "https://one.example/a", "Problem recurs.")
    second = evidence(kernel, claim, "https://two.example/b", "Problem recurs.")
    relation = kernel.propose_relation(first["id"], second["id"], "INDEPENDENT_CONFIRMED", "candidate")
    kernel.confirm_relation(relation["id"], "positive domain-specific review", positive_independence=True)

    decision = kernel.evaluate_claim(claim["id"])

    assert decision["result"] == "SUPPORTED"
    assert "score" not in decision
    assert "ranking" not in decision


def test_question_driven_end_to_end_path_remains_deterministic():
    kernel = CognitiveKernel()
    kernel.register_policy("primary", "1", "PRIMARY_FACT", rationale="bounded fact")
    question = kernel.open_question("Check price.", reason="RESEARCH_NOT_EXECUTED")
    claim = kernel.create_claim(
        "Vendor publishes a price.", {"vendor": "A"}, "PRIMARY_FACT", "primary", "1",
        question_id=question["id"],
    )
    result = run_research(
        kernel, question["id"], claim["id"],
        lambda plan: [{"url": "https://vendor.example/p", "content": "Vendor publishes price 20.",
                       "primary_authenticated": True, "provenance": {"query": "price"}}],
        lambda c, o: [{"excerpt": "Vendor publishes price 20.",
                       "context": "Vendor publishes price 20.", "stance": "SUPPORTS"}],
    )
    admitted = kernel.admit_evidence(result.candidate_evidences[0])
    first = kernel.evaluate_claim(claim["id"])
    second = kernel.evaluate_claim(claim["id"])

    assert admitted["status"] == "ADMITTED"
    assert first["result"] == second["result"] == "SUPPORTED"
    assert second["supersedes"] == first["id"]

