from agents.opportunity_engine import MIN_CATEGORY_MATCHES, detect_candidates, score_article


def test_empty_article_is_noise():
    result = score_article({"id": "e1", "title": "", "text": ""})
    assert result.status == "BRUIT"
    assert result.category_count == 0


def test_article_without_any_signal_is_noise():
    article = {"id": "n1", "title": "Sunny weather today", "text": "Nice weather, nothing else to report."}
    assert score_article(article).status == "BRUIT"


def test_single_category_keyword_alone_is_not_enough():
    # Repeating "AI" many times only ever hits one category -- must not qualify.
    article = {"id": "s1", "title": "AI is everywhere", "text": "AI, AI, and more AI."}
    result = score_article(article)
    assert result.category_count <= 1
    assert result.status == "BRUIT"


def test_rich_article_is_signal():
    article = {
        "id": "r1",
        "title": "I need a tool, this manual process is so frustrating",
        "text": "Looking for software to automate this, I would pay for a subscription.",
    }
    result = score_article(article)
    assert result.status == "SIGNAL"
    assert result.category_count >= MIN_CATEGORY_MATCHES


def test_detect_candidates_filters_out_noise():
    articles = [
        {"id": "e1", "title": "", "text": ""},
        {"id": "n1", "title": "Sunny weather today", "text": "Nice weather."},
        {
            "id": "r1",
            "title": "I need a tool, this manual process is so frustrating",
            "text": "Looking for software to automate this, I would pay for a subscription.",
        },
    ]
    candidates = detect_candidates(articles)
    assert [c.article_id for c in candidates] == ["r1"]


def test_score_explicitly_states_it_is_not_proof():
    article = {"id": "r1", "title": "I need a tool", "text": "This manual process is frustrating, I would pay."}
    note = score_article(article).to_dict()["note"]
    assert "PAS une preuve" in note
