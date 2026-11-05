"""Offline validation of TEST_READY dossier and append-only experiment registry."""
from __future__ import annotations
import argparse, json, tempfile
from datetime import datetime, timezone
from pathlib import Path
from opportunity_engine.business_readiness import assess_candidate_readiness
from opportunity_engine.commercial_protocol import load_protocol
from opportunity_engine.experiment_registry import ExperimentRegistry, derive_experiments
from opportunity_engine.test_ready import build_test_ready_dossier

ROOT=Path(__file__).resolve().parent

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir',type=Path,default=ROOT/'test_ready_dossiers/validation')
    a=p.parse_args(argv); a.output_dir.mkdir(parents=True,exist_ok=True)
    protocol=load_protocol()
    spec={
      "protocol_id":protocol['protocol_id'],"candidate_id":"fixture_candidate","hypothesis":"If the proposed configuration solves the stated problem, qualified visitors will request details.",
      "behavioral_metric":"WAITLIST_SIGNUP","duration_days":7,"max_cost":25,"currency":"EUR","channel":protocol['allowed_channels'][0],
      "asset":"truthful one-page concept page without checkout or stock claim",
      "stop_condition":{"max_cost":25,"max_duration_days":7,"on_safety_issue":True},
      "success_condition":{"metric":"WAITLIST_SIGNUP","operator":">=","value":5,"minimum_eligible_sessions":100},
      "observation_plan":{"metrics":["ELIGIBLE_SESSIONS","WAITLIST_SIGNUP"],"data_classification":"LIVE","result_enters_kernel_as":"OBSERVATION"},
      "risks":["selection bias","channel bias"],
      "truthfulness":{"no_false_stock":True,"no_false_scarcity":True,"no_unverified_delivery_promise":True,"no_unverified_certification":True,"no_unverified_performance_claim":True},
      "privacy":{"contact_collection":"NONE","collects_payment_data":False,"collects_unnecessary_sensitive_data":False,"privacy_notice_present":False,"retention_days":0},
      "payment_collection":False,"preorder_collection":False,"automatic_publication":False,"automatic_spend":False
    }
    readiness=assess_candidate_readiness(investigation_record={"candidate_id":"fixture_candidate","operational_status":"READY_FOR_FURTHER_RESEARCH"},claim_states={"demand_signal":"SUPPORTED","gap_hypothesis":"SUPPORTED"},feasibility_status="FEASIBLE",economics_status="CALCULATED",low_cost_test_defined=True)
    dossier=build_test_ready_dossier(readiness=readiness,experiment_spec=spec,reliability_status="PASS",provenance={"fixture":True})
    (a.output_dir/'synthetic_positive_test_ready_dossier.json').write_text(json.dumps(dossier,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    now=datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    reg_path=a.output_dir/'synthetic_registry.jsonl'; registry=ExperimentRegistry(reg_path)
    registry.append(experiment_id='exp_fixture_001',candidate_id='fixture_candidate',event_type='EXPERIMENT_REGISTERED',recorded_at=now,actor='SYSTEM_RULE',payload={"experiment_spec":spec,"protocol_validation":dossier['protocol_validation']})
    derived=derive_experiments(registry.read())
    summary={"dossier_status":dossier['status'],"registry_events":1,"experiment_status":derived['exp_fixture_001']['status'],"execution_performed":False,"spend":0,"publication":"NONE"}
    (a.output_dir/'VALIDATION_SUMMARY.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(json.dumps(summary,sort_keys=True)); return 0
if __name__=='__main__': raise SystemExit(main())
