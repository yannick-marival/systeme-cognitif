import hashlib
from pathlib import Path

from opportunity_engine.compositional import extract_demand_configuration
from opportunity_engine.market_profile import load_market_profile
from opportunity_engine.profiled_demand import classify_community_text


V1_0 = Path('market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES.json')
V1_1 = Path('market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES_v1.1.0.json')
V1_0_FILE_SHA256 = '010d35c0fe39eaf7471e339ed0c2599ad67d428643a5fd7ba1fac2199c2eff63'


def _types(text: str) -> set[str]:
    profile = load_market_profile(V1_1)
    return {item['signal_type'] for item in classify_community_text(text, profile)}


def test_v1_0_profile_is_preserved_byte_for_byte():
    assert hashlib.sha256(V1_0.read_bytes()).hexdigest() == V1_0_FILE_SHA256
    assert load_market_profile(V1_0).profile_version == '1.0.0'


def test_v1_1_profile_is_explicit_and_distinct():
    old = load_market_profile(V1_0)
    new = load_market_profile(V1_1)
    assert new.profile_id == old.profile_id
    assert new.market_id == old.market_id
    assert new.profile_version == '1.1.0'
    assert new.fingerprint != old.fingerprint


def test_v1_1_detects_paraphrased_mobility_access_burden():
    assert 'RECURRING_COMPLAINT' in _types('My old dog needs help getting into the SUV after long walks.')
    assert 'RECURRING_COMPLAINT' in _types('Our dog is heavy, so we have to lift him into the truck.')
    assert 'RECURRING_COMPLAINT' in _types("She is getting older and I have to lift her into the car.")


def test_v1_1_detects_paraphrased_slip_and_feature_deficit():
    assert 'RECURRING_COMPLAINT' in _types('The dog ramp is too slippery when his paws are wet.')
    assert 'FEATURE_REQUEST' in _types('I wish the dog ramp had a better adjustable edge.')
    assert 'FEATURE_REQUEST' in _types('Our dog ramp could use much better grip.')


def test_v1_1_does_not_fire_on_unrelated_ramp_or_car_language():
    negatives = [
        'The loading ramp at the construction site is slippery after rain.',
        'I drove the car to work and parked near the station.',
        'Great product, works perfectly.',
        'This carpet is slippery on polished stairs.',
        'The warehouse needs a better adjustable loading platform.',
    ]
    profile = load_market_profile(V1_1)
    for text in negatives:
        assert classify_community_text(text, profile) == []


def test_v1_1_english_component_spans_remain_traceable():
    profile = load_market_profile(V1_1)
    excerpt = 'I wish the dog ramp had a better adjustable edge with non-slip grip in the car.'
    config = extract_demand_configuration({
        'signal_id': 'sig-v11-span',
        'observation_id': 'obs-v11-span',
        'source_record_id': 'src-v11-span',
        'signal_type': 'FEATURE_REQUEST',
        'query_seeds': ['rampe voiture chien'],
        'excerpt': excerpt,
    }, market_profile=profile)

    canonicals = {item['canonical'] for item in config['required_components']}
    assert {'RAMP', 'ADJUSTABLE', 'NON_SLIP', 'CAR'} <= canonicals

    for item in config['required_components']:
        source = item['source']
        start = source['span']['start']
        end = source['span']['end']
        assert source['source_record_id'] == 'src-v11-span'
        assert source['field'] == 'excerpt'
        assert source['field_sha256'] == hashlib.sha256(excerpt.encode('utf-8')).hexdigest()
        assert source['span_sha256'] == hashlib.sha256(excerpt[start:end].encode('utf-8')).hexdigest()


def test_v1_0_existing_french_behavior_still_works():
    profile = load_market_profile(V1_0)
    proposals = classify_community_text(
        'Je ne trouve pas de rampe stable pour mon grand chien dans le coffre de la voiture.',
        profile,
    )
    assert 'UNMET_REQUEST' in {item['signal_type'] for item in proposals}
