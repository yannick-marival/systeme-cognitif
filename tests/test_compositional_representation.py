"""Tests for the bounded, deterministic compositional comparison layer."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from opportunity_engine.compositional import (
    COMPARISON_FULL_CONFIGURATION_VISIBLE,
    COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE,
    COMPARISON_INSUFFICIENT_CONFIGURATION,
    COMPARISON_INSUFFICIENT_SUPPLY_DESCRIPTION,
    CONFIGURATION_ELIGIBLE_SIGNAL_TYPES,
    CONFIGURATION_STATUS_EXTRACTED,
    CONFIGURATION_STATUS_INSUFFICIENT,
    build_listing_configuration,
    compare_demand_to_listing,
    extract_demand_configuration,
    has_traceable_positioning_mismatch,
)


def _demand_record(text: str, *, signal_type: str = "FEATURE_REQUEST", signal_id: str = "signal-1") -> dict:
    return {
        "signal_id": signal_id,
        "observation_id": "observation-1",
        "source_record_id": "source-1",
        "query_seeds": ["rangement cuisine"],
        "signal_type": signal_type,
        "excerpt": text,
    }


def _listing(listing_id: str, title: str | None, *, categories: list[str] | None = None) -> dict:
    payload: dict[str, object] = {"itemId": listing_id}
    if title is not None:
        payload["title"] = title
    if categories is not None:
        payload["categories"] = [{"categoryName": value} for value in categories]
    return {
        "content": json.dumps(payload, ensure_ascii=False),
        "provenance": {
            "listing_id": listing_id,
            "source_record_id": "listing-source-{}".format(listing_id),
            "origin_queries": ["rangement cuisine"],
        },
    }


def test_demand_components_are_traceable_to_exact_source_spans():
    record = _demand_record("Ajoute une étagère coulissante dans le tiroir des assiettes.")

    configuration = extract_demand_configuration(record)

    assert configuration["configuration_status"] == CONFIGURATION_STATUS_EXTRACTED
    assert {item["canonical"] for item in configuration["required_components"]} >= {
        "SHELF", "SLIDING", "DRAWER", "PLATES"
    }
    assert configuration["selected_source_fragment"]["field_sha256"] == hashlib.sha256(
        record["excerpt"].encode("utf-8")
    ).hexdigest()
    for group in ("context_terms", "constraint_terms", "use_case_terms", "required_components", "optional_components"):
        for component in configuration[group]:
            source = component["source"]
            start = source["span"]["start"]
            end = source["span"]["end"]
            assert source["field"] == "excerpt"
            assert source["field_sha256"] == hashlib.sha256(record["excerpt"].encode("utf-8")).hexdigest()
            assert record["excerpt"][start:end]
            assert source["span_sha256"] == hashlib.sha256(record["excerpt"][start:end].encode("utf-8")).hexdigest()


def test_extraction_does_not_invent_components_not_present_in_source():
    configuration = extract_demand_configuration(
        _demand_record("Installe une étagère sous l'évier.")
    )

    assert configuration["configuration_status"] == CONFIGURATION_STATUS_EXTRACTED
    assert {item["canonical"] for item in configuration["required_components"]} == {
        "SHELF", "UNDER_SINK"
    }
    assert {item["canonical"] for item in configuration["required_components"]}.isdisjoint({
        "BOX", "CLOTHING", "CAISSON", "BATHROOM"
    })


@pytest.mark.parametrize("signal_type", sorted(CONFIGURATION_ELIGIBLE_SIGNAL_TYPES))
def test_explicit_configuration_is_eligible_without_reclassifying_signal_type(signal_type: str):
    configuration = extract_demand_configuration(_demand_record(
        "Une armoire fermée pour les vêtements dans la salle de bain.",
        signal_type=signal_type,
    ))

    assert configuration["configuration_status"] == CONFIGURATION_STATUS_EXTRACTED
    assert configuration["original_signal_type"] == signal_type


def test_generic_trait_overlap_is_not_a_full_configuration_match():
    demand = extract_demand_configuration(_demand_record(
        "Je cherche un organisateur de tiroir étroit avec compartiments réglables."
    ))
    generic_listing = build_listing_configuration(_listing("listing-generic", "Organisateur de tiroir"))
    full_listing = build_listing_configuration(_listing(
        "listing-full", "Organisateur de tiroir étroit avec compartiments réglables"
    ))

    generic_comparison = compare_demand_to_listing(demand, generic_listing)
    full_comparison = compare_demand_to_listing(demand, full_listing)

    assert generic_comparison["comparison_status"] == COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE
    assert full_comparison["comparison_status"] == COMPARISON_FULL_CONFIGURATION_VISIBLE


def test_same_listing_rule_forbids_cross_listing_component_aggregation():
    demand = extract_demand_configuration(_demand_record(
        "Je cherche un organisateur de tiroir étroit avec compartiments réglables."
    ))
    left = build_listing_configuration(_listing("listing-left", "Organisateur de tiroir"))
    right = build_listing_configuration(_listing(
        "listing-right", "Étagère étroite à compartiments réglables"
    ))

    comparisons = [
        compare_demand_to_listing(demand, left),
        compare_demand_to_listing(demand, right),
    ]

    assert all(item["comparison_status"] != COMPARISON_FULL_CONFIGURATION_VISIBLE for item in comparisons)
    assert all(item["same_listing_rule"] is True for item in comparisons)
    assert has_traceable_positioning_mismatch(comparisons)


def test_full_same_listing_match_suppresses_a_false_positioning_gap():
    demand = extract_demand_configuration(_demand_record(
        "Je cherche un organisateur de tiroir étroit avec compartiments réglables."
    ))
    generic = build_listing_configuration(_listing("listing-generic", "Organisateur de tiroir"))
    full = build_listing_configuration(_listing(
        "listing-full", "Organisateur de tiroir étroit avec compartiments réglables"
    ))

    assert not has_traceable_positioning_mismatch([
        compare_demand_to_listing(demand, generic),
        compare_demand_to_listing(demand, full),
    ])


def test_insufficient_demand_or_supply_does_not_become_market_absence():
    insufficient_demand = extract_demand_configuration(_demand_record("Où trouver ces boîtes ?"))
    usable_demand = extract_demand_configuration(_demand_record(
        "Une armoire fermée pour les vêtements dans la salle de bain."
    ))
    no_description = build_listing_configuration(_listing("listing-empty", None))

    assert insufficient_demand["configuration_status"] == CONFIGURATION_STATUS_INSUFFICIENT
    assert compare_demand_to_listing(insufficient_demand, no_description)["comparison_status"] == (
        COMPARISON_INSUFFICIENT_CONFIGURATION
    )
    supply_comparison = compare_demand_to_listing(usable_demand, no_description)
    assert supply_comparison["comparison_status"] == COMPARISON_INSUFFICIENT_SUPPLY_DESCRIPTION
    assert not has_traceable_positioning_mismatch([supply_comparison])


def test_comparison_outcome_does_not_depend_on_opaque_identifiers_or_listing_order():
    demand = extract_demand_configuration(_demand_record(
        "Je cherche un organisateur de tiroir étroit avec compartiments réglables.",
        signal_id="opaque-demand-a",
    ))
    opaque_demand = extract_demand_configuration(_demand_record(
        "Je cherche un organisateur de tiroir étroit avec compartiments réglables.",
        signal_id="opaque-demand-b",
    ))
    original = [
        build_listing_configuration(_listing("opaque-listing-1", "Organisateur de tiroir")),
        build_listing_configuration(_listing("opaque-listing-2", "Étagère étroite à compartiments réglables")),
    ]
    remapped = [
        build_listing_configuration(_listing("renamed-2", "Étagère étroite à compartiments réglables")),
        build_listing_configuration(_listing("renamed-1", "Organisateur de tiroir")),
    ]

    original_statuses = sorted(compare_demand_to_listing(demand, item)["comparison_status"] for item in original)
    remapped_statuses = sorted(compare_demand_to_listing(opaque_demand, item)["comparison_status"] for item in remapped)

    assert original_statuses == remapped_statuses


def test_local_model_review_pack_is_diagnostic_only_not_human_gold():
    root = Path(__file__).resolve().parents[1]
    pack = root / "first_real_discovery_runs" / "20260911T015601Z" / "human_review"
    facts_path = pack / "review_items.json"
    gold_path = pack / "model_review_gold.json"
    if not facts_path.exists() or not gold_path.exists():
        pytest.skip("the local MODEL_REVIEW diagnostic pack is intentionally not a portable test fixture")

    facts = json.loads(facts_path.read_text(encoding="utf-8"))
    gold = json.loads(gold_path.read_text(encoding="utf-8"))
    assert gold["review_method"] == "MODEL_REVIEW"
    assert gold["automatic_business_effect"] == "NONE"
    assert "HUMAN_GOLD" not in gold_path.read_text(encoding="utf-8")
    verdict_by_id = {item["review_item_id"]: item["final_verdict"] for item in gold["items"]}
    assert facts["review_item_count"] == len(verdict_by_id) == 14

    for item in facts["review_items"]:
        # The pack supplies expected diagnostic classes only.  The production
        # extractor receives neither these labels nor reviewer annotations.
        listings = []
        for listing_id in item["unique_listing_ids"]:
            catalog = facts["offer_catalog"][listing_id]
            listings.append(build_listing_configuration(_listing(
                listing_id,
                catalog.get("title"),
                categories=catalog.get("category_names"),
            )))
        outcomes = []
        for detail in item["signal_details"]:
            configuration = extract_demand_configuration({
                "signal_id": detail["signal_id"],
                "observation_id": item["observation_id"],
                "source_record_id": item["source_record_id"],
                "query_seeds": item["declared_seed_topics"],
                "signal_type": detail["signal_type"],
                "excerpt": item["excerpt"],
            })
            comparisons = [compare_demand_to_listing(configuration, listing) for listing in listings]
            outcomes.append((configuration, comparisons))
        verdict = verdict_by_id[item["review_item_id"]]
        if verdict == "NO_ACTIONABLE_CONFIGURATION":
            assert all(configuration["configuration_status"] == CONFIGURATION_STATUS_INSUFFICIENT for configuration, _ in outcomes)
            assert all(not has_traceable_positioning_mismatch(comparisons) for _, comparisons in outcomes)
        elif verdict == "FULL_CONFIGURATION_VISIBLE":
            assert any(
                COMPARISON_FULL_CONFIGURATION_VISIBLE in {item["comparison_status"] for item in comparisons}
                for _, comparisons in outcomes
            )
            assert all(not has_traceable_positioning_mismatch(comparisons) for _, comparisons in outcomes)
        elif verdict == "GENERIC_TRAIT_ONLY_VISIBLE":
            assert any(configuration["configuration_status"] == CONFIGURATION_STATUS_EXTRACTED for configuration, _ in outcomes)
            assert any(
                COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE in {item["comparison_status"] for item in comparisons}
                and has_traceable_positioning_mismatch(comparisons)
                for _, comparisons in outcomes
            )
        elif verdict == "INSUFFICIENT_CONTEXT":
            assert all(configuration["configuration_status"] == CONFIGURATION_STATUS_INSUFFICIENT for configuration, _ in outcomes)
            assert all(not has_traceable_positioning_mismatch(comparisons) for _, comparisons in outcomes)
        else:
            raise AssertionError("unexpected MODEL_REVIEW verdict: " + verdict)

    production_source = (root / "opportunity_engine" / "compositional.py").read_text(encoding="utf-8")
    assert "model_review" not in production_source.lower()
    assert "human_gold" not in production_source.lower()
