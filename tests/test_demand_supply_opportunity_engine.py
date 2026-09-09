from cognitive_kernel import CognitiveKernel
from opportunity_engine import OpportunityEngine
from opportunity_engine.adaptive import plan_research
from opportunity_engine.asymmetry import detect_timing_gap
from opportunity_engine.business import calculate_unit_economics, evaluate_business
from opportunity_engine.demand import propose_intent, register_proposed_signal
from opportunity_engine.experiments import record_experiment_observation
from opportunity_engine.fulfillment import propose_second_order
from opportunity_engine.kernel_bridge import create_investigation
from opportunity_engine.portfolio import pareto_front
from opportunity_engine.sensors import ImportedSensor, SensorCapture, ingest
from opportunity_engine.temporal import WindowConfig, summarize


def capture(family, content, *, primary=True):
    return SensorCapture(
        locator="https://public.example/" + family.lower(), content=content, family=family,
        captured_at="2026-09-09T12:00:00+00:00", primary_authenticated=primary,
        provenance={"acquisition": "authorized_export"}, data_classification="IMPORTED_REAL",
    )


def signal_engine():
    kernel = CognitiveKernel()
    engine = OpportunityEngine(kernel)
    demand_result = ingest(ImportedSensor("COMMUNITY_CONVERSATION", [
        capture("COMMUNITY_CONVERSATION", "Where can I buy a version with an insulated lid?"),
    ]), kernel)
    supply_result = ingest(ImportedSensor("MARKETPLACE_COMMERCE", [
        capture("MARKETPLACE_COMMERCE", "The observed listing has no insulated lid variant."),
    ]), kernel)
    demand = engine.add_demand_signal(
        demand_result.observation_ids[0], "PURCHASE_INTENT", "Where can I buy a version with an insulated lid?",
        "Where can I buy a version with an insulated lid?", timestamp="2026-09-09T12:00:00+00:00",
        proxy_type="TEXTUAL_DEMAND_PROXY", data_classification="IMPORTED_REAL",
    )
    supply = engine.add_supply_signal(
        supply_result.observation_ids[0], "FEATURE_GAP", "The observed listing has no insulated lid variant.",
        "The observed listing has no insulated lid variant.", timestamp="2026-09-09T12:00:00+00:00",
        observed_as="PUBLIC_LISTING", data_classification="IMPORTED_REAL",
    )
    return kernel, engine, demand, supply


def test_sensor_only_creates_kernel_sources_and_observations():
    kernel = CognitiveKernel()
    result = ingest(ImportedSensor("SEARCH_TREND", [
        capture("SEARCH_TREND", "Authorized trend export row"),
    ]), kernel)

    assert len(result.source_ids) == len(result.observation_ids) == 1
    assert {event["kind"] for event in kernel.journal()} == {"sources", "observations"}


def test_application_records_are_persisted_as_an_append_only_journal(tmp_path):
    kernel = CognitiveKernel()
    engine = OpportunityEngine(kernel, tmp_path / "opportunity-journal.json")
    result = ingest(ImportedSensor("COMMUNITY_CONVERSATION", [
        capture("COMMUNITY_CONVERSATION", "Where can I buy this item?"),
    ]), kernel)
    signal = engine.add_demand_signal(
        result.observation_ids[0], "PURCHASE_INTENT", "Where can I buy this item?",
        "Where can I buy this item?", timestamp="2026-09-09T12:00:00+00:00",
        proxy_type="TEXTUAL_DEMAND_PROXY",
    )
    restored = OpportunityEngine(kernel, tmp_path / "opportunity-journal.json")

    assert restored.get("demand_signals", signal["id"])["id"] == signal["id"]
    assert len(restored.journal()) == 1


