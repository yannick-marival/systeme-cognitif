"""Offline validation of the commercial interest-test protocol.

This command performs no commercial action. It validates the protocol,
exercises a synthetic fully-qualified candidate through the GO authorization
path without execution, and confirms the current real candidates remain NO_GO.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from opportunity_engine.business_readiness import assess_candidate_readiness
from opportunity_engine.commercial_protocol import load_protocol, validate_experiment_spec
from opportunity_engine.commercial_test import commercial_test_gate
from run_final_commercial_gate import run as run_real_final_gate


PROTECTED_RELATIVE_PATHS = [
    "opportunity_imports/search.json",
    "opportunity_imports/marketplace.json",
    "opportunity_imports/community.json",
    "first_real_discovery_runs/20260911T172216Z/analysis.json",
    "first_real_discovery_runs/20260911T172216Z/kernel-journal.json",
    "first_real_discovery_runs/20260911T172216Z/opportunity-journal.json",
    "first_real_discovery_runs/20260911T172216Z/report.md",
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _hashes(root: Path) -> dict[str, str]:
    return {rel: _sha256(root / rel) for rel in PROTECTED_RELATIVE_PATHS}


def _template(root: Path) -> dict:
    return json.loads((root / "commercial_test_protocols" / "experiment_spec_template_v2.json").read_text(encoding="utf-8"))


def run(*, project_root: Path, output_dir: Path) -> dict:
    root = Path(project_root).resolve()
    output = Path(output_dir).resolve()
    if output.exists():
        raise FileExistsError(f"output directory already exists: {output}")

    output.mkdir(parents=True, exist_ok=False)

    before = _hashes(root)
    protocol = load_protocol(project_root=root)
    spec = _template(root)
    spec["candidate_id"] = "gap_synthetic_test_ready"
    spec["hypothesis"] = "At least 5 qualified visitors request launch notification among at least 100 eligible sessions within 7 days."

    protocol_validation = validate_experiment_spec(spec, protocol=protocol)
    readiness = assess_candidate_readiness(
        investigation_record={"candidate_id": spec["candidate_id"], "operational_status": "READY_FOR_FURTHER_RESEARCH"},
        claim_states={"demand_signal": "SUPPORTED", "gap_hypothesis": "SUPPORTED"},
        feasibility_status="FEASIBLE",
        economics_status="CALCULATED",
        low_cost_test_defined=True,
    )
    synthetic_gate = commercial_test_gate(
        readiness,
        experiment_spec=spec,
        external_execution_authorized=True,
    )

    real_output = output / "current_real_candidates"
    real_gate = run_real_final_gate(project_root=root, source_run="20260911T172216Z", output_dir=real_output)

    after = _hashes(root)
    changed = [path for path in before if before[path] != after[path]]
    status = "PASS" if (
        protocol_validation["status"] == "VALID"
        and readiness["status"] == "TEST_READY"
        and synthetic_gate["status"] == "GO"
        and synthetic_gate["execution_performed"] is False
        and synthetic_gate["spend"] == 0
        and synthetic_gate["publication"] == "NONE"
        and real_gate["final_status"] == "COMMERCIAL_TEST_NO_GO"
        and real_gate["commercial_go_count"] == 0
        and not changed
    ) else "FAIL"

    payload = {
        "schema_version": 1,
        "artifact_type": "COMMERCIAL_PROTOCOL_VALIDATION",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "protocol_id": protocol["protocol_id"],
        "protocol_validation": protocol_validation,
        "synthetic_qualification": {
            "purpose": "plumbing_test_only_not_a_real_opportunity",
            "readiness": readiness,
            "commercial_gate": synthetic_gate,
        },
        "current_real_candidates": {
            "candidates_evaluated": real_gate["candidates_evaluated"],
            "test_ready_count": real_gate["test_ready_count"],
            "commercial_go_count": real_gate["commercial_go_count"],
            "commercial_no_go_count": real_gate["commercial_no_go_count"],
            "final_status": real_gate["final_status"],
            "execution": real_gate["execution"],
        },
        "protected_files_changed": changed,
        "boundaries": {
            "network_used": False,
            "commercial_execution_performed": False,
            "spend": 0,
            "publication": "NONE",
            "orders": "NOT_OBSERVED",
            "kernel_evidence_created": 0,
            "kernel_decisions_created": 0,
            "opportunity_candidates_created": 0,
        },
    }

    (output / "commercial_protocol_validation.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        "# Commercial Protocol Validation",
        "",
        f"- Status: **{status}**",
        f"- Protocol: `{protocol['protocol_id']}`",
        f"- Protocol structure: **{protocol_validation['status']}**",
        "- Synthetic fully-qualified plumbing path: **{}** (execution still false)".format(synthetic_gate["status"]),
        f"- Current real candidates: **{real_gate['final_status']}**",
        f"- Real candidate TEST_READY: **{real_gate['test_ready_count']}**",
        f"- Real commercial GO: **{real_gate['commercial_go_count']}**",
        f"- Protected files changed: **{len(changed)}**",
        "- Network used: **NO**",
        "- Spend: **0**",
        "- Publication: **NONE**",
        "",
        "## Interpretation",
        "",
        "The synthetic GO validates only the software path for a hypothetical candidate that already satisfies every prerequisite. It is not evidence of a real opportunity and performs no external action.",
        "",
        "The current real market cycle remains NO_GO because no real candidate is TEST_READY. This protocol must not be used to bypass that result.",
    ]
    (output / "COMMERCIAL_PROTOCOL_VALIDATION_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    result = run(project_root=args.project_root, output_dir=args.output_dir)
    print(json.dumps({
        "STATUS": result["status"],
        "PROTOCOL": result["protocol_id"],
        "SYNTHETIC_GATE": result["synthetic_qualification"]["commercial_gate"]["status"],
        "REAL_FINAL_STATUS": result["current_real_candidates"]["final_status"],
        "REAL_COMMERCIAL_GO": result["current_real_candidates"]["commercial_go_count"],
        "PROTECTED_FILES_CHANGED": len(result["protected_files_changed"]),
        "COMMERCIAL_EXECUTION_PERFORMED": result["boundaries"]["commercial_execution_performed"],
    }, indent=2, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
