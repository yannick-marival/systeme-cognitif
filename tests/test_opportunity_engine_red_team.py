import pytest

from cognitive_kernel import CognitiveKernel
from opportunity_engine import OpportunityEngine, OpportunityError
from opportunity_engine.asymmetry import AsymmetryError, detect_quality_gap, detect_timing_gap
from opportunity_engine.business import calculate_unit_economics, evaluate_business
from opportunity_engine.demand import propose_intent
from opportunity_engine.kernel_bridge import create_investigation
from opportunity_engine.sensors import ImportedSensor, SensorCapture, ingest


def base():
    kernel = CognitiveKernel()
    engine = OpportunityEngine(kernel)
    captures = [
        SensorCapture("https://community.example/one", "This product is frustrating but I will not buy it.", "COMMUNITY_CONVERSATION", "2026-09-01T00:00:00+00:00", data_classification="IMPORTED_REAL"),
        SensorCapture("https://market.example/one", "One observed listing is temporarily unavailable.", "MARKETPLACE_COMMERCE", "2026-09-01T00:00:00+00:00", data_classification="IMPORTED_REAL"),
    ]
    demand_obs = ingest(ImportedSensor("COMMUNITY_CONVERSATION", [captures[0]]), kernel).observation_ids[0]
    supply_obs = ingest(ImportedSensor("MARKETPLACE_COMMERCE", [captures[1]]), kernel).observation_ids[0]
    demand = engine.add_demand_signal(demand_obs, "RECURRING_COMPLAINT", captures[0].content, captures[0].content,
                                      timestamp="2026-09-01T00:00:00+00:00", proxy_type="TEXTUAL_DEMAND_PROXY")
    supply = engine.add_supply_signal(supply_obs, "AVAILABILITY", captures[1].content, captures[1].content,
                                      timestamp="2026-09-01T00:00:00+00:00", observed_as="ONE_LISTING")
    return kernel, engine, demand, supply


def test_viral_or_reposted_text_does_not_create_independent_demand_or_test_ready():
    kernel, engine, demand, supply = base()
    source = kernel.get("sources", demand["source_id"])
    for _ in range(100):
        observation = kernel.register_observation("This product is frustrating but I will not buy it.", source["id"])
        engine.add_demand_signal(observation["id"], "RECURRING_COMPLAINT", "This product is frustrating but I will not buy it.",
                                 "This product is frustrating but I will not buy it.", timestamp="2026-09-01T00:00:00+00:00",
                                 proxy_type="TEXTUAL_DEMAND_PROXY")
    gap = detect_quality_gap(engine, [demand["id"]], [supply["id"]], period={"start": "T0", "end": "T1"}, observed_problem=True)
    investigation = create_investigation(engine, gap["id"], subject="product")
    opportunity = engine.create_opportunity_candidate("reposts", [gap["id"]])

    evaluation = evaluate_business(engine, opportunity["id"], investigation["id"])

    assert evaluation["state"] == "CANDIDATE"
    assert all(kernel.claim_knowledge_state(claim_id) == "UNKNOWN" for claim_id in investigation["claim_ids"])


def test_declining_demand_or_missing_normalization_does_not_create_timing_gap():
    _, engine, demand, supply = base()
    demand_velocity = {"value": -1, "unit": "rate", "method": "m", "period": "T", "source": "d", "directness": "DEMAND_PROXY"}
    supply_velocity = {"value": 0, "unit": "rate", "method": "m", "period": "T", "source": "s", "directness": "SUPPLY_PROXY"}

    assert detect_timing_gap(engine, [demand["id"]], [supply["id"]], demand_velocity=demand_velocity,
                             supply_velocity=supply_velocity, period="T", normalization_method="same rate") is None
    with pytest.raises(AsymmetryError):
        detect_timing_gap(engine, [demand["id"]], [supply["id"]], demand_velocity={"value": 2},
                          supply_velocity={"value": 1}, period="T", normalization_method="")


def test_complaint_without_purchase_intent_remains_a_proposal_not_a_market_conclusion():
    proposal = propose_intent("This product is frustrating but I will not buy it.")

    assert proposal.intent == "PROBLEM"
    assert "purchase" not in proposal.intent.lower()


def test_single_temporary_availability_gap_does_not_become_supply_volume_or_sales():
    _, engine, demand, supply = base()
    supply_signal = engine.get("supply_signals", supply["id"])

    assert supply_signal["observed_as"] == "ONE_LISTING"
    assert "sales" not in str(supply_signal).lower()
    assert "supply_volume" not in str(supply_signal).lower()


def test_impossible_supplier_or_negative_known_economics_drops_without_changing_claims():
    kernel, engine, demand, supply = base()
    gap = detect_quality_gap(engine, [demand["id"]], [supply["id"]], period="T", observed_problem=True)
    hypothesis = engine.create_fulfillment_hypothesis(gap["id"], "ALTERNATIVE_SUPPLIER", "Supplier route")
    opportunity = engine.create_opportunity_candidate("impossible", [gap["id"]], fulfillment_hypothesis_ids=[hypothesis["id"]])
    investigation = create_investigation(engine, gap["id"], subject="product")
    feasibility = engine.add_feasibility(hypothesis["id"], fields={"restriction": "prohibited"}, status="INFEASIBLE")
    before = kernel.journal()

    evaluation = evaluate_business(engine, opportunity["id"], investigation["id"], feasibility_id=feasibility["id"])

    assert evaluation["state"] == "DROP"
    assert kernel.journal() == before


def test_missing_or_obsolete_cost_cannot_produce_a_false_margin():
    economics = calculate_unit_economics(selling_price=30, product_cost=10, shipping=None,
                                         fees=None, taxes=2, acquisition_cost=4, returns_allowance=1)

    assert economics["status"] == "MARGIN_UNKNOWN"
    assert set(economics["unknown_inputs"]) == {"shipping", "fees"}


def test_llm_hypothesis_is_labelled_hypothesis_and_cannot_create_experiment_before_test_ready():
    _, engine, demand, supply = base()
    gap = detect_quality_gap(engine, [demand["id"]], [supply["id"]], period="T", observed_problem=True)
    hypothesis = engine.create_fulfillment_hypothesis(gap["id"], "ACCESSORY", "LLM-proposed accessory", proposed_by="llm")
    opportunity = engine.create_opportunity_candidate("llm hypothesis", [gap["id"]], fulfillment_hypothesis_ids=[hypothesis["id"]])
    evaluation = engine.add_business_evaluation(opportunity["id"], "CANDIDATE", reasons=["not ready"], claim_states={})

    assert hypothesis["status"] == "HYPOTHESIS"
    with pytest.raises(OpportunityError, match="TEST_READY"):
        engine.add_experiment_plan(opportunity["id"], evaluation["id"], hypothesis="h", behavioral_metric="m",
                                   duration="d", max_cost=0, channel="c", asset="a", stop_condition="s",
                                   success_condition="x", risks=[], observation_plan=["click"])
