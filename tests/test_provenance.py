"""Phase 38 -- primary collection provenance.

These tests are about ONE thing: can the chain

    intent -> query -> collection run -> document

be reconstructed from a collected document alone? Phase 37 measured that
it could not, and located the loss in a single place (normalize_article
had no parameter to receive the query, which was a live local variable at
the call site). Everything here checks the repair, and nothing here
measures relevance, H3 or anything downstream.

No network: every collector is exercised through an injected fake
payload (decision D38-14).
"""
import json
import re

import pytest

from agents.collectors import base
from agents.collectors.base import (PROVENANCE_FIELDS, build_provenance,
                                    merge_provenance, normalize_article)

RUN = "run-2026-09-07T10:00:00Z-0001"


def entry(**overrides) -> dict:
    base_entry = {
        "intent_id": "INT-MANUAL-WORK",
        "query_id": "Q-HN-MANUAL-01",
        "query": "spend hours manually spreadsheet",
        "platform": "hackernews",
        "collection_run_id": RUN,
        "collected_at": "2026-09-07T10:00:00Z",
    }
    base_entry.update(overrides)
    return build_provenance(**base_entry)


# --- T1 : builder ------------------------------------------------------------

def test_t1_builder_carries_the_six_mandatory_fields():
    assert set(entry()) == set(PROVENANCE_FIELDS)
    assert all(entry()[field] for field in PROVENANCE_FIELDS)


@pytest.mark.parametrize("field", PROVENANCE_FIELDS)
def test_t1_builder_refuses_an_incomplete_provenance(field):
    """A half-filled provenance looks reconstructible and is not. Better
    to fail loudly at collection than to discover the hole at benchmark
    construction time -- which is exactly what Phase 36 ran into."""
    with pytest.raises(ValueError) as excinfo:
        entry(**{field: ""})
    assert field in str(excinfo.value)


# --- T2 : attachment ---------------------------------------------------------

def test_t2_provenance_is_attached_to_the_document():
    article = normalize_article(
        platform="hackernews", external_id="1", title="t", url="u",
        text="body", provenance=entry(),
    )
    assert article["provenance"] == [entry()]


def test_t2_attached_provenance_is_a_list_not_a_scalar():
    article = normalize_article(
        platform="hackernews", external_id="1", title="t", url="u",
        provenance=entry(),
    )
    assert isinstance(article["provenance"], list)


# --- T3 : absence is absence -------------------------------------------------

def test_t3_no_provenance_means_no_key_at_all():
    """D38-12: a document collected before provenance existed carries no
    key, not a null pretending to be one."""
    article = normalize_article(platform="hackernews", external_id="1", title="t", url="u")
    assert "provenance" not in article


def test_t3_the_shared_article_contract_is_unchanged():
    without = normalize_article(platform="github", external_id="7", title="t", url="u", text="x")
    with_prov = normalize_article(platform="github", external_id="7", title="t", url="u",
                                  text="x", provenance=entry(platform="github"))
    assert set(with_prov) - set(without) == {"provenance"}
    for key in without:
        assert with_prov[key] == without[key]


# --- T4 : multi-valuation ----------------------------------------------------

def test_t4_two_different_provenances_coexist_on_one_document():
    first = entry(query="manual spreadsheet", query_id="Q-1")
    second = entry(query="by hand", query_id="Q-2")
    assert merge_provenance([first], [second]) == [first, second]


def test_t4_a_document_can_belong_to_two_intents():
    a = entry(intent_id="INT-A", query_id="Q-A")
    b = entry(intent_id="INT-B", query_id="Q-B")
    merged = merge_provenance([a], [b])
    assert {e["intent_id"] for e in merged} == {"INT-A", "INT-B"}


# --- T5 : deterministic merge ------------------------------------------------

def test_t5_merge_keeps_every_distinct_entry():
    entries = [entry(query_id="Q-%d" % i) for i in range(4)]
    merged = merge_provenance(entries[:2], entries[2:])
    assert merged == entries


def test_t5_merge_drops_only_strictly_identical_entries():
    same = entry()
    almost = entry(collection_run_id="run-other")
    assert merge_provenance([same], [same]) == [same]
    assert merge_provenance([same], [almost]) == [same, almost]


