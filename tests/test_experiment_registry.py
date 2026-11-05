from pathlib import Path
import json
import pytest
from opportunity_engine.experiment_registry import ExperimentRegistry, ExperimentRegistryError, derive_experiments, validate_events


def test_registry_append_only_hash_chain(tmp_path):
    reg=ExperimentRegistry(tmp_path/'registry.jsonl')
    e1=reg.append(experiment_id='e1',candidate_id='c1',event_type='EXPERIMENT_REGISTERED',recorded_at='2026-09-12T00:00:00+00:00',actor='SYSTEM_RULE',payload={"experiment_spec":{},"protocol_validation":{}})
    e2=reg.append(experiment_id='e1',candidate_id='c1',event_type='EXECUTION_AUTHORIZED',recorded_at='2026-09-12T00:01:00+00:00',actor='HUMAN_OPERATOR',payload={"authorization":"explicit"})
    assert e2['prev_event_hash']==e1['event_hash']
    assert derive_experiments(reg.read())['e1']['status']=='AUTHORIZED'


def test_registry_rejects_invalid_transition(tmp_path):
    reg=ExperimentRegistry(tmp_path/'registry.jsonl')
    with pytest.raises(ExperimentRegistryError):
        reg.append(experiment_id='e1',candidate_id='c1',event_type='EXECUTION_STARTED',recorded_at='2026-09-12T00:00:00+00:00',actor='AUTHORIZED_EXECUTOR',payload={})


def test_registry_detects_tamper(tmp_path):
    reg=ExperimentRegistry(tmp_path/'registry.jsonl')
    reg.append(experiment_id='e1',candidate_id='c1',event_type='EXPERIMENT_REGISTERED',recorded_at='2026-09-12T00:00:00+00:00',actor='SYSTEM_RULE',payload={"experiment_spec":{},"protocol_validation":{}})
    event=json.loads(reg.path.read_text(encoding='utf-8'))
    event['candidate_id']='changed'
    reg.path.write_text(json.dumps(event)+'\n',encoding='utf-8')
    with pytest.raises(ExperimentRegistryError): reg.read()
