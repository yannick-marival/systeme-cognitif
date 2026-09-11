"""Explicit bridge from GapCandidates to atomic Kernel Questions and Claims."""
from __future__ import annotations

from cognitive_kernel import CognitiveKernel, KernelError

from .engine import OpportunityEngine


POLICIES = (
    ("observable_signal", "1", "PRIMARY_FACT", "bounded observation from an authenticated primary export"),
    ("recurrent_experience", "1", "GENERALIZED_CLAIM", "explicitly confirmed independent scoped experiences"),
)


def ensure_mvp_policies(kernel: CognitiveKernel):
    """Register the minimal application policies once, outside the Kernel code."""
    for policy_id, version, claim_type, rationale in POLICIES:
        try:
            kernel.get("policies", policy_id + ":" + version)
        except KernelError:
            kwargs = {"rationale": rationale}
            if policy_id == "recurrent_experience":
                kwargs["required_independent_units"] = 2
            kernel.register_policy(policy_id, version, claim_type, **kwargs)


def _scope(gap, role, subject):
    return {
        "subject": subject, "role": role, "gap_id": gap["id"],
        "period": gap["period"], "comparison_basis": gap.get("comparison_basis"),
        "limitations": gap["limitations"],
    }


def create_investigation(engine: OpportunityEngine, gap_id: str, *, subject: str):
    """Create narrow fact/hypothesis Claims without admitting any Evidence.

    The gap Claim is a narrow, generalized documentation claim—not a causal
    prediction. A stronger causal claim remains specialized and `UNKNOWN`
    until a domain-specific policy exists.
    """
    kernel = engine.kernel
    ensure_mvp_policies(kernel)
    gap = engine.get("gap_candidates", gap_id)
    definitions = [
        (
            "demand_signal",
            "An observable demand proxy for {subject} is present in the declared scope.",
            "PRIMARY_FACT", "observable_signal", "1",
            "What direct observation supports or refutes the mapped demand proxy?",
        ),
        (
            "supply_signal",
            "An observable supply proxy for {subject} is present in the declared scope.",
            "PRIMARY_FACT", "observable_signal", "1",
            "What direct observation supports or refutes the mapped supply proxy?",
        ),
        (
            "gap_hypothesis",
            "The declared {gap_type} indicators for {subject} recur in the declared scope.",
            "GENERALIZED_CLAIM", "recurrent_experience", "1",
            "What discriminating observation would confirm or constrain the proposed gap?",
        ),
    ]
    claims, role_to_question = [], {}
    for role, proposition, claim_type, policy_id, policy_version, objective in definitions:
        claim = kernel.create_claim(
            proposition.format(subject=subject, gap_type=gap["gap_type"]),
            _scope(gap, role, subject), claim_type, policy_id, policy_version,
            created_by="opportunity_application",
        )
        question = kernel.open_question(
            objective, reason="BUSINESS_GAP_CANDIDATE", claim_ids=[claim["id"]],
            plan={"gap_id": gap_id, "claim_role": role, "max_results": 10, "max_iterations": 1},
            created_by="opportunity_application",
        )
        claims.append(claim["id"])
        role_to_question[role] = question["id"]
    return engine.create_investigation(
        gap_id, list(role_to_question.values()), claims,
        claim_roles={role: claim_id for role, claim_id in zip(role_to_question, claims)},
    )
