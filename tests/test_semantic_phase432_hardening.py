from opportunity_engine.semantic_abstention_audit import (
    CONTENT_CLASS_PROMOTIONAL,
    assess_content_quality,
)
from opportunity_engine.semantic_proposal_audit import (
    GROUNDING_NOT_APPLICABLE,
    GROUNDING_PASS,
    GROUNDING_REVIEW,
    assess_proposal_grounding,
)


def test_amazon_affiliate_comment_is_promotional():
    content = (
        "🥇 1. Zen\nhttps://amzn.to/43CWClc\n"
        "🥈 2. Kyg\nhttps://amzn.to/3WHrq0B\n"
        "En tant que Partenaire Amazon, je réalise un bénéfice sur les achats remplissant les conditions requises."
    )
    result = assess_content_quality("COMMUNITY_CONVERSATION", content)
    assert result.classification == CONTENT_CLASS_PROMOTIONAL
    assert "AFFILIATE_MARKER" in result.signals


def test_proposal_grounding_flags_over_specific_case_23():
    content = "Bonjour, \nPeut-on ouvrir les vitres arrières malgré les attaches à leur niveau ?"
    proposal = {
        "proposed_components": ["CAR", "REAR_SEAT", "SEAT_BELT"],
        "proposed_relations": ["ON_REAR_SEAT", "THROUGH_SIDE_DOOR"],
    }
    result = assess_proposal_grounding(content, proposal)
    assert result.status == GROUNDING_REVIEW
    assert "REAR_SEAT" in result.unsupported_components
    assert "SEAT_BELT" in result.unsupported_components
    assert "ON_REAR_SEAT" in result.unsupported_relations
    assert "THROUGH_SIDE_DOOR" in result.unsupported_relations


def test_empty_ontology_case_27_passes_grounding_review():
    content = "Et le chat il y a quelque chose de prévu ?"
    proposal = {"proposed_components": [], "proposed_relations": []}
    result = assess_proposal_grounding(content, proposal)
    assert result.status == GROUNDING_PASS


def test_no_proposal_is_not_applicable():
    result = assess_proposal_grounding("plain source content", None)
    assert result.status == GROUNDING_NOT_APPLICABLE


def test_explicit_supported_labels_pass():
    content = "Je cherche une ceinture pour chien sur le siège arrière de la voiture."
    proposal = {
        "proposed_components": ["CAR", "REAR_SEAT", "SEAT_BELT"],
        "proposed_relations": ["ON_REAR_SEAT"],
    }
    result = assess_proposal_grounding(content, proposal)
    assert result.status == GROUNDING_PASS
