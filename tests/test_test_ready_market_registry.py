from pathlib import Path

import pytest

from opportunity_engine.business_readiness import assess_candidate_readiness
from opportunity_engine.commercial_protocol import load_protocol
from opportunity_engine.experiment_registry import ExperimentRegistry, derive_experiments
from opportunity_engine.market_profile import load_market_profile
from opportunity_engine.test_ready import build_test_ready_dossier
from opportunity_engine.test_ready_registry import (
    RegistryPreparationError,
    build_registry_manifest,
    prepare_registry,
    register_test_ready_dossier,
    validate_registry_manifest,
)


def _spec(candidate_id: str):
    p = load_protocol()
    return {
        'protocol_id': p['protocol_id'], 'candidate_id': candidate_id,
        'hypothesis': 'Qualified visitors will request details.',
        'behavioral_metric': 'WAITLIST_SIGNUP', 'duration_days': 7, 'max_cost': 20,
        'currency': 'EUR', 'channel': p['allowed_channels'][0], 'asset': 'truthful concept page',
        'stop_condition': {'max_cost': 20, 'max_duration_days': 7, 'on_safety_issue': True},
        'success_condition': {'metric': 'WAITLIST_SIGNUP', 'operator': '>=', 'value': 5, 'minimum_eligible_sessions': 100},
        'observation_plan': {'metrics': ['ELIGIBLE_SESSIONS', 'WAITLIST_SIGNUP'], 'data_classification': 'LIVE', 'result_enters_kernel_as': 'OBSERVATION'},
        'risks': ['selection bias'],
        'truthfulness': {'no_false_stock': True, 'no_false_scarcity': True, 'no_unverified_delivery_promise': True, 'no_unverified_certification': True, 'no_unverified_performance_claim': True},
        'privacy': {'contact_collection': 'NONE', 'collects_payment_data': False, 'collects_unnecessary_sensitive_data': False, 'privacy_notice_present': False, 'retention_days': 0},
        'payment_collection': False, 'preorder_collection': False, 'automatic_publication': False, 'automatic_spend': False,
    }


def test_prepared_market_registry_is_empty_and_non_authorizing(tmp_path):
    profile = load_market_profile('market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES.json')
    manifest = prepare_registry(
        profile=profile,
        manifest_path=tmp_path/'manifest.json',
        runtime_registry_path=tmp_path/'runtime'/'experiments.jsonl',
    )
    validate_registry_manifest(manifest, profile=profile)
    assert manifest['state'] == 'READY_EMPTY'
    assert manifest['candidate_count'] == 0
    assert manifest['experiment_count'] == 0
    assert manifest['execution_authorized'] is False
    assert ExperimentRegistry(tmp_path/'runtime'/'experiments.jsonl').read() == []


def test_registry_accepts_only_complete_test_ready_dossier_with_matching_market(tmp_path):
    profile = load_market_profile('market_profiles/FR_DOG_CAR_TRAVEL_ACCESSORIES.json')
    manifest = build_registry_manifest(profile=profile, runtime_registry_path='runtime.jsonl')
    candidate = 'synthetic_test_ready_candidate'
    readiness = assess_candidate_readiness(
        investigation_record={'candidate_id': candidate, 'operational_status': 'READY_FOR_FURTHER_RESEARCH'},
        claim_states={'demand_signal': 'SUPPORTED', 'gap_hypothesis': 'SUPPORTED'},
        feasibility_status='FEASIBLE', economics_status='CALCULATED', low_cost_test_defined=True,
    )
    dossier = build_test_ready_dossier(
        readiness=readiness,
        experiment_spec=_spec(candidate),
        reliability_status='PASS',
        provenance={'market_id': profile.market_id, 'market_profile_sha256': profile.fingerprint, 'synthetic_fixture': True},
    )
    registry = ExperimentRegistry(tmp_path/'experiments.jsonl')
    register_test_ready_dossier(
        registry=registry, manifest=manifest, dossier=dossier,
        experiment_id='exp-synthetic-1', recorded_at='2026-09-12T00:00:00+00:00',
    )
    assert derive_experiments(registry.read())['exp-synthetic-1']['status'] == 'REGISTERED'

    blocked = dict(dossier)
    blocked['status'] = 'BLOCKED'
    with pytest.raises(RegistryPreparationError):
        register_test_ready_dossier(
            registry=ExperimentRegistry(tmp_path/'other.jsonl'), manifest=manifest, dossier=blocked,
            experiment_id='exp-synthetic-2', recorded_at='2026-09-12T00:00:00+00:00',
        )
