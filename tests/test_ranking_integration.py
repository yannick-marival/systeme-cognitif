"""Chapter 12.1 -- the Ranking engine is wired into the pipeline.

The pipeline orchestrates; the engines compute. These tests verify the
wiring and, above all, that wiring it in did not quietly change what the
system does: no automatic research, no legacy influence, no recomputation.
"""
import inspect
import json
from pathlib import Path

import run_pipeline
from agents import ranking_engine
from agents.ranking_engine import BAND_ORDER, rank_opportunities

ROOT = Path(__file__).parent.parent


# --- TEST 1 : le Ranking est reellement appele ------------------------------

def test_1_the_pipeline_actually_calls_the_ranking_engine(monkeypatch):
    """Detecte la suppression de l'appel : un spy, pas la simple presence
    de champs dans un fichier."""
    calls = []
    real = ranking_engine.rank_opportunities

    def spy(opportunities):
        calls.append(len(opportunities))
        return real(opportunities)

    monkeypatch.setattr(run_pipeline, "rank_opportunities", spy)
    run_pipeline.run()

    assert calls, "run_pipeline doit appeler rank_opportunities()"
    assert calls[0] > 0


def test_1b_the_pipeline_does_not_reimplement_the_banding():
    code = "\n".join(line.split("#")[0]
                     for line in inspect.getsource(run_pipeline.run).splitlines())
    assert "rank_opportunities(" in code
    for band in BAND_ORDER:
        assert 'priority_band"] = "{}'.format(band) not in code, \
            "le pipeline ne doit pas attribuer une bande lui-meme"


# --- TEST 2 : le legacy n'influence plus le classement ---------------------

def test_2_legacy_score_does_not_change_the_ranking():
    opportunities = run_pipeline.run()
    base = opportunities[0]

    low = json.loads(json.dumps(base))
    low["scores"]["OPPORTUNITY"] = 5.0
    high = json.loads(json.dumps(base))
    high["scores"]["OPPORTUNITY"] = 100.0

    ranked_low = rank_opportunities([low])[0]
    ranked_high = rank_opportunities([high])[0]

    assert ranked_low.priority_band == ranked_high.priority_band
    assert ranked_low.ranking_reasons == ranked_high.ranking_reasons


def test_2b_the_persisted_order_is_no_longer_the_legacy_order_by_construction():
    """Le pipeline ordonne desormais par le Ranking. Le score legacy reste
    present comme donnee historique."""
    opportunities = run_pipeline.run()

    assert all("OPPORTUNITY" in o["scores"] for o in opportunities), "le legacy reste conserve"
    bands = [o["priority_band"] for o in opportunities]
    assert bands == sorted(bands, key=BAND_ORDER.index), \
        "l'ordre persiste suit les bandes du Ranking"


# --- TEST 3 : le Ranking est persiste --------------------------------------

def test_3_ranking_fields_are_persisted():
    run_pipeline.run()
    stored = json.loads((run_pipeline.MEMORY / "opportunities.json").read_text(encoding="utf-8"))

    assert stored
    for opportunity in stored:
        assert opportunity["priority_band"] in BAND_ORDER
        assert opportunity["rank_within_band"] >= 1
        assert opportunity["ranking_reasons"], "chaque classement doit s'expliquer"


def test_3b_persisted_values_match_the_engine_output():
    opportunities = run_pipeline.run()
    recomputed = {r.opportunity_id: r for r in rank_opportunities(opportunities)}

    for opportunity in opportunities:
        item = recomputed[opportunity["id"]]
        assert opportunity["priority_band"] == item.priority_band
        assert opportunity["ranking_reasons"] == item.ranking_reasons


# --- TEST 4 : determinisme --------------------------------------------------

def test_4_two_pipeline_runs_produce_the_same_ranking():
    first = [(o["id"], o["priority_band"], o["rank_within_band"]) for o in run_pipeline.run()]
    second = [(o["id"], o["priority_band"], o["rank_within_band"]) for o in run_pipeline.run()]
    assert first == second


# --- TESTS 5 / 6 : couverture conservee ------------------------------------

def test_5_every_ranked_opportunity_has_an_epistemic_state():
    opportunities = run_pipeline.run()
    assert len(opportunities) >= 1
    for opportunity in opportunities:
        assert opportunity["epistemic"]["state"]
        assert opportunity["epistemic"]["source"] == "opportunity_consolidation"


