"""
Tests for analysis/ratio_engine.py — Financial ratio computation and trend analysis.
"""

import pytest
from analysis.ratio_engine import RatioEngine, _safe_divide, ratio_engine
from models.schemas import FinancialRatios, FinancialStatement, RatioTrend


class TestSafeDivide:

    def test_normal_division(self):
        assert _safe_divide(10, 5) == 2.0

    def test_zero_denominator_returns_default(self):
        assert _safe_divide(10, 0) == 0.0

    def test_near_zero_denominator_returns_default(self):
        assert _safe_divide(10, 0.0001) == 0.0

    def test_custom_default(self):
        assert _safe_divide(10, 0, default=99.0) == 99.0

    def test_negative_division(self):
        assert _safe_divide(-10, 5) == -2.0


class TestRatioEngine:

    def test_compute_ratios_returns_financial_ratios(self, single_statement):
        engine = RatioEngine()
        ratios = engine.compute_ratios(single_statement)
        assert isinstance(ratios, FinancialRatios)
        assert ratios.fiscal_year == 2023

    def test_current_ratio_positive(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.current_ratio > 0

    def test_dscr_positive_for_healthy(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.dscr > 0

    def test_interest_coverage_positive(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.interest_coverage > 0

    def test_debt_to_equity_computed(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.debt_to_equity >= 0

    def test_profitability_margins(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.gross_margin > 0
        assert ratios.operating_margin > 0
        assert ratios.net_margin > 0
        assert ratios.ebitda_margin > 0

    def test_roe_and_roa(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.roe > 0
        assert ratios.roa > 0

    def test_dso_positive(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.dso > 0

    def test_asset_turnover(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.asset_turnover > 0

    def test_working_capital_positive_healthy(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.working_capital > 0

    def test_all_values_rounded(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        # Check that ratios are rounded to 4 decimals
        assert ratios.current_ratio == round(ratios.current_ratio, 4)
        assert ratios.gross_margin == round(ratios.gross_margin, 4)

    def test_leverage_ratio(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.leverage_ratio > 0
        assert ratios.debt_to_assets > 0
        assert ratios.debt_to_assets < 1.0  # Healthy company

    def test_inventory_turnover(self, single_statement):
        ratios = ratio_engine.compute_ratios(single_statement)
        assert ratios.inventory_turnover > 0


class TestMultiYearRatios:

    def test_compute_multi_year(self, healthy_statements):
        ratios = ratio_engine.compute_multi_year(healthy_statements)
        assert len(ratios) == 3
        # Should be sorted most recent first
        assert ratios[0].fiscal_year == 2023
        assert ratios[1].fiscal_year == 2022
        assert ratios[2].fiscal_year == 2021

    def test_revenue_growth_reflected(self, healthy_statements):
        ratios = ratio_engine.compute_multi_year(healthy_statements)
        # Revenue grew each year, so DSO should be computed for each
        for r in ratios:
            assert r.dso > 0

    def test_empty_statements(self):
        ratios = ratio_engine.compute_multi_year([])
        assert ratios == []

    def test_single_statement_list(self, single_statement):
        ratios = ratio_engine.compute_multi_year([single_statement])
        assert len(ratios) == 1


class TestTrendAnalysis:

    def test_trends_require_two_years(self, single_statement):
        ratios = ratio_engine.compute_multi_year([single_statement])
        trends = ratio_engine.analyze_trends(ratios)
        assert trends == []

    def test_trends_computed_for_multi_year(self, healthy_statements):
        ratios = ratio_engine.compute_multi_year(healthy_statements)
        trends = ratio_engine.analyze_trends(ratios)
        assert len(trends) > 0
        assert isinstance(trends[0], RatioTrend)

    def test_trend_has_all_fields(self, healthy_statements):
        ratios = ratio_engine.compute_multi_year(healthy_statements)
        trends = ratio_engine.analyze_trends(ratios)
        for t in trends:
            assert t.ratio_name
            assert t.current_value is not None
            assert t.prior_value is not None
            assert t.change_pct is not None
            assert t.trend in ("improving", "stable", "deteriorating")
            assert t.assessment

    def test_key_ratios_included(self, healthy_statements):
        ratios = ratio_engine.compute_multi_year(healthy_statements)
        trends = ratio_engine.analyze_trends(ratios)
        names = {t.ratio_name for t in trends}
        assert "Current Ratio" in names
        assert "DSCR" in names
        assert "Gross Margin" in names
        assert "Net Margin" in names
        assert "Return on Equity" in names

    def test_stable_trend_threshold(self, healthy_statements):
        """Changes < 3% should be classified as stable."""
        ratios = ratio_engine.compute_multi_year(healthy_statements)
        trends = ratio_engine.analyze_trends(ratios)
        for t in trends:
            if abs(t.change_pct) < 3.0:
                assert t.trend == "stable"

    def test_improving_assessment_text(self, healthy_statements):
        ratios = ratio_engine.compute_multi_year(healthy_statements)
        trends = ratio_engine.analyze_trends(ratios)
        improving = [t for t in trends if t.trend == "improving"]
        for t in improving:
            assert "improved" in t.assessment.lower() or "positive" in t.assessment.lower()
