"""Source-bound semantic review contracts.

The model-review layer may propose semantic descriptors from one already-stored
source observation. It has no authority to mutate Kernel knowledge state,
change triage tiers, create Evidence/Decisions, or create business objects.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from cognitive_kernel import CognitiveKernel


MODEL_REVIEW_SCHEMA_VERSION = 1
DESCRIPTOR_TYPES = {"SOURCE_SELF_COUNTEREVIDENCE", "LOCAL_CONTEXT_REQUEST"}
COUNTEREVIDENCE_STRENGTHS = {"STRONG", "MODERATE"}
REVIEW_OUTCOMES = {"DESCRIPTORS_PROPOSED", "NO_RELEVANT_DESCRIPTOR", "INSUFFICIENT_CONTEXT"}


class ModelReviewError(ValueError):
    pass


def _stable_id(prefix: str, payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{prefix}_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:24]}"


def make_review_record(*, candidate_id: str, source_record_id: str, observation_id: str,
                       outcome: str, descriptors: list[dict[str, Any]], reviewer: dict[str, Any],
                       limitations: list[str] | None = None) -> dict[str, Any]:
    if outcome not in REVIEW_OUTCOMES:
        raise ModelReviewError("unknown model-review outcome")
    payload = {
        "candidate_id": candidate_id,
        "source_record_id": source_record_id,
        "observation_id": observation_id,
        "outcome": outcome,
        "descriptors": copy.deepcopy(descriptors),
        "reviewer": copy.deepcopy(reviewer),
        "limitations": list(limitations or []),
    }
    payload["review_id"] = _stable_id("mrev", payload)
    return payload


def validate_review_record(record: dict[str, Any], *, kernel: CognitiveKernel,
                           allowed_candidate_ids: set[str] | None = None) -> dict[str, Any]:
    required = {"review_id", "candidate_id", "source_record_id", "observation_id", "outcome", "descriptors", "reviewer"}
    missing = required - set(record)
    if missing:
        raise ModelReviewError("model review missing: " + ", ".join(sorted(missing)))
    if record["outcome"] not in REVIEW_OUTCOMES:
        raise ModelReviewError("unknown model-review outcome")
    if allowed_candidate_ids is not None and record["candidate_id"] not in allowed_candidate_ids:
        raise ModelReviewError("review references unknown candidate")
    observation = kernel.get("observations", record["observation_id"])
    source = kernel.get("sources", observation["source_id"])
    provenance = observation.get("provenance", {})
    observed_source_record_id = provenance.get("source_record_id")
    # Some imports attach source_record_id to the Source provenance rather than Observation.
    if observed_source_record_id is None:
        observed_source_record_id = source.get("provenance", {}).get("source_record_id")
    if observed_source_record_id is not None and observed_source_record_id != record["source_record_id"]:
        raise ModelReviewError("source_record_id does not match the reviewed observation")
    if not isinstance(record["reviewer"], dict) or record["reviewer"].get("authority") != "SEMANTIC_PROPOSAL_ONLY":
        raise ModelReviewError("reviewer authority must be SEMANTIC_PROPOSAL_ONLY")

    descriptors = record["descriptors"]
    if not isinstance(descriptors, list):
        raise ModelReviewError("descriptors must be a list")
    if record["outcome"] == "DESCRIPTORS_PROPOSED" and not descriptors:
        raise ModelReviewError("DESCRIPTORS_PROPOSED requires descriptors")
    if record["outcome"] != "DESCRIPTORS_PROPOSED" and descriptors:
        raise ModelReviewError("non-proposal outcomes cannot carry descriptors")

    for descriptor in descriptors:
        dtype = descriptor.get("descriptor_type")
        if dtype not in DESCRIPTOR_TYPES:
            raise ModelReviewError("unknown descriptor type")
        excerpt = descriptor.get("source_excerpt")
        rationale = descriptor.get("rationale")
        if not isinstance(excerpt, str) or not excerpt.strip() or excerpt not in observation["captured_content"]:
            raise ModelReviewError("descriptor source_excerpt must be verbatim in the reviewed observation")
        if not isinstance(rationale, str) or not rationale.strip():
            raise ModelReviewError("descriptor rationale is required")
        if descriptor.get("source_record_id") != record["source_record_id"] or descriptor.get("observation_id") != record["observation_id"]:
            raise ModelReviewError("descriptor must remain source-bound to its review record")
        if dtype == "SOURCE_SELF_COUNTEREVIDENCE":
            if descriptor.get("strength") not in COUNTEREVIDENCE_STRENGTHS:
                raise ModelReviewError("source counterevidence requires STRONG or MODERATE strength")
        elif "strength" in descriptor and descriptor.get("strength") is not None:
            raise ModelReviewError("LOCAL_CONTEXT_REQUEST does not use a strength field")
        forbidden = {"knowledge_state", "tier", "decision", "evidence_id", "opportunity_id"}
        if forbidden & set(descriptor):
            raise ModelReviewError("semantic descriptors cannot contain epistemic or business authority fields")
    return copy.deepcopy(record)


def validate_review_bundle(bundle: dict[str, Any], *, kernel: CognitiveKernel,
                           allowed_candidate_ids: set[str] | None = None) -> dict[str, Any]:
    if bundle.get("schema_version") != MODEL_REVIEW_SCHEMA_VERSION:
        raise ModelReviewError("unsupported model-review schema")
    if bundle.get("authority") != "SEMANTIC_PROPOSAL_ONLY":
        raise ModelReviewError("bundle authority must be SEMANTIC_PROPOSAL_ONLY")
    if bundle.get("network_access") not in {"NOT_USED", "EXTERNAL_RESEARCH_SIDE_EFFECT_FREE"}:
        raise ModelReviewError("invalid network declaration")
    records = bundle.get("reviews")
    if not isinstance(records, list):
        raise ModelReviewError("reviews must be a list")
    seen = set()
    validated = []
    for record in records:
        checked = validate_review_record(record, kernel=kernel, allowed_candidate_ids=allowed_candidate_ids)
        if checked["candidate_id"] in seen:
            raise ModelReviewError("only one source-bound review record per candidate is allowed in this bundle")
        seen.add(checked["candidate_id"])
        validated.append(checked)
    result = copy.deepcopy(bundle)
    result["reviews"] = validated
    return result


def load_review_bundle(path: str | Path, *, kernel: CognitiveKernel,
                       allowed_candidate_ids: set[str] | None = None) -> dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return validate_review_bundle(payload, kernel=kernel, allowed_candidate_ids=allowed_candidate_ids)
