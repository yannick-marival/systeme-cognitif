from __future__ import annotations

import pytest

from opportunity_engine.demand_boundary import (
    DECISION_NO_PROPOSAL,
    DECISION_PROPOSAL,
    NORMALIZATION_UNIQUE_SPAN_OFFSETS,
    DemandBoundaryError,
    DemandBoundaryProposal,
    DemandBoundaryResult,
    build_boundary_request,
    canonicalize_unique_verbatim,
    source_bound,
)


def _proposal(start=0, end=5, span="hello"):
    return DemandBoundaryProposal(
        exact_source_span=span,
        exact_source_span_start=start,
        exact_source_span_end=end,
        proposed_signal_type="FEATURE_REQUEST",
        semantic_rationale="explicit request",
        language="en",
        diagnostic_confidence=0.9,
    )


def test_boundary_request_has_no_ontology_fields():
    r = build_boundary_request(
        observation_id="o1",
        source_record_id="s1",
        source_type="COMMUNITY_CONVERSATION",
        source_timestamp=None,
        observation_text="hello",
    )
    d = r.as_dict()
    assert "market_id" not in d
    assert "profile_id" not in d
    assert "allowed_components" not in d
    assert "allowed_relations" not in d


def test_boundary_result_invariants():
    p = _proposal()
    yes = DemandBoundaryResult.proposal_result(p)
    no = DemandBoundaryResult.no_proposal("NO_EXPLICIT_DEMAND", "not explicit")
    assert yes.decision == DECISION_PROPOSAL
    assert no.decision == DECISION_NO_PROPOSAL
    with pytest.raises(DemandBoundaryError):
        DemandBoundaryResult(
            decision=DECISION_PROPOSAL,
            proposal=p,
            abstention_reason="OTHER",
            abstention_rationale="bad",
        )


def test_unique_verbatim_offset_is_canonicalized():
    text = "prefix hello suffix"
    p = _proposal(start=0, end=5, span="hello")
    canonical, norms = canonicalize_unique_verbatim(p, text)
    assert source_bound(canonical, text)
    assert (canonical.exact_source_span_start, canonical.exact_source_span_end) == (7, 12)
    assert norms == (NORMALIZATION_UNIQUE_SPAN_OFFSETS,)


def test_ambiguous_span_is_not_canonicalized():
    with pytest.raises(DemandBoundaryError):
        canonicalize_unique_verbatim(
            _proposal(start=1, end=6, span="hello"),
            "hello hello",
        )
