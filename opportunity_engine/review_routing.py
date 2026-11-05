"""Deterministic routing from validated semantic descriptors.

This layer does not rewrite historical triage tiers. It adds a routing overlay
that decides investigation priority only.
"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any


class ReviewRoutingError(ValueError):
    pass


ROUTES = {
    "DEPRIORITIZE_SOURCE_COUNTEREVIDENCE",
    "DEPRIORITIZE_LOCAL_CONTEXT",
    "KEEP_INVESTIGABLE",
    "INVESTIGATE_WITH_COUNTEREVIDENCE",
    "NO_CHANGE",
    "HOLD_INSUFFICIENT_CONTEXT",
}


def _stable_id(candidate_id: str, route: str, descriptors: list[dict[str, Any]]) -> str:
    raw = json.dumps([candidate_id, route, descriptors], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "route_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _descriptor_map(review: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for descriptor in review.get("descriptors", []):
        out.setdefault(descriptor["descriptor_type"], []).append(descriptor)
    return out


def route_candidate(candidate: dict[str, Any], review: dict[str, Any]) -> dict[str, Any]:
    if candidate.get("candidate_id") != review.get("candidate_id"):
        raise ReviewRoutingError("candidate/review mismatch")
    if review.get("outcome") == "INSUFFICIENT_CONTEXT":
        route = "HOLD_INSUFFICIENT_CONTEXT"
        reasons = ["semantic review declared insufficient context"]
    elif review.get("outcome") == "NO_RELEVANT_DESCRIPTOR":
        route = "NO_CHANGE"
        reasons = ["no routing-relevant semantic descriptor proposed"]
    else:
        grouped = _descriptor_map(review)
        strong = [d for d in grouped.get("SOURCE_SELF_COUNTEREVIDENCE", []) if d.get("strength") == "STRONG"]
        moderate = [d for d in grouped.get("SOURCE_SELF_COUNTEREVIDENCE", []) if d.get("strength") == "MODERATE"]
        local = bool(grouped.get("LOCAL_CONTEXT_REQUEST"))
        support = candidate.get("demand_support_descriptors", {})
        def present(name: str) -> bool:
            value = support.get("explicit_" + name, support.get(name))
            if isinstance(value, dict):
                return bool(value.get("present"))
            return bool(value)
        explicit_frustration_or_action = any(present(name) for name in ("purchase_intent", "frustration", "workaround"))
        explicit_unmet = present("unmet_request")
        if strong:
            route = "DEPRIORITIZE_SOURCE_COUNTEREVIDENCE"
            reasons = ["source-bound review found STRONG source self-counterevidence"]
        elif moderate:
            route = "INVESTIGATE_WITH_COUNTEREVIDENCE"
            reasons = ["source-bound review found MODERATE source self-counterevidence"]
        elif local and explicit_frustration_or_action:
            route = "KEEP_INVESTIGABLE"
            reasons = ["local context coexists with explicit frustration, purchase intent, or workaround"]
        elif local:
            route = "DEPRIORITIZE_LOCAL_CONTEXT"
            reasons = [
                "source-bound semantic review identifies a local-context request; an unmet marker alone is not treated as market-wide unmet demand"
                if explicit_unmet else
                "local-context request has no explicit frustration, purchase intent, or workaround"
            ]
        else:
            route = "NO_CHANGE"
            reasons = ["semantic review does not trigger a routing rule"]
    descriptors = copy.deepcopy(review.get("descriptors", []))
    return {
        "routing_id": _stable_id(candidate["candidate_id"], route, descriptors),
        "candidate_id": candidate["candidate_id"],
        "historical_tier": candidate.get("tier"),
        "route": route,
        "reasons": reasons,
        "review_id": review["review_id"],
        "descriptors": descriptors,
        "epistemic_effect": "NONE",
        "business_effect": "NONE",
    }


def build_routing_overlay(triage: dict[str, Any], review_bundle: dict[str, Any]) -> dict[str, Any]:
    candidates = {c["candidate_id"]: c for c in triage.get("canonical_candidates", [])}
    reviews = {r["candidate_id"]: r for r in review_bundle.get("reviews", [])}
    routes = []
    for candidate_id in sorted(candidates):
        review = reviews.get(candidate_id)
        if review is None:
            continue
        routes.append(route_candidate(candidates[candidate_id], review))
    return {
        "schema_version": 1,
        "artifact_type": "MODEL_REVIEW_ROUTING_OVERLAY",
        "authority": "OPERATIONAL_ROUTING_ONLY",
        "source_triage_method_version": triage.get("triage_method_version"),
        "source_review_schema_version": review_bundle.get("schema_version"),
        "routes": routes,
        "counts": {
            route: sum(1 for item in routes if item["route"] == route)
            for route in sorted(ROUTES)
        },
        "boundaries": {
            "historical_tiers_modified": False,
            "kernel_modified": False,
            "evidence_created": 0,
            "decisions_created": 0,
            "opportunities_created": 0,
        },
    }
