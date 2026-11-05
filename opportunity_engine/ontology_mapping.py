"""Phase 4.4.4 Stage B: ontology mapping of already-detected demand."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .demand_boundary import DemandBoundaryProposal

MAPPING_MAPPED = "MAPPED"
MAPPING_PARTIALLY_MAPPED = "PARTIALLY_MAPPED"
MAPPING_UNMAPPED = "UNMAPPED"
MAPPING_STATUSES = (
    MAPPING_MAPPED,
    MAPPING_PARTIALLY_MAPPED,
    MAPPING_UNMAPPED,
)


class OntologyMappingError(ValueError):
    pass


@dataclass(frozen=True)
class OntologyDefinition:
    ontology_id: str
    components: tuple[str, ...]
    relations: tuple[str, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.ontology_id, str) or not self.ontology_id:
            raise OntologyMappingError("ontology_id must be non-empty")
        if len(set(self.components)) != len(self.components):
            raise OntologyMappingError("duplicate ontology component")
        if len(set(self.relations)) != len(self.relations):
            raise OntologyMappingError("duplicate ontology relation")


@dataclass(frozen=True)
class OntologyMappingProposal:
    proposed_components: tuple[str, ...]
    proposed_relations: tuple[str, ...]
    mapping_rationale: str

    def __post_init__(self) -> None:
        if len(set(self.proposed_components)) != len(self.proposed_components):
            raise OntologyMappingError("duplicate proposed component")
        if len(set(self.proposed_relations)) != len(self.proposed_relations):
            raise OntologyMappingError("duplicate proposed relation")
        if not isinstance(self.mapping_rationale, str) or not self.mapping_rationale:
            raise OntologyMappingError("mapping_rationale must be non-empty")

    def as_dict(self) -> dict[str, Any]:
        return {
            "proposed_components": list(self.proposed_components),
            "proposed_relations": list(self.proposed_relations),
            "mapping_rationale": self.mapping_rationale,
        }


@dataclass(frozen=True)
class OntologyMappingResult:
    mapping_status: str
    mapping: OntologyMappingProposal | None
    unmapped_rationale: str | None = None

    def __post_init__(self) -> None:
        if self.mapping_status not in MAPPING_STATUSES:
            raise OntologyMappingError("unsupported mapping_status")
        if self.mapping_status == MAPPING_UNMAPPED:
            if self.mapping is not None:
                raise OntologyMappingError("UNMAPPED cannot contain mapping")
            if not isinstance(self.unmapped_rationale, str) or not self.unmapped_rationale:
                raise OntologyMappingError("UNMAPPED requires rationale")
        else:
            if self.mapping is None:
                raise OntologyMappingError("mapped status requires mapping")
            if self.unmapped_rationale is not None:
                raise OntologyMappingError("mapped status cannot contain unmapped_rationale")

    @classmethod
    def unmapped(cls, rationale: str) -> "OntologyMappingResult":
        return cls(
            mapping_status=MAPPING_UNMAPPED,
            mapping=None,
            unmapped_rationale=rationale,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "mapping_status": self.mapping_status,
            "mapping": self.mapping.as_dict() if self.mapping is not None else None,
            "unmapped_rationale": self.unmapped_rationale,
        }


def validate_mapping_against_ontology(
    result: OntologyMappingResult,
    ontology: OntologyDefinition,
) -> tuple[bool, tuple[str, ...]]:
    if result.mapping_status == MAPPING_UNMAPPED:
        return True, ()

    assert result.mapping is not None
    failures: list[str] = []
    allowed_components = set(ontology.components)
    allowed_relations = set(ontology.relations)

    unsupported_components = [
        value
        for value in result.mapping.proposed_components
        if value not in allowed_components
    ]
    unsupported_relations = [
        value
        for value in result.mapping.proposed_relations
        if value not in allowed_relations
    ]
    if unsupported_components:
        failures.append("UNSUPPORTED_COMPONENT")
    if unsupported_relations:
        failures.append("UNSUPPORTED_RELATION")
    return not failures, tuple(failures)


def mapping_input(
    proposal: DemandBoundaryProposal,
    observation_text: str,
    ontology: OntologyDefinition,
) -> dict[str, Any]:
    return {
        "stage_a_proposal": proposal.as_dict(),
        "observation_text": observation_text,
        "ontology": {
            "ontology_id": ontology.ontology_id,
            "components": list(ontology.components),
            "relations": list(ontology.relations),
        },
    }
