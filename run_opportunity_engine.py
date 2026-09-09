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
from opportunity_engine.sensors import ingest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-journal", required=True, type=Path)
    parser.add_argument("--search-export", type=Path)
    parser.add_argument("--marketplace-export", type=Path)
    parser.add_argument("--community-export", type=Path)
    args = parser.parse_args(argv)
    sources = [
        ("SEARCH_TREND", args.search_export),
        ("MARKETPLACE_COMMERCE", args.marketplace_export),
        ("COMMUNITY_CONVERSATION", args.community_export),
    ]
    if not any(path for _, path in sources):
        parser.error("at least one authorized export is required")
    kernel = CognitiveKernel(args.kernel_journal)
    report = {"sources": 0, "observations": 0, "families": {}}
    for family, path in sources:
        if path is None:
            continue
        result = ingest(load_json_export(path, family=family), kernel)
        report["sources"] += len(result.source_ids)
        report["observations"] += len(result.observation_ids)
        report["families"][family] = {"sources": len(result.source_ids), "observations": len(result.observation_ids)}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    main()