def test_t5_merge_is_deterministic_and_order_preserving():
    a, b, c = entry(query_id="A"), entry(query_id="B"), entry(query_id="C")
    assert merge_provenance([a, b], [c]) == merge_provenance([a, b], [c]) == [a, b, c]
    assert merge_provenance([c], [a, b]) == [c, a, b]


def test_t5_merge_tolerates_missing_sides():
    one = entry()
    assert merge_provenance(None, [one]) == [one]
    assert merge_provenance([one], None) == [one]
    assert merge_provenance(None, None) == []


# --- T6 : JSON round-trip ----------------------------------------------------

def test_t6_provenance_survives_serialization():
    article = normalize_article(
        platform="hackernews", external_id="1", title="t", url="u",
        text="body", provenance=entry(),
    )
    restored = json.loads(json.dumps(article, ensure_ascii=False))
    assert restored["provenance"] == article["provenance"]
    for field in PROVENANCE_FIELDS:
        assert restored["provenance"][0][field] == entry()[field]


def test_t6_html_stripping_does_not_touch_provenance():
    """strip_html rewrites title and text at the normalization boundary;
    provenance must cross that boundary untouched."""
    article = normalize_article(
        platform="hackernews", external_id="1",
        title="<p>a &amp; b</p>", url="u", text="<div>x</div>",
        provenance=entry(query="<p>not markup</p>"),
    )
    assert article["provenance"][0]["query"] == "<p>not markup</p>"


# --- T7 / T8 : GitHub -- the query actually executed --------------------------

CALLER_QUERY = 'is:issue "by hand" OR "manually" in:title,body'
ONE_ISSUE = {"items": [{
    "id": 4242, "title": "Doing it by hand every week",
    "html_url": "https://github.com/acme/tool/issues/1",
    "body": "we copy the rows manually", "created_at": "2026-08-01T12:00:00Z",
}]}


def _github_with(monkeypatch, payload):
    from agents.collectors import github_collector
    monkeypatch.setattr(github_collector, "fetch_json", lambda url, **kw: payload)
    return github_collector


def test_t7_github_records_the_sub_query_not_the_caller_query(monkeypatch):
    """The caller's OR string is never sent to GitHub: _expand_or_query
    decomposes it and each part is asked for on its own. Recording the
    caller's string would attribute a document to a request that was
    never made."""
    github = _github_with(monkeypatch, ONE_ISSUE)
    articles = github.collect(CALLER_QUERY, provenance=entry(platform="github"))

    recorded = [e["query"] for e in articles[0]["provenance"]]
    assert CALLER_QUERY not in recorded
    # _expand_or_query keeps the qualifiers on every part it issues
    assert recorded == ['is:issue in:title,body "by hand"',
                        'is:issue in:title,body "manually"']


def test_t8_github_keeps_both_provenances_for_one_issue(monkeypatch):
    """The same issue answers both sub-queries here. `setdefault` used to
    drop the second answer with no trace."""
    github = _github_with(monkeypatch, ONE_ISSUE)
    articles = github.collect(CALLER_QUERY, provenance=entry(platform="github"))

    assert len(articles) == 1
    assert len(articles[0]["provenance"]) == 2


def test_t8_github_without_provenance_behaves_exactly_as_before(monkeypatch):
    github = _github_with(monkeypatch, ONE_ISSUE)
    articles = github.collect(CALLER_QUERY)

    assert len(articles) == 1
    assert "provenance" not in articles[0]


# --- T9 : platform coherence across every wired collector --------------------

def test_t9_hackernews_provenance_matches_the_real_platform(monkeypatch):
    from agents.collectors import hackernews_collector
    monkeypatch.setattr(hackernews_collector, "fetch_json", lambda url, **kw: {
        "hits": [{"objectID": "9", "title": "manual work", "url": "https://x.example/a",
                  "story_text": "we do it by hand", "created_at": "2026-08-02T00:00:00Z",
                  "author": "someone"}]})
    article = hackernews_collector.collect("spend hours manually",
                                           provenance=entry(platform="hackernews"))[0]
    assert article["provenance"][0]["platform"] == article["platform"] == "hackernews"
    assert article["provenance"][0]["query"] == "spend hours manually spreadsheet"


