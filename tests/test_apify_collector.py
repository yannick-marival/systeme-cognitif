"""Apify collector tests -- no network, no token, no Apify account."""
import json
import urllib.error

import pytest

from agents.collectors import apify_collector
from agents.collectors.apify_collector import (
    APIFY_ACTOR_ERROR,
    APIFY_AUTH_ERROR,
    APIFY_CONFIG_ERROR,
    APIFY_INVALID_RESPONSE,
    APIFY_NETWORK_ERROR,
    APIFY_RATE_LIMIT,
    ApifyClient,
    collect,
)
from agents.collectors.base import CollectorError

# Fixture: what a public-forum page looks like coming out of a content
# crawler -- nested `metadata`, as Actors commonly return.
FORUM_ITEM = {
    "url": "https://example-forum.com/topic/123",
    "text": "I currently reconcile these invoices manually and I am looking for a better solution.",
    "metadata": {
        "title": "Looking for a tool to automate invoice reconciliation",
        "author": "forum_user",
        "languageCode": "en",
        "publishedAt": "2026-08-20T10:00:00Z",
    },
}
BLOG_ITEM = {
    "url": "https://another-blog.example/posts/42",
    "title": "Why our finance team still exports reports by hand",
    "text": "Every month someone rebuilds the same spreadsheet from scratch.",
    "publishedAt": "2026-08-21T09:00:00Z",
}


class MockApifyClient:
    """Injected in place of the real client. Records what it was asked."""

    def __init__(self, items=None, error=None):
        self.items = items if items is not None else []
        self.error = error
        self.calls = []

    def run_actor(self, actor_id, actor_input, limit=25):
        self.calls.append({"actor_id": actor_id, "input": actor_input, "limit": limit})
        if self.error:
            raise self.error
        return self.items


# --- A : token absent --------------------------------------------------------

def test_a_missing_token_raises_an_explicit_config_error(monkeypatch):
    monkeypatch.delenv("APIFY_API_TOKEN", raising=False)
    with pytest.raises(CollectorError) as excinfo:
        ApifyClient()
    assert APIFY_CONFIG_ERROR in str(excinfo.value)
    assert "APIFY_API_TOKEN" in str(excinfo.value)


def test_a2_collect_without_token_fails_before_any_network_call(monkeypatch):
    monkeypatch.delenv("APIFY_API_TOKEN", raising=False)
    with pytest.raises(CollectorError):
        collect(actor_input={"startUrls": [{"url": "https://example.com"}]})


# --- B / C : erreurs API et Actor -------------------------------------------

@pytest.mark.parametrize("status,expected", [
    (401, APIFY_AUTH_ERROR),
    (403, APIFY_AUTH_ERROR),
    (429, APIFY_RATE_LIMIT),
    (404, APIFY_ACTOR_ERROR),
    (500, APIFY_ACTOR_ERROR),
])
def test_b_http_errors_are_mapped_to_explicit_codes(status, expected):
    error = urllib.error.HTTPError("https://api.apify.com", status, "err", {}, None)
    client = MockApifyClient(error=CollectorError(apify_collector._http_error_message(error)))
    with pytest.raises(CollectorError) as excinfo:
        collect(client=client, actor_input={})
    assert expected in str(excinfo.value)


def test_c_network_failure_is_reported_never_swallowed():
    client = MockApifyClient(error=CollectorError("{}: connection reset".format(APIFY_NETWORK_ERROR)))
    with pytest.raises(CollectorError) as excinfo:
        collect(client=client, actor_input={})
    assert APIFY_NETWORK_ERROR in str(excinfo.value)


def test_token_never_appears_in_an_error_message():
    error = urllib.error.HTTPError("https://api.apify.com", 401, "err", {}, None)
    message = apify_collector._http_error_message(error)
    assert "Bearer" not in message and "token" not in message.lower()


# --- D / E / F / G : normalisation ------------------------------------------

