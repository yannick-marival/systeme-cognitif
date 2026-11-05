"""Phase 4.4.4 decoupled Stage-A / Stage-B SHADOW pipeline."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .demand_boundary import (
    DECISION_NO_PROPOSAL,
    DECISION_PROPOSAL,
    DemandBoundaryError,
    DemandBoundaryProposal,
    DemandBoundaryRequest,
    DemandBoundaryResult,
    canonicalize_unique_verbatim,
)
from .ontology_mapping import (
    OntologyDefinition,
    OntologyMappingResult,
    validate_mapping_against_ontology,
)

SOURCE_VALID = "VALID"
SOURCE_INVALID = "INVALID_SOURCE_BOUND"
MAPPING_VALID = "VALID"
MAPPING_INVALID = "INVALID_MAPPING"
MAPPING_NOT_RUN = "NOT_RUN"


class DemandBoundaryEngine(Protocol):
    def evaluate(self, request: DemandBoundaryRequest) -> DemandBoundaryResult:
        ...


class OntologyMapper(Protocol):
    def map_demand(
        self,
        *,
        proposal: DemandBoundaryProposal,
        observation_text: str,
        ontology: OntologyDefinition,
    ) -> OntologyMappingResult:
        ...


@dataclass(frozen=True)
class DecoupledSemanticResult:
    boundary: DemandBoundaryResult
    canonical_boundary_proposal: DemandBoundaryProposal | None
    boundary_normalizations: tuple[str, ...]
    ontology_mapping: OntologyMappingResult | None
    source_validation_status: str
    mapping_validation_status: str
    mapping_validation_failures: tuple[str, ...]

    @property
    def final_demand_decision(self) -> str:
        # Architectural invariant: Stage B/C can never overwrite Stage A.
        return self.boundary.decision

    def as_shadow_record(self) -> dict:
        return {
            "authority": {
                "shadow_only": True,
                "kernel_mutation": False,
                "evidence_creation": False,
                "decision_creation": False,
                "opportunity_creation": False,
                "automatic_promotion": False,
            },
            "stage_a": {
                "boundary": self.boundary.as_dict(),
                "canonical_proposal": (
                    self.canonical_boundary_proposal.as_dict()
                    if self.canonical_boundary_proposal is not None
                    else None
                ),
                "normalizations": list(self.boundary_normalizations),
                "source_validation_status": self.source_validation_status,
            },
            "stage_b": (
                self.ontology_mapping.as_dict()
                if self.ontology_mapping is not None
                else None
            ),
            "stage_c": {
                "mapping_validation_status": self.mapping_validation_status,
                "mapping_validation_failures": list(self.mapping_validation_failures),
            },
            "final_demand_decision": self.final_demand_decision,
        }


def execute_decoupled_semantic_pipeline(
    *,
    request: DemandBoundaryRequest,
    boundary_engine: DemandBoundaryEngine,
    ontology_mapper: OntologyMapper,
    ontology: OntologyDefinition,
) -> DecoupledSemanticResult:
    boundary = boundary_engine.evaluate(request)

    if boundary.decision == DECISION_NO_PROPOSAL:
        return DecoupledSemanticResult(
            boundary=boundary,
            canonical_boundary_proposal=None,
            boundary_normalizations=(),
            ontology_mapping=None,
            source_validation_status=SOURCE_VALID,
            mapping_validation_status=MAPPING_NOT_RUN,
            mapping_validation_failures=(),
        )

    if boundary.decision != DECISION_PROPOSAL or boundary.proposal is None:
        raise DemandBoundaryError("invalid Stage-A transition")

    # Stage B is allowed to map only after Stage A has already established demand.
    mapping = ontology_mapper.map_demand(
        proposal=boundary.proposal,
        observation_text=request.observation_text,
        ontology=ontology,
    )

    # Stage C validates independently. Failure cannot rewrite Stage-A semantics.
    try:
        canonical, normalizations = canonicalize_unique_verbatim(
            boundary.proposal,
            request.observation_text,
        )
        source_status = SOURCE_VALID
    except DemandBoundaryError:
        canonical = boundary.proposal
        normalizations = ()
        source_status = SOURCE_INVALID

    mapping_ok, mapping_failures = validate_mapping_against_ontology(
        mapping,
        ontology,
    )

    return DecoupledSemanticResult(
        boundary=boundary,
        canonical_boundary_proposal=canonical,
        boundary_normalizations=normalizations,
        ontology_mapping=mapping,
        source_validation_status=source_status,
        mapping_validation_status=MAPPING_VALID if mapping_ok else MAPPING_INVALID,
        mapping_validation_failures=mapping_failures,
    )