def test_demand_intent_is_proposed_and_liking_is_not_upgraded_to_purchase_intent():
    assert propose_intent("I adore this bottle.").intent == "INTEREST"
    assert propose_intent("Where can I buy this bottle?").intent == "PURCHASE_INTENT"
    assert propose_intent("If only it existed with a handle.").intent == "UNMET_DEMAND"

    kernel = CognitiveKernel()
    engine = OpportunityEngine(kernel)
    result = ingest(ImportedSensor("COMMUNITY_CONVERSATION", [
        capture("COMMUNITY_CONVERSATION", "I adore this bottle."),
    ]), kernel)
    proposal, signal = register_proposed_signal(engine, result.observation_ids[0], timestamp="2026-09-09T12:00:00+00:00")

    assert proposal.intent == "INTEREST"
    assert signal is None


def test_temporal_metrics_keep_unit_period_method_source_and_proxy_status():
    result = summarize([
        {"timestamp": "2026-01-01T00:00:00+00:00", "value": 10, "unit": "queries/day", "method": "authorized export", "source": "s1", "directness": "DEMAND_PROXY"},
        {"timestamp": "2026-01-11T00:00:00+00:00", "value": 20, "unit": "queries/day", "method": "authorized export", "source": "s1", "directness": "DEMAND_PROXY"},
        {"timestamp": "2026-01-21T00:00:00+00:00", "value": 50, "unit": "queries/day", "method": "authorized export", "source": "s1", "directness": "DEMAND_PROXY"},
    ], metric_name="search_interest", window=WindowConfig("short", "medium", "baseline"))

    assert result["level"]["value"] == 50.0
    assert result["velocity"]["directness"] == "DEMAND_PROXY"
    assert result["acceleration"]["value"] == 2.0
    assert result["velocity"]["period"]["window"]["short_term"] == "short"


def test_timing_gap_is_explainable_candidate_not_kernel_decision():
    kernel, engine, demand, supply = signal_engine()
    gap = detect_timing_gap(
        engine, [demand["id"]], [supply["id"]],
        demand_velocity={"value": 0.8, "unit": "normalized_rate", "method": "same normalization", "period": "T", "source": "d", "directness": "DEMAND_PROXY"},
        supply_velocity={"value": 0.2, "unit": "normalized_rate", "method": "same normalization", "period": "T", "source": "s", "directness": "SUPPLY_PROXY"},
        period={"short": "T1", "baseline": "T0"}, normalization_method="rate per observed listing",
        limitations=["both sides are proxies"],
    )

    assert gap["gap_type"] == "TIMING_GAP"
    assert gap["status"] == "CANDIDATE"
    assert kernel.journal()[0]["kind"] == "sources"
    assert not [event for event in kernel.journal() if event["kind"] == "decisions"]


def test_gap_bridge_creates_atomic_questions_and_claims_but_no_evidence():
    _, engine, demand, supply = signal_engine()
    gap = engine.create_gap_candidate(
        "POSITIONING_GAP", [demand["id"]], [supply["id"]], period={"start": "T0", "end": "T1"},
        trigger_reasons=["use case and feature signal"], limitations=["candidate only"],
    )
    investigation = create_investigation(engine, gap["id"], subject="insulated-lid bottle")

    assert set(investigation["claim_roles"]) == {"demand_signal", "supply_signal", "gap_hypothesis"}
    assert len(investigation["question_ids"]) == len(investigation["claim_ids"]) == 3
    assert all(event["kind"] != "evidences" for event in engine.kernel.journal())


def test_adaptive_research_uses_diagnostic_and_can_stop_when_budget_is_exhausted():
    _, engine, demand, supply = signal_engine()
    gap = engine.create_gap_candidate(
        "POSITIONING_GAP", [demand["id"]], [supply["id"]], period={"start": "T0", "end": "T1"},
        trigger_reasons=["candidate"], limitations=[],
    )
    investigation = create_investigation(engine, gap["id"], subject="bottle")
    claim_id = investigation["claim_roles"]["demand_signal"]
    question_id = investigation["question_ids"][0]
    directive = plan_research(engine, question_id, claim_id, budget={"max_queries": 1, "max_sources": 2, "max_seconds": 30})
    stopped = plan_research(engine, question_id, claim_id, budget={"max_queries": 0, "max_sources": 2, "max_seconds": 30})

    assert "observable source" in directive["action"]
    assert stopped["stopped_because"] == "BUDGET_OR_DIAGNOSTIC_STOP"


