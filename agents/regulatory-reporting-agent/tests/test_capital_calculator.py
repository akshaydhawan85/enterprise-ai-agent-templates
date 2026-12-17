"""Tests for Basel III/IV capital ratio calculator (25+ tests)."""

import pytest
from app.services.capital_calculator import (
    CapitalCalculator, CapitalComponents, CapitalResult,
    RW_GOVERNMENT, RW_BANK, RW_MORTGAGE, RW_CORPORATE, RW_SUBPRIME,
    MIN_CET1_RATIO, MIN_TIER1_RATIO, MIN_TOTAL_CAPITAL_RATIO,
    MIN_LEVERAGE_RATIO, MIN_GSIB_LEVERAGE_RATIO, LOAN_LOSS_RESERVE_RWA_CAP,
)


class TestCET1Calculation:
    def test_cet1_basic(self, capital_calculator):
        comp = CapitalComponents(common_stock=1000, retained_earnings=3000, aoci=-200)
        assert capital_calculator.calculate_cet1(comp) == 3800

    def test_cet1_with_deductions(self, capital_calculator):
        comp = CapitalComponents(common_stock=1000, retained_earnings=3000, aoci=0,
                                 goodwill_deduction=500, intangible_deduction=200, dta_deduction=100)
        assert capital_calculator.calculate_cet1(comp) == 3200

    def test_cet1_floor_at_zero(self, capital_calculator):
        comp = CapitalComponents(common_stock=100, retained_earnings=0,
                                 goodwill_deduction=500)
        assert capital_calculator.calculate_cet1(comp) == 0.0

    def test_cet1_negative_aoci(self, capital_calculator):
        comp = CapitalComponents(common_stock=5000, retained_earnings=2000, aoci=-1000)
        assert capital_calculator.calculate_cet1(comp) == 6000

    def test_cet1_large_bank(self, capital_calculator, capital_components):
        cet1 = capital_calculator.calculate_cet1(capital_components)
        expected = 1_000_000_000 + 3_500_000_000 - 500_000_000 - 1_200_000_000 - 300_000_000 - 200_000_000
        assert cet1 == expected


class TestAdditionalTier1:
    def test_at1_preferred_only(self, capital_calculator):
        comp = CapitalComponents(preferred_stock_at1=500)
        assert capital_calculator.calculate_additional_tier1(comp) == 500

    def test_at1_combined(self, capital_calculator):
        comp = CapitalComponents(preferred_stock_at1=500, subordinated_debt_at1=300)
        assert capital_calculator.calculate_additional_tier1(comp) == 800

    def test_at1_zero(self, capital_calculator):
        comp = CapitalComponents()
        assert capital_calculator.calculate_additional_tier1(comp) == 0


class TestTier2:
    def test_tier2_basic(self, capital_calculator):
        comp = CapitalComponents(subordinated_debt_t2=1000, loan_loss_reserves=200)
        tier2, capped_llr = capital_calculator.calculate_tier2(comp, rwa=50000)
        assert tier2 == 1200
        assert capped_llr == 200

    def test_tier2_llr_cap(self, capital_calculator):
        comp = CapitalComponents(subordinated_debt_t2=1000, loan_loss_reserves=1000)
        tier2, capped_llr = capital_calculator.calculate_tier2(comp, rwa=10000)
        assert capped_llr == 10000 * LOAN_LOSS_RESERVE_RWA_CAP
        assert tier2 == 1000 + capped_llr

    def test_tier2_llr_below_cap(self, capital_calculator):
        comp = CapitalComponents(subordinated_debt_t2=500, loan_loss_reserves=50)
        tier2, capped_llr = capital_calculator.calculate_tier2(comp, rwa=100000)
        assert capped_llr == 50
        assert tier2 == 550


