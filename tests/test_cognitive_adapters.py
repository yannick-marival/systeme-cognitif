from cognitive_kernel import CognitiveKernel
from cognitive_kernel.adapters import import_legacy_article


def test_legacy_article_becomes_only_an_observation_without_invented_provenance():
    kernel = CognitiveKernel()
    observation = import_legacy_article(kernel, {
        "id": "a1", "title": "Manual reporting", "text": "Teams do reports manually.",
        "platform": "forum", "source": "forum.example",
    })

    assert observation["provenance"] is None
    assert kernel.journal()[0]["kind"] == "sources"
    assert kernel.journal()[1]["kind"] == "observations"
    assert "claims" not in {event["kind"] for event in kernel.journal()}

