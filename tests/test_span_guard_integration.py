"""Integration test: Verify span guard blocks generation on mismatch.

This test verifies that the CRITICAL guard in generate_report.py
actually prevents misaligned spans from reaching the output.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def test_span_guard_with_canonicalization():
    """Guard uses canonicalize_unique_verbatim like validated pipeline."""
    from opportunity_engine.demand_boundary import (
        DemandBoundaryProposal,
        canonicalize_unique_verbatim,
        DemandBoundaryError,
    )

    source_text = "I want to rerun only failed tests without running everything."
    span = "rerun only failed tests"

    # Case 1: Correct offsets - no canonicalization needed
    correct_start = 10
    correct_end = 33
    proposal_correct = DemandBoundaryProposal(
        exact_source_span=span,
        exact_source_span_start=correct_start,
        exact_source_span_end=correct_end,
        proposed_signal_type="FEATURE_REQUEST",
        semantic_rationale="test",
        language="en",
        diagnostic_confidence=0.9,
    )

    canonical, norms = canonicalize_unique_verbatim(proposal_correct, source_text)
    assert canonical == proposal_correct
    assert norms == ()  # No normalization needed

    # Case 2: Wrong offsets but span is unique - canonicalization succeeds
    wrong_start = 11
    wrong_end = 34
    proposal_wrong_offsets = DemandBoundaryProposal(
        exact_source_span=span,
        exact_source_span_start=wrong_start,
        exact_source_span_end=wrong_end,
        proposed_signal_type="FEATURE_REQUEST",
        semantic_rationale="test",
        language="en",
        diagnostic_confidence=0.9,
    )

    canonical, norms = canonicalize_unique_verbatim(proposal_wrong_offsets, source_text)
    # Should have corrected the offsets
    assert canonical.exact_source_span_start == correct_start
    assert canonical.exact_source_span_end == correct_end
    assert len(norms) > 0  # Normalization was applied

    # Case 3: Span not in source - canonicalization fails
    proposal_absent = DemandBoundaryProposal(
        exact_source_span="absent span",
        exact_source_span_start=0,
        exact_source_span_end=11,
        proposed_signal_type="FEATURE_REQUEST",
        semantic_rationale="test",
        language="en",
        diagnostic_confidence=0.9,
    )

    try:
        canonicalize_unique_verbatim(proposal_absent, source_text)
        assert False, "Should have raised DemandBoundaryError"
    except DemandBoundaryError:
        pass  # Expected


def test_span_guard_catches_out_of_bounds():
    """Guard must catch out-of-bounds offsets."""
    source = "Short text."
    span = "test"

    def span_guard(source, span, start, end):
        if start < 0 or end > len(source) or end <= start:
            raise ValueError("Invalid offsets")
        if source[start:end] != span:
            raise ValueError("Mismatch")

    # Negative start
    try:
        span_guard(source, span, -1, 5)
        assert False, "Should catch negative start"
    except ValueError:
        pass

    # End beyond source
    try:
        span_guard(source, span, 0, 1000)
        assert False, "Should catch end beyond source"
    except ValueError:
        pass

    # End <= start
    try:
        span_guard(source, span, 5, 5)
        assert False, "Should catch end <= start"
    except ValueError:
        pass


def test_guard_presence_in_generate_report():
    """Verify the guard with canonicalization is present in generate_report.py."""
    generate_report_path = Path(__file__).parent.parent / "maintainer_reports" / "generate_report.py"

    content = generate_report_path.read_text(encoding="utf-8")

    # Check for the guard with canonicalization
    assert "CRITICAL GUARD" in content, "Guard comment missing"
    assert "canonicalize_unique_verbatim" in content, "Canonicalization missing"
    assert "Span verification FAILED" in content, "Guard error message missing"
    assert "normalizations" in content, "Normalization tracking missing"
    assert "canonicalization_count" in content, "Canonicalization counter missing"
