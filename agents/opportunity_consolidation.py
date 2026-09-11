"""Opportunity Consolidation (Chapter 10).

The chain already detects, qualifies, researches and maintains knowledge
states. What was missing: none of that epistemic work ever reached the
opportunity. Audited before writing this module -- `opportunities.json`
carries `problem`, `evidence`, `scores`, `business_analysis` and
`investigation_plan`, but has no `claims`, no `knowledge_states`, no
`research`. Chapters 8 and 9 were producing knowledge the opportunity
never saw.

This module closes that gap. It creates NO new opportunity model: it
consolidates onto the existing one.

    opportunity + knowledge states + research findings
                        |
                        v
            consolidated opportunity
    (claims, independent families, conflicts, diagnostics, provenance)

CONSOLIDATION IS NOT AMPLIFICATION. Nothing here makes an opportunity
more certain than its evidence allows. The module counts, groups, traces
and explains -- it never concludes.

THE TWO VOCABULARIES, kept apart on purpose (P2 raised by the 9.5 audit):

    experiment_validation.REFUTED  = status of a VALIDATION QUESTION
    evidence_update.REFUTED        = KNOWLEDGE STATE about a claim

Same string, different things. They are never compared by equality here;
`KNOWLEDGE_TO_QUESTION_STATUS` maps one onto the other explicitly, and
the mapping refuses the dangerous shortcut: a claim we simply failed to
support stays UNVERIFIED, never REFUTED.

And the operational status of an opportunity is not its epistemic state:
an opportunity can be worth investigating precisely BECAUSE its knowledge
is UNKNOWN.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from agents.evidence_update import (
    CONFLICTING_EVIDENCE,
    independent_families,
    NO_ADMISSIBLE_EVIDENCE,
    NO_EVIDENCE,
    REFUTED,
    SUPPORTED,
    UNKNOWN,
)
from agents.experiment_validation import INCONCLUSIVE, UNVERIFIED
from agents.experiment_validation import REFUTED as QUESTION_REFUTED
from agents.experiment_validation import VERIFIED as QUESTION_VERIFIED

# Knowledge state -> validation question status. Written out rather than
# assumed: the two vocabularies share strings but not meanings.
KNOWLEDGE_TO_QUESTION_STATUS = {
    SUPPORTED: QUESTION_VERIFIED,
    REFUTED: QUESTION_REFUTED,
    UNKNOWN: UNVERIFIED,   # never REFUTED -- not finding is not disproving
}

# Operational statuses, reusing the project's existing vocabulary.
A_INVESTIGUER = "A_INVESTIGUER"
A_SURVEILLER = "A_SURVEILLER"

# Diagnostics: existing ones are reused, none are duplicated.
INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
INDEPENDENT_SUPPORT = "INDEPENDENT_SUPPORT"
SOURCE_DUPLICATION = "SOURCE_DUPLICATION"
NO_RESEARCH_PERFORMED = "NO_RESEARCH_PERFORMED"
UNASSESSABLE_COMPARISON = "UNASSESSABLE_COMPARISON"


@dataclass
class ConsolidatedClaim:
    """One validation question, plus everything the system learned about it."""
    question_id: str
    question: str
    claim_topic: Optional[str]
    knowledge_state: str
    question_status: str
    supporting_sources: List[dict] = field(default_factory=list)
    refuting_sources: List[dict] = field(default_factory=list)
    independent_supporting: int = 0
    independent_refuting: int = 0
    diagnostics: List[str] = field(default_factory=list)
    reason: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "question": self.question,
            "claim_topic": self.claim_topic,
            "knowledge_state": self.knowledge_state,
            "question_status": self.question_status,
            "supporting_sources": self.supporting_sources,
            "refuting_sources": self.refuting_sources,
            "independent_supporting": self.independent_supporting,
            "independent_refuting": self.independent_refuting,
            "diagnostics": self.diagnostics,
            "reason": self.reason,
        }


@dataclass
class ConsolidatedOpportunity:
    opportunity_id: str
    problem: dict
    claims: List[ConsolidatedClaim]
    sources: List[dict]
    source_families: Dict[str, List[str]]
    independent_family_count: int
    knowledge_summary: Dict[str, int]
    diagnostics: List[str]
    operational_status: str
    epistemic_state: str
    consolidated_at: str
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "opportunity_id": self.opportunity_id,
            "problem": self.problem,
            "claims": [c.to_dict() for c in self.claims],
            "sources": self.sources,
            "source_families": self.source_families,
            "independent_family_count": self.independent_family_count,
            "knowledge_summary": self.knowledge_summary,
            "diagnostics": self.diagnostics,
            "operational_status": self.operational_status,
            "epistemic_state": self.epistemic_state,
            "consolidated_at": self.consolidated_at,
            "notes": self.notes,
        }


def _as_dict(value):
    return value.to_dict() if hasattr(value, "to_dict") else value


def _source_entry(item: dict, role: str) -> dict:
    """Keep the full provenance of every source. A source reduced to a count
    cannot be audited, and `evidence_count = 7` is not traceability."""
    return {
        "url": item.get("url") or "",
        "title": item.get("title") or "",
        "excerpt": (item.get("excerpt") or "")[:240],
        "date": item.get("publication_date") or item.get("date"),
        "source_type": item.get("source_type") or item.get("platform") or "",
        "role": role,
    }


def _families_for(sources: List[dict]) -> Dict[str, str]:
    """Independence at the right granularity, via Chapter 9's own function.

    The first version here called build_source_families() directly and
    merged two paraphrases from two DIFFERENT sites into one family --
    reintroducing, one layer higher, the exact granularity bug Chapter 9
    had already diagnosed and fixed: text-similarity is meaningful for
    whole articles, destructive for one-sentence excerpts. There is one
    independence notion for findings, and it lives in evidence_update.
    """
    return independent_families([
        {
            "url": source.get("url") or "item:{}".format(index),
            "excerpt": source.get("excerpt", ""),
        }
        for index, source in enumerate(sources)
    ])


def _consolidate_claim(question: dict, update: Optional[dict]) -> ConsolidatedClaim:
    question_id = question.get("id") or question.get("question_id") or ""
    topic = question.get("related_unknown") or question.get("related_hypothesis")

    if update is None:
        return ConsolidatedClaim(
            question_id=question_id, question=question.get("question", ""),
            claim_topic=topic, knowledge_state=UNKNOWN,
            question_status=UNVERIFIED,
            diagnostics=[NO_RESEARCH_PERFORMED],
            reason="Aucune recherche n'a ete menee sur cette question.",
        )

    state = update.get("new_state", UNKNOWN)
    admitted = update.get("admitted_findings") or []
    supporting = [_source_entry(f, "supports") for f in admitted if f.get("stance") == "supports"]
    refuting = [_source_entry(f, "refutes") for f in admitted if f.get("stance") == "refutes"]

    diagnostics = []
    reason = update.get("reason")
    if reason == CONFLICTING_EVIDENCE:
        diagnostics.append(CONFLICTING_EVIDENCE)
    elif reason in (NO_EVIDENCE, NO_ADMISSIBLE_EVIDENCE):
        diagnostics.append(INSUFFICIENT_EVIDENCE)
    if state == SUPPORTED:
        diagnostics.append(INDEPENDENT_SUPPORT)
    if len(admitted) > update.get("independent_supporting_sources", 0) + \
            update.get("independent_refuting_sources", 0):
        diagnostics.append(SOURCE_DUPLICATION)
    if any("DIAGNOSTIC" in note for note in update.get("notes") or []):
        diagnostics.append(UNASSESSABLE_COMPARISON)

    return ConsolidatedClaim(
        question_id=question_id, question=question.get("question", ""),
        claim_topic=topic, knowledge_state=state,
        # never a string comparison between the two vocabularies
        question_status=KNOWLEDGE_TO_QUESTION_STATUS.get(state, UNVERIFIED),
        supporting_sources=supporting, refuting_sources=refuting,
        independent_supporting=update.get("independent_supporting_sources", 0),
        independent_refuting=update.get("independent_refuting_sources", 0),
        diagnostics=diagnostics, reason=reason,
    )


def _epistemic_state(claims: List[ConsolidatedClaim]) -> str:
    """The opportunity's overall epistemic state.

    Conservative: one conflict or one refutation anywhere prevents calling
    the whole thing SUPPORTED, and a majority of supports never outvotes a
    refutation.
    """
    states = {c.knowledge_state for c in claims}
    if any(CONFLICTING_EVIDENCE in c.diagnostics for c in claims):
        return UNKNOWN
    if REFUTED in states:
        return UNKNOWN if SUPPORTED in states else REFUTED
    if states == {SUPPORTED}:
        return SUPPORTED
    return UNKNOWN


def _operational_status(claims: List[ConsolidatedClaim], epistemic: str) -> str:
    """Operational status is NOT the epistemic state.

    An opportunity whose knowledge is UNKNOWN is precisely the one worth
    investigating -- ignorance is a reason to look, not a reason to drop.
    """
    if any(CONFLICTING_EVIDENCE in c.diagnostics for c in claims):
        return A_INVESTIGUER
    if any(c.knowledge_state == REFUTED for c in claims):
        return A_INVESTIGUER   # a refutation deserves human eyes, never silent rejection
    if any(c.knowledge_state == UNKNOWN for c in claims):
        return A_INVESTIGUER
    return A_SURVEILLER


def consolidate(opportunity: dict, knowledge_updates=None,
                 investigation_plan=None) -> ConsolidatedOpportunity:
    """Gather everything known about one opportunity into a traceable object.

    `knowledge_updates` maps question_id -> EvidenceUpdate (or its dict).
    Missing entries are honest gaps, not failures: the claim is simply
    reported as never researched.
    """
    plan = investigation_plan or opportunity.get("investigation_plan") or {}
    plan = _as_dict(plan)
    updates = {k: _as_dict(v) for k, v in (knowledge_updates or {}).items()}

    claims = [_consolidate_claim(q, updates.get(q.get("id")))
              for q in plan.get("questions") or []]

    # Every source behind every claim, provenance intact.
    sources: List[dict] = []
    for claim in claims:
        sources.extend(claim.supporting_sources)
        sources.extend(claim.refuting_sources)

    families_map = _families_for(sources)
    grouped: Dict[str, List[str]] = defaultdict(list)
    for url, family in families_map.items():
        grouped[family].append(url)

    for claim in claims:
        claim_urls = [s["url"] for s in claim.supporting_sources + claim.refuting_sources]
        distinct = {families_map.get(u, u) for u in claim_urls}
        if len(claim_urls) > len(distinct) and SOURCE_DUPLICATION not in claim.diagnostics:
            claim.diagnostics.append(SOURCE_DUPLICATION)

    summary = {UNKNOWN: 0, SUPPORTED: 0, REFUTED: 0}
    for claim in claims:
        summary[claim.knowledge_state] = summary.get(claim.knowledge_state, 0) + 1

    diagnostics = sorted({d for claim in claims for d in claim.diagnostics})
    epistemic = _epistemic_state(claims)

    notes = []
    if not claims:
        notes.append("Aucune question de validation : rien a consolider sur le plan epistemique.")
    if summary.get(UNKNOWN) and not summary.get(SUPPORTED):
        notes.append(
            "Aucun claim n'est etabli. C'est un etat normal : le systeme sait ce qu'il "
            "ignore et ce qu'il faudrait chercher, il n'invente pas de certitude."
        )

    return ConsolidatedOpportunity(
        opportunity_id=opportunity.get("id", "unknown"),
        problem=opportunity.get("problem", {}),
        claims=claims,
        sources=sources,
        source_families={k: sorted(v) for k, v in grouped.items()},
        independent_family_count=len(grouped),
        knowledge_summary=summary,
        diagnostics=diagnostics,
        operational_status=_operational_status(claims, epistemic),
        epistemic_state=epistemic,
        consolidated_at=datetime.now(timezone.utc).isoformat(),
        notes=notes,
    )


def render(consolidated) -> str:
    c = consolidated.to_dict() if isinstance(consolidated, ConsolidatedOpportunity) else consolidated
    out = ["=" * 60, " OPPORTUNITY CONSOLIDATION", "=" * 60, "",
           "OPPORTUNITY", c["opportunity_id"], "",
           "PROBLEME", c["problem"].get("statement") or "(non formule)", ""]

    out += ["ETAT EPISTEMIQUE", c["epistemic_state"],
            "", "STATUT OPERATIONNEL", c["operational_status"],
            "  (un etat de connaissance INCONNU est une raison d'investiguer,",
            "   pas une raison d'abandonner)", ""]

    out += ["CLAIMS", "-" * 40]
    for claim in c["claims"]:
        out.append("{} [{}] {}".format(claim["question_id"], claim["knowledge_state"],
                                        claim["question"][:70]))
        out.append("   statut de question : {}".format(claim["question_status"]))
        out.append("   soutenant : {} source(s), {} independante(s)".format(
            len(claim["supporting_sources"]), claim["independent_supporting"]))
        out.append("   refutant  : {} source(s), {} independante(s)".format(
            len(claim["refuting_sources"]), claim["independent_refuting"]))
        if claim["diagnostics"]:
            out.append("   diagnostics : {}".format(", ".join(claim["diagnostics"])))
        for source in (claim["supporting_sources"] + claim["refuting_sources"])[:3]:
            out.append("   - [{}] {} ({})".format(source["role"], source["title"][:45] or source["url"][:45],
                                                   source["source_type"]))
            out.append("     {}".format(source["url"][:70]))
    out.append("")

    out += ["FAMILLES DE SOURCES", "-" * 40,
            "{} source(s) -> {} famille(s) independante(s)".format(
                len(c["sources"]), c["independent_family_count"])]
    for family, urls in c["source_families"].items():
        if len(urls) > 1:
            out.append("  {} regroupe {} URLs (non independantes)".format(family, len(urls)))
    out.append("")

    out += ["SYNTHESE", "-" * 40,
            "  SUPPORTED : {}".format(c["knowledge_summary"].get(SUPPORTED, 0)),
            "  UNKNOWN   : {}".format(c["knowledge_summary"].get(UNKNOWN, 0)),
            "  REFUTED   : {}".format(c["knowledge_summary"].get(REFUTED, 0)), ""]

    if c["diagnostics"]:
        out += ["DIAGNOSTICS", "-" * 40] + ["  - " + d for d in c["diagnostics"]] + [""]
    if c["notes"]:
        out += ["NOTES", "-" * 40] + ["  " + n for n in c["notes"]]
    return "\n".join(out)
