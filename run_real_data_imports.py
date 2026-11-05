"""Prepare and validate authorised real-data imports for the fixed FR pilot.

This utility has no opportunity-analysis mode and no automatic collection.  A
network request is made only by an explicit ``ebay`` or ``youtube`` subcommand.
Use ``validate`` before the existing Kernel import command.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from opportunity_engine.market_pilot import load_pilot
from opportunity_engine.real_data_exports import (
    CredentialRequiredError,
    RealDataExportError,
    collect_ebay_import_records,
    collect_youtube_comment_import_records,
    convert_google_trends_csv,
    write_json_export,
)
from opportunity_engine.real_data_validation import validate_real_imports, write_readiness_report


ROOT = Path(__file__).resolve().parent
IMPORTS = ROOT / "opportunity_imports"


def _add_pilot_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--pilot-config",
        type=Path,
        help="optional JSON configuration overriding the declared market and windows",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)

    trends = subcommands.add_parser("trends", help="convert a manually exported Google Trends CSV; never downloads it")
    _add_pilot_argument(trends)
    trends.add_argument("--csv", required=True, type=Path, help="manual Google Trends CSV")
    trends.add_argument("--output", type=Path, default=IMPORTS / "search.json")
    trends.add_argument("--series-id", required=True, help="declared common reference-series identifier")
    trends.add_argument("--reference-query", required=True, help="query present in every comparison batch")
    trends.add_argument("--comparison-group", help="shared group ID; defaults to --series-id")
    trends.add_argument("--query", action="append", help="specific CSV query column to export; repeat as needed")
    trends.add_argument("--captured-at", help="aware ISO-8601 capture timestamp; defaults to now UTC")
    trends.add_argument("--append", action="store_true", help="append a later common-reference batch to search.json")

    ebay = subcommands.add_parser("ebay", help="explicitly collect the official eBay Browse API export")
    _add_pilot_argument(ebay)
    ebay.add_argument("--output", type=Path, default=IMPORTS / "marketplace.json")
    ebay.add_argument("--captured-at", help="aware ISO-8601 capture timestamp; defaults to now UTC")
    ebay.add_argument("--limit", type=int, default=50, help="Browse results per query page (1..200)")
    ebay.add_argument("--pages-per-topic", type=int, default=1, help="Browse pages per seed (1..20)")
    ebay.add_argument("--append", action="store_true", help="append instead of replacing the output export")

    youtube = subcommands.add_parser("youtube", help="explicitly collect individual public YouTube comments")
    _add_pilot_argument(youtube)
    youtube.add_argument("--output", type=Path, default=IMPORTS / "community.json")
    youtube.add_argument("--captured-at", help="aware ISO-8601 capture timestamp; defaults to now UTC")
    youtube.add_argument("--videos-per-query", type=int, default=10, help="video search results per seed (1..50)")
    youtube.add_argument("--comment-pages-per-video", type=int, default=1, help="public-comment pages per video (1..20)")
    youtube.add_argument("--no-replies", action="store_true", help="collect top-level comments only")
    youtube.add_argument("--append", action="store_true", help="append instead of replacing the output export")

    validate = subcommands.add_parser("validate", help="validate all three imports without opening a Kernel")
    _add_pilot_argument(validate)
    validate.add_argument("--search", type=Path, default=IMPORTS / "search.json")
    validate.add_argument("--marketplace", type=Path, default=IMPORTS / "marketplace.json")
    validate.add_argument("--community", type=Path, default=IMPORTS / "community.json")
    validate.add_argument("--report", type=Path, default=ROOT / "REAL_DATA_IMPORT_READINESS.md")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        pilot = load_pilot(args.pilot_config)
        if args.command == "trends":
            records = convert_google_trends_csv(
                args.csv,
                series_id=args.series_id,
                reference_query=args.reference_query,
                comparison_group=args.comparison_group,
                pilot=pilot,
                captured_at=args.captured_at,
                queries=args.query,
            )
            write_json_export(records, args.output, append=args.append)
            print("Wrote {} Google Trends captures to {}".format(len(records), args.output))
            return 0
        if args.command == "ebay":
            records = collect_ebay_import_records(
                pilot=pilot,
                captured_at=args.captured_at,
                limit=args.limit,
                pages_per_topic=args.pages_per_topic,
            )
            write_json_export(records, args.output, append=args.append)
            print("Wrote {} eBay Browse API captures to {}".format(len(records), args.output))
            return 0
        if args.command == "youtube":
            records = collect_youtube_comment_import_records(
                pilot=pilot,
                captured_at=args.captured_at,
                videos_per_query=args.videos_per_query,
                comment_pages_per_video=args.comment_pages_per_video,
                include_replies=not args.no_replies,
            )
            write_json_export(records, args.output, append=args.append)
            print("Wrote {} individual YouTube comment captures to {}".format(len(records), args.output))
            return 0
        readiness = validate_real_imports(
            search_path=args.search,
            marketplace_path=args.marketplace,
            community_path=args.community,
            pilot=pilot,
        )
        write_readiness_report(readiness, args.report)
        print("Readiness report written to {}; READY_FOR_REAL_RUN={}".format(args.report, readiness.report["READY_FOR_REAL_RUN"]))
        return 0 if readiness.ready else 2
    except CredentialRequiredError as exc:
        # The exception names missing variables but never includes their values.
        print(str(exc))
        return 2
    except RealDataExportError as exc:
        print("REAL_DATA_EXPORT_ERROR: {}".format(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
