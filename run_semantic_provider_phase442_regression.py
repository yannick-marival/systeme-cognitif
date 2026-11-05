"""Run the frozen Phase 4.4.2 explicit-demand regression against OpenAI."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from opportunity_engine.semantic_phase442_regression import (
    EXPECTED_CASES,
    Phase442RegressionError,
    execute_phase442_regression,
    preflight,
)
from opportunity_engine.semantic_provider import ProviderBudget, ProviderBudgetExceeded
from opportunity_engine.semantic_provider_openai import (
    OpenAIProviderConfigurationError,
    OpenAIResponsesConfig,
    OpenAIResponsesSemanticProviderClient,
)

EXPECTED_MODEL = "gpt-5.6-luna"
DEFAULT_INPUT_COST_PER_MILLION = 0.20
DEFAULT_OUTPUT_COST_PER_MILLION = 1.20


def _budget() -> ProviderBudget:
    return ProviderBudget(
        max_requests=EXPECTED_CASES,
        max_input_characters=100_000,
        max_output_characters=50_000,
        max_total_tokens=40_000,
        max_estimated_cost=0.015,
        currency="USD",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixture",
        type=Path,
        default=Path("tests/fixtures/semantic_provider/phase442_explicit_demand_boundary.json"),
    )
    parser.add_argument("--model", default=EXPECTED_MODEL)
    parser.add_argument("--max-output-tokens", type=int, default=900)
    parser.add_argument(
        "--reasoning-effort",
        default="none",
        choices=["none", "low", "medium", "high", "xhigh", "max"],
    )
    parser.add_argument("--input-cost-per-million", type=float, default=DEFAULT_INPUT_COST_PER_MILLION)
    parser.add_argument("--output-cost-per-million", type=float, default=DEFAULT_OUTPUT_COST_PER_MILLION)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("semantic_provider_phase442_regression_runs"),
    )
    parser.add_argument("--run-id")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--confirm-network", action="store_true")
    args = parser.parse_args(argv)

    if args.model != EXPECTED_MODEL:
        print(f"PHASE442_REGRESSION_ERROR: model is frozen to {EXPECTED_MODEL}")
        return 2

    budget = _budget()

    try:
        if args.preflight_only:
            report = preflight(
                fixture_path=args.fixture,
                model=args.model,
                max_output_tokens=args.max_output_tokens,
                reasoning_effort=args.reasoning_effort,
                budget=budget,
            )
            print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
            return 0

        if not args.confirm_network:
            print("PHASE442_REGRESSION_ERROR: --confirm-network is required")
            return 2

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            print("PHASE442_REGRESSION_ERROR: OPENAI_API_KEY is not present in the process environment")
            return 2

        config = OpenAIResponsesConfig(
            model=args.model,
            api_key=api_key,
            max_output_tokens=args.max_output_tokens,
            reasoning_effort=args.reasoning_effort,
            input_cost_per_million=args.input_cost_per_million,
            output_cost_per_million=args.output_cost_per_million,
        )
        provider = OpenAIResponsesSemanticProviderClient(config)
        result = execute_phase442_regression(
            project_root=Path.cwd(),
            fixture_path=args.fixture,
            provider=provider,
            budget=budget,
            output_root=args.output_root,
            run_id=args.run_id,
        )
    except (
        Phase442RegressionError,
        ProviderBudgetExceeded,
        OpenAIProviderConfigurationError,
        ValueError,
    ) as exc:
        print(f"PHASE442_REGRESSION_ERROR: {exc}")
        return 2

    print(json.dumps(result["manifest"], ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
