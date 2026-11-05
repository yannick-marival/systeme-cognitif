"""Ingest authorised opportunity exports into the Cognitive Kernel.

This command deliberately has no web-scraping mode. It accepts only exports
that an operator has already obtained lawfully and writes Source/Observation
records; subsequent signal extraction and investigation remain explicit.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from cognitive_kernel import CognitiveKernel
from opportunity_engine.imports import load_json_export
from opportunity_engine.market_pilot import load_pilot
from opportunity_engine.real_data_validation import validate_real_imports, write_readiness_report
from opportunity_engine.sensors import ingest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-journal", required=True, type=Path)
    parser.add_argument("--search-export", type=Path)
    parser.add_argument("--marketplace-export", type=Path)
    parser.add_argument("--community-export", type=Path)
    parser.add_argument(
        "--require-real-triplet",
        action="store_true",
        help="preflight all three real imports before opening the Kernel journal",
    )
    parser.add_argument(
        "--readiness-report",
        type=Path,
        default=Path("REAL_DATA_IMPORT_READINESS.md"),
        help="report written by --require-real-triplet",
    )
    parser.add_argument("--pilot-config", type=Path, help="optional declared pilot JSON used by the real-data preflight")
    args = parser.parse_args(argv)
    sources = [
        ("SEARCH_TREND", args.search_export),
        ("MARKETPLACE_COMMERCE", args.marketplace_export),
        ("COMMUNITY_CONVERSATION", args.community_export),
    ]
    if not any(path for _, path in sources):
        parser.error("at least one authorized export is required")
    if args.require_real_triplet:
        if not all(path for _, path in sources):
            parser.error("--require-real-triplet needs --search-export, --marketplace-export and --community-export")
        readiness = validate_real_imports(
            search_path=args.search_export,
            marketplace_path=args.marketplace_export,
            community_path=args.community_export,
            pilot=load_pilot(args.pilot_config),
        )
        write_readiness_report(readiness, args.readiness_report)
        if not readiness.ready:
            parser.error("REAL_DATA_GATE is blocked; inspect {} before importing".format(args.readiness_report))
    kernel = CognitiveKernel(args.kernel_journal)
    report = {
        "sources": 0, "observations": 0,
        "created_sources": 0, "created_observations": 0,
        "reused_sources": 0, "reused_observations": 0,
        "families": {},
    }
    for family, path in sources:
        if path is None:
            continue
        result = ingest(load_json_export(path, family=family), kernel)
        report["sources"] += len(result.source_ids)
        report["observations"] += len(result.observation_ids)
        report["created_sources"] += len(result.created_source_ids)
        report["created_observations"] += len(result.created_observation_ids)
        report["reused_sources"] += len(result.reused_source_ids)
        report["reused_observations"] += len(result.reused_observation_ids)
        report["families"][family] = {
            "sources": len(result.source_ids),
            "observations": len(result.observation_ids),
            "created_sources": len(result.created_source_ids),
            "created_observations": len(result.created_observation_ids),
            "reused_sources": len(result.reused_source_ids),
            "reused_observations": len(result.reused_observation_ids),
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    main()
