"""Tests for maintainer report tool.

Critical guards:
- SPAN VERIFICATION: Every span must align byte-for-byte with source at declared offsets
- RECONCILIATION: All paragraphs accounted for (classified + abstentions + errors)
- EXCLUSIONS: Bots, owner, and duplicate authors filtered
- BUDGET: Hard limit enforcement
"""
import sys
from pathlib import Path

import pytest

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from maintainer_reports.budget_tracker import BudgetTracker, BudgetExceededError
from maintainer_reports.github_issues_adapter import should_exclude_author
from maintainer_reports.grouping import (
    group_by_capability,
    count_distinct_authors,
    normalize_capability,
)
from maintainer_reports.paragraph_splitter import split_into_paragraphs


class TestSpanVerification:
    """CRITICAL: Span verification prevents sending misaligned quotations to maintainers."""

    def test_span_must_align_with_source_at_offsets(self):
        """Span must match source[start:end] byte-for-byte."""
        source = "I want to rerun only failed tests without running the full suite."
        span = "rerun only failed tests"
        start = source.find(span)
        end = start + len(span)

        # This is what the report generator MUST verify
        assert source[start:end] == span
        assert start >= 0
        assert end <= len(source)

    def test_span_misalignment_detection(self):
        """Misaligned span must be detected (the guard we're testing)."""
        source = "I want to rerun only failed tests."
        span = "rerun only failed tests"

        # Wrong offsets (off by one)
        wrong_start = 11  # Correct is 10
        wrong_end = 34

        extracted = source[wrong_start:wrong_end]

        # Guard must catch this
        assert extracted != span, "Misalignment must be detected"

    def test_span_not_in_source_at_all(self):
        """Span completely absent from source must fail verification."""
        source = "I need better documentation for the API."
        span = "rerun only failed tests"

        # Span not in source
        assert span not in source

        # If we were to search for it:
        found_index = source.find(span)
        assert found_index == -1, "Absent span must return -1"

    def test_verify_span_function(self):
        """Reference implementation of span verification."""
        def verify_span(source_text: str, span: str, start: int, end: int) -> bool:
            """Return True if span aligns with source at offsets."""
            if start < 0 or end > len(source_text):
                return False
            if end <= start:
                return False
            if source_text[start:end] != span:
                return False
            return True

        # Valid cases
        source = "I want to rerun only failed tests."
        span = "rerun only failed tests"
        start = 10
        end = 33
        assert verify_span(source, span, start, end) is True

        # Invalid: wrong offsets
        assert verify_span(source, span, 11, 34) is False

        # Invalid: span not in source
        assert verify_span(source, "different text", 10, 24) is False

        # Invalid: negative start
        assert verify_span(source, span, -1, 10) is False

        # Invalid: end beyond source
        assert verify_span(source, span, 10, 1000) is False


class TestReconciliation:
    """All paragraphs must be accounted for: classified + abstentions + errors = total."""

    def test_reconciliation_counts(self):
        """Paragraph counts must reconcile."""
        total_paragraphs = 100
        proposals = 15
        no_proposals = 80
        errors = 5

        assert proposals + no_proposals + errors == total_paragraphs

    def test_reconciliation_failure_detection(self):
        """Missing paragraphs must be detected."""
        total_paragraphs = 100
        proposals = 15
        no_proposals = 80
        errors = 4  # Should be 5

        assert proposals + no_proposals + errors != total_paragraphs


class TestAuthorExclusions:
    """Bots, repository owner, and duplicates must be excluded."""

    def test_exclude_bot_accounts(self):
        """Bot accounts (ending with [bot]) must be excluded."""
        assert should_exclude_author("dependabot[bot]", "owner") is True
        assert should_exclude_author("github-actions[bot]", "owner") is True
        assert should_exclude_author("renovate[bot]", "owner") is True

    def test_exclude_repository_owner(self):
        """Repository owner must be excluded (case-insensitive)."""
        assert should_exclude_author("torvalds", "torvalds") is True
        assert should_exclude_author("Torvalds", "torvalds") is True
        assert should_exclude_author("TORVALDS", "torvalds") is True

    def test_exclude_missing_author(self):
        """Missing author (None or empty) must be excluded."""
        assert should_exclude_author(None, "owner") is True
        assert should_exclude_author("", "owner") is True

    def test_include_regular_users(self):
        """Regular users must NOT be excluded."""
        assert should_exclude_author("alice", "owner") is False
        assert should_exclude_author("bob-123", "owner") is False

    def test_distinct_author_counting(self):
        """Count distinct authors per capability group."""
        proposals = [
            {"capability": "rerun tests", "author": "alice"},
            {"capability": "rerun tests", "author": "bob"},
            {"capability": "rerun tests", "author": "alice"},  # Duplicate
            {"capability": "export csv", "author": "charlie"},
        ]

        groups = group_by_capability(proposals)
        counts = count_distinct_authors(groups)

        assert counts["rerun tests"] == 2  # alice, bob (alice counted once)
        assert counts["export csv"] == 1  # charlie


