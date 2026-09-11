"""Question-driven research adapter for the cognitive kernel."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .kernel import CognitiveKernel, KernelError


@dataclass
class ResearchResult:
    question_id: str
    claim_id: str
    observations: list[str] = field(default_factory=list)
    candidate_evidences: list[str] = field(default_factory=list)
    stopped_because: str = "NO_RESULTS"
    iterations: int = 0


def run_research(kernel: CognitiveKernel, question_id: str, claim_id: str,
                 search_fn: Callable[[dict], list[dict]],
                 propose_evidence: Callable[[dict, dict], list[dict]],
                 *, max_results: int = 10, max_iterations: int = 1) -> ResearchResult:
    """Collect bounded Observations and create candidate Evidence only.

    search_fn receives the Question research plan and returns documents with
    locator, content and optional source/provenance fields. propose_evidence
    receives the Claim and each stored Observation and returns proposals with
    excerpt, context and stance. Neither callback can create a Decision.
    """
    question = kernel.get("questions", question_id)
    claim = kernel.get("claims", claim_id)
    if question["lifecycle_state"] != "OPEN":
        raise KernelError("research requires an open question")
    if claim_id not in question["claim_ids"] and claim.get("question_id") != question_id:
        raise KernelError("question does not target claim")
    plan = question.get("plan") or {}
    budget = min(max_results, plan.get("max_results", max_results))
    iterations = min(max_iterations, plan.get("max_iterations", max_iterations))
    if budget < 1 or iterations < 1:
        raise KernelError("research budget must be positive")

    result = ResearchResult(question_id=question_id, claim_id=claim_id)
    documents = search_fn(plan)[:budget]
    result.iterations = 1
    if not documents:
        result.stopped_because = "NO_RESULTS"
        return result

    for document in documents:
        locator = document.get("locator") or document.get("url")
        content = document.get("content") or document.get("text")
        if not locator or not content:
            continue
        source = kernel.register_source(
            locator, publisher=document.get("publisher"), origin=document.get("origin"),
            platform=document.get("platform"), primary_authenticated=bool(
                document.get("primary_authenticated")
            ), created_by="research",
        )
        observation = kernel.register_observation(
            content, source["id"], provenance=document.get("provenance"),
            published_at=document.get("published_at"), created_by="research",
        )
        result.observations.append(observation["id"])
        for proposal in propose_evidence(claim, observation):
            candidate = kernel.candidate_evidence(
                claim_id, observation["id"], proposal.get("excerpt", ""),
                proposal.get("context", ""), proposal.get("stance", ""),
                proposed_by=proposal.get("proposed_by", "research_proposal"),
            )
            result.candidate_evidences.append(candidate["id"])
    result.stopped_because = (
        "RESULT_BUDGET_REACHED" if len(documents) >= budget else "RESULTS_EXHAUSTED"
    )
    return result
