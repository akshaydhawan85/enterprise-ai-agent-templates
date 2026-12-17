"""Tests for the budget analysis service (25+ tests)."""

from __future__ import annotations

import pytest

from backend.app.services.budget_analyzer import BudgetAnalyzer


@pytest.fixture
def analyzer():
    return BudgetAnalyzer()


@pytest.fixture
def nih_analyzer():
    return BudgetAnalyzer(program_type="nih")


# ---------- Cost Allowability ----------

class TestCostAllowability:
    def test_normal_cost_allowable(self, analyzer):
        ok, notes = analyzer.check_allowability("Office supplies for program staff", "supplies")
        assert ok is True

    def test_entertainment_unallowable(self, analyzer):
        ok, notes = analyzer.check_allowability("Entertainment for annual gala", "other_direct")
        assert ok is False
        assert "entertainment" in notes.lower()

    def test_alcohol_unallowable(self, analyzer):
        ok, notes = analyzer.check_allowability("Alcoholic beverages for reception", "other_direct")
        assert ok is False

    def test_lobbying_unallowable(self, analyzer):
        ok, notes = analyzer.check_allowability("Lobbying activities for policy change", "contractual")
        assert ok is False

    def test_fines_unallowable(self, analyzer):
        ok, notes = analyzer.check_allowability("Fines and penalties from audit", "other_direct")
        assert ok is False

    def test_bad_debt_unallowable(self, analyzer):
        ok, notes = analyzer.check_allowability("Bad debt write-off", "other_direct")
        assert ok is False

    def test_fundraising_unallowable(self, analyzer):
        ok, notes = analyzer.check_allowability("Fundraising campaign costs", "other_direct")
        assert ok is False

    def test_personnel_allowable(self, analyzer):
        ok, notes = analyzer.check_allowability("Project Director salary", "personnel")
        assert ok is True

    def test_travel_allowable(self, analyzer):
        ok, notes = analyzer.check_allowability("Domestic travel for site visits", "travel")
        assert ok is True


# ---------- Prior Approval ----------

class TestPriorApproval:
    def test_foreign_travel_needs_approval(self, analyzer):
        needed, note = analyzer.check_prior_approval("International travel to Geneva", "travel", 5000)
        assert needed is True

    def test_equipment_above_threshold_needs_approval(self, analyzer):
        needed, note = analyzer.check_prior_approval("Server equipment", "equipment", 6000)
        assert needed is True

    def test_supplies_no_approval(self, analyzer):
        needed, note = analyzer.check_prior_approval("Pens and paper", "supplies", 100)
        assert needed is False

    def test_pre_award_costs_need_approval(self, analyzer):
        needed, note = analyzer.check_prior_approval("Pre-award planning costs", "other_direct", 3000)
        assert needed is True

    def test_participant_support_needs_approval(self, analyzer):
        needed, note = analyzer.check_prior_approval("Participant support stipends", "other_direct", 10000)
        assert needed is True


# ---------- Salary Reasonableness ----------

class TestSalaryReasonableness:
    def test_nih_salary_cap_exceeded(self, nih_analyzer):
        flag = nih_analyzer.check_salary_reasonableness(250_000, "PI", 1.0)
        assert flag is not None
        assert flag["type"] == "salary_cap_exceeded"

    def test_nih_salary_within_cap(self, nih_analyzer):
        flag = nih_analyzer.check_salary_reasonableness(200_000, "PI", 1.0)
        assert flag is None

    def test_no_cap_no_flag(self, analyzer):
        flag = analyzer.check_salary_reasonableness(300_000, "Director", 1.0)
        assert flag is None

    def test_fte_adjusted_salary(self, nih_analyzer):
        flag = nih_analyzer.check_salary_reasonableness(150_000, "Co-PI", 0.5)
        assert flag is not None  # 300k annualized


# ---------- Indirect Cost Analysis ----------

