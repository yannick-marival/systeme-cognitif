from __future__ import annotations

import argparse
import json
from pathlib import Path

from opportunity_engine.semantic_revalidation import revalidate_live_dry_run


def main() -> None:
    p = argparse.ArgumentParser(description="Offline revalidation of an existing Phase 4.3 live dry-run")
    p.add_argument("--market", required=True)
    p.add_argument("--source-run", required=True)
    p.add_argument("--imports-root", required=True)
    p.add_argument("--profile", required=True)
    p.add_argument("--output-root", default="semantic_provider_revalidations")
    args = p.parse_args()
    result = revalidate_live_dry_run(
        project_root=Path.cwd(),
        market_id=args.market,
        source_run_dir=args.source_run,
        imports_root=args.imports_root,
        profile_path=args.profile,
        output_root=args.output_root,
    )
    print(json.dumps(result["manifest"], ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
