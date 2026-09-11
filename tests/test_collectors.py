"""Collector tests never hit the real network -- each collector's HTTP
call goes through `fetch_json`, imported by name into that collector's
own module, so patching `<module>.fetch_json` intercepts it cleanly."""
import pytest

from agents.collectors import (
    github_collector, hackernews_collector, meta_ad_library_collector, reddit_collector, youtube_collector,
)
from agents.collectors.base import CollectorError, make_article_id, normalize_article


def test_make_article_id_is_stable_and_platform_scoped():
    a = make_article_id("hackernews", "12345")
    b = make_article_id("hackernews", "12345")
    c = make_article_id("reddit", "12345")
    assert a == b
    assert a != c


def test_normalize_article_has_all_required_fields():
    article = normalize_article(platform="hackernews", external_id="1", title="T", url="http://x", text="body")
    for field in ("id", "source", "platform", "title", "url", "date", "text"):
        assert field in article
    assert article["platform"] == "hackernews"
    assert article["source"] == "hackernews"


def test_normalize_article_explicit_date_wins_over_timestamp():
    article = normalize_article(platform="github", external_id="1", title="T", url="http://x", date="2020-01-01", timestamp=0)
    assert article["date"] == "2020-01-01"


def test_normalize_article_derives_date_from_timestamp():
    article = normalize_article(platform="hackernews", external_id="1", title="T", url="http://x", timestamp=1_700_000_000)
    assert article["date"].startswith("2023-")


# --- Hacker News ------------------------------------------------------

def test_hackernews_collect_filters_non_story_and_dead_items(monkeypatch):
    responses = {
        "https://hacker-news.firebaseio.com/v0/newstories.json": [1, 2, 3],
        "https://hacker-news.firebaseio.com/v0/item/1.json": {
            "id": 1, "type": "story", "title": "Real story", "url": "http://a", "time": 1_700_000_000,
        },
        "https://hacker-news.firebaseio.com/v0/item/2.json": {"id": 2, "type": "comment"},
        "https://hacker-news.firebaseio.com/v0/item/3.json": {"id": 3, "type": "story", "dead": True, "title": "Dead"},
    }
    monkeypatch.setattr(hackernews_collector, "fetch_json", lambda url, **kw: responses[url])

    articles = hackernews_collector.collect(limit=3)
    assert len(articles) == 1
    assert articles[0]["title"] == "Real story"
    assert articles[0]["platform"] == "hackernews"


def test_hackernews_collect_respects_limit(monkeypatch):
    responses = {
        "https://hacker-news.firebaseio.com/v0/newstories.json": [1, 2, 3, 4, 5],
    }
    for i in range(1, 6):
        responses[f"https://hacker-news.firebaseio.com/v0/item/{i}.json"] = {
            "id": i, "type": "story", "title": f"story {i}", "url": f"http://x/{i}", "time": 1_700_000_000,
        }
    monkeypatch.setattr(hackernews_collector, "fetch_json", lambda url, **kw: responses[url])

    articles = hackernews_collector.collect(limit=2)
    assert len(articles) == 2


def test_hackernews_search_mode_maps_hits_to_articles(monkeypatch):
    payload = {
        "hits": [
            {
                "objectID": "999",
                "title": "Ask HN: I spend hours manually updating spreadsheets",
                "url": None,
                "story_text": "Every week the same copy-paste ritual.",
                "created_at": "2026-08-01T10:00:00.000Z",
            }
        ]
    }
    monkeypatch.setattr(hackernews_collector, "fetch_json", lambda url, **kw: payload)

    articles = hackernews_collector.collect(query="spend hours manually")
    assert len(articles) == 1
    assert articles[0]["platform"] == "hackernews"
    assert articles[0]["date"] == "2026-08-01"
    # no url in the hit -> falls back to the HN item permalink
    assert articles[0]["url"] == "https://news.ycombinator.com/item?id=999"