def test_6_every_ranked_opportunity_has_the_business_fields():
    opportunities = run_pipeline.run()
    for opportunity in opportunities:
        business = opportunity["business"]
        assert "business_value" in business
        assert "epistemic_confidence" in business
        assert business["source"] == "business_qualification"


def test_6b_integration_did_not_reduce_coverage():
    """Le 12.2 avait etabli 10/10 : l'integration ne doit pas regresser."""
    opportunities = run_pipeline.run()
    assert all("epistemic" in o and "business" in o for o in opportunities)
    assert all("priority_band" in o for o in opportunities)


# --- TEST 7 : ordre des etapes ---------------------------------------------

def test_7_consolidation_then_qualification_then_ranking(monkeypatch):
    """Verifie l'ordre reel d'execution avec des spies."""
    order = []

    real_consolidate = run_pipeline.consolidate
    real_qualify = run_pipeline.qualify
    real_rank = run_pipeline.rank_opportunities

    def spy_consolidate(*args, **kwargs):
        order.append("consolidation")
        return real_consolidate(*args, **kwargs)

    def spy_qualify(*args, **kwargs):
        order.append("qualification")
        return real_qualify(*args, **kwargs)

    def spy_rank(*args, **kwargs):
        order.append("ranking")
        return real_rank(*args, **kwargs)

    monkeypatch.setattr(run_pipeline, "consolidate", spy_consolidate)
    monkeypatch.setattr(run_pipeline, "qualify", spy_qualify)
    monkeypatch.setattr(run_pipeline, "rank_opportunities", spy_rank)
    run_pipeline.run()

    assert order.index("consolidation") < order.index("qualification")
    assert order.index("qualification") < order.index("ranking")
    assert order.count("ranking") == 1, "le Ranking s'execute une seule fois, sur l'ensemble"


# --- TEST 8 : aucune recherche reseau introduite ---------------------------

def test_8_the_integration_did_not_enable_automatic_research():
    code = "\n".join(line.split("#")[0]
                     for line in inspect.getsource(run_pipeline).splitlines())
    assert "research_engine" not in code
    assert "default_search_backend" not in code
    assert "execute(" not in code


def test_8b_the_pipeline_still_does_not_read_the_question_level_file():
    code = "\n".join(line.split("#")[0]
                     for line in inspect.getsource(run_pipeline).splitlines())
    assert "knowledge_state.json" not in code
    assert "load_knowledge_state" not in code


# --- Invariants ------------------------------------------------------------

def test_no_priority_score_was_introduced_by_the_integration():
    opportunities = run_pipeline.run()
    for opportunity in opportunities:
        assert not any("score" in key for key in opportunity
                       if key not in ("scores",))
    assert "priority_score" not in inspect.getsource(run_pipeline)


def test_the_third_diagnostic_case_survives_integration():
    """'aucune question ouverte' ne doit pas etre transforme en
    'jamais recherche' ni en 'recherche non concluante'."""
    from agents.ranking_engine import (
        REASON_NEVER_RESEARCHED,
        REASON_NO_INVESTIGATION_PLAN,
        REASON_RESEARCH_INCONCLUSIVE,
    )

    opportunities = run_pipeline.run()
    reasons = {r for o in opportunities for r in o["ranking_reasons"]}

    assert REASON_NO_INVESTIGATION_PLAN in reasons
    for opportunity in opportunities:
        if REASON_NO_INVESTIGATION_PLAN in opportunity["ranking_reasons"]:
            assert REASON_NEVER_RESEARCHED not in opportunity["ranking_reasons"]
            assert REASON_RESEARCH_INCONCLUSIVE not in opportunity["ranking_reasons"]


def test_the_real_high_value_unresearched_case_is_investigated():
    from agents.ranking_engine import A_INVESTIGUER, REASON_NEVER_RESEARCHED

    opportunities = run_pipeline.run()
    never_researched = [o for o in opportunities
                        if REASON_NEVER_RESEARCHED in o["ranking_reasons"]]

    assert never_researched, "le corpus reel contient ce cas"
    for opportunity in never_researched:
        assert opportunity["priority_band"] == A_INVESTIGUER
