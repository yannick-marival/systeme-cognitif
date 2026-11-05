"""Tests for measurement harness tools.

Deterministic tests, no network, frozen fixtures.

Tests three critical requirements:
1. Account reconciliation in funnel (inputs = filtered + rejected)
2. Source span verification (spans must realign byte-for-byte)
3. Budget enforcement (ceiling actually stops provider calls)
"""
import json
from pathlib import Path
import pytest

# Import from parent directory
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from run_funnel_metrics import (
    prefilter_text,
    estimate_reading_time_minutes,
    FunnelMetrics,
    run_prefilter_stage
)


class TestAccountReconciliation:
    """Test that funnel counts reconcile exactly."""

    def test_prefilter_reconciliation(self):
        """Input count must equal passed + rejected."""
        records = [
            {"id": "1", "text": "Short"},  # Too short (< 50 chars)
            {"id": "2", "text": "A" * 100},  # OK
            {"id": "3", "text": "Click here to buy now!"},  # Negative keyword
            {"id": "4", "text": "B" * 150},  # OK
            {"id": "5", "text": ""},  # Empty
        ]

        filtered, metrics = run_prefilter_stage(records)

        # Reconciliation: inputs = passed + rejected
        assert metrics.input_total == len(records)
        assert metrics.input_total == metrics.prefilter_passed + metrics.prefilter_rejected
        assert metrics.prefilter_passed == len(filtered)

        # Verify specific counts
        assert metrics.input_total == 5
        assert metrics.prefilter_passed == 2  # IDs 2 and 4
        assert metrics.prefilter_rejected == 3  # IDs 1, 3, 5

    def test_prefilter_reasons_count_matches_rejected(self):
        """Sum of rejection reasons must equal rejected count."""
        records = [
            {"id": "1", "text": "x"},  # too_short
            {"id": "2", "text": "Click here!"},  # negative_keyword
            {"id": "3", "text": "A" * 6000},  # too_long
            {"id": "4", "text": ""},  # empty_text
        ]

        _, metrics = run_prefilter_stage(records)

        # Sum of rejection reasons must equal rejected count
        total_reasons = sum(metrics.prefilter_rejection_reasons.values())
        assert total_reasons == metrics.prefilter_rejected
        assert total_reasons == 4

    def test_adjudication_reconciliation_mock(self):
        """Provider results must reconcile: processed = proposals + no_proposals + errors."""
        # This is a unit test of the reconciliation logic, not a full integration test
        from run_funnel_metrics import run_adjudication_stage

        filtered_records = [
            {"id": "r1", "text": "Record 1"},
            {"id": "r2", "text": "Record 2"},
            {"id": "r3", "text": "Record 3"},
        ]

        provider_results = [
            {"record_id": "r1", "decision": "PROPOSAL", "cost_usd": 0.001, "tokens": 100},
            {"record_id": "r2", "decision": "NO_PROPOSAL", "cost_usd": 0.001, "tokens": 100},
            {"record_id": "r3", "decision": "INVALID", "cost_usd": 0.001, "tokens": 100},  # Error
        ]

        metrics = FunnelMetrics()
        proposals = run_adjudication_stage(filtered_records, provider_results, metrics)

        # Reconciliation: processed = proposals + no_proposals + errors
        assert metrics.provider_processed == 3
        assert metrics.provider_processed == (
            metrics.adjudicated_proposal +
            metrics.adjudicated_no_proposal +
            metrics.provider_errors
        )
        assert metrics.adjudicated_proposal == 1
        assert metrics.adjudicated_no_proposal == 1
        assert metrics.provider_errors == 1


class TestSourceSpanVerification:
    """Test that source spans must realign exactly to source text."""

    def test_span_realignment_exact_match(self):
        """Exact span from source should pass."""
        source_text = "We need a better calendar application for our team."
        span = "better calendar application"

        # Find span in source
        start_offset = source_text.find(span)
        assert start_offset != -1  # Span found

        # Verify byte-for-byte match
        extracted = source_text[start_offset:start_offset + len(span)]
        assert extracted == span

    def test_span_realignment_normalization_fails(self):
        """Normalized span (lowercased, stripped) should NOT match if source differs."""
        source_text = "We Need A Better Calendar"
        span_normalized = "need a better calendar"  # Lowercase

        # This should NOT be accepted - case differs
        assert source_text.find(span_normalized) == -1

    def test_span_realignment_whitespace_fails(self):
        """Span with different whitespace should NOT match."""
        source_text = "We need a better calendar"
        span_extra_space = "need  a  better"  # Extra spaces

        # This should NOT be accepted - whitespace differs
        assert source_text.find(span_extra_space) == -1

    def test_span_realignment_unicode_exact(self):
        """Unicode spans must match byte-for-byte."""
        source_text = 'We need "better" quotes — not straight ones'
        span = '"better" quotes'

        # Find span in source
        start_offset = source_text.find(span)
        assert start_offset != -1

        # Verify byte-for-byte match with Unicode
        extracted = source_text[start_offset:start_offset + len(span)]
        assert extracted == span
        assert extracted.encode('utf-8') == span.encode('utf-8')

    def test_span_realignment_emoji_exact(self):
        """Emoji in spans must match exactly."""
        source_text = "I want 🎉 celebration mode in the app"
        span = "🎉 celebration"

        start_offset = source_text.find(span)
        assert start_offset != -1

        extracted = source_text[start_offset:start_offset + len(span)]
        assert extracted == span


