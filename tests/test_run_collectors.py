import json

import run_collectors
from agents.collectors.base import CollectorError, normalize_article


def _article(platform, n, title="T"):
    return normalize_article(platform=platform, external_id=str(n), title=title, url=f"http://x/{n}")


def test_run_merges_sources_and_deduplicates(tmp_path, monkeypatch):
    monkeypatch.setattr(run_collectors, "MEMORY", tmp_path)
    monkeypatch.setattr(run_collectors, "COLLECTED_FILE", tmp_path / "collected_articles.json")

    def source_a(**kwargs):
        return [_article("a", 1), _article("a", 2)]

    def source_b(**kwargs):
        return [_article("b", 1)]

    result = run_collectors.run([("a", source_a, {}), ("b", source_b, {})])
    assert len(result) == 3
    assert (tmp_path / "collected_articles.json").exists()


def test_run_survives_a_failing_source(tmp_path, monkeypatch):
    monkeypatch.setattr(run_collectors, "MEMORY", tmp_path)
    monkeypatch.setattr(run_collectors, "COLLECTED_FILE", tmp_path / "collected_articles.json")

    def broken(**kwargs):
        raise CollectorError("simulated failure")

    def working(**kwargs):
        return [_article("ok", 1)]

    result = run_collectors.run([("broken", broken, {}), ("ok", working, {})])
    assert len(result) == 1
    assert result[0]["platform"] == "ok"


def test_run_is_idempotent_across_calls(tmp_path, monkeypatch):
    monkeypatch.setattr(run_collectors, "MEMORY", tmp_path)
    monkeypatch.setattr(run_collectors, "COLLECTED_FILE", tmp_path / "collected_articles.json")

    def source(**kwargs):
        return [_article("a", 1)]

    first = run_collectors.run([("a", source, {})])
    second = run_collectors.run([("a", source, {})])
    assert len(first) == 1
    assert len(second) == 1  # same article id -- not duplicated on a second run


def test_collected_file_is_a_plain_list_compatible_with_run_pipeline(tmp_path, monkeypatch):
    monkeypatch.setattr(run_collectors, "MEMORY", tmp_path)
    collected_file = tmp_path / "collected_articles.json"
    monkeypatch.setattr(run_collectors, "COLLECTED_FILE", collected_file)

    def source(**kwargs):
        return [_article("a", 1)]

    run_collectors.run([("a", source, {})])
    on_disk = json.loads(collected_file.read_text(encoding="utf-8"))
    assert isinstance(on_disk, list)
    assert on_disk[0]["id"] == _article("a", 1)["id"]
