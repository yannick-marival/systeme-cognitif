from opportunity_engine.semantic_abstention_audit import (
    AUDIT_FLAG_EXPECTED_ABSTENTION,
    AUDIT_FLAG_REVIEW_CONVERSATIONAL_ABSTENTION,
    AUDIT_FLAG_REVIEW_LOW_SIGNAL_PROPOSAL,
    CONTENT_CLASS_CONVERSATIONAL,
    CONTENT_CLASS_LISTING_ONLY,
    CONTENT_CLASS_METRIC_ONLY,
    CONTENT_CLASS_PROMOTIONAL,
    abstention_audit_flag,
    assess_content_quality,
)


def test_search_trend_is_deterministically_metric_only():
    result = assess_content_quality("SEARCH_TREND", '"2026-09-01",10')
    assert result.classification == CONTENT_CLASS_METRIC_ONLY
    assert "SEARCH_TREND_SOURCE" in result.signals


def test_marketplace_is_deterministically_listing_only():
    result = assess_content_quality("MARKETPLACE_COMMERCE", '{"title":"dog hammock"}')
    assert result.classification == CONTENT_CLASS_LISTING_ONLY
    assert "MARKETPLACE_SOURCE" in result.signals


def test_real_promotional_youtube_comment_is_promotional():
    text = '🌟Consultez le guide complet pour "Meilleure Housse De Siège Hamac Pour Chien": https://www.truffemaline.com/meilleure-housse-de-siege-hamac-pour-chien-nos-10-meilleurs-choix-avis/'
    result = assess_content_quality("COMMUNITY_CONVERSATION", text)
    assert result.classification == CONTENT_CLASS_PROMOTIONAL
    assert "HAS_URL" in result.signals
    assert "PROMOTIONAL_LEXICON" in result.signals


def test_non_promotional_community_text_remains_conversational():
    result = assess_content_quality("COMMUNITY_CONVERSATION", "I cannot keep my dog secure on long car trips")
    assert result.classification == CONTENT_CLASS_CONVERSATIONAL


def test_abstention_flags_are_review_only_and_deterministic():
    assert abstention_audit_flag(provider_status="NO_PROPOSAL", content_classification=CONTENT_CLASS_PROMOTIONAL) == AUDIT_FLAG_EXPECTED_ABSTENTION
    assert abstention_audit_flag(provider_status="NO_PROPOSAL", content_classification=CONTENT_CLASS_CONVERSATIONAL) == AUDIT_FLAG_REVIEW_CONVERSATIONAL_ABSTENTION
    assert abstention_audit_flag(provider_status="PROPOSAL", content_classification=CONTENT_CLASS_LISTING_ONLY) == AUDIT_FLAG_REVIEW_LOW_SIGNAL_PROPOSAL