def test_t9_youtube_provenance_survives_the_full_description_upgrade(monkeypatch):
    """Both branches of _search must carry provenance: the truncated
    snippet AND the videos.list upgrade."""
    from agents.collectors import youtube_collector
    payloads = {
        "search": {"items": [{"id": {"videoId": "vid1"},
                              "snippet": {"title": "t", "description": "short",
                                          "channelTitle": "chan",
                                          "publishedAt": "2026-08-03T00:00:00Z"}}]},
        "videos": {"items": [{"id": "vid1",
                              "snippet": {"title": "t", "description": "the full description",
                                          "channelTitle": "chan",
                                          "publishedAt": "2026-08-03T00:00:00Z"}}]},
    }
    monkeypatch.setattr(youtube_collector, "fetch_json",
                        lambda url, **kw: payloads["videos" if "/videos?" in url else "search"])
    article = youtube_collector.collect("manual process", api_key="k",
                                        provenance=entry(platform="youtube"))[0]
    assert article["content_status"] == "FULL"          # the upgraded branch
    assert article["provenance"][0]["platform"] == article["platform"] == "youtube"


def test_t9_meta_ad_library_provenance_matches_the_real_platform(monkeypatch):
    from agents.collectors import meta_ad_library_collector as meta
    monkeypatch.setattr(meta, "fetch_json", lambda url, **kw: {"data": [{
        "id": "77", "page_id": "p1", "page_name": "Acme",
        "ad_creative_bodies": ["stop wasting time"],
        "ad_delivery_start_time": "2026-08-04"}]})
    article = meta.collect("gadget", access_token="t",
                           provenance=entry(platform="meta_ad_library"))[0]
    assert article["provenance"][0]["platform"] == article["platform"] == "meta_ad_library"


def test_t9_apify_merges_into_one_provenance_list_not_two_mechanisms():
    from agents.collectors import apify_collector

    class FakeClient:
        def run_actor(self, actor_id, actor_input, limit=25):
            return [{"url": "https://forum.example/t/1", "text": "manual export每week",
                     "title": "Manual export", "author": "u"}]

    article = apify_collector.collect(client=FakeClient(), actor_id="apify/x",
                                      actor_input={"startUrls": ["https://forum.example"]},
                                      provenance=entry(platform="web"))[0]
    assert isinstance(article["provenance"], list)
    kinds = [set(e) for e in article["provenance"]]
    assert set(PROVENANCE_FIELDS) in kinds          # the plan entry
    assert any("actor_id" in k for k in kinds)      # the actor run entry
    actor_entry = next(e for e in article["provenance"] if "actor_id" in e)
    assert actor_entry["actor_input"] == {"startUrls": ["https://forum.example"]}


# --- T10 : the pipeline is untouched and unaffected --------------------------

def test_t10_provenance_does_not_change_pipeline_output(tmp_path, monkeypatch):
    """run_pipeline.py is NOT modified by Phase 38. This checks the other
    half: that a document CARRYING provenance produces byte-identical
    pipeline output to the same document without it."""
    import run_pipeline

    source = json.load(open("memory/articles.json", encoding="utf-8"))

    plain = tmp_path / "plain.json"
    stamped = tmp_path / "stamped.json"
    plain.write_text(json.dumps(source), encoding="utf-8")
    stamped.write_text(json.dumps(
        [dict(a, provenance=[entry(platform=a["platform"])]) for a in source]), encoding="utf-8")

    # Redirect every write away from the repository: memory/*.json must not
    # be touched by this phase (decision D38-13).
    monkeypatch.setattr(run_pipeline, "MEMORY", tmp_path / "out")
    without = run_pipeline.run(plain)
    with_prov = run_pipeline.run(stamped)

    # The dossiers carry their own generation timestamp, which differs
    # between any two runs. Neutralise it so the comparison is about
    # provenance and nothing else.
    assert _without_timestamps(with_prov) == _without_timestamps(without)


_ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[.\d]*(?:[+-]\d{2}:\d{2}|Z)?")


def _without_timestamps(value):
    """Recursively replace generation timestamps with a constant."""
    if isinstance(value, str):
        return _ISO.sub("<TS>", value)
    if isinstance(value, list):
        return [_without_timestamps(v) for v in value]
    if isinstance(value, dict):
        return {k: _without_timestamps(v) for k, v in value.items()}
    return value