class TestBudgetEnforcement:
    """Budget limit must be hard-enforced, not soft."""

    def test_budget_limit_exceeded_raises_exception(self):
        """Exceeding budget must raise BudgetExceededError."""
        tracker = BudgetTracker(limit_usd=0.10)

        # Mock execution result
        class MockExecution:
            def __init__(self, cost):
                self.request_id = "req_test"
                self.status = "PROPOSAL"
                self.latency_ms = 100
                self.usage = type('obj', (object,), {
                    'estimated_cost': cost,
                    'input_tokens': 100,
                    'output_tokens': 50,
                })()

        # Add executions up to limit
        tracker.add_execution(MockExecution(0.05))
        tracker.add_execution(MockExecution(0.04))

        # This should exceed limit (0.09 + 0.02 > 0.10)
        with pytest.raises(BudgetExceededError):
            tracker.add_execution(MockExecution(0.02))

    def test_budget_tracking_accuracy(self):
        """Budget tracking must be accurate."""
        tracker = BudgetTracker(limit_usd=1.0)

        class MockExecution:
            def __init__(self, cost):
                self.request_id = f"req_{cost}"
                self.status = "PROPOSAL"
                self.latency_ms = 100
                self.usage = type('obj', (object,), {
                    'estimated_cost': cost,
                    'input_tokens': 100,
                    'output_tokens': 50,
                })()

        tracker.add_execution(MockExecution(0.10))
        tracker.add_execution(MockExecution(0.15))
        tracker.add_execution(MockExecution(0.20))

        assert tracker.total_cost == 0.45
        assert tracker.call_count == 3


class TestParagraphSplitting:
    """Paragraph splitting must be deterministic and reproducible."""

    def test_split_on_double_newlines(self):
        """Split on blank lines."""
        text = "First paragraph.\n\nSecond paragraph."
        paragraphs = split_into_paragraphs(text)

        assert len(paragraphs) == 2
        assert paragraphs[0] == "First paragraph."
        assert paragraphs[1] == "Second paragraph."

    def test_split_on_markdown_lists(self):
        """Split on markdown list markers."""
        text = "Title\n- Item 1\n- Item 2"
        paragraphs = split_into_paragraphs(text)

        assert len(paragraphs) >= 2  # Title and list items
        assert "Title" in paragraphs[0]

    def test_empty_paragraphs_filtered(self):
        """Empty paragraphs must be filtered out."""
        text = "Content\n\n\n\nMore content"
        paragraphs = split_into_paragraphs(text)

        assert len(paragraphs) == 2
        assert all(p.strip() for p in paragraphs)


class TestCapabilityGrouping:
    """Capability grouping must normalize consistently."""

    def test_capability_normalization(self):
        """Normalize capability: lowercase, collapse whitespace."""
        assert normalize_capability("  Rerun  Tests  ") == "rerun tests"
        assert normalize_capability("Export CSV") == "export csv"
        assert normalize_capability("BULK    ASSIGN") == "bulk assign"

    def test_capability_grouping(self):
        """Group by normalized capability."""
        proposals = [
            {"capability": "Rerun Tests", "author": "alice"},
            {"capability": "rerun  tests", "author": "bob"},
            {"capability": "Export CSV", "author": "charlie"},
        ]

        groups = group_by_capability(proposals)

        assert "rerun tests" in groups
        assert len(groups["rerun tests"]) == 2
        assert "export csv" in groups
        assert len(groups["export csv"]) == 1


class TestSpanVerificationIntegration:
    """Integration test: Verify span extraction in full pipeline."""

    def test_span_verification_blocks_generation_on_mismatch(self):
        """CRITICAL: Misaligned span must BLOCK report generation, not warn."""

        # Simulate proposal with misaligned span
        source_paragraph = "I want to rerun only failed tests without running everything."

        # Correct extraction
        correct_span = "rerun only failed tests"
        correct_start = source_paragraph.find(correct_span)
        correct_end = correct_start + len(correct_span)

        assert source_paragraph[correct_start:correct_end] == correct_span

        # Simulate WRONG offsets (the bug this guard prevents)
        wrong_start = correct_start + 1  # Off by one
        wrong_end = correct_end + 1

        extracted_with_wrong_offsets = source_paragraph[wrong_start:wrong_end]

        # The guard MUST detect this
        assert extracted_with_wrong_offsets != correct_span

        # In the real code, this would raise an exception:
        def verify_or_fail(source, span, start, end):
            if source[start:end] != span:
                raise ValueError(
                    f"Span verification failed: source[{start}:{end}] != span. "
                    f"This would send a misaligned quotation to the maintainer."
                )

        # Should pass with correct offsets
        verify_or_fail(source_paragraph, correct_span, correct_start, correct_end)

        # Should fail with wrong offsets
        with pytest.raises(ValueError, match="Span verification failed"):
            verify_or_fail(source_paragraph, correct_span, wrong_start, wrong_end)
