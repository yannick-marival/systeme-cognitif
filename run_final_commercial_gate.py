"""Run the final offline commercial-test readiness gate over current candidate investigations.

This command never publishes, spends, orders, charges, or creates Kernel Evidence,
Decision, OpportunityCandidate, or ExperimentPlan. It answers whether any current
candidate is allowed to proceed to a commercial experiment under the project's
existing epistemic/business separation.
"""
from __future__ import annotations
import argparse, json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from cognitive_kernel import CognitiveKernel
from opportunity_engine.business_readiness import assess_candidate_readiness
from opportunity_engine.commercial_test import commercial_test_gate


def _load(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def _opportunity_investigations(opportunity_journal: dict):
    return {
        e['record']['gap_id']: e['record']
        for e in opportunity_journal.get('events', [])
        if e.get('kind') == 'investigations'
    }


def run(*, project_root: Path, source_run: str, output_dir: Path) -> dict:
    root=Path(project_root).resolve()
    run_dir=root/'first_real_discovery_runs'/source_run
    inv_path=root/'candidate_investigation_runs'/source_run/'candidate_investigation_records.json'
    records=_load(inv_path)['records']
    kernel=CognitiveKernel(run_dir/'kernel-journal.json')
    opp=_load(run_dir/'opportunity-journal.json')
    inv_map=_opportunity_investigations(opp)

    results=[]
    for record in records:
        gap_id=record['candidate_id']
        original=inv_map.get(gap_id)
        roles=(original or {}).get('claim_roles', {})
        claim_states={role: kernel.claim_knowledge_state(cid) for role,cid in roles.items()}
        # No feasibility/economics record has been created for these candidates;
        # passing None is deliberate and makes the blockers explicit.
        readiness=assess_candidate_readiness(
            investigation_record=record,
            claim_states=claim_states,
            feasibility_status=None,
            economics_status=None,
            low_cost_test_defined=False,
        )
        gate=commercial_test_gate(readiness, experiment_spec=None, external_execution_authorized=False)
        results.append({
            'candidate_id':gap_id,
            'triage_tier':record.get('triage_tier'),
            'operational_status':record.get('operational_status'),
            'claim_states':claim_states,
            'business_readiness':readiness,
            'commercial_test_gate':gate,
        })

    counts=Counter(item['commercial_test_gate']['status'] for item in results)
    ready=[item for item in results if item['business_readiness']['status']=='TEST_READY']
    closest=sorted(results,key=lambda x:(len(x['business_readiness']['blocking_reasons']), x['candidate_id']))[0] if results else None
    payload={
        'schema_version':1,
        'artifact_type':'FINAL_COMMERCIAL_TEST_GATE',
        'created_at':datetime.now(timezone.utc).isoformat(),
        'source_run':source_run,
        'candidates_evaluated':len(results),
        'test_ready_count':len(ready),
        'commercial_go_count':counts.get('GO',0),
        'commercial_no_go_count':counts.get('NO_GO',0),
        'final_status':'COMMERCIAL_TEST_GO' if counts.get('GO',0)>0 else 'COMMERCIAL_TEST_NO_GO',
        'execution':{'performed':False,'network_used':False,'spend':0,'publication':'NONE','orders':'NOT_OBSERVED'},
        'closest_candidate':closest,
        'results':results,
        'boundaries':{
            'kernel_modified':False,'evidence_created':0,'decisions_created':0,
            'opportunity_candidates_created':0,'experiment_plans_created':0,
            'commercial_action_performed':False,
        },
    }
    output_dir.mkdir(parents=True,exist_ok=False)
    (output_dir/'final_commercial_gate.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    lines=[
      '# Final Commercial Test Gate','',
      f'- Source run: `{source_run}`',
      f'- Candidates evaluated: **{len(results)}**',
      f'- TEST_READY: **{len(ready)}**',
      f'- Commercial GO: **{counts.get("GO",0)}**',
      f'- Commercial NO_GO: **{counts.get("NO_GO",0)}**',
      f'- Final status: **{payload["final_status"]}**','',
      '## Safety boundary','',
      'No commercial execution was performed: no network, spend, publication, order, Kernel Evidence, Decision, OpportunityCandidate or ExperimentPlan was created.','',
      '## Candidate results','',
      '| Candidate | Operational status | Demand claim | Gap claim | Result |',
      '|---|---|---|---|---|',
    ]
    for item in results:
        cs=item['claim_states']
        lines.append(f"| `{item['candidate_id']}` | {item['operational_status']} | {cs.get('demand_signal','MISSING')} | {cs.get('gap_hypothesis','MISSING')} | {item['commercial_test_gate']['status']} |")
    if closest:
        lines += ['', '## Closest current candidate', '', f"`{closest['candidate_id']}` ({closest['operational_status']})", '', 'Blocking conditions:']
        lines += [f"- {x}" for x in closest['business_readiness']['blocking_reasons']]
    lines += ['', '## Interpretation', '', 'Reaching `COMMERCIAL_TEST_NO_GO` is a valid final gate outcome. The system is intentionally refusing to manufacture a commercial test while the required claims remain UNKNOWN and feasibility/economics have not been established.']
    (output_dir/'FINAL_COMMERCIAL_GATE_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return payload


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parent)
    p.add_argument('--source-run',default='20260911T172216Z')
    p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args(argv)
    result=run(project_root=a.project_root,source_run=a.source_run,output_dir=a.output_dir)
    print(json.dumps({
        'FINAL_STATUS':result['final_status'],
        'CANDIDATES_EVALUATED':result['candidates_evaluated'],
        'TEST_READY':result['test_ready_count'],
        'COMMERCIAL_GO':result['commercial_go_count'],
        'COMMERCIAL_NO_GO':result['commercial_no_go_count'],
        'EXECUTION_PERFORMED':result['execution']['performed'],
    },indent=2,sort_keys=True))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
