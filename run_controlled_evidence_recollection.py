"""Bounded controlled recollection for Evidence Accumulation provenance."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from opportunity_engine.evidence_recollection import (
    ControlledRecollectionError,
    collect_controlled_community_candidate,
    run_recollection_exit_control,
)

ROOT = Path(__file__).resolve().parent


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    collect = sub.add_parser("collect")
    collect.add_argument("--confirm-network", action="store_true")
    collect.add_argument("--run-id")
    collect.add_argument("--videos-per-query", type=int, default=5)
    collect.add_argument("--comment-pages-per-video", type=int, default=1)
    collect.add_argument("--include-replies", action="store_true")

    check = sub.add_parser("exit-control")
    check.add_argument("--collection-run", required=True, type=Path)
    check.add_argument("--exit-run-id", default="exit_control")

    args = parser.parse_args(argv)
    try:
        if args.command == "collect":
            result = collect_controlled_community_candidate(
                project_root=ROOT,
                run_id=args.run_id,
                confirm_network=args.confirm_network,
                videos_per_query=args.videos_per_query,
                comment_pages_per_video=args.comment_pages_per_video,
                include_replies=args.include_replies,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
            return 0
        result = run_recollection_exit_control(
            project_root=ROOT,
            collection_run=args.collection_run,
            exit_run_id=args.exit_run_id,
        )
        print(json.dumps(result["exit_control"], ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if result["exit_control"]["status"].startswith("PASS_") else 2
    except (ControlledRecollectionError, OSError, ValueError) as exc:
        print("CONTROLLED_RECOLLECTION_ERROR: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
