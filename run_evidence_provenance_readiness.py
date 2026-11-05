"""Audit whether a source run can structurally satisfy Evidence Accumulation provenance thresholds."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from opportunity_engine.evidence_readiness import EvidenceReadinessError, run_provenance_readiness_audit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--run-id")
    args = parser.parse_args(argv)
    try:
        result = run_provenance_readiness_audit(
            project_root=Path(__file__).resolve().parent,
            source_run=args.source_run,
            output_root=args.output_root,
            audit_run_id=args.run_id,
        )
    except EvidenceReadinessError as exc:
        print(f"EVIDENCE_PROVENANCE_READINESS_ERROR: {exc}")
        return 2
    readiness = result["readiness"]
    print(json.dumps({
        "EVIDENCE_PROVENANCE_READINESS_STATUS": readiness["status"],
        "BLOCKERS": readiness["blockers"],
        "METRICS": readiness["metrics"],
        "OUTPUT_DIR": result["output_dir"],
        "NETWORK_ACCESS": "NONE",
        "KERNEL_MUTATED": False,
        "ENGINE_MUTATED": False,
    }, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
