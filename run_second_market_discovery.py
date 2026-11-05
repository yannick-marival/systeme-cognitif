"""Execute the profile-aware second-market discovery over existing real exports only."""
from __future__ import annotations
import argparse, json
from datetime import datetime, timezone
from pathlib import Path
from opportunity_engine.profiled_discovery import ProfiledDiscoveryError, run_profiled_real_discovery

ROOT = Path(__file__).resolve().parent
MARKET = "FR_DOG_CAR_TRAVEL_ACCESSORIES"
BASE = ROOT / "second_market_pilot" / MARKET

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--search", type=Path, default=BASE / "opportunity_imports" / "search.json")
    parser.add_argument("--marketplace", type=Path, default=BASE / "opportunity_imports" / "marketplace.json")
    parser.add_argument("--community", type=Path, default=BASE / "opportunity_imports" / "community.json")
    parser.add_argument("--pilot-config", type=Path, default=ROOT / "pilot_dog_car_travel_5_seeds.json")
    parser.add_argument("--market-profile", type=Path, default=ROOT / "market_profiles" / f"{MARKET}_v1.1.0.json")
    parser.add_argument("--run-dir", type=Path)
    parser.add_argument("--confirm-profiled-discovery", action="store_true")
    args = parser.parse_args(argv)
    if not args.confirm_profiled_discovery:
        print("PROFILED_REAL_DISCOVERY_ERROR: pass --confirm-profiled-discovery")
        return 2
    run_dir = args.run_dir or (BASE / "runs" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    try:
        result = run_profiled_real_discovery(
            search_path=args.search, marketplace_path=args.marketplace, community_path=args.community,
            pilot_config=args.pilot_config, market_profile_path=args.market_profile, run_dir=run_dir,
            base_kernel_journal=ROOT / "opportunity_data" / "kernel-journal.json",
        )
    except (ProfiledDiscoveryError, OSError, ValueError) as exc:
        print("PROFILED_REAL_DISCOVERY_ERROR: " + str(exc))
        return 2
    c = result["counts"]
    print(json.dumps({
        "STATUS": result["status"], "MARKET": result["market_id"], "RUN_DIR": str(run_dir),
        "OBSERVATIONS": c["observations_total"], "DEMAND_SIGNALS": c["demand_signals_total"],
        "DEMAND_CONFIGURATIONS": c["demand_configurations"], "COMPARISONS": c["compositional_comparisons"],
        "POSITIONING_GAPS": c["positioning_gap_candidates"], "CLAIMS_UNKNOWN": c["claims"]["UNKNOWN"],
        "EVIDENCE": 0, "DECISIONS": 0, "OPPORTUNITIES": 0,
    }, ensure_ascii=False, indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
