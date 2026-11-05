import json
from pathlib import Path
import pytest
from opportunity_engine.investigation import (
    CandidateInvestigationError, CandidateInvestigationLedger,
    make_investigation_record, validate_record,
)

ROOT=Path(__file__).resolve().parents[1]


def record(cid='gap_test'):
    return make_investigation_record(candidate_id=cid,triage_tier='A',canonical_configuration={'required_components':[{'canonical':'X','role':'required'}]},source_candidate_ids=[cid],demand_source_record_ids=['source:1'],observation_ids=['obs_1'])


def test_investigation_transition_contract(tmp_path):
    ledger=CandidateInvestigationLedger(tmp_path/'journal.json')
    ledger.register(record(),provenance={'fixture':True})
    ledger.transition('gap_test','TRIAGED',reason='triage',provenance={'fixture':True})
    ledger.transition('gap_test','INVESTIGATING',reason='start',provenance={'fixture':True})
    ledger.transition('gap_test','WATCHING',reason='watch',provenance={'fixture':True})
    assert ledger.get('gap_test')['operational_status']=='WATCHING'


def test_forbidden_direct_jump_to_ready(tmp_path):
    ledger=CandidateInvestigationLedger(tmp_path/'journal.json')
    ledger.register(record(),provenance={'fixture':True})
    with pytest.raises(CandidateInvestigationError):
        ledger.transition('gap_test','READY_FOR_FURTHER_RESEARCH',reason='bad',provenance={'fixture':True})


def test_investigation_observation_is_not_evidence(tmp_path):
    ledger=CandidateInvestigationLedger(tmp_path/'journal.json')
    ledger.register(record(),provenance={'fixture':True})
    ledger.transition('gap_test','TRIAGED',reason='triage',provenance={'fixture':True})
    ledger.transition('gap_test','INVESTIGATING',reason='start',provenance={'fixture':True})
    obs=ledger.attach_observation('gap_test',source_locator='fixture://x',captured_at='2026-09-11',content_summary='x',observed_fact='x',source_type='FIXTURE',relation_to_candidate='CONTEXT',provenance={'fixture':True})
    assert obs['is_evidence'] is False
    assert 'knowledge_state' not in ledger.get('gap_test')


def test_downranked_and_stopped_do_not_imply_refuted():
    for status in ('DOWNRANKED','STOPPED','WATCHING'):
        r=record(status)
        r['operational_status']=status
        out=validate_record(r)
        assert 'knowledge_state' not in out


def test_ready_does_not_create_opportunity():
    r=record()
    r['operational_status']='READY_FOR_FURTHER_RESEARCH'
    assert 'opportunity_candidate_id' not in validate_record(r)


def test_persistent_journal_replays(tmp_path):
    path=tmp_path/'journal.json'
    ledger=CandidateInvestigationLedger(path)
    ledger.register(record(),provenance={'fixture':True})
    ledger.transition('gap_test','TRIAGED',reason='triage',provenance={'fixture':True})
    loaded=CandidateInvestigationLedger(path)
    assert loaded.get('gap_test')['operational_status']=='TRIAGED'
    assert len(loaded.journal())==2


def test_real_investigation_sidecar_distribution():
    payload=json.loads((ROOT/'candidate_investigation_runs/20260911T172216Z/candidate_investigation_records.json').read_text(encoding='utf-8'))
    statuses={r['operational_status'] for r in payload['records']}
    assert {'STOPPED','DOWNRANKED','WATCHING','TRIAGED'} <= statuses
    assert all('knowledge_state' not in r for r in payload['records'])
