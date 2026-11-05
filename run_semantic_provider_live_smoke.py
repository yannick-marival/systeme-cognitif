"""Run the Phase 4.2 explicit 3-request real-provider SHADOW smoke test."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from opportunity_engine.semantic_live_shadow import SemanticLiveShadowError, execute_live_shadow_smoke
from opportunity_engine.semantic_provider import ProviderBudget, ProviderBudgetExceeded
from opportunity_engine.semantic_provider_openai import (
    OpenAIProviderConfigurationError,
    OpenAIResponsesConfig,
    OpenAIResponsesSemanticProviderClient,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market", required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--imports-root", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--max-requests", type=int, default=3)
    parser.add_argument("--max-total-tokens", type=int, default=12_000)
    parser.add_argument("--max-output-tokens", type=int, default=900)
    parser.add_argument("--max-estimated-cost", type=float)
    parser.add_argument("--input-cost-per-million", type=float)
    parser.add_argument("--output-cost-per-million", type=float)
    parser.add_argument("--reasoning-effort", default="none", choices=["none", "low", "medium", "high", "xhigh", "max"])
    parser.add_argument("--output-root", type=Path, default=Path("semantic_provider_live_runs"))
    parser.add_argument("--run-id")
    parser.add_argument("--confirm-network", action="store_true")
    args = parser.parse_args(argv)

    if not args.confirm_network:
        print("SEMANTIC_PROVIDER_LIVE_ERROR: --confirm-network is required")
        return 2
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("SEMANTIC_PROVIDER_LIVE_ERROR: OPENAI_API_KEY is not present in the process environment")
        return 2
    try:
        config = OpenAIResponsesConfig(
            model=args.model,
            api_key=api_key,
            max_output_tokens=args.max_output_tokens,
            reasoning_effort=args.reasoning_effort,
            input_cost_per_million=args.input_cost_per_million,
            output_cost_per_million=args.output_cost_per_million,
        )
        provider = OpenAIResponsesSemanticProviderClient(config)
        budget = ProviderBudget(
            max_requests=args.max_requests,
            max_input_characters=600_000,
            max_output_characters=60_000,
            max_total_tokens=args.max_total_tokens,
            max_estimated_cost=args.max_estimated_cost,
            currency="USD",
        )
        result = execute_live_shadow_smoke(
            project_root=Path.cwd(),
            market_id=args.market,
            plan_path=args.plan,
            imports_root=args.imports_root,
            profile_path=args.profile,
            provider=provider,
            budget=budget,
            max_requests=args.max_requests,
            output_root=args.output_root,
            run_id=args.run_id,
        )
    except (SemanticLiveShadowError, ProviderBudgetExceeded, OpenAIProviderConfigurationError, ValueError) as exc:
        print(f"SEMANTIC_PROVIDER_LIVE_ERROR: {exc}")
        return 2

    print(json.dumps(result["manifest"], ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