def test_hackernews_search_skips_hits_without_id(monkeypatch):
    monkeypatch.setattr(hackernews_collector, "fetch_json", lambda url, **kw: {"hits": [{"title": "orphan"}]})
    assert hackernews_collector.collect(query="x") == []


def test_hackernews_collect_raises_collector_error_on_network_failure(monkeypatch):
    def boom(url, **kw):
        raise CollectorError("simulated network failure")
    monkeypatch.setattr(hackernews_collector, "fetch_json", boom)

    with pytest.raises(CollectorError):
        hackernews_collector.collect(limit=1)


# --- GitHub -------------------------------------------------------------

def test_github_collect_maps_issues_to_articles(monkeypatch):
    payload = {
        "items": [
            {
                "id": 111,
                "title": "Manually reconciling invoices is painful",
                "html_url": "https://github.com/example/repo/issues/1",
                "body": "We do this by hand every month.",
                "created_at": "2026-08-01T10:00:00Z",
            }
        ]
    }
    monkeypatch.setattr(github_collector, "fetch_json", lambda url, **kw: payload)

    articles = github_collector.collect(query="manual process", limit=10)
    assert len(articles) == 1
    assert articles[0]["platform"] == "github"
    assert articles[0]["date"] == "2026-08-01"
    assert "invoices" in articles[0]["title"]


def test_github_collect_respects_limit(monkeypatch):
    payload = {"items": [{"id": i, "title": f"issue {i}", "html_url": "x", "created_at": "2026-08-01T00:00:00Z"} for i in range(5)]}
    monkeypatch.setattr(github_collector, "fetch_json", lambda url, **kw: payload)
    assert len(github_collector.collect(query="x", limit=2)) == 2


# --- Reddit ---------------------------------------------------------------

def test_reddit_collect_maps_posts_to_articles(monkeypatch):
    payload = {
        "data": {
            "children": [
                {"data": {
                    "id": "abc123",
                    "title": "Anyone else waste hours on manual reports?",
                    "permalink": "/r/smallbusiness/comments/abc123/x/",
                    "selftext": "Every week...",
                    "created_utc": 1_700_000_000,
                }}
            ]
        }
    }
    monkeypatch.setattr(reddit_collector, "fetch_json", lambda url, **kw: payload)

    articles = reddit_collector.collect(subreddit="smallbusiness", limit=10)
    assert len(articles) == 1
    assert articles[0]["platform"] == "reddit"
    assert articles[0]["url"] == "https://www.reddit.com/r/smallbusiness/comments/abc123/x/"


def test_reddit_collect_raises_collector_error_on_blocked_request(monkeypatch):
    def boom(url, **kw):
        raise CollectorError("HTTP 403")
    monkeypatch.setattr(reddit_collector, "fetch_json", boom)

    with pytest.raises(CollectorError):
        reddit_collector.collect(subreddit="smallbusiness")


# --- Meta Ad Library -----------------------------------------------------

def test_meta_ad_library_requires_a_token(monkeypatch):
    monkeypatch.delenv("META_AD_LIBRARY_TOKEN", raising=False)
    with pytest.raises(CollectorError):
        meta_ad_library_collector.collect(search_terms="gadget")


def test_meta_ad_library_accepts_explicit_token_without_env(monkeypatch):
    monkeypatch.delenv("META_AD_LIBRARY_TOKEN", raising=False)
    monkeypatch.setattr(meta_ad_library_collector, "fetch_json", lambda url, **kw: {"data": []})
    # must not raise
    meta_ad_library_collector.collect(search_terms="gadget", access_token="explicit-token")


