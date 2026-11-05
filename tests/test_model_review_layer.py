import json
from pathlib import Path
import pytest
from cognitive_kernel import CognitiveKernel
from opportunity_engine.model_review import ModelReviewError, make_review_record, validate_review_bundle
from opportunity_engine.review_routing import build_routing_overlay

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'first_real_discovery_runs/20260911T172216Z'


def _inputs():
    triage=json.loads((RUN/'candidate_triage/candidate_triage.json').read_text(encoding='utf-8'))
    kernel=CognitiveKernel(RUN/'kernel-journal.json')
    bundle=json.loads((ROOT/'model_review_runs/20260911T172216Z/model_review.json').read_text(encoding='utf-8'))
    return triage,kernel,bundle


def test_source_bound_model_review_bundle_validates():
    triage,kernel,bundle=_inputs()
    out=validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids={c['candidate_id'] for c in triage['canonical_candidates']})
    assert len(out['reviews'])==11
    assert out['authority']=='SEMANTIC_PROPOSAL_ONLY'


def test_model_review_excerpt_must_be_verbatim():
    triage,kernel,bundle=_inputs()
    broken=json.loads(json.dumps(bundle))
    target=next(r for r in broken['reviews'] if r['descriptors'])
    target['descriptors'][0]['source_excerpt']='invented text not in source'
    with pytest.raises(ModelReviewError):
        validate_review_bundle(broken,kernel=kernel,allowed_candidate_ids={c['candidate_id'] for c in triage['canonical_candidates']})


def test_model_review_has_no_epistemic_authority_fields():
    triage,kernel,bundle=_inputs()
    broken=json.loads(json.dumps(bundle))
    target=next(r for r in broken['reviews'] if r['descriptors'])
    target['descriptors'][0]['knowledge_state']='REFUTED'
    with pytest.raises(ModelReviewError):
        validate_review_bundle(broken,kernel=kernel,allowed_candidate_ids={c['candidate_id'] for c in triage['canonical_candidates']})


def test_strong_self_counterevidence_deprioritizes_without_refutation():
    triage,kernel,bundle=_inputs()
    validated=validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids={c['candidate_id'] for c in triage['canonical_candidates']})
    overlay=build_routing_overlay(triage,validated)
    route=next(r for r in overlay['routes'] if r['candidate_id']=='gap_cba7b52c8ec44982ab80e7e4b7a1139d')
    assert route['route']=='DEPRIORITIZE_SOURCE_COUNTEREVIDENCE'
    assert route['epistemic_effect']=='NONE'
    assert 'knowledge_state' not in route


def test_local_context_with_frustration_stays_investigable():
    triage,kernel,bundle=_inputs()
    overlay=build_routing_overlay(triage,validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids={c['candidate_id'] for c in triage['canonical_candidates']}))
    route=next(r for r in overlay['routes'] if r['candidate_id']=='gap_03e65e5e25f74a5db0725c0eb310956b')
    assert route['route']=='KEEP_INVESTIGABLE'


def test_local_context_unmet_marker_alone_not_market_unmet():
    triage,kernel,bundle=_inputs()
    overlay=build_routing_overlay(triage,validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids={c['candidate_id'] for c in triage['canonical_candidates']}))
    route=next(r for r in overlay['routes'] if r['candidate_id']=='gap_37acbb5dbe2e4e5a969ae1f8372e7f3d')
    assert route['route']=='DEPRIORITIZE_LOCAL_CONTEXT'


def test_moderate_counterevidence_remains_investigable():
    triage,kernel,bundle=_inputs()
    overlay=build_routing_overlay(triage,validate_review_bundle(bundle,kernel=kernel,allowed_candidate_ids={c['candidate_id'] for c in triage['canonical_candidates']}))
    route=next(r for r in overlay['routes'] if r['candidate_id']=='gap_59a3698705f04a779847ababfd4d674b')
    assert route['route']=='INVESTIGATE_WITH_COUNTEREVIDENCE'
