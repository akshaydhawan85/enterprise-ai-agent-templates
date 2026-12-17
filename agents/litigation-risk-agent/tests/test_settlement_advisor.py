"""Tests for settlement_advisor.py - 22 tests covering BATNA/ZOPA, Nash, decision trees."""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.settlement_advisor import (
    determine_complexity, project_litigation_costs, calculate_batna,
    calculate_zopa, nash_bargaining_solution, build_decision_tree,
    generate_scenarios, compute_settlement_analysis,
)


class TestDetermineComplexity:
    def test_class_action_is_mega(self):
        assert determine_complexity(1_000_000, 1, True, []) == "mega"

    def test_large_damages_is_mega(self):
        assert determine_complexity(100_000_000, 1, False, []) == "mega"

    def test_many_plaintiffs_is_mega(self):
        assert determine_complexity(1_000_000, 200, False, []) == "mega"

    def test_antitrust_is_complex(self):
        assert determine_complexity(1_000_000, 1, False, ["antitrust"]) == "complex"

    def test_small_contract_is_simple(self):
        assert determine_complexity(500_000, 1, False, ["contract"]) == "simple"


class TestLitigationCosts:
    def test_returns_phases(self):
        result = project_litigation_costs("complex", "pleadings")
        assert "phases" in result
        assert len(result["phases"]) > 0

    def test_total_positive(self):
        result = project_litigation_costs("complex", "pleadings")
        assert result["total_mid"] > 0

    def test_later_stage_less_remaining(self):
        early = project_litigation_costs("complex", "pleadings")
        late = project_litigation_costs("complex", "pre_trial")
        assert late["total_mid"] < early["total_mid"]


class TestBATNA:
    def test_defendant_batna_includes_costs(self):
        batna = calculate_batna(1_000_000, 0.3, 500_000, 24, is_defendant=True)
        assert batna >= 500_000  # At least the litigation costs

    def test_plaintiff_batna_nets_costs(self):
        batna = calculate_batna(1_000_000, 0.8, 200_000, 24, is_defendant=False)
        # Plaintiff BATNA = prob * PV(judgment) - costs, should be positive at high prob
        assert batna > 0

    def test_higher_probability_changes_batna(self):
        low_prob = calculate_batna(1_000_000, 0.3, 500_000, 24, is_defendant=True)
        high_prob = calculate_batna(1_000_000, 0.8, 500_000, 24, is_defendant=True)
        assert high_prob < low_prob  # probability_of_winning is the defendant's own: exposure falls as it rises

    def test_discount_rate_reduces_value(self):
        no_discount = calculate_batna(1_000_000, 0.5, 0, 24, discount_rate=0.0, is_defendant=True)
        with_discount = calculate_batna(1_000_000, 0.5, 0, 24, discount_rate=0.1, is_defendant=True)
        assert with_discount < no_discount


class TestZOPA:
    def test_zopa_exists_when_overlap(self):
        result = calculate_zopa(800_000, 400_000)
        assert result["zopa_exists"] is True
        assert result["zopa_low"] == 400_000
        assert result["zopa_high"] == 800_000

    def test_no_zopa_when_no_overlap(self):
        result = calculate_zopa(300_000, 500_000)
        assert result["zopa_exists"] is False
        assert result["gap"] > 0

    def test_zopa_size(self):
        result = calculate_zopa(1_000_000, 600_000)
        assert result["zopa_size"] == 400_000


class TestNashBargaining:
    def test_equal_power_is_midpoint(self):
        nash = nash_bargaining_solution(800_000, 400_000, 0.5)
        expected = 400_000 + 0.5 * (800_000 - 400_000)
        assert abs(nash - expected) < 1.0

    def test_defendant_power_shifts_down(self):
        equal = nash_bargaining_solution(800_000, 400_000, 0.5)
        defendant_strong = nash_bargaining_solution(800_000, 400_000, 0.7)
        assert defendant_strong < equal

    def test_no_zopa_returns_midpoint(self):
        nash = nash_bargaining_solution(300_000, 500_000)
        assert nash == 400_000


class TestDecisionTree:
    def test_returns_branches(self):
        tree = build_decision_tree(1_000_000, 0.6, 500_000, 300_000)
        assert "branches" in tree
        assert len(tree["branches"]) == 3

    def test_optimal_strategy_identified(self):
        tree = build_decision_tree(1_000_000, 0.6, 500_000, 300_000)
        assert tree["optimal_strategy"] in ["settle", "trial", "trial_with_appeal"]

    def test_settlement_advantage_calculated(self):
        tree = build_decision_tree(5_000_000, 0.8, 1_000_000, 600_000)
        assert "settlement_advantage" in tree


class TestScenarios:
    def test_returns_four_scenarios(self):
        scenarios = generate_scenarios(1_000_000, 0.5, 500_000, 300_000, 700_000)
        assert len(scenarios) == 4

    def test_scenarios_have_required_fields(self):
        scenarios = generate_scenarios(1_000_000, 0.5, 500_000, 300_000, 700_000)
        for s in scenarios:
            assert "name" in s
            assert "total_cost" in s
            assert "probability" in s


class TestFullSettlementAnalysis:
    def test_returns_complete_analysis(self):
        result = compute_settlement_analysis(
            expected_judgment=5_000_000, probability_of_liability=0.6,
            defense_costs=500_000, plaintiff_costs=300_000,
        )
        assert "defendant_batna" in result
        assert "plaintiff_batna" in result
        assert "zopa" in result
        assert "nash_point" in result
        assert "recommendation" in result

    def test_recommendation_mentions_settlement_when_appropriate(self):
        result = compute_settlement_analysis(
            expected_judgment=5_000_000, probability_of_liability=0.7,
            defense_costs=500_000, plaintiff_costs=300_000,
        )
        assert "settlement" in result["recommendation"].lower() or "settle" in result["recommendation"].lower()
