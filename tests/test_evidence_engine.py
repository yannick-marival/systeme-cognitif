import json
from pathlib import Path

from agents.evidence_engine import build_source_families, content_words, gather_evidence, relevance

ROOT = Path(__file__).parent.parent


def load_articles():
    return json.loads((ROOT / "memory" / "articles.json").read_text(encoding="utf-8"))


def test_shared_generic_keywords_alone_do_not_create_relevance():
    a = {"id": "x1", "title": "Seed: a new database", "text": "AI agent business API automation"}
    b = {"id": "x2", "title": "DeepSeek releases model", "text": "AI agent business API automation"}
    score, shared = relevance(a, b)
    assert shared == set()
    assert score == 0.0


def test_false_positive_hn_cluster_is_not_linked_by_evidence_engine():
    """Seed / DeepSeek / Vomit / Huzzah / TigerBeetle only share generic
    words (AI, agent, business, API, automation) -- brief section 5's
    canonical false-positive trap. None should be linked to each other."""
    articles = load_articles()
    families = build_source_families(articles)
    lookup = {a["id"]: a for a in articles}

    trap_ids = ["a07", "a08", "a09", "a10", "a11"]
    for seed_id in trap_ids:
        evidence = gather_evidence(lookup[seed_id], articles, families)
        linked = {e.source_article_id for e in evidence if e.source_type != "direct"}
        other_trap_ids = set(trap_ids) - {seed_id}
        assert linked.isdisjoint(other_trap_ids), f"{seed_id} was wrongly linked to {linked & other_trap_ids}"


def test_genuine_problem_cluster_is_linked():
    """a01/a02/a06 all describe the same real problem (manual financial
    reporting) using different words -- they must be linked as evidence."""
    articles = load_articles()
    families = build_source_families(articles)
    lookup = {a["id"]: a for a in articles}

    evidence = gather_evidence(lookup["a01"], articles, families)
    linked = {e.source_article_id for e in evidence}
    assert "a02" in linked
    assert "a06" in linked


def test_duplicate_press_release_family_collapses():
    """a12 (original press release), a13 and a14 (reworded reposts) must
    be recognised as one family, not three independent sources."""
    articles = load_articles()
    families = build_source_families(articles)
    assert families["a12"] == families["a13"] == families["a14"]


def test_reposts_of_same_family_are_marked_derivative():
    articles = load_articles()
    families = build_source_families(articles)
    lookup = {a["id"]: a for a in articles}

    evidence = gather_evidence(lookup["a12"], articles, families)
    by_id = {e.source_article_id: e for e in evidence}
    assert by_id["a12"].source_type == "direct"
    if "a13" in by_id:
        assert by_id["a13"].source_type == "derivative"
    if "a14" in by_id:
        assert by_id["a14"].source_type == "derivative"


def test_same_origin_articles_are_one_family_not_independent_sources():
    """Regression from real collected data: a bot filing repetitive issues
    in ONE GitHub repo was counted as three independent corroborations.
    Same origin = one voice = one family (brief section 9)."""
    articles = [
        {"id": "g1", "platform": "github", "origin": "github:acme/tools",
         "title": "update-github-info failed", "text": "the job failed again", "date": "2026-08-01"},
        {"id": "g2", "platform": "github", "origin": "github:acme/tools",
         "title": "Deep Report missing tool", "text": "another unrelated failure here", "date": "2026-08-02"},
        {"id": "g3", "platform": "github", "origin": "github:other/repo",
         "title": "Something else entirely", "text": "a genuinely different project", "date": "2026-08-03"},
    ]
    families = build_source_families(articles)
    assert families["g1"] == families["g2"], "same repo must collapse into one family"
    assert families["g3"] != families["g1"], "a different repo stays independent"


def test_articles_without_origin_stay_independent():
    """The curated fixtures carry no `origin` field -- they must keep
    behaving exactly as before this rule existed."""
    articles = [
        {"id": "x1", "platform": "reddit", "date": "2026-08-01",
         "title": "Compiling financial reports by hand every Monday",
         "text": "Our accountant rebuilds the same spreadsheet from scratch each week."},
        {"id": "x2", "platform": "forum", "date": "2026-08-02",
         "title": "Which warehouse robots handle cold storage?",
         "text": "Looking at automated picking hardware for a refrigerated facility."},
    ]
    families = build_source_families(articles)
    assert families["x1"] != families["x2"]


def test_evidence_items_are_traceable():
    articles = load_articles()
    families = build_source_families(articles)
    lookup = {a["id"]: a for a in articles}

    evidence = gather_evidence(lookup["a01"], articles, families)
    required_fields = {
        "source", "title", "url", "platform", "date", "excerpt",
        "evidence_type", "source_type", "family_id", "relevance_score",
    }
    for item in evidence:
        d = item.to_dict()
        assert required_fields.issubset(d.keys())


def test_empty_articles_have_no_content_words():
    assert content_words({"id": "e1", "title": "", "text": ""}) == set()


def test_generic_business_vocabulary_does_not_create_relevance():
    """Regression: 'businesses' (plural) used to escape the stopword filter
    because a naive stemmer produced a different stem than 'business'
    (singular), and vague filler like 'modern company' was enough on its
    own to link two unrelated AI/business articles."""
    a = {"id": "y1", "title": "Huzzah gateway", "text": "Huzzah helps modern companies and their business."}
    b = {"id": "y2", "title": "AI in business", "text": "AI is transforming how modern companies do business."}
    score, shared = relevance(a, b)
    assert shared == set()
    assert score == 0.0


def test_manually_is_recognised_as_a_generic_automation_word():
    """'manually' (adverb) must be excluded just like 'manual' is -- both
    describe *how* something is done, not the subject of the problem."""
    a = {"id": "y3", "title": "X", "text": "We do this manually every time."}
    b = {"id": "y4", "title": "Y", "text": "They also do it manually, unrelated topic entirely."}
    _, shared = relevance(a, b)
    assert "manual" not in shared and "manually" not in shared
