"""Phase 23 -- verrouillage des corrections de la chaine de perception.

Trois defauts mesures en Phase 22 :
  1. la requete GitHub configuree provoquait un HTTP 504 ;
  2. YouTube livrait des descriptions tronquees prises pour du contenu ;
  3. le HTML brut devenait des mots de contenu et creait de faux
     rapprochements entre contenus sans rapport.

Aucun de ces tests ne touche a la logique de decision. Ils portent
uniquement sur la collecte et la normalisation.
"""
import pytest

from agents.collectors import github_collector, youtube_collector
from agents.collectors.base import (
    CONTENT_FULL,
    CONTENT_PREVIEW,
    CollectorError,
    normalize_article,
    strip_html,
)
from agents.evidence_engine import content_words, relevance
from run_collectors import SOURCE_MISCONFIGURED, SOURCE_UNAVAILABLE, classify_failure


# --- 1. HTML : le defaut le plus couteux -----------------------------------

def test_html_markup_never_becomes_a_content_word():
    """DEFAUT MESURE : 4 posts HN sur 8 portaient href/http/nofollow/rel
    comme mots de contenu."""
    article = normalize_article(
        platform="hackernews", external_id="1",
        title="Show HN: my tool",
        url="https://example.com",
        text='<p>I built it. See <a href="https://x.example" rel="nofollow">the demo</a>.</p>',
    )
    words = content_words(article)

    for pollutant in ("href", "nofollow", "rel", "http"):
        assert pollutant not in words, pollutant
    assert "built" in words and "demo" in words, "le texte utile survit"


def test_two_unrelated_posts_are_no_longer_linked_by_their_markup():
    """LE faux positif de la Phase 22 : un outil de release iOS et un
    framework d'agents IA juges pertinents l'un pour l'autre sur du
    balisage. Test au niveau de la NORMALISATION -- relevance() est
    inchangee et n'a pas a l'etre."""
    markup = ('<p>Details <a href="https://a.example" rel="nofollow">here</a>. '
              '<a href="https://b.example" rel="nofollow">And here</a>.</p>')
    ios = normalize_article(platform="hackernews", external_id="a",
                            title="Easier iOS and Android app releases",
                            url="https://x", text="Mobile builds. " + markup)
    agents = normalize_article(platform="hackernews", external_id="b",
                               title="AI agents that collaborate",
                               url="https://y", text="Swarm orchestration. " + markup)

    _, shared = relevance(ios, agents)
    assert not (shared & {"href", "nofollow", "rel", "http", "com"}), \
        "le balisage ne doit plus etre du vocabulaire partage"


def test_entities_are_decoded_not_tokenised():
    article = normalize_article(platform="hackernews", external_id="c",
                                title="When You&#39;re Elon Musk", url="u",
                                text="I&#x27;ve been building &amp; shipping.")
    assert article["title"] == "When You're Elon Musk"
    assert "&" not in article["title"]
    assert "building & shipping" in article["text"]


def test_a_literal_escaped_tag_is_not_stripped_as_markup():
    """Ordre du traitement : on retire les balises AVANT de decoder les
    entites, sinon un "&lt;p&gt;" ecrit par un auteur deviendrait une
    balise que l'on supprimerait ensuite."""
    article = normalize_article(platform="hackernews", external_id="d",
                                title="t", url="u",
                                text="Use the &lt;p&gt; tag for paragraphs.")
    assert "<p>" in article["text"]


def test_strip_html_is_idempotent_and_safe_on_plain_text():
    plain = "Compiling financial reports manually is slow."
    assert strip_html(plain) == plain
    assert strip_html(strip_html(plain)) == plain
    assert strip_html("") == ""
    assert strip_html(None) == ""


# --- 2. GitHub : la requete OR qui expirait --------------------------------

def test_an_or_query_is_split_into_one_simple_query_per_term():
    """La requete exacte qui renvoyait HTTP 504 en Phase 22."""
    expanded = github_collector._expand_or_query(
        'is:issue "by hand" OR "manually" OR "so much time" in:title,body')

    assert len(expanded) == 3
    for q in expanded:
        assert "OR" not in q.upper().split()
        assert "is:issue" in q and "in:title,body" in q, "les qualificateurs sont conserves"
    assert '"by hand"' in expanded[0]
    assert '"so much time"' in expanded[2], "aucun terme n'est perdu"


def test_a_query_without_or_is_left_untouched():
    assert github_collector._expand_or_query("manual spreadsheet") == ["manual spreadsheet"]


def test_results_of_several_queries_are_merged_and_deduplicated(monkeypatch):
    """Le meme ticket remonte par deux termes : il ne doit compter qu'une fois."""
    def fake(url, **kw):
        return {"items": [{"id": 1, "title": "same issue", "body": "b",
                           "html_url": "https://github.com/o/r/issues/1",
                           "created_at": "2026-08-01T00:00:00Z"}]}
    monkeypatch.setattr(github_collector, "fetch_json", fake)

    items = github_collector.collect('"a" OR "b" OR "c"', limit=15)
    assert len(items) == 1


