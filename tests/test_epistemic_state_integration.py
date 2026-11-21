"""Chapter 12.1 -- the aggregated epistemic state reaches the production flow.

The 12.1 audit found that `knowledge_state.json` holds states per
(opportunity, question), while the state a ranking layer needs is the
AGGREGATE -- and that aggregate is computed by Consolidation's own
conservative rules (a conflict or a refutation anywhere blocks SUPPORTED).

So the pipeline now calls Consolidation and carries its result. These
tests lock the boundary: Consolidation stays the single source of truth,
nobody re-derives the aggregate, and "not researched" never silently
becomes "researched and unknown".
"""
import json
from pathlib import Path

import run_pipeline
from agents.opportunity_consolidation import NO_RESEARCH_PERFORMED, consolidate
from agents.evidence_update import SUPPORTED, UNKNOWN

ROOT = Path(__file__).parent.parent


def question(qid="Q001"):
    return {"id": qid, "question": "q?", "related_unknown": "un inconnu"}


def opportunity(questions=None, opp_id="opp_x"):
    return {
        "id": opp_id,
        "problem": {"statement": "un probleme"},
        "investigation_plan": {"questions": questions or [question()]},
    }


# --- 1. L'etat provient de la Consolidation ---------------------------------

def test_1_the_pipeline_attaches_an_epistemic_state_from_consolidation():
    opportunities = run_pipeline.run()
    retained = [o for o in opportunities if run_pipeline.is_retained(o)]
    assert retained, "le pipeline doit retenir au moins une opportunite"

    for opportunity_dict in retained:
        assert "epistemic" in opportunity_dict
        assert opportunity_dict["epistemic"]["source"] == "opportunity_consolidation"
        assert opportunity_dict["epistemic"]["state"] in (UNKNOWN, SUPPORTED, "REFUTED")


def test_1b_the_attached_state_equals_what_consolidation_computes():
    """Aucune valeur recalculee ni approchee : c'est exactement la sortie
    de Consolidation."""
    opportunities = run_pipeline.run()
    retained = [o for o in opportunities if run_pipeline.is_retained(o)][0]

    recomputed = consolidate(retained, {})
    assert retained["epistemic"]["state"] == recomputed.epistemic_state
    assert retained["epistemic"]["knowledge_summary"] == recomputed.knowledge_summary


# --- 2. Le futur Ranking peut consommer cet etat ----------------------------

def test_2_the_state_is_persisted_and_readable_without_running_the_pipeline():
    run_pipeline.run()
    stored = json.loads((run_pipeline.MEMORY / "opportunities.json").read_text(encoding="utf-8"))
    retained = [o for o in stored if o.get("epistemic")]

    assert retained, "l'etat doit etre lisible depuis memory/opportunities.json"
    for opportunity_dict in retained:
        assert opportunity_dict["epistemic"]["state"]
        assert opportunity_dict["epistemic"]["consolidated_at"], "horodatage pour detecter l'obsolescence"


# --- 3. L'etat n'est jamais recalcule ailleurs ------------------------------

def test_3_only_consolidation_computes_the_aggregated_state():
    """Verification structurelle : la regle d'agregation n'existe qu'a un
    seul endroit."""
    agents = ROOT / "agents"
    holders = [path.name for path in agents.glob("*.py")
               if "_epistemic_state" in path.read_text(encoding="utf-8")]
    assert holders == ["opportunity_consolidation.py"]


def test_3b_the_pipeline_does_not_reimplement_the_aggregation_rules():
    """Comportemental : le pipeline ne definit aucune regle d'agregation,
    il delegue. (Les commentaires peuvent citer ces noms pour expliquer
    pourquoi -- seul le code executable compte.)"""
    import inspect

    source = inspect.getsource(run_pipeline.run)
    code = "\n".join(line.split("#")[0] for line in source.splitlines())

    assert "CONFLICTING_EVIDENCE" not in code
    assert "_epistemic_state" not in code
    assert "consolidate(" in code, "le pipeline appelle Consolidation plutot que de la copier"


