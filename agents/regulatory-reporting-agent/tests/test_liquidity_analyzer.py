"""Tests for LCR and NSFR liquidity calculations (20+ tests)."""

import math
import pytest
from app.services.liquidity_analyzer import (
    LiquidityAnalyzer, LCRComponents, NSFRComponents,
    HAIRCUT_LEVEL2A, HAIRCUT_LEVEL2B_CORP, HAIRCUT_LEVEL2B_EQUITY,
    HAIRCUT_LEVEL2B_RMBS, LEVEL2_CAP_PCT, LEVEL2B_CAP_PCT,
    RETAIL_STABLE_RUNOFF, RETAIL_LESS_STABLE_RUNOFF,
    WHOLESALE_OPERATIONAL_RUNOFF, WHOLESALE_NON_OPERATIONAL_RUNOFF,
    INFLOW_CAP_PCT, ASF_STABLE_RETAIL, RSF_MORTGAGES, RSF_CORPORATE_LOANS,
)


class TestHQLACalculation:
    def test_level1_no_haircut(self, liquidity_analyzer):
        comp = LCRComponents(cash=1000, central_bank_reserves=2000, government_bonds=3000)
        l1, _, _, total, _, _ = liquidity_analyzer.calculate_hqla(comp)
        assert l1 == 6000
        assert total == 6000

    def test_level2a_haircut(self, liquidity_analyzer):
        comp = LCRComponents(cash=100_000, gse_bonds=1000, aa_corporate_bonds=1000)  # Level 1 so the caps don't bind
        _, l2a, _, _, _, _ = liquidity_analyzer.calculate_hqla(comp)
        assert l2a == pytest.approx(2000 * (1 - HAIRCUT_LEVEL2A), abs=1)

    def test_level2b_haircut_corporate(self, liquidity_analyzer):
        comp = LCRComponents(cash=100_000, bbb_corporate_bonds=1000)
        _, _, l2b, _, _, _ = liquidity_analyzer.calculate_hqla(comp)
        expected = 1000 * (1 - HAIRCUT_LEVEL2B_CORP)
        assert l2b == pytest.approx(expected, abs=1)

    def test_level2b_haircut_rmbs(self, liquidity_analyzer):
        comp = LCRComponents(cash=100_000, rmbs=1000)
        _, _, l2b, _, _, _ = liquidity_analyzer.calculate_hqla(comp)
        expected = 1000 * (1 - HAIRCUT_LEVEL2B_RMBS)
        assert l2b == pytest.approx(expected, abs=1)

    def test_level2_cap_40pct(self, liquidity_analyzer):
        # Large Level 2A relative to Level 1
        comp = LCRComponents(cash=100, gse_bonds=10000, aa_corporate_bonds=10000)
        _, _, _, total, l2_cap, _ = liquidity_analyzer.calculate_hqla(comp)
        assert l2_cap is True

    def test_no_level1_means_no_level2(self, liquidity_analyzer):
        # Basel III: Level 2 is capped at 2/3 of Level 1, so without Level 1 none of it counts
        comp = LCRComponents(gse_bonds=1000, bbb_corporate_bonds=1000)
        _, l2a, l2b, total, l2_cap, _ = liquidity_analyzer.calculate_hqla(comp)
        assert (l2a, l2b, total) == (0, 0, 0)
        assert l2_cap is True

    def test_level2_at_most_40pct_of_hqla(self, liquidity_analyzer):
        comp = LCRComponents(cash=1000, gse_bonds=5000)
        l1, l2a, _, total, _, _ = liquidity_analyzer.calculate_hqla(comp)
        assert l2a == pytest.approx(2 / 3 * l1)
        assert l2a / total == pytest.approx(0.40)

    def test_no_cap_needed(self, liquidity_analyzer):
        comp = LCRComponents(cash=10000, gse_bonds=100)
        _, _, _, _, l2_cap, _ = liquidity_analyzer.calculate_hqla(comp)
        assert l2_cap is False


class TestCashOutflows:
    def test_retail_stable_3pct(self, liquidity_analyzer):
        comp = LCRComponents(retail_stable_deposits=10000)
        outflows = liquidity_analyzer.calculate_outflows(comp)
        assert outflows == pytest.approx(10000 * RETAIL_STABLE_RUNOFF)

    def test_retail_less_stable_10pct(self, liquidity_analyzer):
        comp = LCRComponents(retail_less_stable_deposits=10000)
        outflows = liquidity_analyzer.calculate_outflows(comp)
        assert outflows == pytest.approx(10000 * RETAIL_LESS_STABLE_RUNOFF)

    def test_wholesale_non_operational_100pct(self, liquidity_analyzer):
        comp = LCRComponents(wholesale_non_operational=5000)
        outflows = liquidity_analyzer.calculate_outflows(comp)
        assert outflows == 5000

    def test_combined_outflows(self, liquidity_analyzer):
        comp = LCRComponents(
            retail_stable_deposits=10000, retail_less_stable_deposits=5000,
            wholesale_operational=3000, wholesale_non_operational=2000,
        )
        outflows = liquidity_analyzer.calculate_outflows(comp)
        expected = 10000 * 0.03 + 5000 * 0.10 + 3000 * 0.25 + 2000 * 1.0
        assert outflows == pytest.approx(expected)