def test_one_failing_query_does_not_lose_the_others(monkeypatch):
    calls = {"n": 0}

    def flaky(url, **kw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise CollectorError("HTTP Error 504: Gateway Timeout")
        return {"items": [{"id": calls["n"], "title": "t", "body": "b",
                           "html_url": "https://github.com/o/r/issues/%d" % calls["n"],
                           "created_at": "2026-08-01T00:00:00Z"}]}
    monkeypatch.setattr(github_collector, "fetch_json", flaky)

    items = github_collector.collect('"a" OR "b" OR "c"', limit=15)
    assert len(items) == 2, "les deux requetes survivantes doivent produire leurs resultats"


def test_when_every_query_fails_the_error_is_raised_not_swallowed(monkeypatch):
    """'source injoignable' ne doit jamais ressembler a 'rien trouve'."""
    def always_fails(url, **kw):
        raise CollectorError("HTTP Error 504: Gateway Timeout")
    monkeypatch.setattr(github_collector, "fetch_json", always_fails)

    with pytest.raises(CollectorError) as exc:
        github_collector.collect('"a" OR "b"', limit=15)
    assert "504" in str(exc.value)


def test_github_never_fabricates_results_on_failure(monkeypatch):
    monkeypatch.setattr(github_collector, "fetch_json",
                        lambda url, **kw: {"items": []})
    assert github_collector.collect('"a" OR "b"', limit=15) == []


# --- 3. YouTube : un extrait de recherche n'est pas un document ------------

def test_a_search_snippet_is_upgraded_to_the_full_description(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "fake")
    truncated = "AI automation for SMEs refers to using "
    complete = truncated + "software agents to remove repetitive manual steps from invoicing."

    def fake(url, **kw):
        if "/search?" in url:
            return {"items": [{"id": {"videoId": "v1"},
                               "snippet": {"title": "t", "description": truncated,
                                           "publishedAt": "2026-08-01T00:00:00Z"}}]}
        return {"items": [{"id": "v1",
                           "snippet": {"title": "t", "description": complete,
                                       "publishedAt": "2026-08-01T00:00:00Z"}}]}
    monkeypatch.setattr(youtube_collector, "fetch_json", fake)

    article = youtube_collector.collect(query="manual process")[0]
    assert article["text"] == complete
    assert article["content_status"] == CONTENT_FULL
    assert len(content_words(article)) > len(content_words({"title": "t", "text": truncated}))


def test_a_failed_enrichment_degrades_honestly_and_is_labelled(monkeypatch):
    """Interdit : gonfler un extrait avec du texte invente. Obligatoire :
    dire que ce n'est qu'un extrait."""
    monkeypatch.setenv("YOUTUBE_API_KEY", "fake")
    truncated = "AI automation for SMEs refers to using "

    def fake(url, **kw):
        if "/search?" in url:
            return {"items": [{"id": {"videoId": "v1"},
                               "snippet": {"title": "t", "description": truncated,
                                           "publishedAt": "2026-08-01T00:00:00Z"}}]}
        raise CollectorError("quota exceeded")
    monkeypatch.setattr(youtube_collector, "fetch_json", fake)

    article = youtube_collector.collect(query="manual process")[0]
    # strip_html normalise les espaces de bord : c'est le contenu qui doit
    # etre conserve intact, pas la mise en forme.
    assert article["text"] == truncated.strip(), "l'extrait est conserve tel quel"
    assert article["content_status"] == CONTENT_PREVIEW, "et il est etiquete comme extrait"


def test_a_malformed_videos_payload_is_not_mistaken_for_content(monkeypatch):
    """Si videos.list renvoie autre chose que ce qu'on a demande, on garde
    l'extrait plutot que d'accepter une charge utile inconnue."""
    monkeypatch.setenv("YOUTUBE_API_KEY", "fake")
    payload = {"items": [{"id": {"videoId": "v1"},
                          "snippet": {"title": "t", "description": "snippet",
                                      "publishedAt": "2026-08-01T00:00:00Z"}}]}
    monkeypatch.setattr(youtube_collector, "fetch_json", lambda url, **kw: payload)

    article = youtube_collector.collect(query="q")[0]
    assert article["content_status"] == CONTENT_PREVIEW


# --- 4. Etats de source distincts -------------------------------------------

def test_missing_credentials_and_dead_source_are_not_the_same_state():
    assert classify_failure(CollectorError(
        "no Meta Ad Library access token -- set META_AD_LIBRARY_TOKEN")) == SOURCE_MISCONFIGURED
    assert classify_failure(CollectorError(
        "no YouTube Data API key -- set YOUTUBE_API_KEY")) == SOURCE_MISCONFIGURED
    assert classify_failure(CollectorError(
        "request to https://www.reddit.com/... failed: HTTP Error 403: Blocked")) == SOURCE_UNAVAILABLE
    assert classify_failure(CollectorError(
        "HTTP Error 504: Gateway Timeout")) == SOURCE_UNAVAILABLE


# --- 5. Aucun assouplissement des regles de decision -----------------------

def test_the_repair_did_not_touch_any_decision_threshold():
    from agents.evidence_engine import MIN_RELEVANCE, MIN_SHARED_CONTENT_WORDS
    from agents.evidence_quality_gate import (MIN_INDEPENDENT_EVIDENCE, MIN_PLATFORMS,
                                              MIN_RELEVANT_EVIDENCE, RELEVANCE_FLOOR)
    from agents.research_engine import MIN_PROBLEM_COVERAGE

    assert MIN_RELEVANCE == 0.12
    assert MIN_SHARED_CONTENT_WORDS == 2
    assert RELEVANCE_FLOOR == 0.12
    assert MIN_PROBLEM_COVERAGE == 0.30
    assert MIN_RELEVANT_EVIDENCE == 3
    assert MIN_INDEPENDENT_EVIDENCE == 2
    assert MIN_PLATFORMS == 2
