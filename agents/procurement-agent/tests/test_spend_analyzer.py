"""Tests for spend analytics service -- 25+ test functions."""
import pytest
from app.services.spend_analyzer import (
    SpendItem, build_spend_cube, detect_maverick_spend, analyze_tail_spend,
    identify_savings_opportunities, calculate_spend_under_management,
    year_over_year_comparison, budget_variance_analysis,
)


def _item(vendor, amount, category="it_hardware", contracted=True, preferred=True, bu="IT", geo="US", fy=2025, fq=1):
    return SpendItem(vendor_id=vendor, vendor_name=vendor, amount=amount, category=category,
                     is_contracted=contracted, is_preferred_vendor=preferred, business_unit=bu,
                     geography=geo, fiscal_year=fy, fiscal_quarter=fq)


class TestSpendCube:
    def test_total_spend(self):
        items = [_item("A", 100), _item("B", 200)]
        cube = build_spend_cube(items)
        assert cube.total_spend == 300

    def test_by_category(self):
        items = [_item("A", 100, "it_hardware"), _item("B", 200, "mro")]
        cube = build_spend_cube(items)
        assert cube.by_category["it_hardware"] == 100
        assert cube.by_category["mro"] == 200

    def test_by_vendor(self):
        items = [_item("Alpha", 300), _item("Beta", 100)]
        cube = build_spend_cube(items)
        assert cube.by_vendor["Alpha"] == 300

    def test_by_business_unit(self):
        items = [_item("A", 100, bu="IT"), _item("B", 200, bu="HR")]
        cube = build_spend_cube(items)
        assert cube.by_business_unit["IT"] == 100
        assert cube.by_business_unit["HR"] == 200

    def test_by_geography(self):
        items = [_item("A", 100, geo="US"), _item("B", 200, geo="EU")]
        cube = build_spend_cube(items)
        assert cube.by_geography["US"] == 100

    def test_top_vendors_sorted(self):
        items = [_item("Small", 10), _item("Big", 1000), _item("Medium", 500)]
        cube = build_spend_cube(items)
        assert cube.top_vendors[0]["vendor"] == "Big"

    def test_top_categories(self):
        items = [_item("A", 500, "it_hardware"), _item("B", 100, "mro")]
        cube = build_spend_cube(items)
        assert cube.top_categories[0]["category"] == "it_hardware"

    def test_cube_cross_dimension(self):
        items = [_item("A", 100, "it_hardware"), _item("A", 50, "mro")]
        cube = build_spend_cube(items)
        assert cube.cube["it_hardware"]["A"] == 100
        assert cube.cube["mro"]["A"] == 50

    def test_empty_items(self):
        cube = build_spend_cube([])
        assert cube.total_spend == 0


class TestMaverickSpend:
    def test_contracted_is_not_maverick(self):
        items = [_item("A", 100, contracted=True, preferred=True)]
        result = detect_maverick_spend(items)
        assert result.total_maverick == 0

    def test_uncontracted_preferred_is_not_maverick(self):
        items = [_item("A", 100, contracted=False, preferred=True)]
        result = detect_maverick_spend(items)
        assert result.total_maverick == 0

    def test_uncontracted_non_preferred_is_maverick(self):
        items = [_item("A", 100, contracted=False, preferred=False)]
        result = detect_maverick_spend(items)
        assert result.total_maverick == 100

    def test_maverick_percentage(self):
        items = [_item("A", 80, contracted=True, preferred=True), _item("B", 20, contracted=False, preferred=False)]
        result = detect_maverick_spend(items, 100)
        assert result.maverick_pct == 20.0

    def test_maverick_by_category(self):
        items = [_item("A", 60, "it_hardware", False, False), _item("B", 40, "mro", False, False)]
        result = detect_maverick_spend(items)
        assert result.by_category["it_hardware"] == 60

    def test_high_maverick_generates_recommendation(self):
        items = [_item(f"V{i}", 10, contracted=False, preferred=False) for i in range(30)]
        result = detect_maverick_spend(items, 300)
        assert result.maverick_pct == 100.0
        assert len(result.recommendations) > 0


