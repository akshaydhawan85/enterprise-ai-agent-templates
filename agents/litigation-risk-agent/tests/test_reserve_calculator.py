"""Tests for reserve_calculator.py - 22 tests covering ASC 450, IAS 37, disclosure."""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.reserve_calculator import (
    classify_probability, calculate_reserve_components, calculate_reserve_range,
    determine_disclosure_requirements, generate_disclosure_text,
    calculate_quarterly_change, compute_aggregate_reserve, compute_full_reserve,
)


class TestClassifyProbability:
    def test_probable_asc450(self):
        assert classify_probability(0.80, "ASC 450") == "probable"

    def test_reasonably_possible_asc450(self):
        assert classify_probability(0.50, "ASC 450") == "reasonably_possible"

    def test_remote_asc450(self):
        assert classify_probability(0.10, "ASC 450") == "remote"

    def test_probable_ias37(self):
        assert classify_probability(0.60, "IAS 37") == "probable"

    def test_possible_ias37(self):
        assert classify_probability(0.30, "IAS 37") == "possible"

    def test_remote_ias37(self):
        assert classify_probability(0.05, "IAS 37") == "remote"

    def test_boundary_at_75_asc450(self):
        assert classify_probability(0.75, "ASC 450") == "probable"

    def test_invalid_probability_raises(self):
        with pytest.raises(ValueError):
            classify_probability(1.5)

    def test_negative_probability_raises(self):
        with pytest.raises(ValueError):
            classify_probability(-0.1)


class TestReserveComponents:
    def test_all_components_positive_when_probable(self):
        result = calculate_reserve_components(100_000, 500_000, 1_000_000, 200_000, probability_of_loss=0.8)
        assert result.damages_component > 0
        assert result.defense_cost_component > 0
        assert result.total > 0

    def test_interest_component_with_rate(self):
        result = calculate_reserve_components(100_000, 500_000, 1_000_000, 200_000,
                                              prejudgment_interest_rate=0.05, time_to_resolution_years=2.0, probability_of_loss=0.5)
        assert result.interest_component > 0

    def test_no_interest_without_rate(self):
        result = calculate_reserve_components(100_000, 500_000, 1_000_000, 200_000, probability_of_loss=0.5)
        assert result.interest_component == 0

    def test_ias37_uses_midpoint(self):
        asc = calculate_reserve_components(100_000, 500_000, 1_000_000, 0, probability_of_loss=0.8, standard="ASC 450")
        ias = calculate_reserve_components(100_000, 500_000, 1_000_000, 0, probability_of_loss=0.8, standard="IAS 37")
        assert ias.damages_component > asc.damages_component  # IAS uses mid, ASC uses low


class TestReserveRange:
    def test_probable_has_accrual(self):
        result = calculate_reserve_range(100_000, 500_000, 1_000_000, 200_000, probability_of_loss=0.8)
        assert result["accrued_amount"] > 0

    def test_remote_has_zero_accrual(self):
        result = calculate_reserve_range(100_000, 500_000, 1_000_000, 200_000, probability_of_loss=0.1)
        assert result["accrued_amount"] == 0.0

    def test_range_ordering(self):
        result = calculate_reserve_range(100_000, 500_000, 1_000_000, 200_000, probability_of_loss=0.8)
        assert result["reserve_low"] <= result["reserve_mid"] <= result["reserve_high"]


class TestDisclosureRequirements:
    def test_probable_requires_accrual(self):
        reqs = determine_disclosure_requirements("probable")
        assert reqs["accrue"] is True
        assert reqs["disclose_in_notes"] is True

    def test_reasonably_possible_disclose_only(self):
        reqs = determine_disclosure_requirements("reasonably_possible")
        assert reqs["accrue"] is False
        assert reqs["disclose_in_notes"] is True

    def test_remote_no_action(self):
        reqs = determine_disclosure_requirements("remote")
        assert reqs["no_action"] is True


class TestDisclosureText:
    def test_probable_mentions_accrued(self):
        text = generate_disclosure_text("Smith v. Corp", "probable", 100_000, 500_000, 200_000, "employment")
        assert "accrued" in text.lower()
        assert "$200,000" in text

    def test_reasonably_possible_mentions_no_accrual(self):
        text = generate_disclosure_text("Smith v. Corp", "reasonably_possible", 100_000, 500_000, 0, "employment")
        assert "no accrual" in text.lower() or "not probable" in text.lower()

    def test_remote_returns_empty(self):
        text = generate_disclosure_text("Smith v. Corp", "remote", 0, 0, 0, "contract")
        assert text == ""


class TestQuarterlyChange:
    def test_increase_detected(self):
        result = calculate_quarterly_change(500_000, 300_000)
        assert result["change_amount"] == 200_000
        assert "increase" in result["classification"]

    def test_decrease_detected(self):
        result = calculate_quarterly_change(200_000, 500_000)
        assert result["change_amount"] == -300_000
        assert "decrease" in result["classification"]

    def test_unchanged(self):
        result = calculate_quarterly_change(500_000, 500_000)
        assert result["classification"] == "unchanged"


class TestAggregateReserve:
    def test_sums_correctly(self):
        cases = [
            {"accrued_amount": 100_000, "reserve_low": 80_000, "reserve_mid": 100_000, "reserve_high": 150_000},
            {"accrued_amount": 200_000, "reserve_low": 150_000, "reserve_mid": 200_000, "reserve_high": 300_000},
        ]
        result = compute_aggregate_reserve(cases)
        assert result["total_accrued"] == 300_000
        assert result["num_cases"] == 2

    def test_correlation_adjustment(self):
        cases = [
            {"accrued_amount": 100_000, "reserve_low": 80_000, "reserve_mid": 100_000, "reserve_high": 150_000},
            {"accrued_amount": 200_000, "reserve_low": 150_000, "reserve_mid": 200_000, "reserve_high": 300_000},
        ]
        result = compute_aggregate_reserve(cases, correlation_factor=0.3)
        assert result["correlation_adjustment"] > 0
        assert result["adjusted_total"] > result["total_reserve_mid"]

    def test_empty_cases(self):
        result = compute_aggregate_reserve([])
        assert result["num_cases"] == 0
        assert result["total_accrued"] == 0.0


class TestFullReserve:
    def test_complete_output(self):
        result = compute_full_reserve("Smith v. Corp", "employment", 100_000, 500_000, 1_000_000,
                                       200_000, 0.8, "2024Q4")
        assert "classification" in result
        assert "accrued_amount" in result
        assert "disclosure_text" in result
        assert "quarterly_change" in result
