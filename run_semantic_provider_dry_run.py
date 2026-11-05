"""Create a deterministic Phase 4.1 semantic-provider dry-run plan without network access."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from opportunity_engine.semantic_dry_run import (
    DEFAULT_REPLAY_SAMPLE_SIZE,
    DEFAULT_SAMPLE_SIZE,
    DRY_RUN_PLAN_VERSION,
    SemanticDryRunError,
    build_dry_run_plan,
    dry_run_plan_sha256,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market", required=True)
    parser.add_argument("--imports-root", type=Path, required=True)
    parser.add_argument("--sample-size", type=int, default=DEFAULT_SAMPLE_SIZE)
    parser.add_argument("--replay-sample-size", type=int, default=DEFAULT_REPLAY_SAMPLE_SIZE)
    parser.add_argument("--seed", default=DRY_RUN_PLAN_VERSION)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    try:
        plan = build_dry_run_plan(
            imports_root=args.imports_root,
            market_id=args.market,
            sample_size=args.sample_size,
            replay_sample_size=args.replay_sample_size,
            seed=args.seed,
        )
    except SemanticDryRunError as exc:
        print(f"SEMANTIC_PROVIDER_DRY_RUN_ERROR: {exc}")
        return 2

    plan_hash = dry_run_plan_sha256(plan)
    envelope = {
        "status": "DRY_RUN_PLAN_READY",
        "plan_sha256": plan_hash,
        "plan": plan,
    }
    rendered = json.dumps(envelope, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
