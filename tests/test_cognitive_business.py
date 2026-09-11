from cognitive_kernel import CognitiveKernel
from cognitive_kernel.business import opportunity_view


def test_business_view_reads_decisions_without_creating_a_score_or_state():
    kernel = CognitiveKernel()
    kernel.register_policy("primary", "1", "PRIMARY_FACT", rationale="fact")
    claim = kernel.create_claim("A fact.", {"subject": "A"}, "PRIMARY_FACT", "primary", "1")

    view = opportunity_view(kernel, "opp_1", [claim["id"]])

    assert view["application_status"] == "REQUIRES_HUMAN_REVIEW"
    assert view["claims"][0]["knowledge_state"] == "UNKNOWN"
    assert "score" not in str(view).lower()
    assert kernel.decisions_for_claim(claim["id"]) == []

