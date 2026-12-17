"""Tests for damages_estimator.py - 28 tests covering all damages categories."""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.damages_estimator import (
    estimate_compensatory_damages, estimate_punitive_damages,
    estimate_statutory_damages, estimate_treble_damages,
    calculate_fee_shifting, compute_expected_value,
    estimate_full_damages, PUNITIVE_CAPS, STATUTORY_PENALTIES,
)


class TestCompensatoryDamages:
    def test_returns_list_of_components(self):
        result = estimate_compensatory_damages(1_000_000, ["contract"])
        assert isinstance(result, list)
        assert len(result) >= 2

    def test_lost_profits_is_positive(self):
        result = estimate_compensatory_damages(5_000_000, ["contract"], fact_strength=7.0)
        lost_profits = [c for c in result if c.subcategory == "lost_profits"][0]
        assert lost_profits.mid > 0

    def test_higher_fact_strength_increases_damages(self):
        low = estimate_compensatory_damages(1_000_000, ["contract"], fact_strength=3.0)
        high = estimate_compensatory_damages(1_000_000, ["contract"], fact_strength=9.0)
        lp_low = [c for c in low if c.subcategory == "lost_profits"][0]
        lp_high = [c for c in high if c.subcategory == "lost_profits"][0]
        assert lp_high.mid > lp_low.mid

    def test_consequential_damages_for_contract(self):
        result = estimate_compensatory_damages(1_000_000, ["contract"])
        consequential = [c for c in result if c.subcategory == "consequential"]
        assert len(consequential) == 1

    def test_no_consequential_for_employment(self):
        result = estimate_compensatory_damages(1_000_000, ["employment"])
        consequential = [c for c in result if c.subcategory == "consequential"]
        assert len(consequential) == 0

    def test_multi_plaintiff_increases_damages(self):
        single = estimate_compensatory_damages(1_000_000, ["contract"], num_plaintiffs=1)
        multi = estimate_compensatory_damages(1_000_000, ["contract"], num_plaintiffs=100)
        single_total = sum(c.mid for c in single)
        multi_total = sum(c.mid for c in multi)
        assert multi_total > single_total

    def test_low_always_less_than_high(self):
        result = estimate_compensatory_damages(1_000_000, ["tort"])
        for c in result:
            assert c.low <= c.mid <= c.high

    def test_zero_claimed_uses_default(self):
        result = estimate_compensatory_damages(0, ["contract"])
        total = sum(c.mid for c in result)
        assert total > 0


class TestPunitiveDamages:
    def test_basic_punitive(self):
        result = estimate_punitive_damages(1_000_000, conduct_egregiousness=7.0)
        assert result.mid > 0

    def test_zero_compensatory_returns_zero(self):
        result = estimate_punitive_damages(0)
        assert result.mid == 0

    def test_state_cap_applied(self):
        result = estimate_punitive_damages(1_000_000, jurisdiction_state="TX", conduct_egregiousness=9.0)
        assert result.mid <= 1_000_000 * 2 + 200_000  # TX cap

    def test_higher_egregiousness_increases_punitive(self):
        low = estimate_punitive_damages(1_000_000, conduct_egregiousness=3.0)
        high = estimate_punitive_damages(1_000_000, conduct_egregiousness=9.0)
        assert high.mid > low.mid

    def test_repeat_offender_enhancement(self):
        normal = estimate_punitive_damages(1_000_000, conduct_egregiousness=7.0, repeat_offender=False)
        repeat = estimate_punitive_damages(1_000_000, conduct_egregiousness=7.0, repeat_offender=True)
        assert repeat.mid >= normal.mid

    def test_constitutional_limit(self):
        result = estimate_punitive_damages(100_000, conduct_egregiousness=10.0)
        assert result.mid <= 100_000 * 9  # Single digit ratio


class TestStatutoryDamages:
    def test_tcpa_damages(self):
        result = estimate_statutory_damages("TCPA", num_violations=1000)
        assert result.mid > 0
        assert result.low <= result.mid <= result.high

    def test_willful_multiplier(self):
        normal = estimate_statutory_damages("TCPA", num_violations=100, willful=False)
        willful = estimate_statutory_damages("TCPA", num_violations=100, willful=True)
        assert willful.mid > normal.mid

    def test_unknown_statute_returns_zero(self):
        result = estimate_statutory_damages("UNKNOWN_STATUTE")
        assert result.mid == 0

    def test_class_action_cap(self):
        result = estimate_statutory_damages("FDCPA", num_violations=100000, is_class_action=True)
        assert result.high <= 500_000  # FDCPA class cap

    def test_employer_size_cap(self):
        small = estimate_statutory_damages("Title_VII", employer_size=50)
        large = estimate_statutory_damages("Title_VII", employer_size=1000)
        # Larger employer has higher cap, so max per violation is higher
        assert large.high >= small.high


class TestTrebleDamages:
    def test_antitrust_treble(self):
        result = estimate_treble_damages(1_000_000, "antitrust", willfulness_score=8.0)
        assert result.mid > 0

    def test_no_treble_for_contract(self):
        result = estimate_treble_damages(1_000_000, "contract")
        assert result.mid == 0

    def test_higher_willfulness_increases_treble(self):
        low = estimate_treble_damages(1_000_000, "antitrust", willfulness_score=3.0)
        high = estimate_treble_damages(1_000_000, "antitrust", willfulness_score=9.0)
        assert high.mid > low.mid


class TestFeeShifting:
    def test_fee_shifting_when_applicable(self):
        result = calculate_fee_shifting(500_000, fee_shifting_applicable=True, prevailing_probability=0.7)
        assert result.mid > 0

    def test_no_fee_shifting_when_not_applicable(self):
        result = calculate_fee_shifting(500_000, fee_shifting_applicable=False)
        assert result.mid == 0


class TestExpectedValue:
    def test_basic_expected_value(self):
        ev = compute_expected_value(100_000, 500_000, 1_000_000, 0.5)
        expected = (100_000 + 500_000 + 1_000_000) / 3.0 * 0.5
        assert abs(ev - expected) < 1.0

    def test_zero_probability_returns_zero(self):
        ev = compute_expected_value(100_000, 500_000, 1_000_000, 0.0)
        assert ev == 0.0


class TestFullDamagesEstimation:
    def test_returns_all_categories(self):
        result = estimate_full_damages(5_000_000, ["contract"], liability_probability=0.6)
        assert "compensatory" in result
        assert "punitive" in result
        assert "statutory" in result
        assert "total" in result
        assert "expected_value" in result

    def test_total_equals_sum(self):
        result = estimate_full_damages(5_000_000, ["contract"])
        total_mid = result["compensatory"]["mid"] + result["punitive"]["mid"] + result["statutory"]["mid"]
        assert abs(result["total"]["mid"] - total_mid) < 1.0

    def test_components_list_populated(self):
        result = estimate_full_damages(5_000_000, ["contract"])
        assert len(result["components"]) >= 2
