"""Tests for compliance checker: 22 tests covering NCCI edits, LCD/NCD, modifier rules."""

import pytest
from app.services.compliance_checker import ComplianceChecker


@pytest.fixture
def checker():
    return ComplianceChecker()


class TestNCCIPTP:
    def test_ncci_edit_detected(self, checker):
        issues = checker.check_ncci_ptp(["45385", "45378"])
        assert len(issues) > 0
        assert issues[0].check_type == "ncci_ptp"

    def test_ncci_edit_with_modifier_bypass(self, checker):
        issues = checker.check_ncci_ptp(["45385", "45380"], modifiers={"45380": ["59"]})
        assert len(issues) > 0
        assert issues[0].result == "warning"

    def test_ncci_no_edit(self, checker):
        issues = checker.check_ncci_ptp(["99214", "71046"])
        assert len(issues) == 0

    def test_ncci_edit_no_bypass_allowed(self, checker):
        issues = checker.check_ncci_ptp(["45385", "45378"])
        assert len(issues) > 0
        assert issues[0].result == "fail"

    def test_ncci_multiple_edits(self, checker):
        issues = checker.check_ncci_ptp(["45385", "45380", "45378"])
        assert len(issues) >= 2


class TestMUE:
    def test_mue_within_limit(self, checker):
        issues = checker.check_mue(["99214"], {"99214": 1})
        fail_issues = [i for i in issues if i.result == "fail"]
        assert len(fail_issues) == 0

    def test_mue_exceeds_limit(self, checker):
        issues = checker.check_mue(["99214"], {"99214": 3})
        fail_issues = [i for i in issues if i.result == "fail"]
        assert len(fail_issues) > 0

    def test_mue_at_max_warning(self, checker):
        issues = checker.check_mue(["45385"], {"45385": 4})
        warnings = [i for i in issues if i.result == "warning"]
        assert len(warnings) > 0

    def test_mue_appendectomy_one_unit(self, checker):
        issues = checker.check_mue(["44970"], {"44970": 2})
        fail_issues = [i for i in issues if i.result == "fail"]
        assert len(fail_issues) > 0


class TestMedicalNecessity:
    def test_lcd_met_colonoscopy(self, checker):
        issues = checker.check_medical_necessity(["45385"], ["K63.5"])
        fail_issues = [i for i in issues if i.check_type == "lcd_ncd" and i.result == "fail"]
        assert len(fail_issues) == 0

    def test_lcd_not_met_colonoscopy(self, checker):
        issues = checker.check_medical_necessity(["45385"], ["I10"])
        fail_issues = [i for i in issues if i.check_type == "lcd_ncd" and i.result == "fail"]
        assert len(fail_issues) > 0

    def test_lcd_met_tka(self, checker):
        issues = checker.check_medical_necessity(["27447"], ["M17.11"])
        fail_issues = [i for i in issues if i.check_type == "lcd_ncd" and i.result == "fail"]
        assert len(fail_issues) == 0

    def test_lcd_met_cardiac_cath(self, checker):
        issues = checker.check_medical_necessity(["93458"], ["I20.9"])
        fail_issues = [i for i in issues if i.check_type == "lcd_ncd" and i.result == "fail"]
        assert len(fail_issues) == 0

    def test_lcd_not_met_echo(self, checker):
        issues = checker.check_medical_necessity(["93306"], ["M17.11"])
        fail_issues = [i for i in issues if i.check_type == "lcd_ncd" and i.result == "fail"]
        assert len(fail_issues) > 0


class TestAgeSex:
    def test_age_appropriate(self, checker):
        issues = checker.check_age_sex(["27447"], 65, "F")
        fail_issues = [i for i in issues if i.result == "fail"]
        assert len(fail_issues) == 0

    def test_age_too_young_for_tka(self, checker):
        issues = checker.check_age_sex(["27447"], 10, "M")
        fail_issues = [i for i in issues if i.result == "fail"]
        assert len(fail_issues) > 0


class TestGlobalPeriod:
    def test_global_period_conflict(self, checker):
        issues = checker.check_global_period_conflicts(["27447", "27130"])
        assert len(issues) > 0
        assert issues[0].check_type == "global_period"

    def test_no_global_period_for_minor(self, checker):
        issues = checker.check_global_period_conflicts(["99214", "93000"])
        assert len(issues) == 0


class TestCheckAll:
    def test_check_all_colonoscopy(self, checker):
        issues = checker.check_all(
            procedure_codes=["45385", "45378"],
            diagnosis_codes=["K63.5"],
        )
        assert len(issues) > 0  # Should find NCCI edit

    def test_check_all_clean_encounter(self, checker):
        issues = checker.check_all(
            procedure_codes=["99214"],
            diagnosis_codes=["I10"],
        )
        # No LCD for 99214, no NCCI issues
        fail_issues = [i for i in issues if i.result == "fail"]
        assert len(fail_issues) == 0
