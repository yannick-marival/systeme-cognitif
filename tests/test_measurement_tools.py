"""Tests for measurement harness tools.

Deterministic tests, no network, frozen fixtures.

Tests three critical requirements:
1. Account reconciliation in funnel (inputs = filtered + rejected)
2. Source span verification (spans must realign byte-for-byte)
3. Budget enforcement (ceiling actually stops provider calls)
"""
import json
from dataclasses import dataclass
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

# Import production code for budget enforcement
from opportunity_engine.semantic_provider import (
    ProviderBudget,
    ProviderBudgetLedger,
    ProviderBudgetExceeded,
)

# Import production code for source span verification
from opportunity_engine.demand_boundary import (
    DemandBoundaryProposal,
    DemandBoundaryError,
    source_bound,
    canonicalize_unique_verbatim,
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
    """Test that source spans must realign exactly to source text using PRODUCTION code."""

    def test_source_bound_exact_match(self):
        """Exact span with correct offsets should pass source_bound()."""
        observation_text = "We need a better calendar application for our team."
        span = "better calendar application"
        start = observation_text.index(span)
        end = start + len(span)

        proposal = DemandBoundaryProposal(
            exact_source_span=span,
            exact_source_span_start=start,
            exact_source_span_end=end,
            proposed_signal_type="FEATURE_REQUEST",
            semantic_rationale="User needs better calendar",
            language="en",
            diagnostic_confidence=0.9
        )

        # Production code: source_bound() must return True
        assert source_bound(proposal, observation_text)

    def test_source_bound_wrong_offsets_fails(self):
        """Span with wrong offsets should FAIL source_bound()."""
        observation_text = "We need a better calendar application"
        span = "better calendar"

        # Use WRONG offsets (point to wrong part of text)
        start = 0  # Points to "We need a bette" not "better calendar"
        end = start + len(span)

        proposal = DemandBoundaryProposal(
            exact_source_span=span,
            exact_source_span_start=start,
            exact_source_span_end=end,
            proposed_signal_type="FEATURE_REQUEST",
            semantic_rationale="Test",
            language="en",
            diagnostic_confidence=0.9
        )

        # Production code: source_bound() must return False (wrong offsets)
        assert not source_bound(proposal, observation_text)

    def test_source_bound_normalized_text_fails(self):
        """Normalized span (lowercase) should FAIL source_bound() if source differs."""
        observation_text = "We Need A Better Calendar"
        span_normalized = "need a better calendar"  # Lowercase - NOT in source

        # Can't even find it
        assert observation_text.find(span_normalized) == -1

        # If we try with wrong offsets, source_bound() will fail
        proposal = DemandBoundaryProposal(
            exact_source_span=span_normalized,
            exact_source_span_start=0,
            exact_source_span_end=len(span_normalized),
            proposed_signal_type="FEATURE_REQUEST",
            semantic_rationale="Test",
            language="en",
            diagnostic_confidence=0.9
        )

        # Production code: source_bound() must return False
        assert not source_bound(proposal, observation_text)

    def test_canonicalize_unique_verbatim_corrects_offsets(self):
        """canonicalize_unique_verbatim() should correct offsets if span is unique."""
        observation_text = "We need a better calendar application for our team."
        span = "better calendar"

        # Provide WRONG offsets
        proposal = DemandBoundaryProposal(
            exact_source_span=span,
            exact_source_span_start=0,  # WRONG
            exact_source_span_end=len(span),  # WRONG
            proposed_signal_type="FEATURE_REQUEST",
            semantic_rationale="Test",
            language="en",
            diagnostic_confidence=0.9
        )

        # Production code: canonicalize should correct offsets
        canonical, normalizations = canonicalize_unique_verbatim(proposal, observation_text)

        # Should have corrected offsets
        assert source_bound(canonical, observation_text)
        assert "CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS" in normalizations

    def test_canonicalize_non_unique_span_fails(self):
        """canonicalize_unique_verbatim() should FAIL if span appears multiple times."""
        observation_text = "better and better and better still"
        span = "better"  # Appears 3 times

        # Give WRONG offsets to force canonicalization attempt
        proposal = DemandBoundaryProposal(
            exact_source_span=span,
            exact_source_span_start=999,  # WRONG offset
            exact_source_span_end=999 + len(span),  # WRONG offset
            proposed_signal_type="FEATURE_REQUEST",
            semantic_rationale="Test",
            language="en",
            diagnostic_confidence=0.9
        )

        # Production code: canonicalize must raise DemandBoundaryError (span not unique)
        with pytest.raises(DemandBoundaryError, match="not uniquely canonicalizable"):
            canonicalize_unique_verbatim(proposal, observation_text)

    def test_canonicalize_span_not_in_text_fails(self):
        """canonicalize_unique_verbatim() should FAIL if span not in text at all."""
        observation_text = "We need a better calendar"
        span = "MISSING_SPAN"  # Not in text

        proposal = DemandBoundaryProposal(
            exact_source_span=span,
            exact_source_span_start=0,
            exact_source_span_end=len(span),
            proposed_signal_type="FEATURE_REQUEST",
            semantic_rationale="Test",
            language="en",
            diagnostic_confidence=0.9
        )

        # Production code: canonicalize must raise DemandBoundaryError
        with pytest.raises(DemandBoundaryError, match="not uniquely canonicalizable"):
            canonicalize_unique_verbatim(proposal, observation_text)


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
    """Test that budget ceilings actually stop execution using PRODUCTION code."""

    @dataclass
    class MockRequest:
        """Minimal mock of SemanticRequest for testing."""
        input_characters: int

    @dataclass
    class MockResult:
        """Minimal mock of ProviderResult for testing."""
        proposal: dict | None
        usage: "TestBudgetEnforcement.MockUsage"

    @dataclass
    class MockUsage:
        """Minimal mock of ProviderUsage."""
        total_tokens: int | None
        estimated_cost: float | None = None

    def test_max_requests_ceiling_enforced(self):
        """ProviderBudgetLedger must enforce max_requests ceiling."""
        budget = ProviderBudget(
            max_requests=3,
            max_input_characters=1_000_000,
            max_output_characters=1_000_000
        )
        ledger = ProviderBudgetLedger(budget=budget)

        # First 3 requests should succeed
        for i in range(3):
            request = self.MockRequest(input_characters=100)
            ledger.reserve_request(request)

        assert ledger.requests == 3

        # 4th request should FAIL
        request = self.MockRequest(input_characters=100)
        with pytest.raises(ProviderBudgetExceeded, match="max_requests exceeded"):
            ledger.reserve_request(request)

        # Request count did not increment
        assert ledger.requests == 3

    def test_max_input_characters_ceiling_enforced(self):
        """ProviderBudgetLedger must enforce max_input_characters ceiling."""
        budget = ProviderBudget(
            max_requests=100,
            max_input_characters=500,
            max_output_characters=1_000_000
        )
        ledger = ProviderBudgetLedger(budget=budget)

        # First request: 300 chars - OK
        request1 = self.MockRequest(input_characters=300)
        ledger.reserve_request(request1)
        assert ledger.input_characters == 300

        # Second request: 150 chars - OK (total 450)
        request2 = self.MockRequest(input_characters=150)
        ledger.reserve_request(request2)
        assert ledger.input_characters == 450

        # Third request: 100 chars - FAIL (would be 550 > 500)
        request3 = self.MockRequest(input_characters=100)
        with pytest.raises(ProviderBudgetExceeded, match="max_input_characters exceeded"):
            ledger.reserve_request(request3)

        # Input characters did not increment
        assert ledger.input_characters == 450

    def test_max_output_characters_ceiling_enforced(self):
        """ProviderBudgetLedger must enforce max_output_characters ceiling."""
        budget = ProviderBudget(
            max_requests=100,
            max_input_characters=1_000_000,
            max_output_characters=250
        )
        ledger = ProviderBudgetLedger(budget=budget)

        # First result: ~80 chars output - OK
        result1 = self.MockResult(
            proposal={"key": "x" * 70},  # ~80 chars when JSON-serialized
            usage=self.MockUsage(total_tokens=None)
        )
        ledger.record_result(result1)
        assert ledger.output_characters > 0
        first_output = ledger.output_characters

        # Second result: another ~80 chars - OK (total ~160)
        result2 = self.MockResult(
            proposal={"key": "y" * 70},
            usage=self.MockUsage(total_tokens=None)
        )
        ledger.record_result(result2)
        second_output = ledger.output_characters

        # Third result: another ~80 chars - OK (total ~240)
        result3 = self.MockResult(
            proposal={"key": "z" * 70},
            usage=self.MockUsage(total_tokens=None)
        )
        ledger.record_result(result3)
        assert ledger.output_characters <= 250

        # Fourth result: another ~80 chars - FAIL (would exceed 250)
        result4 = self.MockResult(
            proposal={"key": "w" * 70},
            usage=self.MockUsage(total_tokens=None)
        )
        with pytest.raises(ProviderBudgetExceeded, match="max_output_characters exceeded"):
            ledger.record_result(result4)

    def test_max_total_tokens_ceiling_enforced(self):
        """ProviderBudgetLedger must enforce max_total_tokens ceiling when set."""
        budget = ProviderBudget(
            max_requests=100,
            max_input_characters=1_000_000,
            max_output_characters=1_000_000,
            max_total_tokens=1000
        )
        ledger = ProviderBudgetLedger(budget=budget)

        # First result: 600 tokens - OK
        result1 = self.MockResult(
            proposal=None,
            usage=self.MockUsage(total_tokens=600)
        )
        ledger.record_result(result1)
        assert ledger.total_tokens == 600

        # Second result: 300 tokens - OK (total 900)
        result2 = self.MockResult(
            proposal=None,
            usage=self.MockUsage(total_tokens=300)
        )
        ledger.record_result(result2)
        assert ledger.total_tokens == 900

        # Third result: 200 tokens - FAIL (would be 1100 > 1000)
        result3 = self.MockResult(
            proposal=None,
            usage=self.MockUsage(total_tokens=200)
        )
        with pytest.raises(ProviderBudgetExceeded, match="max_total_tokens exceeded"):
            ledger.record_result(result3)

        # Tokens did not increment
        assert ledger.total_tokens == 900


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