def test_second_order_mapper_creates_multiple_hypotheses_not_facts():
    _, engine, demand, supply = signal_engine()
    trend = engine.create_trend_candidate("insulated lids", [demand["id"]], scope={"market": "bottles"})
    gap = engine.create_gap_candidate(
        "POSITIONING_GAP", [demand["id"]], [supply["id"]], period="T",
        trigger_reasons=["candidate"], limitations=[],
    )
    hypotheses = propose_second_order(engine, trend["id"], gap["id"], [
        {"category": "ACCESSORY", "description": "A cleaning accessory for the new lid."},
        {"category": "SECOND_ORDER_PRODUCT", "description": "A transport solution for the new use."},
    ])

    assert [item["status"] for item in hypotheses] == ["HYPOTHESIS", "HYPOTHESIS"]
    assert all("second-order hypothesis" in item["limitations"] for item in hypotheses)


def test_business_states_and_draft_only_experiment_are_separate_from_kernel_states():
    kernel, engine, demand, supply = signal_engine()
    gap = engine.create_gap_candidate(
        "QUALITY_GAP", [demand["id"]], [supply["id"]], period={"start": "T0", "end": "T1"},
        trigger_reasons=["candidate"], limitations=[],
    )
    hypothesis = engine.create_fulfillment_hypothesis(gap["id"], "IMPROVED_VARIANT", "Insulated-lid variant")
    opportunity = engine.create_opportunity_candidate("Insulated-lid bottle", [gap["id"]], fulfillment_hypothesis_ids=[hypothesis["id"]])
    investigation = create_investigation(engine, gap["id"], subject="bottle")
    feasibility = engine.add_feasibility(hypothesis["id"], fields={"supplier": "not observed"}, status="UNKNOWN")
    evaluation = evaluate_business(engine, opportunity["id"], investigation["id"], feasibility_id=feasibility["id"])

    assert evaluation["state"] == "CANDIDATE"
    assert set(evaluation["claim_states"].values()) == {"UNKNOWN"}
    assert "SUPPORTED" not in evaluation["state"]
    assert kernel.decisions_for_claim(investigation["claim_ids"][0]) == []


def test_economics_refuses_missing_inputs_and_portfolio_uses_pareto_not_a_score():
    unknown = calculate_unit_economics(selling_price=50, product_cost=10, shipping=5, fees=None, taxes=2, acquisition_cost=4, returns_allowance=1)
    calculated = calculate_unit_economics(selling_price=50, product_cost=10, shipping=5, fees=3, taxes=2, acquisition_cost=4, returns_allowance=1)
    front = pareto_front({
        "fast": {"capital_requirement": 1, "execution_time": 1, "demand_velocity": 5, "supply_velocity": 1, "observed_frustration": 4, "observed_purchase_intent": 4, "execution_complexity": 1, "saturation_proxy": 1, "uncertainty_count": 1},
        "slow": {"capital_requirement": 2, "execution_time": 2, "demand_velocity": 4, "supply_velocity": 2, "observed_frustration": 3, "observed_purchase_intent": 3, "execution_complexity": 2, "saturation_proxy": 2, "uncertainty_count": 2},
        "unknown": {"capital_requirement": None},
    })

    assert unknown["status"] == "MARGIN_UNKNOWN"
    assert calculated["status"] == "CALCULATED"
    assert calculated["contribution"] == 25
    assert front["front"] == ["fast"]
    assert front["excluded_unknown_dimensions"] == ["unknown"]
    assert "score" not in str(front).lower()


def test_experiment_feedback_is_an_observation_and_never_a_simulated_sale():
    kernel = CognitiveKernel()
    observation = record_experiment_observation(
        kernel, locator="local://draft-result", content="3 waitlist signups were imported.",
        captured_at="2026-09-09T13:00:00+00:00", metric={"waitlist_signups": 3},
        data_classification="SYNTHETIC_TEST",
    )

    assert kernel.get("observations", observation["id"])["provenance"]["data_classification"] == "SYNTHETIC_TEST"
    assert not [event for event in kernel.journal() if event["kind"] == "decisions"]
