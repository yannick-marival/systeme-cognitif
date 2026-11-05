from __future__ import annotations

from opportunity_engine.ontology_mapping import (
    MAPPING_MAPPED,
    MAPPING_UNMAPPED,
    OntologyDefinition,
    OntologyMappingProposal,
    OntologyMappingResult,
    validate_mapping_against_ontology,
)


def _ontology():
    return OntologyDefinition(
        ontology_id="DOG_CAR",
        components=("CAR", "BARRIER"),
        relations=("IN_CAR",),
    )


def test_unmapped_is_valid_and_preserves_no_fake_mapping():
    result = OntologyMappingResult.unmapped("no matching ontology concept")
    ok, failures = validate_mapping_against_ontology(result, _ontology())
    assert result.mapping_status == MAPPING_UNMAPPED
    assert result.mapping is None
    assert ok is True
    assert failures == ()


def test_mapping_validation_detects_out_of_ontology_values():
    result = OntologyMappingResult(
        mapping_status=MAPPING_MAPPED,
        mapping=OntologyMappingProposal(
            proposed_components=("PHONE",),
            proposed_relations=("IN_CAR",),
            mapping_rationale="test",
        ),
    )
    ok, failures = validate_mapping_against_ontology(result, _ontology())
    assert ok is False
    assert failures == ("UNSUPPORTED_COMPONENT",)
