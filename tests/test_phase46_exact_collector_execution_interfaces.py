from __future__ import annotations
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tests/fixtures/semantic_provider/phase46_exact_collector_execution_interfaces.json"
EXPECTED = "bf4cc789a0d22cbdca421544650c68ef7713e0c76c37a518c4e06548cc258ecd"

def test_exact_interface_manifest():
    raw = MANIFEST.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED
    d = json.loads(raw.decode("utf-8"))
    assert d["selected_platforms"] == ["HACKER_NEWS", "GITHUB", "REDDIT"]
    assert d["network_used"] is False
    assert d["collectors_executed"] is False
    assert d["b1_broad_evidence_is_not_execution_manifest"] is True
    for platform in d["selected_platforms"]:
        root = d["platforms"][platform]
        assert root["root_module"].startswith("agents/collectors/")
        assert any(f.startswith("collect(") or f.startswith("async collect(") for f in root["root_functions"])
        assert root["dependency_closure"]