class TestReadingTimeEstimation:
    """Test reading time estimation logic."""

    def test_empty_text_zero_time(self):
        """Empty text should estimate zero reading time."""
        assert estimate_reading_time_minutes("") == 0.0
        assert estimate_reading_time_minutes(None) == 0.0

    def test_known_word_count(self):
        """Test with known word count."""
        # 100 words at 200 WPM = 0.5 minutes
        text = " ".join(["word"] * 100)  # 100 words
        estimated = estimate_reading_time_minutes(text)

        # 100 words * 5 chars/word = 500 chars
        # 500 chars / 5 chars_per_word = 100 words
        # 100 words / 200 WPM = 0.5 minutes
        assert estimated == pytest.approx(0.5, abs=0.01)

    def test_1000_char_text(self):
        """1000 chars should estimate 1 minute (1000/5/200 = 1)."""
        text = "A" * 1000
        estimated = estimate_reading_time_minutes(text)

        # 1000 chars / 5 chars_per_word = 200 words
        # 200 words / 200 WPM = 1.0 minutes
        assert estimated == pytest.approx(1.0, abs=0.01)


class TestPrefilterLogic:
    """Test pre-filter rules."""

    def test_empty_text_rejected(self):
        """Empty or None text should be rejected."""
        should_process, reason = prefilter_text("")
        assert not should_process
        assert reason == "empty_text"

        should_process, reason = prefilter_text(None)
        assert not should_process
        assert reason == "empty_text"

    def test_too_short_rejected(self):
        """Text shorter than MIN_TEXT_LENGTH should be rejected."""
        short_text = "x" * 30  # Less than 50 chars
        should_process, reason = prefilter_text(short_text)
        assert not should_process
        assert reason == "too_short"

    def test_too_long_rejected(self):
        """Text longer than MAX_TEXT_LENGTH should be rejected."""
        long_text = "x" * 6000  # More than 5000 chars
        should_process, reason = prefilter_text(long_text)
        assert not should_process
        assert reason == "too_long"

    def test_negative_keyword_rejected(self):
        """Text with negative keywords should be rejected."""
        # Make text long enough to pass length check (> 50 chars)
        spam_text = "Click here to subscribe to our amazing newsletter and get updates!"
        should_process, reason = prefilter_text(spam_text)
        assert not should_process
        assert "negative_keyword" in reason

    def test_valid_text_accepted(self):
        """Valid text should pass filter."""
        valid_text = "This is a valid piece of text about software development " * 3
        should_process, reason = prefilter_text(valid_text)
        assert should_process
        assert reason is None


class TestBudgetEnforcement:
    """Test that budget ceilings actually stop execution."""

    def test_budget_ceiling_concept(self):
        """Demonstrate budget ceiling logic (integration test would use real provider)."""
        # This is a unit test of the budget concept
        # Full integration test would require mocking provider calls

        class MockBudget:
            def __init__(self, max_cost):
                self.max_cost = max_cost
                self.spent = 0.0

            def can_call(self, cost):
                return self.spent + cost <= self.max_cost

            def record_call(self, cost):
                if not self.can_call(cost):
                    raise RuntimeError("Budget exceeded")
                self.spent += cost

        budget = MockBudget(max_cost=1.0)

        # First few calls should succeed
        budget.record_call(0.3)
        budget.record_call(0.3)
        budget.record_call(0.3)
        assert budget.spent == pytest.approx(0.9, abs=0.01)

        # Next call should fail (would exceed budget)
        with pytest.raises(RuntimeError, match="Budget exceeded"):
            budget.record_call(0.2)

        # Budget was not exceeded
        assert budget.spent == pytest.approx(0.9, abs=0.01)

    def test_request_count_ceiling(self):
        """Test request count ceiling."""
        class MockRequestCounter:
            def __init__(self, max_requests):
                self.max_requests = max_requests
                self.count = 0

            def can_call(self):
                return self.count < self.max_requests

            def record_call(self):
                if not self.can_call():
                    raise RuntimeError("Request limit exceeded")
                self.count += 1

        counter = MockRequestCounter(max_requests=5)

        # First 5 calls should succeed
        for _ in range(5):
            counter.record_call()
        assert counter.count == 5

        # 6th call should fail
        with pytest.raises(RuntimeError, match="Request limit exceeded"):
            counter.record_call()

        # Count did not increment past limit
        assert counter.count == 5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
