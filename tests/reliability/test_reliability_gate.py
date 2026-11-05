from pathlib import Path

from reliability.gate import run_reliability_gate

ROOT = Path(__file__).resolve().parents[2]


def test_global_reliability_gate_passes_in_isolated_output(tmp_path):
    result = run_reliability_gate(
        project_root=ROOT,
        baseline="20260911T172216Z",
        output_dir=tmp_path / "gate",
    )
    assert result["status"] == "PASS"
    assert result["determinism"]["status"] == "PASS"
    assert result["unexpected_differences"] == []
    assert result["protected_files_changed"] == []
    assert result["network_used"] is False
    assert result["credential_access"] is False
    assert result["components"]["triage_regression"] == "PASS_STATIC_BASELINE"
    assert result["components"]["investigation_contract"]["status"] == "PASS"
    assert result["components"]["investigation_contract"]["records"] == 11
