"""Run the isolated Semantic Demand Proposal Layer in Phase-2 SHADOW_ONLY mode."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from opportunity_engine.semantic_shadow import (
    DisabledProvider,
    FakeProvider,
    SemanticShadowError,
    run_shadow,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market", required=True)
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--provider", choices=("DISABLED", "FAKE"), default="DISABLED")
    parser.add_argument("--fake-plan", type=Path)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--shadow-run-id")
    args = parser.parse_args(argv)

    if args.provider == "DISABLED":
        if args.fake_plan is not None:
            parser.error("--fake-plan is only valid with --provider FAKE")
        provider = DisabledProvider()
    else:
        if args.fake_plan is None:
            parser.error("--provider FAKE requires --fake-plan")
        provider = FakeProvider.from_path(args.fake_plan)

    try:
        result = run_shadow(
            project_root=Path(__file__).resolve().parent,
            market_id=args.market,
            source_run=args.source_run,
            profile_path=args.profile,
            provider=provider,
            output_root=args.output_root,
            shadow_run_id=args.shadow_run_id,
        )
    except SemanticShadowError as exc:
        print(f"SEMANTIC_SHADOW_ERROR: {exc}")
        return 2

    summary = result["summary"]
    print(json.dumps({
        "SEMANTIC_SHADOW_STATUS": "PASS",
        "SHADOW_RUN_ID": summary["shadow_run_id"],
        "MARKET": summary["market_id"],
        "PROVIDER": summary["provider"],
        "COMMUNITY_OBSERVATIONS": summary["community_observations"],
        "PROPOSALS_TOTAL": summary["proposals_total"],
        "VALID_PROPOSALS": summary["valid_proposals"],
        "INVALID_PROPOSALS": summary["invalid_proposals"],
        "NETWORK_ACCESS": summary["network_access"],
        "KERNEL_MUTATED": summary["kernel_mutation"],
        "ENGINE_MUTATED": summary["engine_mutation"],
        "OUTPUT_DIR": result["output_dir"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
