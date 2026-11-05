"""Prepare an empty market-scoped TEST_READY experiment registry offline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from opportunity_engine.market_profile import load_market_profile
from opportunity_engine.test_ready_registry import prepare_registry

ROOT = Path(__file__).resolve().parent
MARKET_ID = "FR_DOG_CAR_TRAVEL_ACCESSORIES"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market-profile", type=Path, default=ROOT / "market_profiles" / f"{MARKET_ID}.json")
    parser.add_argument("--manifest", type=Path, default=ROOT / "experiment_registry" / "markets" / MARKET_ID / "registry_manifest.json")
    parser.add_argument("--runtime-registry", type=Path, default=ROOT / "experiment_registry" / "runtime" / MARKET_ID / "experiments.jsonl")
    args = parser.parse_args(argv)
    profile = load_market_profile(args.market_profile)
    if profile.market_id != MARKET_ID:
        raise SystemExit("profile market_id does not match second-market registry")
    try:
        runtime_ref = str(args.runtime_registry.resolve().relative_to(ROOT))
    except ValueError:
        runtime_ref = str(args.runtime_registry)
    manifest = prepare_registry(
        profile=profile,
        manifest_path=args.manifest,
        runtime_registry_path=args.runtime_registry,
        runtime_registry_ref=runtime_ref,
    )
    print(json.dumps({
        "status": "TEST_READY_REGISTRY_PREPARED",
        "market_id": profile.market_id,
        "registry_id": manifest["registry_id"],
        "candidate_count": manifest["candidate_count"],
        "experiment_count": manifest["experiment_count"],
        "execution_authorized": manifest["execution_authorized"],
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
