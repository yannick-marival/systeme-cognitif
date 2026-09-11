import pytest
from fastapi.testclient import TestClient

import run_pipeline
from agents import source_reputation
from api import store
from api.main import app


@pytest.fixture(scope="module", autouse=True)
def ensure_pipeline_has_run():
    # The API only reads memory/*.json -- make sure it exists and reflects
    # the current code, regardless of test execution order.
    run_pipeline.run()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DECISIONS_FILE", tmp_path / "decisions.json")
    monkeypatch.setattr(source_reputation, "REPUTATION_FILE", tmp_path / "source_reputation.json")
    return TestClient(app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_list_opportunities_returns_pipeline_output(client):
    resp = client.get("/opportunities")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list) and len(data) > 0
    assert all("effective_status" in o for o in data)


def test_opportunities_are_sorted_by_score_descending(client):
    scores = [o["scores"]["OPPORTUNITY"] for o in client.get("/opportunities").json()]
    assert scores == sorted(scores, reverse=True)


def test_min_score_filter(client):
    resp = client.get("/opportunities", params={"min_score": 90})
    assert all(o["scores"]["OPPORTUNITY"] >= 90 for o in resp.json())


def test_get_single_opportunity_includes_explanation(client):
    opp_id = client.get("/opportunities").json()[0]["id"]
    resp = client.get(f"/opportunities/{opp_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert "explanation" in body
    assert "PROBLEME" in body["explanation"]


def test_unknown_opportunity_is_404(client):
    assert client.get("/opportunities/opp_does_not_exist").status_code == 404
    assert client.get("/evidence/opp_does_not_exist").status_code == 404


def test_get_evidence_for_opportunity_is_traceable(client):
    opp_id = client.get("/opportunities").json()[0]["id"]
    evidence = client.get(f"/evidence/{opp_id}").json()
    assert isinstance(evidence, list) and len(evidence) > 0
    for item in evidence:
        assert "url" in item and "source_type" in item


def test_reject_requires_a_reason(client):
    opp_id = client.get("/opportunities").json()[0]["id"]
    assert client.post(f"/opportunities/{opp_id}/reject", json={}).status_code == 422


def test_reject_with_reason_is_recorded_and_persists(client):
    opp_id = client.get("/opportunities").json()[0]["id"]
    resp = client.post(f"/opportunities/{opp_id}/reject", json={"reason": "trop de bruit"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "REJETEE"

    detail = client.get(f"/opportunities/{opp_id}").json()
    assert detail["human_decision"]["reason"] == "trop de bruit"
    assert detail["effective_status"] == "REJETEE"


def test_validate_opportunity(client):
    opp_id = client.get("/opportunities").json()[0]["id"]
    resp = client.post(f"/opportunities/{opp_id}/validate", json={})
    assert resp.status_code == 200
    assert resp.json()["status"] == "VALIDEE"


def test_investigate_opportunity(client):
    opp_id = client.get("/opportunities").json()[0]["id"]
    resp = client.post(f"/opportunities/{opp_id}/investigate", json={"reason": "creuser plus"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "A_INVESTIGUER"


def test_action_on_unknown_opportunity_is_404(client):
    resp = client.post("/opportunities/opp_does_not_exist/validate", json={})
    assert resp.status_code == 404


def test_stats_reflects_decisions(client):
    opp_id = client.get("/opportunities").json()[0]["id"]
    client.post(f"/opportunities/{opp_id}/validate", json={})
    stats = client.get("/stats").json()
    assert stats["decisions_recorded"] == 1
    assert stats["total_opportunities"] > 0


def test_reject_updates_source_reputation_for_involved_platforms(client):
    opp_id = client.get("/opportunities").json()[0]["id"]
    evidence = client.get(f"/evidence/{opp_id}").json()
    platforms = {e["platform"] for e in evidence}

    client.post(f"/opportunities/{opp_id}/reject", json={"reason": "trop de bruit"})

    reputation = client.get("/source-reputation").json()
    assert platforms.issubset(reputation.keys())
    for platform in platforms:
        assert reputation[platform]["rejected"] == 1
        assert reputation[platform]["effective_quality"] < reputation[platform]["base_quality"]


def test_source_reputation_starts_empty(client):
    assert client.get("/source-reputation").json() == {}


def test_dashboard_serves_html(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "OPPORTUNITIES" in resp.text
