"""Chapter 12.2 -- the API speaks the same priority language as the pipeline.

Pipeline computes. Persistence keeps. API reads and exposes.
"""
import inspect
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import run_pipeline
from agents.ranking_engine import BAND_ORDER, rank_opportunities
from api import main as api_main
from api import store
from api.main import app

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module", autouse=True)
def ensure_pipeline_has_run():
    run_pipeline.run()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DECISIONS_FILE", tmp_path / "decisions.json")
    monkeypatch.setattr("agents.source_reputation.REPUTATION_FILE", tmp_path / "reputation.json")
    return TestClient(app)


# --- Corpus discriminant ----------------------------------------------------
#
# Sur les donnees reelles actuelles, le score legacy decroit exactement dans
# l'ordre du Ranking (96.9 -> 15.9). Les deux ordres coincident, donc AUCUN
# test base sur ce corpus ne peut distinguer "l'API classe par le Ranking" de
# "l'API classe par le legacy" : remettre l'ancien tri laisse la suite verte.
# Ce corpus fabrique la divergence, et c'est lui qui fait reellement foi.


def _opportunity(opp_id, state, value, qualification, legacy, confidence=50.0):
    return {
        "id": opp_id,
        "status": "A_INVESTIGUER",
        "scores": {"OPPORTUNITY": legacy, "EPISTEMIC_STRENGTH": 50.0},
        "epistemic": {"state": state, "diagnostics": [],
                      "knowledge_summary": {"UNKNOWN": 1, "SUPPORTED": 0, "REFUTED": 0}},
        "business": {"business_value": value, "qualification": qualification,
                     "epistemic_confidence": confidence,
                     "business_dimensions": {"PAIN": value}},
    }


# Legacy decroissant : haut_legacy (100) > refutee (99) > bas_legacy (5).
# Ranking : bas_legacy (SUPPORTED, fort) > haut_legacy (UNKNOWN, faible) > refutee.
# Les deux ordres sont incompatibles : un tri par le legacy est detectable.
DISCRIMINATING = [
    _opportunity("opp_bas_legacy", "SUPPORTED", 90.0, "EXCEPTIONAL", legacy=5.0),
    _opportunity("opp_haut_legacy", "UNKNOWN", 20.0, "WEAK", legacy=100.0),
    _opportunity("opp_refutee", "REFUTED", 99.0, "EXCEPTIONAL", legacy=99.0),
]
RANKING_ORDER = ["opp_bas_legacy", "opp_haut_legacy", "opp_refutee"]
LEGACY_ORDER = ["opp_haut_legacy", "opp_refutee", "opp_bas_legacy"]


@pytest.fixture
def discriminating_client(tmp_path, monkeypatch):
    """Un client servi par un corpus ou l'ordre Ranking != l'ordre legacy."""
    opportunities = json.loads(json.dumps(DISCRIMINATING))
    for item in rank_opportunities(opportunities):
        for opportunity in opportunities:
            if opportunity["id"] == item.opportunity_id:
                opportunity["priority_band"] = item.priority_band
                opportunity["rank_within_band"] = item.rank_within_band
                opportunity["ranking_reasons"] = item.ranking_reasons

    path = tmp_path / "opportunities.json"
    path.write_text(json.dumps(opportunities), encoding="utf-8")
    monkeypatch.setattr(store, "OPPORTUNITIES_FILE", path)
    monkeypatch.setattr(store, "DECISIONS_FILE", tmp_path / "decisions.json")
    monkeypatch.setattr("agents.source_reputation.REPUTATION_FILE", tmp_path / "reputation.json")
    return TestClient(app)


def test_0_the_discriminating_corpus_really_discriminates():
    """Garde-fou du garde-fou : si un jour ces deux ordres coincident, les
    tests ci-dessous redeviendraient vacuoux sans prevenir."""
    assert RANKING_ORDER != LEGACY_ORDER
    assert [item.opportunity_id
            for item in rank_opportunities(json.loads(json.dumps(DISCRIMINATING)))] == RANKING_ORDER
    assert sorted(DISCRIMINATING, key=lambda o: -o["scores"]["OPPORTUNITY"]) == \
        [next(o for o in DISCRIMINATING if o["id"] == i) for i in LEGACY_ORDER]


