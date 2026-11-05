from pathlib import Path
from run_final_commercial_gate import run

ROOT=Path(__file__).resolve().parents[1]


def test_real_current_candidates_reach_safe_final_no_go(tmp_path):
    result=run(project_root=ROOT,source_run='20260911T172216Z',output_dir=tmp_path/'final')
    assert result['final_status']=='COMMERCIAL_TEST_NO_GO'
    assert result['test_ready_count']==0
    assert result['commercial_go_count']==0
    assert result['execution']['performed'] is False
    assert result['execution']['spend']==0
    assert result['boundaries']['evidence_created']==0
    assert result['boundaries']['decisions_created']==0
    assert result['boundaries']['opportunity_candidates_created']==0
