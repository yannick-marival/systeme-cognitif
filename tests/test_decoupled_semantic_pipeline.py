from __future__ import annotations

from opportunity_engine.demand_boundary import (
    DECISION_NO_PROPOSAL,
    DECISION_PROPOSAL,
    DemandBoundaryProposal,
    DemandBoundaryResult,
    build_boundary_request,
)
from opportunity_engine.decoupled_semantic_pipeline import (
    MAPPING_INVALID,
    MAPPING_NOT_RUN,
    SOURCE_INVALID,
    execute_decoupled_semantic_pipeline,
)
from opportunity_engine.ontology_mapping import (
    MAPPING_MAPPED,
    OntologyDefinition,
    OntologyMappingProposal,
    OntologyMappingResult,
)


class Boundary:
    def __init__(self, result):
        self.result = result
        self.calls = 0

    def evaluate(self, request):
        self.calls += 1
        return self.result


class Mapper:
    def __init__(self, result):
        self.result = result
        self.calls = 0

    def map_demand(self, *, proposal, observation_text, ontology):
        self.calls += 1
        return self.result


def _request(text):
    return build_boundary_request(
        observation_id="o",
        source_record_id="s",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp=None,
        observation_text=text,
    )


def _proposal(text, *, start=0, end=None):
    if end is None:
        end = len(text)
    return DemandBoundaryProposal(
        exact_source_span=text,
        exact_source_span_start=start,
        exact_source_span_end=end,
        proposed_signal_type="FEATURE_REQUEST",
        semantic_rationale="explicit",
        language="fr",
        diagnostic_confidence=0.9,
    )


def _ontology():
    return OntologyDefinition(
        ontology_id="DOG_CAR",
        components=("CAR",),
        relations=("IN_CAR",),
    )


def test_stage_b_is_never_called_for_no_proposal():
    boundary = Boundary(
        DemandBoundaryResult.no_proposal("NO_EXPLICIT_DEMAND", "not demand")
    )
    mapper = Mapper(OntologyMappingResult.unmapped("unused"))
    result = execute_decoupled_semantic_pipeline(
        request=_request("simple statement"),
        boundary_engine=boundary,
        ontology_mapper=mapper,
        ontology=_ontology(),
    )
    assert result.final_demand_decision == DECISION_NO_PROPOSAL
    assert mapper.calls == 0
    assert result.mapping_validation_status == MAPPING_NOT_RUN


def test_unmapped_stage_b_cannot_erase_stage_a_demand():
    text = "Je veux un téléphone avec deux jours de batterie."
    boundary = Boundary(DemandBoundaryResult.proposal_result(_proposal(text)))
    mapper = Mapper(OntologyMappingResult.unmapped("phone absent from dog/car ontology"))
    result = execute_decoupled_semantic_pipeline(
        request=_request(text),
        boundary_engine=boundary,
        ontology_mapper=mapper,
        ontology=_ontology(),
    )
    assert mapper.calls == 1
    assert result.final_demand_decision == DECISION_PROPOSAL
    assert result.ontology_mapping.mapping_status == "UNMAPPED"
    assert result.as_shadow_record()["final_demand_decision"] == DECISION_PROPOSAL


def test_invalid_stage_b_mapping_cannot_erase_stage_a_demand():
    text = "Je veux un téléphone."
    boundary = Boundary(DemandBoundaryResult.proposal_result(_proposal(text)))
    mapper = Mapper(
        OntologyMappingResult(
            mapping_status=MAPPING_MAPPED,
            mapping=OntologyMappingProposal(
                proposed_components=("PHONE",),
                proposed_relations=(),
                mapping_rationale="out of ontology",
            ),
        )
    )
    result = execute_decoupled_semantic_pipeline(
        request=_request(text),
        boundary_engine=boundary,
        ontology_mapper=mapper,
        ontology=_ontology(),
    )
    assert result.final_demand_decision == DECISION_PROPOSAL
    assert result.mapping_validation_status == MAPPING_INVALID
    assert "UNSUPPORTED_COMPONENT" in result.mapping_validation_failures


def test_invalid_source_span_does_not_become_no_proposal():
    text = "Je cherche une alternative."
    bad = DemandBoundaryProposal(
        exact_source_span="texte absent",
        exact_source_span_start=0,
        exact_source_span_end=11,
        proposed_signal_type="UNMET_REQUEST",
        semantic_rationale="explicit",
        language="fr",
        diagnostic_confidence=0.9,
    )
    boundary = Boundary(DemandBoundaryResult.proposal_result(bad))
    mapper = Mapper(OntologyMappingResult.unmapped("no mapping"))
    result = execute_decoupled_semantic_pipeline(
        request=_request(text),
        boundary_engine=boundary,
        ontology_mapper=mapper,
        ontology=_ontology(),
    )
    assert result.final_demand_decision == DECISION_PROPOSAL
    assert result.source_validation_status == SOURCE_INVALID
