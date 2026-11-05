import copy
import json
from pathlib import Path

import pytest

from opportunity_engine.market_profile import MarketProfileError, load_market_profile, profile_from_mapping
from opportunity_engine.profiled_demand import classify_community_text


PROFILE_PATH = Path('market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES.json')


def test_second_market_profile_loads_and_is_deterministic():
    first = load_market_profile(PROFILE_PATH)
    second = load_market_profile(PROFILE_PATH)
    assert first.market_id == 'FR_DOG_CAR_TRAVEL_ACCESSORIES'
    assert first.profile_version == '1.0.0'
    assert first.fingerprint == second.fingerprint
    assert first.marketplace_temporal_mode == 'CROSS_SECTIONAL_ONLY'
    assert len(first.seed_topics) == 5
    assert len(first.component_rules) >= 20


def test_profile_rejects_marketplace_temporal_inference_mode():
    payload = json.loads(PROFILE_PATH.read_text(encoding='utf-8'))
    payload['marketplace']['temporal_mode'] = 'HISTORICAL'
    with pytest.raises(MarketProfileError):
        profile_from_mapping(payload)


def test_profile_rejects_invalid_regex():
    payload = json.loads(PROFILE_PATH.read_text(encoding='utf-8'))
    payload['community']['signal_rules'][0]['patterns'] = ['(']
    with pytest.raises(MarketProfileError):
        profile_from_mapping(payload)


def test_profiled_community_classifier_is_domain_scoped():
    profile = load_market_profile(PROFILE_PATH)
    proposals = classify_community_text(
        "Je ne trouve pas de rampe stable pour mon grand chien dans le coffre de la voiture.", profile
    )
    types = {item['signal_type'] for item in proposals}
    assert 'UNMET_REQUEST' in types
    # The same lexical complaint without declared dog/car context must not fire.
    assert classify_community_text("Je ne trouve pas la référence du livre.", profile) == []
