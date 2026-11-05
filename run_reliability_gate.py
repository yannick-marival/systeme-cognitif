"""Run the global offline reliability and regression safety gate."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from reliability.gate import run_reliability_gate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", default="20260911T172216Z")
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    result = run_reliability_gate(
        project_root=args.project_root,
        baseline=args.baseline,
        output_dir=args.output_dir,
    )
    summary = {
        "GLOBAL_RELIABILITY_GATE": result["status"],
        "BASELINE": result["baseline"],
        "SOURCE_INTEGRITY": result["source_integrity"]["status"],
        "KERNEL_CONTRACT": result["components"]["kernel_contract"]["status"],
        "DISCOVERY_REGRESSION": result["components"]["discovery_regression"],
        "COMPOSITIONAL_REGRESSION": result["components"]["compositional_regression"],
        "TRIAGE_REGRESSION": result["components"]["triage_regression"],
        "INVESTIGATION_CONTRACT": result["components"]["investigation_contract"],
        "DETERMINISM": result["determinism"]["status"],
        "UNEXPECTED_DIFFERENCES_COUNT": len(result["unexpected_differences"]),
        "PROTECTED_FILES_CHANGED": len(result["protected_files_changed"]),
        "NETWORK_USED": result["network_used"],
        "CREDENTIAL_ACCESS": result["credential_access"],
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if result["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
