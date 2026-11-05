"""Execute Phase 4.4.3 unseen cross-domain holdout."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from opportunity_engine.semantic_phase443_holdout import (
    EXPECTED_CASES,
    Phase443HoldoutError,
    execute_holdout,
    preflight,
)
from opportunity_engine.semantic_provider import ProviderBudget, ProviderBudgetExceeded
from opportunity_engine.semantic_provider_openai import (
    OpenAIProviderConfigurationError,
    OpenAIResponsesConfig,
    OpenAIResponsesSemanticProviderClient,
)

EXPECTED_MODEL = "gpt-5.6-luna"


def _budget() -> ProviderBudget:
    return ProviderBudget(
        max_requests=EXPECTED_CASES,
        max_input_characters=180_000,
        max_output_characters=90_000,
        max_total_tokens=70_000,
        max_estimated_cost=0.025,
        currency="USD",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, default=Path("tests/fixtures/semantic_provider/phase443_holdout_freeze.json"))
    parser.add_argument("--fixture", type=Path, default=Path("tests/fixtures/semantic_provider/phase443_unseen_holdout.json"))
    parser.add_argument("--provider-path", type=Path, default=Path("opportunity_engine/semantic_provider_openai.py"))
    parser.add_argument("--model", default=EXPECTED_MODEL)
    parser.add_argument("--max-output-tokens", type=int, default=900)
    parser.add_argument("--reasoning-effort", default="none", choices=["none","low","medium","high","xhigh","max"])
    parser.add_argument("--input-cost-per-million", type=float, default=0.20)
    parser.add_argument("--output-cost-per-million", type=float, default=1.20)
    parser.add_argument("--output-root", type=Path, default=Path("semantic_provider_phase443_holdout_runs"))
    parser.add_argument("--run-id")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--confirm-network", action="store_true")
    args = parser.parse_args(argv)

    if args.model != EXPECTED_MODEL:
        print(f"PHASE443_HOLDOUT_ERROR: model is frozen to {EXPECTED_MODEL}")
        return 2

    budget = _budget()

    try:
        if args.preflight_only:
            report = preflight(
                freeze_path=args.freeze,
                fixture_path=args.fixture,
                provider_path=args.provider_path,
                model=args.model,
                budget=budget,
            )
            print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
            return 0

        if not args.confirm_network:
            print("PHASE443_HOLDOUT_ERROR: --confirm-network is required")
            return 2

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            print("PHASE443_HOLDOUT_ERROR: OPENAI_API_KEY missing")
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
        result = execute_holdout(
            project_root=Path.cwd(),
            freeze_path=args.freeze,
            fixture_path=args.fixture,
            provider_path=args.provider_path,
            provider=provider,
            budget=budget,
            output_root=args.output_root,
            run_id=args.run_id,
        )
    except (Phase443HoldoutError, ProviderBudgetExceeded, OpenAIProviderConfigurationError, ValueError) as exc:
        print(f"PHASE443_HOLDOUT_ERROR: {exc}")
        return 2

    print(json.dumps(result["manifest"], ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