class TestCashInflows:
    def test_inflows_below_cap(self, liquidity_analyzer):
        comp = LCRComponents(maturing_secured_lending=100, maturing_unsecured_receivables=50)
        inflows, cap_applied = liquidity_analyzer.calculate_inflows(comp, total_outflows=10000)
        assert inflows == 150
        assert cap_applied is False

    def test_inflows_capped_at_75pct(self, liquidity_analyzer):
        comp = LCRComponents(maturing_secured_lending=8000, maturing_unsecured_receivables=5000)
        inflows, cap_applied = liquidity_analyzer.calculate_inflows(comp, total_outflows=10000)
        assert inflows == pytest.approx(10000 * INFLOW_CAP_PCT)
        assert cap_applied is True


class TestLCRRatio:
    def test_lcr_above_minimum(self, liquidity_analyzer):
        comp = LCRComponents(
            cash=5000, government_bonds=5000,
            retail_stable_deposits=10000, retail_less_stable_deposits=5000,
            wholesale_operational=3000,
        )
        result = liquidity_analyzer.calculate_lcr(comp)
        assert result.lcr_ratio > 1.0
        assert result.meets_minimum is True

    def test_lcr_below_minimum(self, liquidity_analyzer):
        comp = LCRComponents(cash=100, wholesale_non_operational=10000)
        result = liquidity_analyzer.calculate_lcr(comp)
        assert result.lcr_ratio < 1.0
        assert result.meets_minimum is False

    def test_lcr_zero_outflows(self, liquidity_analyzer):
        comp = LCRComponents(cash=1000)
        result = liquidity_analyzer.calculate_lcr(comp)
        assert result.lcr_ratio == float("inf")
        assert result.meets_minimum is True

    def test_lcr_full_data(self, liquidity_analyzer, liquidity_data):
        result = liquidity_analyzer.calculate_from_dict(liquidity_data)
        assert "lcr" in result
        assert result["lcr"]["lcr_ratio"] > 0


class TestNSFR:
    def test_asf_calculation(self, liquidity_analyzer):
        comp = NSFRComponents(capital=5000, stable_retail_deposits=10000)
        asf, components = liquidity_analyzer.calculate_asf(comp)
        assert components["capital"] == 5000
        assert components["stable_retail_deposits"] == pytest.approx(10000 * ASF_STABLE_RETAIL)

    def test_rsf_cash_zero(self, liquidity_analyzer):
        comp = NSFRComponents(cash=5000)
        rsf, components = liquidity_analyzer.calculate_rsf(comp)
        assert components["cash"] == 0

    def test_rsf_mortgages(self, liquidity_analyzer):
        comp = NSFRComponents(residential_mortgages=10000)
        rsf, components = liquidity_analyzer.calculate_rsf(comp)
        assert components["residential_mortgages"] == pytest.approx(10000 * RSF_MORTGAGES)

    def test_nsfr_above_minimum(self, liquidity_analyzer):
        comp = NSFRComponents(capital=5000, stable_retail_deposits=15000, corporate_loans=10000)
        result = liquidity_analyzer.calculate_nsfr(comp)
        assert result.nsfr_ratio > 1.0
        assert result.meets_minimum is True

    def test_nsfr_below_minimum(self, liquidity_analyzer):
        comp = NSFRComponents(wholesale_funding_lt1yr=1000, corporate_loans=10000, other_assets=5000)
        result = liquidity_analyzer.calculate_nsfr(comp)
        assert result.nsfr_ratio < 1.0
        assert result.meets_minimum is False

    def test_nsfr_zero_rsf(self, liquidity_analyzer):
        comp = NSFRComponents(capital=5000, cash=10000)
        result = liquidity_analyzer.calculate_nsfr(comp)
        assert result.nsfr_ratio == float("inf")


class TestCombined:
    def test_calculate_all(self, liquidity_analyzer):
        lcr_comp = LCRComponents(cash=5000, government_bonds=3000, retail_stable_deposits=10000)
        nsfr_comp = NSFRComponents(capital=5000, stable_retail_deposits=10000, corporate_loans=8000)
        result = liquidity_analyzer.calculate_all(lcr_comp, nsfr_comp)
        assert "lcr" in result
        assert "nsfr" in result
        assert result["lcr"]["meets_minimum"] is True

    def test_calculate_from_dict(self, liquidity_analyzer, liquidity_data):
        result = liquidity_analyzer.calculate_from_dict(liquidity_data)
        assert "lcr" in result
        assert "nsfr" in result
        assert isinstance(result["lcr"]["lcr_ratio"], float)
        assert isinstance(result["nsfr"]["nsfr_ratio"], float)