def test_meta_ad_library_maps_ads_to_articles(monkeypatch):
    monkeypatch.setenv("META_AD_LIBRARY_TOKEN", "fake-token")
    payload = {
        "data": [
            {
                "id": "123456",
                "page_name": "CoolGadgetsCo",
                "ad_creative_bodies": ["This gadget sold out 3 times, get yours now"],
                "ad_creative_link_titles": ["The gadget everyone wants"],
                "ad_creative_link_descriptions": ["Free shipping this week"],
                "ad_delivery_start_time": "2026-08-01T00:00:00+0000",
                "ad_snapshot_url": "https://www.facebook.com/ads/library/?id=123456",
                "publisher_platforms": ["facebook", "instagram"],
            }
        ]
    }
    monkeypatch.setattr(meta_ad_library_collector, "fetch_json", lambda url, **kw: payload)

    articles = meta_ad_library_collector.collect(search_terms="gadget")
    assert len(articles) == 1
    article = articles[0]
    assert article["platform"] == "meta_ad_library"
    assert article["title"] == "The gadget everyone wants"
    assert article["date"] == "2026-08-01"
    assert "sold out" in article["text"]


def test_meta_ad_library_falls_back_to_page_name_without_link_title(monkeypatch):
    monkeypatch.setenv("META_AD_LIBRARY_TOKEN", "fake-token")
    payload = {"data": [{
        "id": "1", "page_name": "AcmeShop",
        "ad_creative_bodies": ["Buy this now, limited stock"],
        "ad_delivery_start_time": "2026-08-01T00:00:00+0000",
        "ad_snapshot_url": "https://x",
    }]}
    monkeypatch.setattr(meta_ad_library_collector, "fetch_json", lambda url, **kw: payload)

    articles = meta_ad_library_collector.collect(search_terms="gadget")
    assert "AcmeShop" in articles[0]["title"]


def test_meta_ad_library_raises_on_api_error_payload(monkeypatch):
    monkeypatch.setenv("META_AD_LIBRARY_TOKEN", "fake-token")
    monkeypatch.setattr(
        meta_ad_library_collector, "fetch_json",
        lambda url, **kw: {"error": {"message": "Invalid OAuth access token"}},
    )
    with pytest.raises(CollectorError):
        meta_ad_library_collector.collect(search_terms="gadget")


# --- YouTube ---------------------------------------------------------------

def test_youtube_requires_an_api_key(monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    with pytest.raises(CollectorError):
        youtube_collector.collect(query="manual process")


def test_youtube_search_maps_videos_to_articles(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "fake-key")
    payload = {
        "items": [
            {
                "id": {"videoId": "abc123"},
                "snippet": {
                    "title": "How I stopped doing this manually",
                    "description": "Tired of manual reports, here is what I built.",
                    "publishedAt": "2026-08-01T12:00:00Z",
                },
            }
        ]
    }
    monkeypatch.setattr(youtube_collector, "fetch_json", lambda url, **kw: payload)

    articles = youtube_collector.collect(query="manual process")
    assert len(articles) == 1
    assert articles[0]["platform"] == "youtube"
    assert articles[0]["url"] == "https://www.youtube.com/watch?v=abc123"
    assert articles[0]["date"] == "2026-08-01"


def test_youtube_search_skips_items_without_video_id(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "fake-key")
    payload = {"items": [{"id": {}, "snippet": {"title": "no id"}}]}
    monkeypatch.setattr(youtube_collector, "fetch_json", lambda url, **kw: payload)
    assert youtube_collector.collect(query="x") == []


def test_youtube_trending_mode_when_no_query(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "fake-key")
    payload = {"items": [{"id": "xyz789", "snippet": {"title": "Trending video", "publishedAt": "2026-08-01T00:00:00Z"}}]}
    monkeypatch.setattr(youtube_collector, "fetch_json", lambda url, **kw: payload)

    articles = youtube_collector.collect()
    assert len(articles) == 1
    assert articles[0]["title"] == "Trending video"


def test_youtube_raises_on_api_error_payload(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "fake-key")
    monkeypatch.setattr(
        youtube_collector, "fetch_json",
        lambda url, **kw: {"error": {"message": "API key not valid"}},
    )
    with pytest.raises(CollectorError):
        youtube_collector.collect(query="x")
