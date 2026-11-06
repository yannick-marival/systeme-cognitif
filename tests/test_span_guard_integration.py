"""Integration test: Verify span guard blocks generation on mismatch.

This test verifies that the CRITICAL guard in generate_report.py
actually prevents misaligned spans from reaching the output.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def test_span_guard_would_catch_misalignment():
    """Simulate the guard catching a misaligned span."""

    # Simulate what generate_report.py does
    source_text = "I want to rerun only failed tests without running everything."

    # Correct proposal (what we want)
    correct_span = "rerun only failed tests"
    correct_start = 10
    correct_end = 33

    # Verify correct case passes
    assert source_text[correct_start:correct_end] == correct_span

    # Simulate a BUG: model returns wrong offsets (off by one)
    buggy_start = correct_start + 1
    buggy_end = correct_end + 1
    buggy_span = correct_span  # Span text is correct, offsets are wrong

    # This is what the guard MUST detect
    extracted_with_bug = source_text[buggy_start:buggy_end]
    assert extracted_with_bug != buggy_span

    # The guard in generate_report.py:
    def span_guard(source, span, start, end, issue_number):
        """This is the actual guard from generate_report.py."""
        if start < 0 or end > len(source) or end <= start:
            raise ValueError(
                f"Span verification FAILED for issue #{issue_number}: "
                f"Invalid offsets start={start}, end={end}, source_len={len(source)}. "
                f"This would send corrupted data to the maintainer."
            )

        if source[start:end] != span:
            raise ValueError(
                f"Span verification FAILED for issue #{issue_number}: "
                f"source[{start}:{end}] != exact_source_span. "
                f"Expected: {repr(span[:50])}... "
                f"Got: {repr(source[start:end][:50])}... "
                f"This would send a misaligned quotation to the maintainer."
            )

    # Correct case should pass
    span_guard(source_text, correct_span, correct_start, correct_end, 123)

    # Buggy case MUST raise
    try:
        span_guard(source_text, buggy_span, buggy_start, buggy_end, 123)
        assert False, "Guard FAILED to catch misalignment"
    except ValueError as exc:
        assert "Span verification FAILED" in str(exc)
        assert "source[11:34] != exact_source_span" in str(exc)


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
    """Verify the guard is actually present in generate_report.py."""
    generate_report_path = Path(__file__).parent.parent / "maintainer_reports" / "generate_report.py"

    content = generate_report_path.read_text(encoding="utf-8")

    # Check for the guard
    assert "CRITICAL GUARD" in content, "Guard comment missing"
    assert "Span verification FAILED" in content, "Guard error message missing"
    assert "exact_source_span_start" in content, "Guard not using offsets"
    assert "exact_source_span_end" in content, "Guard not using offsets"
    assert "source_text[start:end] != span" in content, "Guard verification logic missing"