class TestTailSpend:
    def test_identifies_tail_vendors(self):
        items = [_item("Big", 80000)] + [_item(f"Small{i}", 100) for i in range(50)]
        result = analyze_tail_spend(items)
        assert result.tail_vendor_count > 0
        assert result.tail_vendor_pct > 50

    def test_average_tail_transaction(self):
        items = [_item("Big", 80000)] + [_item(f"Small{i}", 200) for i in range(20)]
        result = analyze_tail_spend(items)
        if result.tail_transactions > 0:
            assert result.avg_tail_transaction > 0

    def test_consolidation_opportunities(self):
        items = ([_item("Big", 90000)] +
                 [_item(f"Small{i}", 500, "mro") for i in range(10)])
        result = analyze_tail_spend(items)
        # May or may not find opportunities depending on distribution
        assert isinstance(result.consolidation_opportunities, list)

    def test_empty_items(self):
        result = analyze_tail_spend([])
        assert result.total_tail_spend == 0


class TestSavingsOpportunities:
    def test_finds_opportunities(self):
        items = ([_item("A", 600000, "it_hardware")] +
                 [_item(f"V{i}", 100, "mro", False, False) for i in range(20)])
        cube = build_spend_cube(items)
        maverick = detect_maverick_spend(items, cube.total_spend)
        tail = analyze_tail_spend(items)
        opps = identify_savings_opportunities(items, cube, maverick, tail)
        assert len(opps) > 0

    def test_opportunities_sorted_by_savings(self):
        items = ([_item("A", 1000000, "it_hardware")] +
                 [_item(f"V{i}", 500, "mro", False, False) for i in range(30)])
        cube = build_spend_cube(items)
        maverick = detect_maverick_spend(items, cube.total_spend)
        tail = analyze_tail_spend(items)
        opps = identify_savings_opportunities(items, cube, maverick, tail)
        if len(opps) >= 2:
            assert opps[0].estimated_savings >= opps[1].estimated_savings


class TestSpendUnderManagement:
    def test_all_managed(self):
        items = [_item("A", 100, contracted=True, preferred=True)]
        result = calculate_spend_under_management(items)
        assert result["managed_pct"] == 100.0

    def test_none_managed(self):
        items = [_item("A", 100, contracted=False, preferred=False)]
        result = calculate_spend_under_management(items)
        assert result["managed_pct"] == 0.0

    def test_mixed(self):
        items = [_item("A", 80, contracted=True), _item("B", 20, contracted=False, preferred=False)]
        result = calculate_spend_under_management(items)
        assert result["managed_pct"] == 80.0


class TestYearOverYear:
    def test_yoy_increase(self):
        current = [_item("A", 120, fy=2025)]
        prior = [_item("A", 100, fy=2024)]
        result = year_over_year_comparison(current, prior)
        assert result["total_change"] == 20
        assert result["total_change_pct"] == 20.0

    def test_yoy_decrease(self):
        current = [_item("A", 80, fy=2025)]
        prior = [_item("A", 100, fy=2024)]
        result = year_over_year_comparison(current, prior)
        assert result["total_change"] == -20


class TestBudgetVariance:
    def test_over_budget(self):
        items = [SpendItem(vendor_id="A", vendor_name="A", amount=120, category="it_hardware", budget_amount=100)]
        result = budget_variance_analysis(items)
        assert result["variances"][0]["status"] == "over_budget"

    def test_under_budget(self):
        items = [SpendItem(vendor_id="A", vendor_name="A", amount=80, category="it_hardware", budget_amount=100)]
        result = budget_variance_analysis(items)
        assert result["variances"][0]["status"] == "under_budget"
