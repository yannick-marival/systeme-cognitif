"""Isolated collection controller for FR_DOG_CAR_TRAVEL_ACCESSORIES.

Network is used only by explicit ``ebay`` or ``youtube`` commands.  Google
Trends remains a manual CSV export, converted by ``trends``.  Outputs never
write to the first-market opportunity_imports directory.
"""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from opportunity_engine.market_pilot import load_pilot
from opportunity_engine.real_data_exports import (
    CredentialRequiredError, RealDataExportError, collect_ebay_import_records,
    collect_youtube_comment_import_records, convert_google_trends_csv, write_json_export,
)
from opportunity_engine.real_data_validation import validate_real_imports, write_readiness_report

ROOT = Path(__file__).resolve().parent
MARKET = "FR_DOG_CAR_TRAVEL_ACCESSORIES"
BASE = ROOT / "second_market_pilot" / MARKET
IMPORTS = BASE / "opportunity_imports"
PILOT = ROOT / "pilot_dog_car_travel_5_seeds.json"

def _sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None

def _manifest():
    files = {name: IMPORTS / f"{name}.json" for name in ("search", "marketplace", "community")}
    return {name: {"path": str(path.relative_to(ROOT)), "exists": path.exists(), "sha256": _sha(path)} for name, path in files.items()}

def _write_manifest(status: str, *, network_used: bool):
    BASE.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "market_id": MARKET, "status": status, "network_used": network_used,
               "first_market_imports_modified": False, "files": _manifest()}
    (BASE / "COLLECTION_MANIFEST.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    return payload

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    e = sub.add_parser("ebay"); e.add_argument("--limit", type=int, default=50); e.add_argument("--pages-per-topic", type=int, default=1); e.add_argument("--confirm-network", action="store_true")
    y = sub.add_parser("youtube"); y.add_argument("--videos-per-query", type=int, default=10); y.add_argument("--comment-pages-per-video", type=int, default=1); y.add_argument("--no-replies", action="store_true"); y.add_argument("--confirm-network", action="store_true")
    t = sub.add_parser("trends"); t.add_argument("--csv", required=True, type=Path); t.add_argument("--series-id", default="FR_DOG_CAR_TRAVEL_ACCESSORIES_20260912"); t.add_argument("--reference-query", default="rampe voiture chien")
    sub.add_parser("validate")
    args = p.parse_args(argv)
    pilot = load_pilot(PILOT)
    IMPORTS.mkdir(parents=True, exist_ok=True)
    try:
        if args.command == "status":
            readiness = validate_real_imports(search_path=IMPORTS/"search.json", marketplace_path=IMPORTS/"marketplace.json", community_path=IMPORTS/"community.json", pilot=pilot)
            payload = _write_manifest("READY" if readiness.ready else "INCOMPLETE", network_used=False)
            print(readiness.render(), end="")
            if readiness.report["SEARCH_TREND_STATUS"] != "READY":
                print("SECOND_MARKET_MANUAL_TRENDS_ACTION: see second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/GOOGLE_TRENDS_MANUAL_EXPORT.md")
            print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
            return 0 if readiness.ready else 2
        if args.command == "ebay":
            if not args.confirm_network:
                print("SECOND_MARKET_COLLECTION_ERROR: ebay requires --confirm-network"); return 2
            records = collect_ebay_import_records(pilot=pilot, limit=args.limit, pages_per_topic=args.pages_per_topic)
            write_json_export(records, IMPORTS/"marketplace.json", append=False)
            _write_manifest("PARTIAL", network_used=True)
            print(f"Wrote {len(records)} eBay records")
            return 0
        if args.command == "youtube":
            if not args.confirm_network:
                print("SECOND_MARKET_COLLECTION_ERROR: youtube requires --confirm-network"); return 2
            records = collect_youtube_comment_import_records(pilot=pilot, videos_per_query=args.videos_per_query, comment_pages_per_video=args.comment_pages_per_video, include_replies=not args.no_replies)
            write_json_export(records, IMPORTS/"community.json", append=False)
            _write_manifest("PARTIAL", network_used=True)
            print(f"Wrote {len(records)} YouTube comment records")
            return 0
        if args.command == "trends":
            records = convert_google_trends_csv(args.csv, series_id=args.series_id, reference_query=args.reference_query, pilot=pilot)
            write_json_export(records, IMPORTS/"search.json", append=False)
            _write_manifest("PARTIAL", network_used=False)
            print(f"Wrote {len(records)} Google Trends rows")
            return 0
        readiness = validate_real_imports(search_path=IMPORTS/"search.json", marketplace_path=IMPORTS/"marketplace.json", community_path=IMPORTS/"community.json", pilot=pilot)
        write_readiness_report(readiness, BASE/"REAL_DATA_IMPORT_READINESS.md")
        _write_manifest("READY" if readiness.ready else "INCOMPLETE", network_used=False)
        print(readiness.render(), end="")
        if readiness.report["SEARCH_TREND_STATUS"] != "READY":
            print("SECOND_MARKET_MANUAL_TRENDS_ACTION: see second_market_pilot/FR_DOG_CAR_TRAVEL_ACCESSORIES/GOOGLE_TRENDS_MANUAL_EXPORT.md")
        return 0 if readiness.ready else 2
    except CredentialRequiredError as exc:
        print(str(exc)); _write_manifest("BLOCKED", network_used=args.command in {"ebay","youtube"}); return 2
    except RealDataExportError as exc:
        print("REAL_DATA_EXPORT_ERROR: " + str(exc)); _write_manifest("BLOCKED", network_used=args.command in {"ebay","youtube"}); return 2

if __name__ == "__main__":
    raise SystemExit(main())
