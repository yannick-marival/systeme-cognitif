"""Offline preflight for the second market and its declarative Market Profile.

This command never collects, performs network I/O, reads credentials, or
modifies real datasets. It validates that market-specific semantics have been
externalized far enough to proceed to an authorized collection phase.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from opportunity_engine.compositional import (
    COMPARISON_FULL_CONFIGURATION_VISIBLE,
    build_listing_configuration,
    compare_demand_to_listing,
    extract_demand_configuration,
)
from opportunity_engine.market_pilot import load_pilot
from opportunity_engine.market_profile import MarketProfileError, load_market_profile
from opportunity_engine.profiled_demand import classify_community_text

ROOT = Path(__file__).resolve().parent
DEFAULT_PROFILE = ROOT / "market_profiles" / "FR_DOG_CAR_TRAVEL_ACCESSORIES.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _smoke_profile(profile) -> list[dict[str, object]]:
    checks: list[dict[str, object]] = []
    proposals = classify_community_text(
        "Je ne trouve pas de rampe pliable antidérapante pour mon grand chien dans le coffre de la voiture.",
        profile,
    )
    signal_types = {item["signal_type"] for item in proposals}
    checks.append({
        "id": "PROFILED_COMMUNITY_CLASSIFIER_READY",
        "blocking": "UNMET_REQUEST" not in signal_types,
        "details": {"signal_types": sorted(signal_types)},
    })

    demand = extract_demand_configuration({
        "signal_id": "smoke_signal",
        "observation_id": "smoke_observation",
        "source_record_id": "smoke_source",
        "signal_type": "UNMET_REQUEST",
        "query_seeds": ["rampe voiture chien"],
        "excerpt": "Je ne trouve pas de rampe pliable antidérapante pour mon grand chien dans le coffre de la voiture.",
    }, market_profile=profile)
    demand_components = {item["canonical"] for item in demand["required_components"]}
    checks.append({
        "id": "PROFILED_COMPOSITIONAL_DEMAND_READY",
        "blocking": not {"RAMP", "FOLDABLE", "NON_SLIP", "LARGE_DOG", "TRUNK", "CAR"}.issubset(demand_components),
        "details": {"components": sorted(demand_components), "status": demand["configuration_status"]},
    })

    listing = build_listing_configuration({
        "content": {
            "itemId": "smoke-listing",
            "title": "Rampe pliable antidérapante pour grand chien coffre voiture",
            "categories": [{"categoryName": "Accessoires de transport chien"}],
        },
        "provenance": {
            "listing_id": "smoke-listing",
            "source_record_id": "smoke-listing-source",
            "origin_queries": ["rampe voiture chien"],
        },
    }, market_profile=profile)
    comparison = compare_demand_to_listing(demand, listing)
    checks.append({
        "id": "PROFILED_SAME_LISTING_COMPARISON_READY",
        "blocking": comparison["comparison_status"] != COMPARISON_FULL_CONFIGURATION_VISIBLE,
        "details": {"comparison_status": comparison["comparison_status"], "same_listing_rule": comparison["same_listing_rule"]},
    })
    return checks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot-config", type=Path, default=ROOT / "pilot_dog_car_travel_5_seeds.json")
    parser.add_argument("--market-profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "second_market_pilot" / "FR_DOG_CAR_TRAVEL_ACCESSORIES")
    args = parser.parse_args(argv)

    pilot = load_pilot(args.pilot_config)
    checks: list[dict[str, object]] = []
    try:
        profile = load_market_profile(args.market_profile)
    except MarketProfileError as exc:
        profile = None
        checks.append({"id": "MARKET_PROFILE_VALID", "blocking": True, "details": {"error": str(exc)}})

    if profile is not None:
        checks.extend([
            {"id": "MARKET_PROFILE_VALID", "blocking": False, "details": {"fingerprint": profile.fingerprint}},
            {"id": "PROFILE_MARKET_ID_MATCH", "blocking": profile.market_id != pilot.market_id},
            {"id": "PROFILE_SEEDS_MATCH", "blocking": tuple(profile.seed_topics) != tuple(pilot.seed_topics)},
            {"id": "PROFILE_GEO_MATCH", "blocking": profile.geo != pilot.geo or profile.territory != pilot.territory},
            {"id": "PROFILE_SOURCE_FAMILIES_COMPLETE", "blocking": set(profile.source_families) != {"SEARCH_TREND", "MARKETPLACE_COMMERCE", "COMMUNITY_CONVERSATION"}},
            {"id": "PROFILE_MARKETPLACE_CROSS_SECTIONAL", "blocking": profile.marketplace_temporal_mode != "CROSS_SECTIONAL_ONLY"},
            {"id": "PROFILE_COMPONENT_RULES_PRESENT", "blocking": not bool(profile.component_rules)},
            {"id": "PROFILE_COMMUNITY_RULES_PRESENT", "blocking": not bool(profile.signal_rules)},
        ])
        checks.extend(_smoke_profile(profile))

    # The original first-market runner intentionally stays frozen/hard-coded.
    # That is a regression-safety feature, not a blocker for the profiled path.
    legacy_text = (ROOT / "run_first_real_discovery.py").read_text(encoding="utf-8")
    checks.append({
        "id": "LEGACY_FIRST_MARKET_RUNNER_ISOLATED",
        "blocking": False,
        "details": {"legacy_market_constant_present": 'MARKET_ID = "FR_HOME_ORGANIZATION_SMALL_SPACES"' in legacy_text},
    })

    blockers = [str(item["id"]) for item in checks if item.get("blocking")]
    profile_ref = None if profile is None else {
        "profile_id": profile.profile_id,
        "profile_version": profile.profile_version,
        "sha256": profile.fingerprint,
        "path": str(args.market_profile.resolve().relative_to(ROOT)),
    }
    result = {
        "schema_version": 2,
        "market_id": pilot.market_id,
        "pilot_config": str(args.pilot_config.resolve().relative_to(ROOT)),
        "pilot_config_sha256": sha(args.pilot_config),
        "market_profile": profile_ref,
        "network_used": False,
        "credential_access": False,
        "data_modified": False,
        "checks": checks,
        "blocking_reasons": blockers,
        "status": "GO_PROFILE_READY_FOR_COLLECTION" if not blockers else "NO_GO_PROFILE_INVALID",
        "next_action": (
            "Proceed only to authorized isolated collection for this market, then use the profile-aware demand/compositional path."
            if not blockers else
            "Fix the declarative profile or its local adapters without modifying the frozen first-market baseline."
        ),
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "SECOND_MARKET_GENERALIZATION_PREFLIGHT.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        "# Second Market Generalization Preflight",
        "",
        f"- Market: `{pilot.market_id}`",
        f"- Status: **{result['status']}**",
        "- Network used: **NO**",
        "- Credential access: **NO**",
        "- Real data modified: **NO**",
        "",
        "## Declarative profile",
        "",
    ]
    if profile_ref:
        lines += [
            f"- Profile: `{profile_ref['profile_id']}` v`{profile_ref['profile_version']}`",
            f"- Fingerprint: `{profile_ref['sha256']}`",
            f"- Components: **{len(profile.component_rules)}**",
            f"- Relations: **{len(profile.relation_rules)}**",
            f"- Community signal rules: **{len(profile.signal_rules)}**",
        ]
    lines += ["", "## Blocking checks"]
    lines += [f"- `{item}`" for item in blockers] or ["- None"]
    lines += [
        "",
        "## Decision",
        "",
        result["next_action"],
        "",
        "The frozen first-market runner remains unchanged. This preflight is not a market verdict and creates no Evidence, Decision, OpportunityCandidate, TEST_READY dossier, experiment, or commercial status.",
    ]
    (args.output_dir / "SECOND_MARKET_GENERALIZATION_AUDIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "blocking_reasons": blockers}, ensure_ascii=False))
    return 2 if blockers else 0


if __name__ == "__main__":
    raise SystemExit(main())
