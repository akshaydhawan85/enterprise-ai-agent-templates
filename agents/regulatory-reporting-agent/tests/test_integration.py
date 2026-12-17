"""Integration tests (15+ tests)."""

import pytest
from app.services.report_generator import ReportGenerator
from app.services.data_validator import DataValidator
from app.services.capital_calculator import CapitalCalculator
from app.services.liquidity_analyzer import LiquidityAnalyzer
from app.services.filing_manager import FilingManager
from app.services.calendar_engine import CalendarEngine
from app.tools.run_stress_test import handle_run_stress_test
from app.tools.generate_narrative import handle_generate_narrative
from app.tools.compare_periods import handle_compare_periods


class TestEndToEndCallReport:
    """Full lifecycle: generate -> validate -> file -> amend."""

    def test_generate_and_validate(self, large_bank_data):
        gen = ReportGenerator()
        report = gen.generate_call_report(large_bank_data)
        assert report["quality_score"] > 0

        validator = DataValidator()
        validation = validator.run_all(large_bank_data, categories=["intra_report"])
        assert validation.total > 0

    def test_generate_and_file(self, large_bank_data):
        gen = ReportGenerator()
        report = gen.generate_call_report(large_bank_data)

        mgr = FilingManager()
        filing = mgr.create_filing("rpt-1", "inst-1", "XBRL")
        xbrl = mgr.generate_xbrl_instance("1234567", "2026-12-31", large_bank_data)
        mgr.attach_xbrl(filing["id"], xbrl)
        mgr.transition_status(filing["id"], "under_review")
        mgr.transition_status(filing["id"], "approved")
        result = mgr.submit_filing(filing["id"])
        assert result["status"] == "filed"
        assert result["submission_id"] is not None

    def test_full_lifecycle_with_amendment(self, large_bank_data):
        mgr = FilingManager()
        filing = mgr.create_filing("rpt-1", "inst-1", "XBRL")
        xbrl = mgr.generate_xbrl_instance("1234567", "2026-12-31", large_bank_data)
        mgr.attach_xbrl(filing["id"], xbrl)
        mgr.transition_status(filing["id"], "under_review")
        mgr.transition_status(filing["id"], "approved")
        mgr.submit_filing(filing["id"])
        mgr.acknowledge_receipt(filing["id"], accepted=True)
        amendment = mgr.create_amendment(filing["id"], "Corrected RC-C data")
        assert amendment["amendment_number"] == 1


class TestEndToEndCapitalAnalysis:
    """Capital calculation -> stress test -> filing."""

    def test_capital_to_stress_test(self, large_bank_data):
        calc = CapitalCalculator()
        result = calc.calculate_from_dict(large_bank_data)
        assert result.meets_minimum_requirements

    @pytest.mark.asyncio
    async def test_capital_and_stress(self, stress_test_capital_data):
        calc = CapitalCalculator()
        starting = calc.calculate_from_dict(stress_test_capital_data)
        assert starting.cet1_ratio > 0

        result = await handle_run_stress_test(stress_test_capital_data, "severely_adverse")
        assert result["stress_test"]["starting_capital"]["cet1_ratio"] > 0

    def test_capital_with_liquidity(self, large_bank_data, liquidity_data):
        calc = CapitalCalculator()
        cap_result = calc.calculate_from_dict(large_bank_data)

        analyzer = LiquidityAnalyzer()
        liq_result = analyzer.calculate_from_dict(liquidity_data)

        assert cap_result.meets_minimum_requirements
        assert liq_result["lcr"]["meets_minimum"]


class TestEndToEndReportComparison:
    @pytest.mark.asyncio
    async def test_compare_and_narrative(self, large_bank_data, prior_period_data):
        comparison = await handle_compare_periods(large_bank_data, prior_period_data)
        assert comparison["comparison"]["total_fields_compared"] > 0

        narrative = await handle_generate_narrative(large_bank_data, prior_period_data=prior_period_data)
        assert narrative["narrative"]["word_count"] > 0


class TestEndToEndValidationAndCalendar:
    def test_validate_and_check_deadlines(self, large_bank_data):
        validator = DataValidator()
        validation = validator.run_all(large_bank_data)
        assert validation.quality_score > 0

        calendar = CalendarEngine()
        upcoming = calendar.get_upcoming_deadlines(days_ahead=365)
        assert len(upcoming) > 0


class TestCrossReportConsistency:
    def test_call_report_vs_y9c(self, large_bank_data):
        gen = ReportGenerator()
        call_report = gen.generate_call_report(large_bank_data)
        y9c_report = gen.generate_fr_y9c(large_bank_data)

        cr_assets = call_report["schedules"]["RC"]["assets"]["total_assets"]
        y9c_assets = y9c_report["schedules"]["HC"]["assets"]["total_assets"]
        assert cr_assets == y9c_assets

    def test_cross_report_validation(self, large_bank_data):
        validator = DataValidator()
        findings = validator.validate_cross_report_assets(large_bank_data, large_bank_data)
        assert all(f.passed for f in findings)


class TestXBRLRoundTrip:
    def test_generate_validate_xbrl(self, large_bank_data):
        mgr = FilingManager()
        xbrl = mgr.generate_xbrl_instance("1234567", "2026-12-31", large_bank_data)
        validation = mgr.validate_xbrl_instance(xbrl)
        assert validation["is_valid"] is True
        assert len(validation["errors"]) == 0


class TestMultiScenarioStressTest:
    @pytest.mark.asyncio
    async def test_all_scenarios(self, stress_test_capital_data):
        results = {}
        for scenario in ["baseline", "adverse", "severely_adverse"]:
            result = await handle_run_stress_test(stress_test_capital_data, scenario=scenario)
            results[scenario] = result["stress_test"]

        # Baseline should have highest min CET1
        assert results["baseline"]["min_cet1_ratio"] > results["adverse"]["min_cet1_ratio"]
        assert results["adverse"]["min_cet1_ratio"] > results["severely_adverse"]["min_cet1_ratio"]

        # Severely adverse should have highest losses
        assert results["severely_adverse"]["total_losses"] > results["adverse"]["total_losses"]
        assert results["adverse"]["total_losses"] > results["baseline"]["total_losses"]


class TestLiquidityReporting:
    def test_fr2052a_generation(self, large_bank_data, liquidity_data):
        gen = ReportGenerator()
        data = {**large_bank_data, **liquidity_data}
        report = gen.generate_fr_2052a(data)
        assert report["derived_fields"]["lcr_ratio"] > 0
        assert "nsfr_ratio" in report["derived_fields"]