class TestIndirectCosts:
    def test_no_indirect_costs(self, analyzer):
        items = [{"category": "personnel", "federal_amount": 100000}]
        result = analyzer.analyze_indirect_costs(items)
        assert result.rate_type == "none"

    def test_de_minimis_within_limits(self, analyzer):
        items = [
            {"category": "personnel", "federal_amount": 100000},
            {"category": "indirect", "federal_amount": 10000},
        ]
        result = analyzer.analyze_indirect_costs(items)
        assert result.rate_type == "de_minimis"
        assert result.is_within_limits is True

    def test_de_minimis_exceeds(self, analyzer):
        items = [
            {"category": "personnel", "federal_amount": 100000},
            {"category": "indirect", "federal_amount": 20000},
        ]
        result = analyzer.analyze_indirect_costs(items)
        assert result.is_within_limits is False

    def test_negotiated_rate_within(self, analyzer):
        items = [
            {"category": "personnel", "federal_amount": 100000},
            {"category": "indirect", "federal_amount": 45000},
        ]
        result = analyzer.analyze_indirect_costs(items, negotiated_rate=0.50)
        assert result.rate_type == "negotiated"
        assert result.is_within_limits is True

    def test_negotiated_rate_exceeded(self, analyzer):
        items = [
            {"category": "personnel", "federal_amount": 100000},
            {"category": "indirect", "federal_amount": 60000},
        ]
        result = analyzer.analyze_indirect_costs(items, negotiated_rate=0.50)
        assert result.is_within_limits is False


# ---------- Match Analysis ----------

class TestMatchAnalysis:
    def test_not_required(self, analyzer):
        items = [{"category": "personnel", "federal_amount": 100000, "non_federal_amount": 0}]
        result = analyzer.analyze_match(items, False, None)
        assert result.meets_requirement is True

    def test_match_met(self, analyzer):
        items = [{"category": "personnel", "federal_amount": 75000, "non_federal_amount": 25000}]
        result = analyzer.analyze_match(items, True, 0.25)
        assert result.meets_requirement is True

    def test_match_shortfall(self, analyzer):
        items = [{"category": "personnel", "federal_amount": 90000, "non_federal_amount": 10000}]
        result = analyzer.analyze_match(items, True, 0.25)
        assert result.meets_requirement is False


# ---------- Category Reasonableness ----------

class TestCategoryReasonableness:
    def test_excessive_travel_flagged(self, analyzer):
        totals = {"travel": 50000}
        flags = analyzer.check_category_reasonableness(totals, 100000)
        assert any(f["category"] == "travel" for f in flags)

    def test_normal_personnel_not_flagged(self, analyzer):
        totals = {"personnel": 50000}
        flags = analyzer.check_category_reasonableness(totals, 100000)
        personnel_flags = [f for f in flags if f["category"] == "personnel"]
        assert len(personnel_flags) == 0

    def test_excessive_contractual_flagged(self, analyzer):
        totals = {"contractual": 60000}
        flags = analyzer.check_category_reasonableness(totals, 100000)
        assert any(f["category"] == "contractual" for f in flags)


# ---------- Full Budget Analysis ----------

class TestFullAnalysis:
    def test_clean_budget(self, analyzer, budget_items):
        report = analyzer.analyze_budget("app1", budget_items)
        assert report.total_budget > 0
        assert report.overall_assessment

    def test_unallowable_detected(self, analyzer):
        items = [
            {"category": "other_direct", "description": "Entertainment costs", "federal_amount": 5000, "non_federal_amount": 0},
            {"category": "personnel", "description": "Staff salary", "federal_amount": 80000, "non_federal_amount": 0},
        ]
        report = analyzer.analyze_budget("app1", items)
        assert len(report.unallowable_costs) > 0

    def test_category_breakdown_populated(self, analyzer, budget_items):
        report = analyzer.analyze_budget("app1", budget_items)
        assert "personnel" in report.category_breakdown

    def test_cost_sharing_analysis(self, analyzer, budget_items):
        report = analyzer.analyze_budget("app1", budget_items, cost_sharing_required=True, cost_sharing_ratio=0.10)
        assert report.match_analysis is not None
        assert report.match_analysis.required is True
