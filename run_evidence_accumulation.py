"""Run the deterministic offline Evidence Accumulation Layer."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from opportunity_engine.evidence_accumulation import EvidenceAccumulationError, run_accumulation


def _load_optional_json(path: Path | None):
    if path is None:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvidenceAccumulationError("unable to read contradictions JSON") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--semantic-run", type=Path, required=True)
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument("--contradictions", type=Path)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--run-id")
    args = parser.parse_args(argv)

    try:
        result = run_accumulation(
            project_root=Path(__file__).resolve().parent,
            semantic_run=args.semantic_run,
            source_run=args.source_run,
            output_root=args.output_root,
            accumulation_run_id=args.run_id,
            contradictions=_load_optional_json(args.contradictions),
        )
    except EvidenceAccumulationError as exc:
        print(f"EVIDENCE_ACCUMULATION_ERROR: {exc}")
        return 2

    summary = result["summary"]
    print(json.dumps({
        "EVIDENCE_ACCUMULATION_STATUS": "PASS",
        "ACCUMULATION_RUN_ID": summary["accumulation_run_id"],
        "MARKET": summary["market_id"],
        "CLUSTERS_TOTAL": summary["clusters_total"],
        "INVESTIGATION_READY": summary["investigation_ready_clusters"],
        "ACCUMULATING": summary["accumulating_clusters"],
        "INVESTIGATION_QUESTION_PROPOSALS": summary["investigation_question_proposals"],
        "DUPLICATES_REJECTED": summary["duplicates_rejected"],
        "NETWORK_ACCESS": "NONE",
        "KERNEL_MUTATED": False,
        "ENGINE_MUTATED": False,
        "OUTPUT_DIR": result["output_dir"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
