"""Tests for regulatory report generation (25+ tests)."""

import pytest
from app.services.report_generator import ReportGenerator


class TestScheduleRC:
    def test_total_assets_sum(self, report_generator, large_bank_data):
        rc = report_generator.generate_schedule_rc(large_bank_data)
        assert rc["assets"]["total_assets"] == large_bank_data["total_assets"]

    def test_total_liabilities(self, report_generator, large_bank_data):
        rc = report_generator.generate_schedule_rc(large_bank_data)
        assert rc["liabilities"]["total_liabilities"] == large_bank_data["total_liabilities"]

    def test_total_equity(self, report_generator, large_bank_data):
        rc = report_generator.generate_schedule_rc(large_bank_data)
        expected = (large_bank_data["common_stock"] + large_bank_data["surplus"]
                    + large_bank_data["retained_earnings"] + large_bank_data["aoci"])
        assert rc["equity"]["total_equity"] == expected

    def test_liabilities_plus_equity(self, report_generator, large_bank_data):
        rc = report_generator.generate_schedule_rc(large_bank_data)
        assert rc["total_liabilities_and_equity"] == rc["liabilities"]["total_liabilities"] + rc["equity"]["total_equity"]

    def test_schedule_title(self, report_generator, large_bank_data):
        rc = report_generator.generate_schedule_rc(large_bank_data)
        assert rc["schedule"] == "RC"
        assert "Consolidated" in rc["title"]


class TestScheduleRI:
    def test_net_interest_income(self, report_generator, large_bank_data):
        ri = report_generator.generate_schedule_ri(large_bank_data)
        expected = large_bank_data["interest_income"] - large_bank_data["interest_expense"]
        assert ri["net_interest_income"] == expected

    def test_net_income_calculation(self, report_generator, large_bank_data):
        ri = report_generator.generate_schedule_ri(large_bank_data)
        nii = large_bank_data["interest_income"] - large_bank_data["interest_expense"]
        pre_tax = nii - large_bank_data["provision_for_loan_losses"] + large_bank_data["non_interest_income"] - large_bank_data["non_interest_expense"]
        net = pre_tax - large_bank_data["income_tax_expense"]
        assert ri["net_income"] == net

    def test_pre_tax_income(self, report_generator, large_bank_data):
        ri = report_generator.generate_schedule_ri(large_bank_data)
        assert ri["pre_tax_income"] == ri["net_income"] + large_bank_data["income_tax_expense"]


class TestScheduleRCR:
    def test_contains_capital_ratios(self, report_generator, large_bank_data):
        rcr = report_generator.generate_schedule_rc_r(large_bank_data)
        assert "cet1_ratio" in rcr
        assert "tier1_ratio" in rcr
        assert "total_capital_ratio" in rcr

    def test_capital_ratios_positive(self, report_generator, large_bank_data):
        rcr = report_generator.generate_schedule_rc_r(large_bank_data)
        assert rcr["cet1_ratio"] > 0
        assert rcr["tier1_ratio"] >= rcr["cet1_ratio"]

    def test_leverage_ratio(self, report_generator, large_bank_data):
        rcr = report_generator.generate_schedule_rc_r(large_bank_data)
        assert rcr["leverage_ratio"] > 0


class TestScheduleRCC:
    def test_net_loans(self, report_generator, large_bank_data):
        rcc = report_generator.generate_schedule_rc_c(large_bank_data)
        expected = large_bank_data["gross_loans"] - large_bank_data["allowance_loan_losses"]
        assert rcc["net_loans"] == expected

    def test_loan_categories(self, report_generator, large_bank_data):
        rcc = report_generator.generate_schedule_rc_c(large_bank_data)
        assert "real_estate_loans" in rcc
        assert "commercial_industrial" in rcc
        assert "consumer_loans" in rcc


class TestScheduleRCL:
    def test_total_off_balance(self, report_generator, large_bank_data):
        rcl = report_generator.generate_schedule_rc_l(large_bank_data)
        expected = (large_bank_data["unused_commitments"] + large_bank_data["standby_letters_of_credit"]
                    + large_bank_data["commercial_letters_of_credit"] + large_bank_data["derivatives_notional"]
                    + large_bank_data["other_off_balance"])
        assert rcl["total_off_balance_sheet"] == expected


