from opportunity_engine.business_readiness import assess_candidate_readiness
from opportunity_engine.commercial_test import commercial_test_gate


def base_record(status='READY_FOR_FURTHER_RESEARCH'):
    return {'candidate_id':'gap_x','operational_status':status}


def test_business_gate_requires_supported_claims_and_feasibility_economics():
    result=assess_candidate_readiness(investigation_record=base_record(),claim_states={'demand_signal':'UNKNOWN','gap_hypothesis':'UNKNOWN'},feasibility_status='UNKNOWN',economics_status='MARGIN_UNKNOWN',low_cost_test_defined=False)
    assert result['status']=='NO_GO'
    assert result['creates_opportunity_candidate'] is False


def test_business_gate_can_reach_test_ready_only_when_all_conditions_met():
    result=assess_candidate_readiness(investigation_record=base_record(),claim_states={'demand_signal':'SUPPORTED','gap_hypothesis':'SUPPORTED'},feasibility_status='FEASIBLE',economics_status='CALCULATED',low_cost_test_defined=True)
    assert result['status']=='TEST_READY'


def test_commercial_test_gate_refuses_non_test_ready():
    readiness=assess_candidate_readiness(investigation_record=base_record('WATCHING'),claim_states={'demand_signal':'UNKNOWN','gap_hypothesis':'UNKNOWN'})
    result=commercial_test_gate(readiness,experiment_spec={},external_execution_authorized=True)
    assert result['status']=='NO_GO'
    assert result['execution_performed'] is False
    assert result['spend']==0


def test_commercial_gate_still_requires_explicit_external_execution_authorization():
    readiness=assess_candidate_readiness(investigation_record=base_record(),claim_states={'demand_signal':'SUPPORTED','gap_hypothesis':'SUPPORTED'},feasibility_status='FEASIBLE',economics_status='CALCULATED',low_cost_test_defined=True)
    spec={'hypothesis':'h','behavioral_metric':'signup','duration':'7d','max_cost':50,'channel':'landing_page','asset':'page','stop_condition':'cost cap','success_condition':'5 signups'}
    result=commercial_test_gate(readiness,experiment_spec=spec,external_execution_authorized=False)
    assert result['status']=='NO_GO'
    assert 'external commercial execution is not authorized in this run' in result['blocking_reasons']