def test_0b_the_api_returns_the_ranking_order_not_the_legacy_order(discriminating_client):
    """LE test de ce chapitre. Il echoue si l'API retrie par le legacy."""
    api_order = [o["id"] for o in discriminating_client.get("/opportunities").json()]

    assert api_order == RANKING_ORDER
    assert api_order != LEGACY_ORDER


def test_0c_a_refuted_opportunity_is_last_despite_a_high_legacy_score(discriminating_client):
    opportunities = discriminating_client.get("/opportunities").json()
    assert opportunities[-1]["id"] == "opp_refutee"
    assert opportunities[-1]["scores"]["OPPORTUNITY"] == 99.0


def test_0d_an_opportunity_produced_before_the_ranking_sorts_last(tmp_path, monkeypatch):
    """Donnee heritee, sans priority_band : elle ne doit ni faire planter
    l'API, ni etre reclassee sur son score legacy de 100."""
    opportunities = json.loads(json.dumps(DISCRIMINATING))
    for item in rank_opportunities(opportunities):
        for opportunity in opportunities:
            if opportunity["id"] == item.opportunity_id:
                opportunity["priority_band"] = item.priority_band
                opportunity["rank_within_band"] = item.rank_within_band
                opportunity["ranking_reasons"] = item.ranking_reasons

    legacy_only = _opportunity("opp_heritee", "UNKNOWN", 10.0, "LOW", legacy=100.0)
    legacy_only.pop("epistemic")
    legacy_only.pop("business")
    opportunities.append(legacy_only)

    path = tmp_path / "opportunities.json"
    path.write_text(json.dumps(opportunities), encoding="utf-8")
    monkeypatch.setattr(store, "OPPORTUNITIES_FILE", path)
    monkeypatch.setattr(store, "DECISIONS_FILE", tmp_path / "decisions.json")

    api_order = [o["id"] for o in TestClient(app).get("/opportunities").json()]

    assert api_order == RANKING_ORDER + ["opp_heritee"]


# --- TEST 1 : l'ordre API est celui du Ranking ------------------------------

def test_1_api_order_matches_the_ranking_order(client):
    """Reference independante : l'ordre attendu vient du moteur de Ranking
    lui-meme, PAS de la fonction de tri de l'API (ce serait tautologique)."""
    stored = json.loads((run_pipeline.MEMORY / "opportunities.json").read_text(encoding="utf-8"))
    expected = [item.opportunity_id for item in rank_opportunities(stored)]

    api_order = [o["id"] for o in client.get("/opportunities").json()]

    assert api_order == expected


def test_1b_api_order_is_grouped_by_band_in_reading_order(client):
    bands = [o["priority_band"] for o in client.get("/opportunities").json()]
    assert bands == sorted(bands, key=BAND_ORDER.index)


def test_1c_ranks_increase_inside_each_band(client):
    opportunities = client.get("/opportunities").json()
    seen: dict = {}
    for opportunity in opportunities:
        band, rank = opportunity["priority_band"], opportunity["rank_within_band"]
        if band in seen:
            assert rank > seen[band], "les rangs doivent croitre dans une bande"
        seen[band] = rank


# --- TEST 2 : le legacy n'ordonne plus rien ---------------------------------

def test_2_the_api_ordering_never_falls_back_to_the_legacy_score():
    code = "\n".join(line.split("#")[0]
                     for line in inspect.getsource(api_main._ranking_order).splitlines())
    assert "OPPORTUNITY" not in code
    assert "scores" not in code


def test_2b_changing_the_legacy_score_does_not_change_the_api_order():
    stored = json.loads((run_pipeline.MEMORY / "opportunities.json").read_text(encoding="utf-8"))

    low = json.loads(json.dumps(stored))
    high = json.loads(json.dumps(stored))
    for index, opportunity in enumerate(low):
        opportunity["scores"]["OPPORTUNITY"] = 5.0 + index
    for index, opportunity in enumerate(high):
        opportunity["scores"]["OPPORTUNITY"] = 100.0 - index

    assert [o["id"] for o in sorted(low, key=api_main._ranking_order)] == \
           [o["id"] for o in sorted(high, key=api_main._ranking_order)]


