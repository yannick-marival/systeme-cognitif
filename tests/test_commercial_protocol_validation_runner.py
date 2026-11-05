from __future__ import annotations

import hashlib
from pathlib import Path

from run_commercial_protocol_validation import PROTECTED_RELATIVE_PATHS, run

ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def test_offline_commercial_protocol_validation_runner(tmp_path):
    before = {rel: sha(ROOT / rel) for rel in PROTECTED_RELATIVE_PATHS}
    result = run(project_root=ROOT, output_dir=tmp_path / "validation")
    after = {rel: sha(ROOT / rel) for rel in PROTECTED_RELATIVE_PATHS}

    assert result["status"] == "PASS"
    assert result["synthetic_qualification"]["commercial_gate"]["status"] == "GO"
    assert result["synthetic_qualification"]["commercial_gate"]["execution_performed"] is False
    assert result["current_real_candidates"]["final_status"] == "COMMERCIAL_TEST_NO_GO"
    assert result["current_real_candidates"]["commercial_go_count"] == 0
    assert result["boundaries"]["network_used"] is False
    assert result["boundaries"]["spend"] == 0
    assert result["boundaries"]["publication"] == "NONE"
    assert result["protected_files_changed"] == []
    assert before == after
