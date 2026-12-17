"""Tests for the eligibility checker service (25+ tests)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from backend.app.models import EligibilityResult
from backend.app.services.eligibility_checker import EligibilityChecker


@pytest.fixture
def checker():
    return EligibilityChecker()


# ---------- Entity Type Tests ----------

class TestEntityType:
    def test_eligible_entity_type_passes(self, checker):
        result = checker.check_entity_type("nonprofit_501c3", ["nonprofit_501c3", "local_government"])
        assert result.result == EligibilityResult.PASS

    def test_ineligible_entity_type_fails(self, checker):
        result = checker.check_entity_type("small_business", ["nonprofit_501c3", "local_government"])
        assert result.result == EligibilityResult.FAIL

    def test_no_restrictions_passes(self, checker):
        result = checker.check_entity_type("small_business", [])
        assert result.result == EligibilityResult.PASS

    def test_educational_institution_eligible(self, checker):
        result = checker.check_entity_type("educational_institution", ["educational_institution"])
        assert result.result == EligibilityResult.PASS

    def test_tribal_entity_eligible(self, checker):
        result = checker.check_entity_type("tribal", ["tribal", "nonprofit_501c3"])
        assert result.result == EligibilityResult.PASS


# ---------- SAM Registration Tests ----------

class TestSAMRegistration:
    def test_active_registration_passes(self, checker):
        result = checker.check_sam_registration(True, date.today() + timedelta(days=180))
        assert result.result == EligibilityResult.PASS

    def test_not_registered_fails(self, checker):
        result = checker.check_sam_registration(False, None)
        assert result.result == EligibilityResult.FAIL

    def test_expired_registration_fails(self, checker):
        result = checker.check_sam_registration(True, date.today() - timedelta(days=1))
        assert result.result == EligibilityResult.FAIL

    def test_expiring_soon_warns(self, checker):
        result = checker.check_sam_registration(True, date.today() + timedelta(days=15))
        assert result.result == EligibilityResult.WARNING

    def test_no_expiration_date_passes(self, checker):
        result = checker.check_sam_registration(True, None)
        assert result.result == EligibilityResult.PASS


# ---------- UEI Tests ----------

class TestUEI:
    def test_valid_uei_passes(self, checker):
        result = checker.check_uei("ABC123DEF456")
        assert result.result == EligibilityResult.PASS

    def test_no_uei_fails(self, checker):
        result = checker.check_uei(None)
        assert result.result == EligibilityResult.FAIL

    def test_empty_uei_fails(self, checker):
        result = checker.check_uei("")
        assert result.result == EligibilityResult.FAIL

    def test_wrong_length_uei_fails(self, checker):
        result = checker.check_uei("ABC123")
        assert result.result == EligibilityResult.FAIL

    def test_non_alphanumeric_uei_fails(self, checker):
        result = checker.check_uei("ABC-123-DEF!")
        assert result.result == EligibilityResult.FAIL


# ---------- Exclusion Tests ----------

class TestExclusion:
    def test_no_exclusions_passes(self, checker):
        result = checker.check_exclusion([])
        assert result.result == EligibilityResult.PASS

    def test_active_exclusion_fails(self, checker):
        result = checker.check_exclusion([{"active": True, "type": "debarment"}])
        assert result.result == EligibilityResult.FAIL

    def test_inactive_exclusion_passes(self, checker):
        result = checker.check_exclusion([{"active": False}])
        assert result.result == EligibilityResult.PASS

    def test_no_data_warns(self, checker):
        result = checker.check_exclusion(None)
        assert result.result == EligibilityResult.WARNING


# ---------- Federal Debt Tests ----------

class TestFederalDebt:
    def test_no_debt_passes(self, checker):
        result = checker.check_federal_debt(False)
        assert result.result == EligibilityResult.PASS

    def test_has_debt_fails(self, checker):
        result = checker.check_federal_debt(True)
        assert result.result == EligibilityResult.FAIL

    def test_unknown_warns(self, checker):
        result = checker.check_federal_debt(None)
        assert result.result == EligibilityResult.WARNING


# ---------- Single Audit Tests ----------

class TestSingleAudit:
    def test_below_threshold_na(self, checker):
        result = checker.check_single_audit(500_000, False)
        assert result.result == EligibilityResult.NOT_APPLICABLE

    def test_above_threshold_no_audit_fails(self, checker):
        result = checker.check_single_audit(1_000_000, False)
        assert result.result == EligibilityResult.FAIL

    def test_above_threshold_with_audit_passes(self, checker):
        result = checker.check_single_audit(1_000_000, True)
        assert result.result == EligibilityResult.PASS

    def test_material_findings_warns(self, checker):
        result = checker.check_single_audit(
            1_000_000, True, [{"material": True, "description": "Questioned costs"}]
        )
        assert result.result == EligibilityResult.WARNING

    def test_unknown_expenditures_warns(self, checker):
        result = checker.check_single_audit(None, None)
        assert result.result == EligibilityResult.WARNING


# ---------- Matching Funds Tests ----------

class TestMatchingFunds:
    def test_not_required_na(self, checker):
        result = checker.check_matching_funds(False, None, 100_000, None)
        assert result.result == EligibilityResult.NOT_APPLICABLE

    def test_required_but_missing_fails(self, checker):
        result = checker.check_matching_funds(True, 0.25, 100_000, None)
        assert result.result == EligibilityResult.FAIL

    def test_sufficient_match_passes(self, checker):
        result = checker.check_matching_funds(True, 0.25, 300_000, 100_000)
        assert result.result == EligibilityResult.PASS

    def test_insufficient_match_fails(self, checker):
        result = checker.check_matching_funds(True, 0.50, 500_000, 50_000)
        assert result.result == EligibilityResult.FAIL


# ---------- Award Amount Tests ----------

class TestAwardAmount:
    def test_within_range_passes(self, checker):
        result = checker.check_award_amount(250_000, 100_000, 500_000)
        assert result.result == EligibilityResult.PASS

    def test_below_minimum_fails(self, checker):
        result = checker.check_award_amount(50_000, 100_000, 500_000)
        assert result.result == EligibilityResult.FAIL

    def test_above_maximum_fails(self, checker):
        result = checker.check_award_amount(600_000, 100_000, 500_000)
        assert result.result == EligibilityResult.FAIL


# ---------- Certifications Tests ----------

class TestCertifications:
    def test_all_present_passes(self, checker):
        certs = {"lobbying": True, "debarment_suspension": True, "drug_free_workplace": True, "civil_rights": True}
        result = checker.check_certifications(certs)
        assert result.result == EligibilityResult.PASS

    def test_missing_cert_fails(self, checker):
        certs = {"lobbying": True, "debarment_suspension": True}
        result = checker.check_certifications(certs)
        assert result.result == EligibilityResult.FAIL


# ---------- Past Performance Tests ----------

class TestPastPerformance:
    def test_good_performance_passes(self, checker):
        pp = {"prior_awards": [{"agency": "HHS", "late_reports": False, "audit_findings": False}]}
        result = checker.check_past_performance(pp)
        assert result.result == EligibilityResult.PASS

    def test_no_data_warns(self, checker):
        result = checker.check_past_performance(None)
        assert result.result == EligibilityResult.WARNING

    def test_audit_findings_warns(self, checker):
        pp = {"prior_awards": [{"agency": "HHS", "audit_findings": True}]}
        result = checker.check_past_performance(pp)
        assert result.result == EligibilityResult.WARNING


# ---------- Full Check Integration ----------

class TestRunAllChecks:
    def test_full_pass(self, checker, application_data, program_data):
        report = checker.run_all_checks(application_data, program_data)
        assert report.overall_result in (EligibilityResult.PASS, EligibilityResult.WARNING)
        assert len(report.checks) >= 10
        assert report.summary

    def test_ineligible_entity_produces_fail(self, checker, application_data, program_data):
        application_data["entity_type"] = "small_business"
        report = checker.run_all_checks(application_data, program_data)
        assert report.overall_result == EligibilityResult.FAIL

    def test_no_sam_produces_fail(self, checker, application_data, program_data):
        application_data["sam_registered"] = False
        report = checker.run_all_checks(application_data, program_data)
        assert report.overall_result == EligibilityResult.FAIL