class TestCallReport:
    def test_call_report_031(self, report_generator, large_bank_data):
        report = report_generator.generate_call_report(large_bank_data, "031")
        assert report["report_type"] == "FFIEC_031"
        assert "schedules" in report
        assert "RC" in report["schedules"]
        assert "RI" in report["schedules"]
        assert "RC-R" in report["schedules"]

    def test_call_report_041(self, report_generator, large_bank_data):
        report = report_generator.generate_call_report(large_bank_data, "041")
        assert report["form_type"] == "041"

    def test_derived_fields(self, report_generator, large_bank_data):
        report = report_generator.generate_call_report(large_bank_data)
        derived = report["derived_fields"]
        assert "roa" in derived
        assert "roe" in derived
        assert "nim" in derived
        assert "efficiency_ratio" in derived
        assert "cet1_ratio" in derived

    def test_quality_score(self, report_generator, large_bank_data):
        report = report_generator.generate_call_report(large_bank_data)
        assert 0 <= report["quality_score"] <= 100

    def test_validation_summary(self, report_generator, large_bank_data):
        report = report_generator.generate_call_report(large_bank_data)
        vs = report["validation_summary"]
        assert "total" in vs
        assert "passed" in vs


class TestFRY9C:
    def test_y9c_report_type(self, report_generator, large_bank_data):
        report = report_generator.generate_fr_y9c(large_bank_data)
        assert report["report_type"] == "FR_Y9C"

    def test_y9c_consolidated(self, report_generator, large_bank_data):
        data = {**large_bank_data, "subsidiaries": [large_bank_data]}
        report = report_generator.generate_fr_y9c(data)
        assert "HC" in report["schedules"]

    def test_y9c_multiple_subsidiaries(self, report_generator, large_bank_data):
        sub1 = {k: v / 2 if isinstance(v, (int, float)) else v for k, v in large_bank_data.items()}
        sub2 = {k: v / 2 if isinstance(v, (int, float)) else v for k, v in large_bank_data.items()}
        data = {**large_bank_data, "subsidiaries": [sub1, sub2]}
        report = report_generator.generate_fr_y9c(data)
        assert report["derived_fields"]["subsidiary_count"] == 2


class TestFR2052a:
    def test_2052a_lcr(self, report_generator, large_bank_data):
        data = {**large_bank_data, "cash": 5_000_000_000, "central_bank_reserves": 3_000_000_000,
                "government_bonds": 5_000_000_000, "retail_stable_deposits": 10_000_000_000}
        report = report_generator.generate_fr_2052a(data)
        assert "lcr" in report["schedules"]
        assert "nsfr" in report["schedules"]

    def test_2052a_derived(self, report_generator, large_bank_data):
        data = {**large_bank_data, "cash": 5_000_000_000, "central_bank_reserves": 3_000_000_000}
        report = report_generator.generate_fr_2052a(data)
        assert "lcr_ratio" in report["derived_fields"]


class TestGenerateReport:
    def test_route_call_report(self, report_generator, large_bank_data):
        result = report_generator.generate_report("FFIEC_031", large_bank_data)
        assert "schedules" in result

    def test_route_y9c(self, report_generator, large_bank_data):
        result = report_generator.generate_report("FR_Y9C", large_bank_data)
        assert result["report_type"] == "FR_Y9C"

    def test_generated_at_timestamp(self, report_generator, large_bank_data):
        result = report_generator.generate_report("FFIEC_031", large_bank_data)
        assert "generated_at" in result


class TestPeriodComparison:
    def test_variance_calculation(self, report_generator, large_bank_data, prior_period_data):
        variances = report_generator.compare_periods(large_bank_data, prior_period_data)
        assert len(variances) > 0
        assert all("percentage_change" in v for v in variances)

    def test_material_variance_flagged(self, report_generator):
        current = {"total_assets": 12000}
        prior = {"total_assets": 10000}
        variances = report_generator.compare_periods(current, prior, ["total_assets"])
        assert variances[0]["requires_explanation"] is True
        assert variances[0]["percentage_change"] == 20.0

    def test_small_variance_not_flagged(self, report_generator):
        current = {"total_assets": 10500}
        prior = {"total_assets": 10000}
        variances = report_generator.compare_periods(current, prior, ["total_assets"])
        assert variances[0]["requires_explanation"] is False
