"""Chapter 12.2 -- the data and rules a Ranking layer will need.

No ranking is implemented here. These tests guarantee that when it is
built, it will find every axis already computed by its rightful producer,
on every opportunity, and will never have to recompute anything.
"""
import json
from pathlib import Path

import run_pipeline
from agents.business_qualification import qualify
from agents.opportunity_consolidation import NO_RESEARCH_PERFORMED, consolidate

ROOT = Path(__file__).parent.parent


# --- P0 : couverture epistemique complete -----------------------------------

def test_every_opportunity_has_an_epistemic_state_retained_or_not():
    """L'audit avait trouve 9 opportunites sur 10 sans champ epistemique,
    alors que l'API les liste toutes : comportement indefini en aval."""
    opportunities = run_pipeline.run()

    assert opportunities
    for opportunity in opportunities:
        assert "epistemic" in opportunity, "{} sans etat epistemique".format(opportunity["id"])
        assert opportunity["epistemic"]["state"] in ("UNKNOWN", "SUPPORTED", "REFUTED")
        assert opportunity["epistemic"]["source"] == "opportunity_consolidation"


def test_non_retained_opportunities_are_consolidated_too():
    opportunities = run_pipeline.run()
    non_retained = [o for o in opportunities if not run_pipeline.is_retained(o)]

    assert non_retained, "le corpus doit contenir des opportunites non retenues"
    for opportunity in non_retained:
        assert opportunity["epistemic"]["state"] == "UNKNOWN"


def test_no_opportunity_is_silently_left_without_a_state():
    stored = json.loads((run_pipeline.MEMORY / "opportunities.json").read_text(encoding="utf-8"))
    assert stored
    assert all("epistemic" in o for o in stored)


def test_no_research_performed_stays_distinguishable_from_absence_of_state():
    """Les deux produisent UNKNOWN, mais pas pour la meme raison."""
    opportunities = run_pipeline.run()
    retained = [o for o in opportunities if run_pipeline.is_retained(o)][0]
    non_retained = [o for o in opportunities if not run_pipeline.is_retained(o)][0]

    assert NO_RESEARCH_PERFORMED in retained["epistemic"]["diagnostics"]
    # une opportunite sans plan d'investigation n'a rien a rechercher :
    # son absence de diagnostic est elle-meme une information
    assert non_retained["epistemic"]["diagnostics"] == []
    assert retained["epistemic"]["diagnostics"] != non_retained["epistemic"]["diagnostics"]


def test_consolidation_rules_are_not_duplicated_in_the_pipeline():
    import inspect

    code = "\n".join(line.split("#")[0]
                     for line in inspect.getsource(run_pipeline.run).splitlines())
    assert "_epistemic_state" not in code
    assert "consolidate(" in code


# --- P1 : axes business persistes -------------------------------------------

def test_business_axes_are_persisted_on_every_opportunity():
    opportunities = run_pipeline.run()

    for opportunity in opportunities:
        business = opportunity.get("business")
        assert business, "{} sans qualification business".format(opportunity["id"])
        assert "business_value" in business
        assert "business_dimensions" in business
        assert "epistemic_confidence" in business
        assert business["source"] == "business_qualification"


def test_persisted_values_match_what_qualify_produces():
    """Aucune valeur recalculee ni approchee."""
    opportunities = run_pipeline.run()
    opportunity = opportunities[0]

    recomputed = qualify(opportunity, {"epistemic_state": opportunity["epistemic"]["state"]})
    assert opportunity["business"]["business_value"] == recomputed.business_value
    assert opportunity["business"]["business_dimensions"] == recomputed.business_dimensions
    assert opportunity["business"]["epistemic_confidence"] == recomputed.epistemic_confidence


def test_business_axes_are_readable_from_disk_without_running_the_pipeline():
    run_pipeline.run()
    stored = json.loads((run_pipeline.MEMORY / "opportunities.json").read_text(encoding="utf-8"))

    assert all("business" in o for o in stored)
    assert any(o["business"]["business_value"] != "UNKNOWN" for o in stored)


def test_legacy_score_changes_nothing_in_the_persisted_axes():
    opportunities = run_pipeline.run()
    opportunity = dict(opportunities[0])

    low = dict(opportunity, scores=dict(opportunity["scores"], OPPORTUNITY=5.0))
    high = dict(opportunity, scores=dict(opportunity["scores"], OPPORTUNITY=100.0))
    state = {"epistemic_state": opportunity["epistemic"]["state"]}

    assert qualify(low, state).business_value == qualify(high, state).business_value
    assert qualify(low, state).epistemic_confidence == qualify(high, state).epistemic_confidence
    assert consolidate(low, {}).epistemic_state == consolidate(high, {}).epistemic_state


def test_qualification_logic_itself_was_not_changed():
    from agents.business_qualification import DIMENSION_WEIGHTS, QUALIFICATION_BANDS

    assert set(DIMENSION_WEIGHTS) == {
        "PAIN", "DEMAND", "COMMERCIAL", "AUDIENCE_CLARITY", "MONETIZATION_CLARITY"}
    assert [label for _, label in QUALIFICATION_BANDS] == [
        "EXCEPTIONAL", "STRONG", "INTERESTING", "WEAK", "LOW"]


# --- P1 : la politique de bandes, validee sur fixtures en memoire ----------
# Aucune persistance : ce sont des scenarios, pas des donnees du systeme.

def decide(business, state):
    """Politique corrigee apres le defaut trouve a l'audit du chapitre 12 :
    l'etat epistemique prime sur la valeur business pour choisir la bande.
    Une opportunite ETABLIE n'est jamais 'trop incertaine'."""
    if state == "REFUTED":
        return "ECARTEE"
    if state == "SUPPORTED":
        return "A_EXPLOITER" if business >= 70 else "A_SURVEILLER"
    if business >= 70:
        return "A_INVESTIGUER"
    if business >= 40:
        return "A_SURVEILLER"
    return "TROP_INCERTAIN"


def test_policy_case_A_supported_and_valuable_is_exploitable():
    assert decide(90, "SUPPORTED") == "A_EXPLOITER"


def test_policy_case_B_valuable_but_unknown_is_worth_investigating():
    assert decide(90, "UNKNOWN") == "A_INVESTIGUER"


def test_policy_case_C_regression_established_is_never_too_uncertain():
    """Defaut trouve a l'audit : une opportunite SUPPORTED avec confiance 95
    etait etiquetee TROP_INCERTAIN -- factuellement faux, c'etait la plus
    certaine du lot."""
    assert decide(20, "SUPPORTED") == "A_SURVEILLER"
    assert decide(20, "SUPPORTED") != "TROP_INCERTAIN"


def test_policy_case_D_a_refutation_is_never_exploitable():
    assert decide(100, "REFUTED") == "ECARTEE"
    assert decide(100, "REFUTED") != "A_EXPLOITER"


def test_policy_unknown_is_not_treated_as_worthless():
    """UNKNOWN signifie 'on ne peut pas conclure', pas 'sans valeur'."""
    assert decide(90, "UNKNOWN") == "A_INVESTIGUER"
    assert decide(90, "UNKNOWN") != "TROP_INCERTAIN"


def test_policy_legacy_plays_no_role():
    """La politique ne prend que deux axes : le legacy n'y figure pas."""
    import inspect

    assert "OPPORTUNITY" not in inspect.getsource(decide)


def test_policy_business_value_can_change_the_band():
    assert decide(30, "UNKNOWN") != decide(90, "UNKNOWN")
