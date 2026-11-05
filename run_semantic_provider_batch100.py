"""Run Phase 4.4: frozen 100 primary + 10 replay OpenAI semantic SHADOW batch.

The sample, gates, authority constraints, and hard budget are read from the
pre-frozen Phase 4.4 plan. Use --preflight-only before any network execution.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping

from opportunity_engine.semantic_batch100 import (
    DEFAULT_GATES,
    PRIMARY_SAMPLE_SIZE,
    REPLAY_SAMPLE_SIZE,
    LIVE_DRY_RUN_PROTOCOL_VERSION,
    SemanticLiveDryRunError,
    execute_live_shadow_batch100,
)
from opportunity_engine.semantic_live_shadow import _load_import_index
from opportunity_engine.semantic_provider import ProviderBudget, ProviderBudgetExceeded
from opportunity_engine.semantic_provider_openai import (
    OpenAIProviderConfigurationError,
    OpenAIResponsesConfig,
    OpenAIResponsesSemanticProviderClient,
)
from opportunity_engine.semantic_shadow import sha256_text


EXPECTED_PLAN_VERSION = "SEMANTIC_PROVIDER_BATCH100_PLAN_V1"
EXPECTED_MODEL = "gpt-5.6-luna"
EXPECTED_REASONING_EFFORT = "none"
EXPECTED_MAX_OUTPUT_TOKENS = 900

EXPECTED_PRIMARY_BY_FAMILY = {
    "SEARCH_TREND": 39,
    "MARKETPLACE_COMMERCE": 39,
    "COMMUNITY_CONVERSATION": 22,
}
EXPECTED_REPLAY_BY_FAMILY = {
    "SEARCH_TREND": 3,
    "MARKETPLACE_COMMERCE": 3,
    "COMMUNITY_CONVERSATION": 4,
}
EXPECTED_CORPUS_BY_FAMILY = {
    "SEARCH_TREND": 265,
    "MARKETPLACE_COMMERCE": 252,
    "COMMUNITY_CONVERSATION": 22,
}
EXPECTED_BUDGET = {
    "currency": "USD",
    "max_estimated_cost": 0.05,
    "max_input_characters": 600000,
    "max_output_characters": 180000,
    "max_requests": 110,
    "max_total_tokens": 180000,
}
EXPECTED_AUTHORITY = {
    "automatic_promotion": False,
    "decision_creation": False,
    "evidence_creation": False,
    "kernel_mutation": False,
    "opportunity_creation": False,
    "shadow_only": True,
}


class Phase44ConfigurationError(ValueError):
    pass


def _canonical_plan_sha(plan: Mapping[str, Any]) -> str:
    raw = json.dumps(
        plan,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _item_key(item: Mapping[str, Any]) -> tuple[str, str]:
    family = item.get("source_family")
    record_id = item.get("source_record_id")
    if not isinstance(family, str) or not family:
        raise Phase44ConfigurationError("plan item missing source_family")
    if not isinstance(record_id, str) or not record_id:
        raise Phase44ConfigurationError("plan item missing source_record_id")
    content_sha = item.get("content_sha256")
    if not isinstance(content_sha, str) or len(content_sha) != 64:
        raise Phase44ConfigurationError("plan item missing valid content_sha256")
    return family, record_id


def _section_items(
    plan: Mapping[str, Any],
    section_name: str,
    expected_total: int,
    expected_by_family: Mapping[str, int],
) -> list[dict[str, Any]]:
    section = plan.get(section_name)
    if not isinstance(section, Mapping):
        raise Phase44ConfigurationError(f"missing plan section: {section_name}")
    if section.get("selected") != expected_total:
        raise Phase44ConfigurationError(
            f"{section_name}.selected must be {expected_total}"
        )
    items = section.get("items")
    if not isinstance(items, list) or len(items) != expected_total:
        raise Phase44ConfigurationError(
            f"{section_name}.items must contain exactly {expected_total} items"
        )

    normalized: list[dict[str, Any]] = []
    keys: set[tuple[str, str]] = set()
    for raw_item in items:
        if not isinstance(raw_item, Mapping):
            raise Phase44ConfigurationError(f"{section_name} contains invalid item")
        item = dict(raw_item)
        key = _item_key(item)
        if key in keys:
            raise Phase44ConfigurationError(f"{section_name} contains duplicate {key}")
        keys.add(key)
        normalized.append(item)

    counts = dict(Counter(item["source_family"] for item in normalized))
    if counts != dict(expected_by_family):
        raise Phase44ConfigurationError(
            f"{section_name} family counts changed: {counts}"
        )

    target = section.get("target_by_source_family")
    observed_target = dict(target) if isinstance(target, Mapping) else None
    if observed_target != dict(expected_by_family):
        raise Phase44ConfigurationError(
            f"{section_name} target_by_source_family changed: {observed_target}"
        )
    return normalized


def _validate_plan_document(
    document: Mapping[str, Any],
    *,
    market_id: str,
) -> tuple[dict[str, Any], str]:
    plan = document.get("plan")
    stored_sha = document.get("plan_sha256")
    if not isinstance(plan, Mapping):
        raise Phase44ConfigurationError("plan document missing plan mapping")
    if not isinstance(stored_sha, str) or len(stored_sha) != 64:
        raise Phase44ConfigurationError("plan document missing plan_sha256")

    plan = dict(plan)
    computed_sha = _canonical_plan_sha(plan)
    if computed_sha != stored_sha:
        raise Phase44ConfigurationError(
            f"canonical plan SHA mismatch: stored={stored_sha} computed={computed_sha}"
        )

    if plan.get("plan_version") != EXPECTED_PLAN_VERSION:
        raise Phase44ConfigurationError("unexpected Phase 4.4 plan_version")
    if plan.get("market_id") != market_id:
        raise Phase44ConfigurationError("plan market_id mismatch")

    corpus = plan.get("corpus")
    if not isinstance(corpus, Mapping):
        raise Phase44ConfigurationError("plan corpus missing")
    if corpus.get("total_observations") != 539:
        raise Phase44ConfigurationError("corpus total_observations changed")
    corpus_by = corpus.get("by_source_family")
    observed_corpus = dict(corpus_by) if isinstance(corpus_by, Mapping) else None
    if observed_corpus != EXPECTED_CORPUS_BY_FAMILY:
        raise Phase44ConfigurationError(
            f"corpus family counts changed: {observed_corpus}"
        )

    primary = _section_items(
        plan,
        "sample",
        PRIMARY_SAMPLE_SIZE,
        EXPECTED_PRIMARY_BY_FAMILY,
    )
    replay = _section_items(
        plan,
        "replay_stability_sample",
        REPLAY_SAMPLE_SIZE,
        EXPECTED_REPLAY_BY_FAMILY,
    )
    primary_keys = {_item_key(x) for x in primary}
    replay_keys = {_item_key(x) for x in replay}
    if not replay_keys.issubset(primary_keys):
        raise Phase44ConfigurationError("replay sample is not a subset of primary")

    gates = plan.get("frozen_gates")
    if not isinstance(gates, Mapping) or dict(gates) != dict(DEFAULT_GATES):
        raise Phase44ConfigurationError(
            f"frozen gates differ from executor gates: {gates}"
        )

    budget = plan.get("frozen_budget")
    if not isinstance(budget, Mapping) or dict(budget) != EXPECTED_BUDGET:
        raise Phase44ConfigurationError(
            f"frozen budget changed: {budget}"
        )

    authority = plan.get("authority")
    if not isinstance(authority, Mapping) or dict(authority) != EXPECTED_AUTHORITY:
        raise Phase44ConfigurationError(
            f"authority constraints changed: {authority}"
        )

    continuity = plan.get("continuity")
    expected_continuity = {
        "base_primary_preserved": 30,
        "base_replay_preserved": 5,
        "primary_is_strict_superset_of_phase4_3": True,
        "replay_is_strict_superset_of_phase4_3": True,
    }
    if not isinstance(continuity, Mapping) or dict(continuity) != expected_continuity:
        raise Phase44ConfigurationError(
            f"continuity constraints changed: {continuity}"
        )

    execution = plan.get("execution")
    if not isinstance(execution, Mapping):
        raise Phase44ConfigurationError("execution constraints missing")
    if execution.get("provider_requests_planned") != 110:
        raise Phase44ConfigurationError("provider_requests_planned must be 110")
    if execution.get("historical_artifacts_mutation") is not False:
        raise Phase44ConfigurationError("historical artifacts must be immutable")
    if execution.get("mandatory_stop_after_run") != "HUMAN_REVIEW_BEFORE_ANY_FULL_CORPUS_RUN":
        raise Phase44ConfigurationError("mandatory stop changed")
    if execution.get("network_access") != "EXPLICIT_PROVIDER_ONLY_AT_EXECUTION":
        raise Phase44ConfigurationError("network policy changed")
    if execution.get("credential_access") != "PROCESS_ENVIRONMENT_ONLY_AT_EXECUTION":
        raise Phase44ConfigurationError("credential policy changed")

    review = plan.get("human_review_policy")
    if not isinstance(review, Mapping):
        raise Phase44ConfigurationError("human_review_policy missing")
    if review.get("required") is not True:
        raise Phase44ConfigurationError("human review must remain mandatory")
    if review.get("automatic_progression_after_batch") is not False:
        raise Phase44ConfigurationError("automatic progression must remain disabled")

    return plan, stored_sha


def _validate_source_continuity(
    plan: Mapping[str, Any],
    *,
    project_root: Path,
) -> None:
    source_rel = plan.get("source_plan")
    source_sha = plan.get("source_plan_sha256")
    if not isinstance(source_rel, str) or not source_rel:
        raise Phase44ConfigurationError("source_plan missing")
    rel = Path(source_rel)
    if rel.is_absolute() or ".." in rel.parts:
        raise Phase44ConfigurationError("source_plan must be a safe relative path")
    source_path = project_root / rel
    if not source_path.is_file():
        raise Phase44ConfigurationError(f"source plan missing: {source_path}")
    if not isinstance(source_sha, str) or _file_sha(source_path) != source_sha:
        raise Phase44ConfigurationError("source Phase 4.1 plan SHA mismatch")

    source_doc = json.loads(source_path.read_text(encoding="utf-8"))
    source_plan = source_doc.get("plan")
    if not isinstance(source_plan, Mapping):
        raise Phase44ConfigurationError("source Phase 4.1 plan malformed")

    old_primary = (source_plan.get("sample") or {}).get("items")
    old_replay = (source_plan.get("replay_stability_sample") or {}).get("items")
    if not isinstance(old_primary, list) or len(old_primary) != 30:
        raise Phase44ConfigurationError("source Phase 4.1 primary sample changed")
    if not isinstance(old_replay, list) or len(old_replay) != 5:
        raise Phase44ConfigurationError("source Phase 4.1 replay sample changed")

    new_primary = (plan.get("sample") or {}).get("items") or []
    new_replay = (plan.get("replay_stability_sample") or {}).get("items") or []
    old_primary_keys = {_item_key(x) for x in old_primary}
    old_replay_keys = {_item_key(x) for x in old_replay}
    new_primary_keys = {_item_key(x) for x in new_primary}
    new_replay_keys = {_item_key(x) for x in new_replay}

    if not old_primary_keys.issubset(new_primary_keys):
        raise Phase44ConfigurationError("Phase 4.4 lost historical primary items")
    if not old_replay_keys.issubset(new_replay_keys):
        raise Phase44ConfigurationError("Phase 4.4 lost historical replay items")


def _validate_imports(
    plan: Mapping[str, Any],
    *,
    imports_root: Path,
    market_id: str,
) -> None:
    index = _load_import_index(imports_root.resolve(), market_id)
    all_items = list(plan["sample"]["items"]) + list(
        plan["replay_stability_sample"]["items"]
    )
    for item in all_items:
        key = _item_key(item)
        row = index.get(key)
        if row is None:
            raise Phase44ConfigurationError(
                f"frozen item missing from canonical imports: {key}"
            )
        content = row.get("content")
        if not isinstance(content, str):
            raise Phase44ConfigurationError(f"source content missing: {key}")
        if sha256_text(content) != item["content_sha256"]:
            raise Phase44ConfigurationError(
                f"frozen content hash mismatch: {key}"
            )


def _preflight(
    *,
    project_root: Path,
    market_id: str,
    plan_path: Path,
    imports_root: Path,
    profile_path: Path,
) -> tuple[dict[str, Any], str, str]:
    if not plan_path.is_file():
        raise Phase44ConfigurationError(f"plan not found: {plan_path}")
    if not profile_path.is_file():
        raise Phase44ConfigurationError(f"profile not found: {profile_path}")

    document = json.loads(plan_path.read_text(encoding="utf-8"))
    if not isinstance(document, Mapping):
        raise Phase44ConfigurationError("plan document must be a JSON object")

    plan, plan_sha = _validate_plan_document(document, market_id=market_id)
    _validate_source_continuity(plan, project_root=project_root)
    _validate_imports(plan, imports_root=imports_root, market_id=market_id)
    return plan, plan_sha, _file_sha(plan_path)


def _compatibility_plan_document(
    plan: Mapping[str, Any],
    plan_sha: str,
) -> dict[str, Any]:
    return {
        "status": "DRY_RUN_PLAN_READY",
        "plan_sha256": plan_sha,
        "plan": dict(plan),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market", required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--imports-root", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--model", default=EXPECTED_MODEL)
    parser.add_argument("--max-output-tokens", type=int, default=EXPECTED_MAX_OUTPUT_TOKENS)
    parser.add_argument("--input-cost-per-million", type=float)
    parser.add_argument("--output-cost-per-million", type=float)
    parser.add_argument(
        "--reasoning-effort",
        default=EXPECTED_REASONING_EFFORT,
        choices=["none", "low", "medium", "high", "xhigh", "max"],
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("semantic_provider_batch100_runs"),
    )
    parser.add_argument("--run-id")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--confirm-network", action="store_true")
    args = parser.parse_args(argv)

    try:
        project_root = Path.cwd()
        plan, plan_sha, plan_file_sha = _preflight(
            project_root=project_root,
            market_id=args.market,
            plan_path=args.plan,
            imports_root=args.imports_root,
            profile_path=args.profile,
        )

        if args.model != EXPECTED_MODEL:
            raise Phase44ConfigurationError(
                f"model is frozen to {EXPECTED_MODEL}"
            )
        if args.reasoning_effort != EXPECTED_REASONING_EFFORT:
            raise Phase44ConfigurationError(
                f"reasoning_effort is frozen to {EXPECTED_REASONING_EFFORT}"
            )
        if args.max_output_tokens != EXPECTED_MAX_OUTPUT_TOKENS:
            raise Phase44ConfigurationError(
                f"max_output_tokens is frozen to {EXPECTED_MAX_OUTPUT_TOKENS}"
            )

        preflight = {
            "status": "PHASE_4_4_PREFLIGHT_PASS",
            "protocol_version": LIVE_DRY_RUN_PROTOCOL_VERSION,
            "market_id": args.market,
            "plan_version": plan["plan_version"],
            "plan_sha256": plan_sha,
            "plan_file_sha256": plan_file_sha,
            "primary_requests": PRIMARY_SAMPLE_SIZE,
            "replay_requests": REPLAY_SAMPLE_SIZE,
            "provider_requests_planned": EXPECTED_BUDGET["max_requests"],
            "model": EXPECTED_MODEL,
            "reasoning_effort": EXPECTED_REASONING_EFFORT,
            "max_output_tokens": EXPECTED_MAX_OUTPUT_TOKENS,
            "frozen_budget": EXPECTED_BUDGET,
            "authority": EXPECTED_AUTHORITY,
            "network_used": False,
            "provider_calls": 0,
        }

        if args.preflight_only:
            print(json.dumps(preflight, ensure_ascii=False, indent=2, sort_keys=True))
            return 0

        if not args.confirm_network:
            raise Phase44ConfigurationError(
                "--confirm-network is required for real provider execution"
            )
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise Phase44ConfigurationError(
                "OPENAI_API_KEY is not present in the process environment"
            )
        if args.input_cost_per_million is None or args.output_cost_per_million is None:
            raise Phase44ConfigurationError(
                "both provider pricing arguments are required for execution"
            )
        if args.input_cost_per_million < 0 or args.output_cost_per_million < 0:
            raise Phase44ConfigurationError("provider pricing cannot be negative")

        config = OpenAIResponsesConfig(
            model=args.model,
            api_key=api_key,
            max_output_tokens=args.max_output_tokens,
            reasoning_effort=args.reasoning_effort,
            input_cost_per_million=args.input_cost_per_million,
            output_cost_per_million=args.output_cost_per_million,
        )
        provider = OpenAIResponsesSemanticProviderClient(config)

        frozen_budget = plan["frozen_budget"]
        budget = ProviderBudget(
            max_requests=int(frozen_budget["max_requests"]),
            max_input_characters=int(frozen_budget["max_input_characters"]),
            max_output_characters=int(frozen_budget["max_output_characters"]),
            max_total_tokens=int(frozen_budget["max_total_tokens"]),
            max_estimated_cost=float(frozen_budget["max_estimated_cost"]),
            currency=str(frozen_budget["currency"]),
        )

        with tempfile.TemporaryDirectory(prefix="phase44_batch100_") as td:
            compat_plan = Path(td) / "phase44_compat_plan.json"
            compat_plan.write_text(
                json.dumps(
                    _compatibility_plan_document(plan, plan_sha),
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
            result = execute_live_shadow_batch100(
                project_root=project_root,
                market_id=args.market,
                plan_path=compat_plan,
                imports_root=args.imports_root,
                profile_path=args.profile,
                provider=provider,
                budget=budget,
                output_root=args.output_root,
                run_id=args.run_id,
            )

        print(json.dumps(result["manifest"], ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    except (
        Phase44ConfigurationError,
        SemanticLiveDryRunError,
        ProviderBudgetExceeded,
        OpenAIProviderConfigurationError,
        OSError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        print(f"SEMANTIC_PROVIDER_BATCH100_ERROR: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