# --- TESTS 3 / 4 / 5 : bandes, raisons, rangs exposes ----------------------

def test_3_the_api_exposes_the_priority_band(client):
    for opportunity in client.get("/opportunities").json():
        assert opportunity["priority_band"] in BAND_ORDER


def test_3b_the_band_filter_returns_only_that_band(client):
    all_opportunities = client.get("/opportunities").json()
    band = all_opportunities[0]["priority_band"]

    filtered = client.get("/opportunities", params={"priority_band": band}).json()
    assert filtered
    assert all(o["priority_band"] == band for o in filtered)


def test_4_the_api_exposes_the_ranking_reasons(client):
    for opportunity in client.get("/opportunities").json():
        assert opportunity["ranking_reasons"], "chaque priorite doit s'expliquer"


def test_5_the_api_exposes_the_rank_within_band(client):
    for opportunity in client.get("/opportunities").json():
        assert opportunity["rank_within_band"] >= 1


# --- TEST 6 : determinisme --------------------------------------------------

def test_6_two_identical_requests_return_the_same_order(client):
    first = [o["id"] for o in client.get("/opportunities").json()]
    second = [o["id"] for o in client.get("/opportunities").json()]
    assert first == second


# --- TEST 7 : aucune recherche reseau ---------------------------------------

def test_7_the_api_triggers_no_research_and_no_recomputation():
    code = "\n".join(line.split("#")[0]
                     for line in inspect.getsource(api_main).splitlines())
    assert "research_engine" not in code
    assert "rank_opportunities" not in code, "l'API lit le Ranking, elle ne le recalcule pas"
    assert "qualify(" not in code
    assert "consolidate(" not in code
    assert "knowledge_state" not in code


# --- Coherence pipeline <-> API ---------------------------------------------

def test_pipeline_and_api_agree_on_the_order(client):
    pipeline_order = [o["id"] for o in run_pipeline.run()]
    api_order = [o["id"] for o in client.get("/opportunities").json()]
    assert pipeline_order == api_order, "une seule logique de priorite doit exister"


def test_the_critical_real_case_keeps_its_band_through_the_api(client):
    """opp_cluster_0001 : UNKNOWN, business 95.5, jamais recherche.
    L'API ne doit pas le reclasser sur son score legacy de 96.9."""
    from agents.ranking_engine import A_INVESTIGUER, REASON_NEVER_RESEARCHED

    opportunities = client.get("/opportunities").json()
    target = [o for o in opportunities if o["id"] == "opp_cluster_0001"]
    assert target, "l'opportunite reelle doit etre exposee"

    opportunity = target[0]
    assert opportunity["priority_band"] == A_INVESTIGUER
    assert REASON_NEVER_RESEARCHED in opportunity["ranking_reasons"]
    assert opportunity["epistemic"]["state"] == "UNKNOWN"


def test_no_priority_score_is_exposed(client):
    for opportunity in client.get("/opportunities").json():
        assert "priority_score" not in opportunity


# --- min_score : conserve tel quel, documente comme legacy -----------------

def test_min_score_still_filters_on_the_legacy_score_by_design(client):
    """Conserve volontairement : c'est un filtre, pas un classement, et le
    deprecier est une decision produit, pas une integration technique."""
    filtered = client.get("/opportunities", params={"min_score": 90}).json()
    assert all(o["scores"]["OPPORTUNITY"] >= 90 for o in filtered)


def test_min_score_filters_without_reordering(client):
    """Meme filtre par le legacy, l'ORDRE reste celui du Ranking."""
    filtered = client.get("/opportunities", params={"min_score": 10}).json()
    bands = [o["priority_band"] for o in filtered]
    assert bands == sorted(bands, key=BAND_ORDER.index)
