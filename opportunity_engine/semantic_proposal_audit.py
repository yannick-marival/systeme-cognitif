"""Phase 4.3.2 deterministic proposal-grounding review audit.

Review-only layer. It never mutates provider output, validator output,
SemanticProposal, Evidence, Decision, Opportunity, or Kernel authority.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata
from typing import Any, Mapping

PROPOSAL_GROUNDING_AUDIT_VERSION = "1.0.0"

GROUNDING_PASS = "PASS"
GROUNDING_REVIEW = "REVIEW"
GROUNDING_NOT_APPLICABLE = "NOT_APPLICABLE"

_RELATION_STOPWORDS = {
    "ON", "IN", "AT", "TO", "FROM", "WITH", "WITHOUT", "THROUGH",
    "OF", "FOR", "BY", "NEAR", "UNDER", "OVER",
}

_CONCEPT_ALIASES: dict[str, tuple[str, ...]] = {
    "CAR": ("car", "voiture", "auto", "automobile", "vehicule"),
    "REAR": ("rear", "arriere", "arrieres"),
    "FRONT": ("front", "avant"),
    "SEAT": ("seat", "siege", "sieges", "banquette"),
    "BELT": ("belt", "ceinture", "ceintures", "sangle", "sangles", "harnais"),
    "SIDE": ("side", "cote", "lateral", "laterale", "laterales"),
    "DOOR": ("door", "doors", "porte", "portes", "portiere", "portieres"),
    "WINDOW": ("window", "windows", "vitre", "vitres", "fenetre", "fenetres"),
    "TRUNK": ("trunk", "boot", "coffre"),
    "RAMP": ("ramp", "rampe", "rampes"),
    "DOG": ("dog", "dogs", "chien", "chiens"),
    "CAT": ("cat", "cats", "chat", "chats"),
}


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    no_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", no_marks.lower()).strip()


def _label_concepts(label: str, *, relation: bool) -> tuple[str, ...]:
    parts = tuple(part for part in label.upper().split("_") if part)
    if relation:
        parts = tuple(part for part in parts if part not in _RELATION_STOPWORDS)
    return parts


def _concept_supported(concept: str, normalized_content: str) -> bool | None:
    aliases = _CONCEPT_ALIASES.get(concept)
    if aliases is None:
        return None
    tokens = set(normalized_content.split())
    return any(alias in tokens for alias in aliases)


@dataclass(frozen=True)
class ProposalGroundingAudit:
    audit_version: str
    status: str
    unsupported_components: tuple[str, ...]
    unsupported_relations: tuple[str, ...]
    unchecked_terms: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "audit_version": self.audit_version,
            "status": self.status,
            "unsupported_components": list(self.unsupported_components),
            "unsupported_relations": list(self.unsupported_relations),
            "unchecked_terms": list(self.unchecked_terms),
        }


def assess_proposal_grounding(
    content: str,
    proposal: Mapping[str, Any] | None,
) -> ProposalGroundingAudit:
    if not isinstance(content, str):
        raise TypeError("content must be a string")
    if proposal is None:
        return ProposalGroundingAudit(
            PROPOSAL_GROUNDING_AUDIT_VERSION,
            GROUNDING_NOT_APPLICABLE,
            (),
            (),
            (),
        )
    if not isinstance(proposal, Mapping):
        raise TypeError("proposal must be a mapping or None")

    normalized = _normalize(content)
    unsupported_components: list[str] = []
    unsupported_relations: list[str] = []
    unchecked: set[str] = set()

    def evaluate(label: str, *, relation: bool) -> tuple[bool, bool]:
        concepts = _label_concepts(label, relation=relation)
        known_results: list[bool] = []
        for concept in concepts:
            supported = _concept_supported(concept, normalized)
            if supported is None:
                unchecked.add(concept)
            else:
                known_results.append(supported)
        has_known = bool(known_results)
        fully_supported = has_known and all(known_results)
        return has_known, fully_supported

    components = proposal.get("proposed_components") or []
    relations = proposal.get("proposed_relations") or []

    if not isinstance(components, list) or not all(isinstance(x, str) for x in components):
        raise TypeError("proposed_components must be a list of strings")
    if not isinstance(relations, list) or not all(isinstance(x, str) for x in relations):
        raise TypeError("proposed_relations must be a list of strings")

    for label in components:
        has_known, supported = evaluate(label, relation=False)
        if has_known and not supported:
            unsupported_components.append(label)

    for label in relations:
        has_known, supported = evaluate(label, relation=True)
        if has_known and not supported:
            unsupported_relations.append(label)

    status = GROUNDING_REVIEW if unsupported_components or unsupported_relations else GROUNDING_PASS
    return ProposalGroundingAudit(
        PROPOSAL_GROUNDING_AUDIT_VERSION,
        status,
        tuple(unsupported_components),
        tuple(unsupported_relations),
        tuple(sorted(unchecked)),
    )
