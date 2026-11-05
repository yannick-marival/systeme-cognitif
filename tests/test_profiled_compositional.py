from pathlib import Path

from opportunity_engine.compositional import (
    COMPARISON_FULL_CONFIGURATION_VISIBLE,
    build_listing_configuration,
    compare_demand_to_listing,
    extract_demand_configuration,
)
from opportunity_engine.market_profile import load_market_profile


def test_profiled_demand_and_supply_compare_one_listing_only():
    profile = load_market_profile(Path('market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES.json'))
    demand = extract_demand_configuration({
        'signal_id': 'sig-dog-1',
        'observation_id': 'obs-dog-1',
        'source_record_id': 'src-dog-1',
        'signal_type': 'UNMET_REQUEST',
        'query_seeds': ['rampe voiture chien'],
        'excerpt': "Je ne trouve pas de rampe pliable antidérapante pour mon grand chien dans le coffre de la voiture.",
    }, market_profile=profile)
    required = {item['canonical'] for item in demand['required_components']}
    assert {'RAMP', 'FOLDABLE', 'NON_SLIP', 'LARGE_DOG', 'TRUNK', 'CAR'} <= required

    listing = build_listing_configuration({
        'content': {'itemId': 'item-1', 'title': 'Rampe pliable antidérapante grand chien coffre voiture'},
        'provenance': {'listing_id': 'item-1', 'source_record_id': 'ebay:item-1', 'origin_queries': ['rampe voiture chien']},
    }, market_profile=profile)
    comparison = compare_demand_to_listing(demand, listing)
    assert comparison['comparison_status'] == COMPARISON_FULL_CONFIGURATION_VISIBLE
    assert comparison['same_listing_rule'] is True


def test_profile_does_not_merge_two_partial_listings():
    profile = load_market_profile(Path('market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES.json'))
    demand = extract_demand_configuration({
        'signal_id': 'sig-dog-2',
        'observation_id': 'obs-dog-2',
        'source_record_id': 'src-dog-2',
        'signal_type': 'FEATURE_REQUEST',
        'query_seeds': ['rampe voiture chien'],
        'excerpt': "Il faudrait une rampe pliable antidérapante pour grand chien dans le coffre de la voiture.",
    }, market_profile=profile)
    a = build_listing_configuration({
        'content': {'itemId': 'item-a', 'title': 'Rampe pliable chien coffre voiture'},
        'provenance': {'listing_id': 'item-a', 'source_record_id': 'ebay:item-a', 'origin_queries': ['rampe voiture chien']},
    }, market_profile=profile)
    b = build_listing_configuration({
        'content': {'itemId': 'item-b', 'title': 'Tapis antidérapant grand chien coffre voiture'},
        'provenance': {'listing_id': 'item-b', 'source_record_id': 'ebay:item-b', 'origin_queries': ['rampe voiture chien']},
    }, market_profile=profile)
    assert compare_demand_to_listing(demand, a)['comparison_status'] != COMPARISON_FULL_CONFIGURATION_VISIBLE
    assert compare_demand_to_listing(demand, b)['comparison_status'] != COMPARISON_FULL_CONFIGURATION_VISIBLE