def test_d_a_valid_response_becomes_an_article():
    client = MockApifyClient([FORUM_ITEM])
    articles = collect(client=client, actor_input={})

    assert len(articles) == 1
    article = articles[0]
    assert article["title"] == "Looking for a tool to automate invoice reconciliation"
    assert article["url"] == FORUM_ITEM["url"]
    assert article["text"].startswith("I currently reconcile")
    assert article["date"] == "2026-08-20"


def test_e_an_empty_dataset_yields_no_article_and_no_error():
    assert collect(client=MockApifyClient([]), actor_input={}) == []


def test_f_missing_fields_stay_empty_and_are_never_invented():
    minimal = {"url": "https://example-forum.com/topic/999"}
    article = collect(client=MockApifyClient([minimal]), actor_input={})[0]

    assert article["title"] == "", "un titre absent ne doit pas etre fabrique depuis le contenu"
    assert article["text"] == ""
    # Phase 38: la provenance est une LISTE d'evenements de collecte. Sans
    # plan de collecte, elle ne contient que l'execution de l'Actor.
    assert article["provenance"][0]["author"] is None
    assert article["provenance"][0]["language"] is None


def test_f2_an_item_without_url_and_without_text_is_dropped():
    assert collect(client=MockApifyClient([{"metadata": {"author": "x"}}]), actor_input={}) == []


def test_g_several_items_are_all_normalized():
    articles = collect(client=MockApifyClient([FORUM_ITEM, BLOG_ITEM]), actor_input={})
    assert len(articles) == 2
    assert {a["platform"] for a in articles} == {"web"}
    assert {a["source"] for a in articles} == {"apify"}


def test_top_level_fields_win_over_nested_metadata():
    item = dict(BLOG_ITEM, metadata={"title": "should not override"})
    article = collect(client=MockApifyClient([item]), actor_input={})[0]
    assert article["title"] == BLOG_ITEM["title"]


# --- H : deduplication -------------------------------------------------------

def test_h_the_same_item_twice_is_collected_once():
    articles = collect(client=MockApifyClient([FORUM_ITEM, dict(FORUM_ITEM)]), actor_input={})
    assert len(articles) == 1


def test_h2_two_different_pages_with_similar_text_stay_distinct():
    """Deux pages differentes peuvent avoir un texte proche : la similarite
    textuelle n'est jamais une preuve d'identite."""
    a = {"url": "https://forum-a.example/1", "text": "We reconcile invoices manually every month."}
    b = {"url": "https://forum-b.example/1", "text": "We reconcile invoices manually every month."}
    articles = collect(client=MockApifyClient([a, b]), actor_input={})

    assert len(articles) == 2
    assert articles[0]["id"] != articles[1]["id"]


# --- I : provenance ----------------------------------------------------------

def test_i_provenance_is_preserved():
    article = collect(client=MockApifyClient([FORUM_ITEM]), actor_input={}, actor_id="apify/x")[0]

    assert article["source"] == "apify"
    assert article["platform"] == "web"
    assert article["origin"] == "domain:example-forum.com"
    assert article["url"] == FORUM_ITEM["url"]
    assert article["date"] == "2026-08-20"
    assert article["provenance"][0]["actor_id"] == "apify/x"
    assert article["provenance"][0]["author"] == "forum_user"


def test_origin_is_the_real_publisher_never_apify():
    """Si origin valait "apify", toutes les pages collectees ainsi
    formeraient une seule source et le mecanisme d'independance des
    preuves s'effondrerait."""
    articles = collect(client=MockApifyClient([FORUM_ITEM, BLOG_ITEM]), actor_input={})
    origins = {a["origin"] for a in articles}

    assert origins == {"domain:example-forum.com", "domain:another-blog.example"}
    assert "apify" not in " ".join(origins)


# --- J : reutilisation du contrat existant -----------------------------------

def test_j_articles_match_the_existing_collector_contract():
    """Le contrat doit etre identique a celui produit par un collecteur deja
    en place, pas seulement 'contenir les bons champs'."""
    from agents.collectors.base import normalize_article

    reference = normalize_article(platform="hackernews", external_id="1", title="t",
                                  url="https://news.ycombinator.com/item?id=1",
                                  text="c", origin="domain:example.com")
    apify_article = collect(client=MockApifyClient([FORUM_ITEM]), actor_input={})[0]

    # memes cles, a la provenance additive pres
    assert set(reference) == set(apify_article) - {"provenance"}


