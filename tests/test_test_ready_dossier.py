from opportunity_engine.test_ready import build_test_ready_dossier
from opportunity_engine.commercial_protocol import load_protocol


def _valid_spec():
    p=load_protocol()
    return {"protocol_id":p['protocol_id'],"candidate_id":"c1","hypothesis":"Qualified visitors will request details.","behavioral_metric":"WAITLIST_SIGNUP","duration_days":7,"max_cost":20,"currency":"EUR","channel":p['allowed_channels'][0],"asset":"truthful concept page","stop_condition":{"max_cost":20,"max_duration_days":7,"on_safety_issue":True},"success_condition":{"metric":"WAITLIST_SIGNUP","operator":">=","value":5,"minimum_eligible_sessions":100},"observation_plan":{"metrics":["ELIGIBLE_SESSIONS","WAITLIST_SIGNUP"],"data_classification":"LIVE","result_enters_kernel_as":"OBSERVATION"},"risks":["selection bias"],"truthfulness":{"no_false_stock":True,"no_false_scarcity":True,"no_unverified_delivery_promise":True,"no_unverified_certification":True,"no_unverified_performance_claim":True},"privacy":{"contact_collection":"NONE","collects_payment_data":False,"collects_unnecessary_sensitive_data":False,"privacy_notice_present":False,"retention_days":0},"payment_collection":False,"preorder_collection":False,"automatic_publication":False,"automatic_spend":False}


def test_complete_dossier_does_not_authorize_execution():
    r={"candidate_id":"c1","status":"TEST_READY","blocking_reasons":[]}
    d=build_test_ready_dossier(readiness=r,experiment_spec=_valid_spec(),reliability_status='PASS')
    assert d['status']=='TEST_READY_DOSSIER_COMPLETE'
    assert d['execution_authorized'] is False
    assert d['creates_kernel_evidence'] is False


def test_blocked_if_reliability_not_pass():
    r={"candidate_id":"c1","status":"TEST_READY","blocking_reasons":[]}
    d=build_test_ready_dossier(readiness=r,experiment_spec=_valid_spec(),reliability_status='FAIL')
    assert d['status']=='BLOCKED'
    assert any('Reliability' in x for x in d['blocking_reasons'])