# --- 4. knowledge_state.json reste au niveau question ----------------------

def test_4_knowledge_state_file_stays_at_question_granularity():
    path = run_pipeline.MEMORY / "knowledge_state.json"
    if not path.exists():
        return  # produit uniquement par les chapitres 8-9, non cables
    states = json.loads(path.read_text(encoding="utf-8"))
    for key, entry in states.items():
        assert ":" in key, "la cle reste opportunity_id:question_id"
        assert "question_id" in entry


def test_4b_the_pipeline_never_reads_the_question_level_file():
    """Comportemental : le pipeline n'importe pas le lecteur d'etats par
    question et n'y accede jamais."""
    import inspect

    code = "\n".join(line.split("#")[0]
                     for line in inspect.getsource(run_pipeline).splitlines())

    assert "load_knowledge_state" not in code
    assert "knowledge_state.json" not in code
    assert not hasattr(run_pipeline, "load_knowledge_state")


# --- 5. "non recherche" reste distinct de "recherche mais inconnu" ---------

def test_5_not_researched_is_distinguishable_from_researched_and_unknown():
    """La distinction existait deja (diagnostic NO_RESEARCH_PERFORMED) et
    doit survivre a l'integration : les deux cas donnent UNKNOWN, mais pas
    pour la meme raison."""
    never_researched = consolidate(opportunity(), {})

    researched_but_unknown = consolidate(opportunity(), {"Q001": {
        "new_state": UNKNOWN, "reason": "no_admissible_evidence",
        "admitted_findings": [], "notes": [],
        "independent_supporting_sources": 0, "independent_refuting_sources": 0,
    }})

    assert never_researched.epistemic_state == researched_but_unknown.epistemic_state == UNKNOWN
    assert NO_RESEARCH_PERFORMED in never_researched.claims[0].diagnostics
    assert NO_RESEARCH_PERFORMED not in researched_but_unknown.claims[0].diagnostics


def test_5b_the_pipeline_reports_that_no_research_was_performed():
    opportunities = run_pipeline.run()
    retained = [o for o in opportunities if run_pipeline.is_retained(o)][0]

    assert NO_RESEARCH_PERFORMED in retained["epistemic"]["diagnostics"], \
        "le systeme doit dire qu'il n'a pas cherche, pas seulement qu'il ne sait pas"


# --- 6. Le legacy n'influence jamais l'etat epistemique --------------------

def test_6_legacy_score_has_no_effect_on_the_epistemic_state():
    low = opportunity()
    low["scores"] = {"OPPORTUNITY": 5.0}
    high = opportunity()
    high["scores"] = {"OPPORTUNITY": 100.0}

    assert consolidate(low, {}).epistemic_state == consolidate(high, {}).epistemic_state


# --- 7. Les regles de Consolidation sont inchangees ------------------------

def test_7_consolidation_rules_were_not_modified():
    """Un conflit bloque SUPPORTED, une majorite ne l'emporte pas sur une
    refutation : comportement du chapitre 10, inchange."""
    conflicting = consolidate(opportunity(), {"Q001": {
        "new_state": UNKNOWN, "reason": "conflicting_evidence",
        "admitted_findings": [
            {"url": "https://a.example/1", "stance": "supports", "excerpt": "x", "title": "a"},
            {"url": "https://b.example/2", "stance": "refutes", "excerpt": "y", "title": "b"},
        ],
        "notes": [], "independent_supporting_sources": 1, "independent_refuting_sources": 1,
    }})

    assert conflicting.epistemic_state == UNKNOWN
    assert conflicting.claims[0].supporting_sources and conflicting.claims[0].refuting_sources


def test_7b_the_pipeline_does_not_run_the_research_engine():
    """Le pipeline doit rester deterministe et hors reseau."""
    source = (ROOT / "run_pipeline.py").read_text(encoding="utf-8")
    assert "research_engine" not in source
    assert "default_search_backend" not in source