def test_j3_provenance_is_additive_and_does_not_alter_the_shared_contract():
    """La provenance est une cle en plus, jamais une modification de
    base.py : les consommateurs existants l'ignorent."""
    from agents.collectors.base import normalize_article

    article = collect(client=MockApifyClient([FORUM_ITEM]), actor_input={})[0]
    base_keys = set(normalize_article(platform="web", external_id="1", title="t",
                                       url="u", text="c", origin="o"))
    assert set(article) - base_keys == {"provenance"}


def test_j2_no_second_normalization_function_was_created():
    """Le collecteur doit passer par normalize_article(), pas par un
    deuxieme modele d'article."""
    source = (apify_collector.__file__)
    with open(source, encoding="utf-8") as handle:
        code = handle.read()
    assert "normalize_article(" in code
    assert "def normalize_article" not in code, "aucune normalisation concurrente"


# --- Test d'architecture (le principal) --------------------------------------

def test_architecture_the_cognitive_engines_never_learn_the_data_came_from_apify():
    """Un article Apify doit traverser les moteurs existants sans qu'aucun
    n'ait besoin de savoir d'ou il vient."""
    from agents.evidence_engine import build_source_families, relevance
    from agents.opportunity_engine import score_article

    articles = collect(client=MockApifyClient([FORUM_ITEM, BLOG_ITEM]), actor_input={})

    # Opportunity Engine : accepte l'article tel quel
    signal = score_article(articles[0])
    assert signal.article_id == articles[0]["id"]
    assert signal.status in ("SIGNAL", "BRUIT")

    # Evidence Engine : pertinence et familles de sources fonctionnent
    score, _ = relevance(articles[0], articles[1])
    assert 0.0 <= score <= 1.0
    families = build_source_families(articles)
    assert len(set(families.values())) == 2, "deux domaines distincts = deux familles"


def test_architecture_an_apify_page_is_an_observation_not_evidence():
    """Une page collectee n'est jamais automatiquement une preuve."""
    from agents.evidence_quality_gate import evaluate

    articles = collect(client=MockApifyClient([FORUM_ITEM]), actor_input={})
    evidence = [{
        "source_article_id": articles[0]["id"], "platform": articles[0]["platform"],
        "evidence_type": "BESOIN", "family_id": articles[0]["id"], "date": articles[0]["date"],
        "source_quality": 0.4, "source_type": "direct", "relevance_score": 1.0,
    }]
    assessment = evaluate("c", evidence)

    assert assessment.status == "A_SURVEILLER", "une page seule ne franchit pas le Quality Gate"


# --- Configuration -----------------------------------------------------------

def test_actor_id_is_configurable_and_not_hardcoded_to_a_platform(monkeypatch):
    client = MockApifyClient([FORUM_ITEM])
    collect(client=client, actor_id="someone/other-actor", actor_input={"startUrls": []})
    assert client.calls[0]["actor_id"] == "someone/other-actor"

    monkeypatch.setenv("APIFY_ACTOR_ID", "env/actor")
    client2 = MockApifyClient([FORUM_ITEM])
    collect(client=client2, actor_input={})
    assert client2.calls[0]["actor_id"] == "env/actor"


def test_actor_input_is_passed_through_untouched():
    client = MockApifyClient([])
    payload = {"startUrls": [{"url": "https://example-forum.com"}], "maxCrawlPages": 5}
    collect(client=client, actor_input=payload)
    assert client.calls[0]["input"] == payload


def test_no_social_platform_is_hardcoded():
    with open(apify_collector.__file__, encoding="utf-8") as handle:
        code = handle.read().lower()
    for platform in ("instagram", "tiktok"):
        assert "\"{}\"".format(platform) not in code and "'{}'".format(platform) not in code