class TestRWACalculation:
    def test_rwa_government_zero_weight(self, capital_calculator):
        comp = CapitalComponents(government_bonds=10000)
        rwa, breakdown = capital_calculator.calculate_rwa(comp)
        assert breakdown["government_bonds"] == 0.0

    def test_rwa_bank_20pct(self, capital_calculator):
        comp = CapitalComponents(bank_exposures=10000)
        rwa, breakdown = capital_calculator.calculate_rwa(comp)
        assert breakdown["bank_exposures"] == 2000

    def test_rwa_mortgage_50pct(self, capital_calculator):
        comp = CapitalComponents(mortgage_exposures=10000)
        rwa, breakdown = capital_calculator.calculate_rwa(comp)
        assert breakdown["mortgage_exposures"] == 5000

    def test_rwa_corporate_100pct(self, capital_calculator):
        comp = CapitalComponents(corporate_exposures=10000)
        rwa, breakdown = capital_calculator.calculate_rwa(comp)
        assert breakdown["corporate_exposures"] == 10000

    def test_rwa_subprime_150pct(self, capital_calculator):
        comp = CapitalComponents(subprime_exposures=10000)
        rwa, breakdown = capital_calculator.calculate_rwa(comp)
        assert breakdown["subprime_exposures"] == 15000

    def test_rwa_total(self, capital_calculator):
        comp = CapitalComponents(
            government_bonds=5000, bank_exposures=3000, mortgage_exposures=10000,
            corporate_exposures=20000, subprime_exposures=500, other_assets=2000,
        )
        rwa, _ = capital_calculator.calculate_rwa(comp)
        expected = 0 + 600 + 5000 + 20000 + 750 + 2000
        assert rwa == expected


class TestFullCalculation:
    def test_meets_minimums_well_capitalized(self, capital_calculator, capital_components):
        result = capital_calculator.calculate(capital_components)
        assert result.meets_minimum_requirements is True

    def test_cet1_ratio(self, capital_calculator):
        comp = CapitalComponents(common_stock=450, retained_earnings=0,
                                 corporate_exposures=10000, total_exposure=10000)
        result = capital_calculator.calculate(comp)
        assert result.cet1_ratio == pytest.approx(0.045, abs=0.001)

    def test_rwa_override(self, capital_calculator):
        comp = CapitalComponents(common_stock=1000, corporate_exposures=5000)
        result = capital_calculator.calculate(comp, rwa_override=20000)
        assert result.rwa == 20000
        assert result.cet1_ratio == pytest.approx(1000 / 20000, abs=0.001)

    def test_leverage_ratio(self, capital_calculator):
        comp = CapitalComponents(common_stock=1000, total_exposure=20000)
        result = capital_calculator.calculate(comp, rwa_override=10000)
        assert result.leverage_ratio == pytest.approx(1000 / 20000, abs=0.001)

    def test_gsib_leverage_minimum(self, capital_calculator):
        comp = CapitalComponents(common_stock=400, total_exposure=10000, is_gsib=True)
        result = capital_calculator.calculate(comp, rwa_override=5000)
        # 400/10000 = 4% < 5% G-SIB minimum
        assert result.meets_minimum_requirements is False

    def test_buffer_requirements(self, capital_calculator):
        comp = CapitalComponents(
            common_stock=1000, gsib_surcharge_pct=2.0,
            countercyclical_buffer_pct=0.5, stress_capital_buffer_pct=3.0,
        )
        ccb, cyc, gsib, scb, total = capital_calculator.calculate_buffers(comp)
        assert gsib == pytest.approx(0.02)
        assert cyc == pytest.approx(0.005)
        assert scb == pytest.approx(0.03)

    def test_surplus_deficit_positive(self, capital_calculator, capital_components):
        result = capital_calculator.calculate(capital_components)
        assert result.cet1_surplus_deficit > -1  # should have some surplus or near zero

    def test_calculate_from_dict(self, capital_calculator):
        data = {"common_stock": 1000, "retained_earnings": 2000, "total_rwa": 20000, "total_exposure": 25000}
        result = capital_calculator.calculate_from_dict(data)
        assert result.cet1 == 3000
        assert result.rwa == 20000


class TestCapitalProjection:
    def test_project_forward_with_income(self, capital_calculator, capital_components):
        starting = capital_calculator.calculate(capital_components)
        projected = capital_calculator.project_capital(starting, losses=100, ppnr=200)
        assert projected.cet1 > starting.cet1

    def test_project_forward_with_net_loss(self, capital_calculator, capital_components):
        starting = capital_calculator.calculate(capital_components)
        projected = capital_calculator.project_capital(starting, losses=500, ppnr=200)
        assert projected.cet1 < starting.cet1

    def test_project_capital_depleted(self, capital_calculator):
        comp = CapitalComponents(common_stock=100, corporate_exposures=10000, total_exposure=10000)
        starting = capital_calculator.calculate(comp, rwa_override=10000)
        projected = capital_calculator.project_capital(starting, losses=200, ppnr=50)
        assert projected.cet1 == 0.0  # Floored at zero
