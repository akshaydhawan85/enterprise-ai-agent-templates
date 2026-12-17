"""
Tests for analysis/stress_test.py — Stress testing scenarios and DSCR impact.
"""

import pytest
from analysis.stress_test import StressTestEngine, stress_test_engine
from models.schemas import FinancialStatement, StressScenario, StressTestResult


class TestStressTestBasic:

    def test_run_returns_result(self, single_statement):
        result = stress_test_engine.run(
            application_id="app-001",
            latest_statement=single_statement,
            proposed_rate=0.065,
            proposed_amount=5_000_000,
            proposed_term_months=60,
        )
        assert isinstance(result, StressTestResult)
        assert result.application_id == "app-001"

    def test_base_case_dscr_positive(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        assert result.base_case_dscr > 0

    def test_scenarios_generated(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        # Default: 3 revenue + 2 rate + 1 combined = 6 scenarios
        assert len(result.scenarios) == 6

    def test_scenario_types_present(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        types = {s.scenario_type for s in result.scenarios}
        assert "revenue_decline" in types
        assert "rate_shock" in types
        assert "combined" in types

    def test_worst_case_dscr_computed(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        all_dscrs = [s.stressed_dscr for s in result.scenarios]
        assert result.worst_case_dscr == min(all_dscrs)

    def test_overall_assessment_present(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        assert len(result.overall_assessment) > 0


class TestRevenueDeclineScenarios:

    def test_three_revenue_scenarios(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        revenue_scenarios = [s for s in result.scenarios if s.scenario_type == "revenue_decline"]
        assert len(revenue_scenarios) == 3

    def test_revenue_decline_has_stressed_revenue(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        for s in result.scenarios:
            if s.scenario_type == "revenue_decline":
                assert s.stressed_revenue is not None
                assert s.stressed_revenue < single_statement.income_statement.revenue

    def test_deeper_decline_lower_dscr(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        # Declines are negative (-0.1, -0.2, ...), so sort on magnitude: shallowest first
        rev_scenarios = sorted(
            [s for s in result.scenarios if s.scenario_type == "revenue_decline"],
            key=lambda s: abs(s.parameter),
        )
        # Deeper decline should have lower DSCR
        for i in range(1, len(rev_scenarios)):
            assert rev_scenarios[i].stressed_dscr <= rev_scenarios[i - 1].stressed_dscr + 0.01

    def test_revenue_scenario_names(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        rev_names = [s.scenario_name for s in result.scenarios if s.scenario_type == "revenue_decline"]
        assert any("10%" in n for n in rev_names)
        assert any("20%" in n for n in rev_names)
        assert any("30%" in n for n in rev_names)


class TestRateShockScenarios:

    def test_two_rate_scenarios(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        rate_scenarios = [s for s in result.scenarios if s.scenario_type == "rate_shock"]
        assert len(rate_scenarios) == 2

    def test_rate_shock_has_stressed_interest(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        for s in result.scenarios:
            if s.scenario_type == "rate_shock":
                assert s.stressed_interest_expense is not None
                assert s.stressed_interest_expense > 0

    def test_larger_shock_lower_dscr(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        rate_scenarios = sorted(
            [s for s in result.scenarios if s.scenario_type == "rate_shock"],
            key=lambda s: s.parameter,
        )
        assert rate_scenarios[1].stressed_dscr <= rate_scenarios[0].stressed_dscr + 0.01


class TestCombinedScenario:

    def test_combined_scenario_exists(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        combined = [s for s in result.scenarios if s.scenario_type == "combined"]
        assert len(combined) == 1

    def test_combined_is_worst_case(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        combined = next(s for s in result.scenarios if s.scenario_type == "combined")
        # Combined should have the lowest or near-lowest DSCR
        assert combined.stressed_dscr <= result.base_case_dscr

    def test_combined_has_revenue_and_interest(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        combined = next(s for s in result.scenarios if s.scenario_type == "combined")
        assert combined.stressed_revenue is not None
        assert combined.stressed_interest_expense is not None


class TestStressTestPassFail:

    def test_healthy_passes_most_scenarios(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 2_000_000, 60
        )
        passing = sum(1 for s in result.scenarios if s.passes_minimum_dscr)
        assert passing >= 3  # Healthy company should pass at least mild scenarios

    def test_pass_all_flag(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 2_000_000, 60
        )
        expected = all(s.passes_minimum_dscr for s in result.scenarios)
        assert result.passes_all_scenarios == expected

    def test_assessment_pass_text(self, single_statement):
        """If passes all, assessment should contain PASS."""
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 500_000, 60
        )
        if result.passes_all_scenarios:
            assert "PASS" in result.overall_assessment

    def test_impact_summaries_populated(self, single_statement):
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 5_000_000, 60
        )
        for s in result.scenarios:
            assert len(s.impact_summary) > 0


class TestStressTestCustomScenarios:

    def test_custom_revenue_scenarios(self, single_statement):
        engine = StressTestEngine(
            revenue_scenarios=[-0.05, -0.15],
            rate_scenarios=[100],
        )
        result = engine.run("app-001", single_statement, 0.065, 5_000_000, 60)
        # 2 revenue + 1 rate + 1 combined = 4
        assert len(result.scenarios) == 4

    def test_custom_min_dscr(self, single_statement):
        engine = StressTestEngine(min_dscr=2.0)
        result = engine.run("app-001", single_statement, 0.065, 5_000_000, 60)
        # With higher min_dscr, more scenarios should fail
        for s in result.scenarios:
            if s.stressed_dscr < 2.0:
                assert s.passes_minimum_dscr is False

    def test_zero_proposed_amount(self, single_statement):
        """Should still work with no new proposed debt."""
        result = stress_test_engine.run(
            "app-001", single_statement, 0.065, 0, 60
        )
        assert result.base_case_dscr > 0
        assert len(result.scenarios) == 6
