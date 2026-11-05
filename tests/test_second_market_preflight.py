import json
import run_second_market_preflight as pre


def test_second_market_preflight_is_offline_and_profile_ready(tmp_path):
    rc = pre.main([
        '--pilot-config', 'pilot_dog_car_travel_5_seeds.json',
        '--market-profile', 'market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES.json',
        '--output-dir', str(tmp_path),
    ])
    assert rc == 0
    result = json.loads((tmp_path/'SECOND_MARKET_GENERALIZATION_PREFLIGHT.json').read_text(encoding='utf-8'))
    assert result['network_used'] is False
    assert result['credential_access'] is False
    assert result['data_modified'] is False
    assert result['status'] == 'GO_PROFILE_READY_FOR_COLLECTION'
    assert result['blocking_reasons'] == []
    checks = {item['id']: item for item in result['checks']}
    assert checks['PROFILED_COMMUNITY_CLASSIFIER_READY']['blocking'] is False
    assert checks['PROFILED_COMPOSITIONAL_DEMAND_READY']['blocking'] is False
    assert checks['PROFILED_SAME_LISTING_COMPARISON_READY']['blocking'] is False
    assert checks['LEGACY_FIRST_MARKET_RUNNER_ISOLATED']['blocking'] is False
