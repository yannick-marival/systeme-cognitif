import json
from pathlib import Path
import pytest
from cognitive_kernel import CognitiveKernel
from opportunity_engine.model_review import ModelReviewError, make_review_record, validate_review_bundle
from opportunity_engine.review_routing import build_routing_overlay

ROOT=Path(__file__).resolve().parents[1]
# Synthetic cases, one per routing rule. The real run inputs
# (first_real_discovery_runs/20260911T172216Z, model_review_runs/20260911T172216Z)
# were lost on 2026-11-21; see docs/incident-2026-11-21.md.
CASES=ROOT/'tests/fixtures/model_review/synthetic_review_cases.json'
REVIEWER={'name':'synthetic-fixture-reviewer','authority':'SEMANTIC_PROPOSAL_ONLY'}


def _inputs():
    spec=json.loads(CASES.read_text(encoding='utf-8'))
    kernel=CognitiveKernel()  # in memory, nothing persisted
    candidates=[]
    reviews=[]
    for case in spec['cases']:
        source=kernel.register_source('synthetic://'+case['source_record_id'],platform='synthetic')
        observation=kernel.register_observation(
            case['content'],source['id'],provenance={'source_record_id':case['source_record_id']})
        candidates.append({
            'candidate_id':case['candidate_id'],
            'tier':case['tier'],
            'demand_support_descriptors':case['demand_support_descriptors'],
        })
        descriptors=[dict(d,source_record_id=case['source_record_id'],observation_id=observation['id'])
                     for d in case['descriptors']]
        reviews.append(make_review_record(
            candidate_id=case['candidate_id'],source_record_id=case['source_record_id'],
            observation_id=observation['id'],outcome='DESCRIPTORS_PROPOSED',
            descriptors=descriptors,reviewer=REVIEWER))
    triage={'triage_method_version':spec['triage_method_version'],'canonical_candidates':candidates}
    bundle={'schema_version':1,'authority':'SEMANTIC_PROPOSAL_ONLY','network_access':'NOT_USED','reviews':reviews}
    return triage,kernel,bundle


def _allowed(triage):
    return {c['candidate_id'] for c in triage['canonical_candidates']}


def test_synthetic_bundle_is_valid_before_mutation():
    # Control: the unmutated fixture validates, so the rejections below are
    # caused by the mutation under test, not by a broken fixture.
    triage,kernel,bundle=_inputs()
    out=validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids=_allowed(triage))
    assert len(out['reviews'])==len(triage['canonical_candidates'])==4
    assert out['authority']=='SEMANTIC_PROPOSAL_ONLY'


def test_every_routing_rule_is_reached_by_its_synthetic_case():
    triage,kernel,bundle=_inputs()
    spec=json.loads(CASES.read_text(encoding='utf-8'))
    overlay=build_routing_overlay(triage,validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids=_allowed(triage)))
    routes={r['candidate_id']:r['route'] for r in overlay['routes']}
    assert routes=={c['candidate_id']:c['expected_route'] for c in spec['cases']}
    assert len(set(routes.values()))==4


def test_model_review_excerpt_must_be_verbatim():
    triage,kernel,bundle=_inputs()
    broken=json.loads(json.dumps(bundle))
    target=next(r for r in broken['reviews'] if r['descriptors'])
    target['descriptors'][0]['source_excerpt']='invented text not in source'
    with pytest.raises(ModelReviewError,match='verbatim'):
        validate_review_bundle(broken,kernel=kernel,allowed_candidate_ids=_allowed(triage))


def test_model_review_has_no_epistemic_authority_fields():
    triage,kernel,bundle=_inputs()
    broken=json.loads(json.dumps(bundle))
    target=next(r for r in broken['reviews'] if r['descriptors'])
    target['descriptors'][0]['knowledge_state']='REFUTED'
    with pytest.raises(ModelReviewError,match='epistemic or business authority'):
        validate_review_bundle(broken,kernel=kernel,allowed_candidate_ids=_allowed(triage))


def test_strong_self_counterevidence_deprioritizes_without_refutation():
    triage,kernel,bundle=_inputs()
    validated=validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids=_allowed(triage))
    overlay=build_routing_overlay(triage,validated)
    route=next(r for r in overlay['routes'] if r['candidate_id']=='gap_synthetic_strong_counterevidence')
    assert route['route']=='DEPRIORITIZE_SOURCE_COUNTEREVIDENCE'
    assert route['epistemic_effect']=='NONE'
    assert 'knowledge_state' not in route


def test_local_context_with_frustration_stays_investigable():
    triage,kernel,bundle=_inputs()
    overlay=build_routing_overlay(triage,validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids=_allowed(triage)))
    route=next(r for r in overlay['routes'] if r['candidate_id']=='gap_synthetic_local_with_frustration')
    assert route['route']=='KEEP_INVESTIGABLE'


def test_local_context_unmet_marker_alone_not_market_unmet():
    triage,kernel,bundle=_inputs()
    overlay=build_routing_overlay(triage,validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids=_allowed(triage)))
    route=next(r for r in overlay['routes'] if r['candidate_id']=='gap_synthetic_local_unmet_only')
    assert route['route']=='DEPRIORITIZE_LOCAL_CONTEXT'


def test_moderate_counterevidence_remains_investigable():
    triage,kernel,bundle=_inputs()
    overlay=build_routing_overlay(triage,validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids=_allowed(triage)))
    route=next(r for r in overlay['routes'] if r['candidate_id']=='gap_synthetic_moderate_counterevidence')
    assert route['route']=='INVESTIGATE_WITH_COUNTEREVIDENCE'
