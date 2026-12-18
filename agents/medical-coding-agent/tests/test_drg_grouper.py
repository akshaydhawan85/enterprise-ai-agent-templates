"""Tests for DRG grouper: 22 tests covering MDC assignment, CC/MCC, surgical hierarchy, DRG calculation."""

import pytest
from app.services.drg_grouper import DRGGrouper


@pytest.fixture
def grouper():
    return DRGGrouper()


class TestMDCAssignment:
    def test_mdc_circulatory(self, grouper):
        mdc, desc = grouper.assign_mdc("I50.21")
        assert mdc == "05"

    def test_mdc_respiratory(self, grouper):
        mdc, desc = grouper.assign_mdc("J18.9")
        assert mdc == "04"

    def test_mdc_digestive(self, grouper):
        mdc, desc = grouper.assign_mdc("K35.80")
        assert mdc == "06"

    def test_mdc_musculoskeletal(self, grouper):
        mdc, desc = grouper.assign_mdc("M17.11")
        assert mdc == "08"

    def test_mdc_endocrine(self, grouper):
        mdc, desc = grouper.assign_mdc("E11.65")
        assert mdc == "10"

    def test_mdc_infectious(self, grouper):
        mdc, desc = grouper.assign_mdc("A41.9")
        assert mdc == "18"


class TestCCMCCClassification:
    def test_mcc_acute_systolic_hf(self, grouper):
        tier = grouper.classify_cc_mcc(["I50.21", "I10"], "I21.9")
        assert tier == "MCC"

    def test_cc_chronic_hf(self, grouper):
        tier = grouper.classify_cc_mcc(["I50.22", "I10"], "J18.9")
        assert tier == "CC"

    def test_noncc_hypertension_only(self, grouper):
        tier = grouper.classify_cc_mcc(["I10"], "J18.9")
        assert tier == "NonCC"

    def test_mcc_sepsis(self, grouper):
        tier = grouper.classify_cc_mcc(["A41.9", "R65.20"], "J18.9")
        assert tier == "MCC"

    def test_cc_diabetes_with_complications(self, grouper):
        tier = grouper.classify_cc_mcc(["E11.65", "I10"], "J18.9")
        assert tier == "CC"


class TestDRGGrouping:
    def test_heart_failure_mcc(self, grouper):
        # N17.9 (acute kidney failure) is the MCC; I48.91 alone is not, and would group to 292
        drg = grouper.group("I50.21", ["I50.21", "I48.91", "N17.9"], [])
        assert drg.drg_code == "291"
        assert drg.is_surgical is False

    def test_heart_failure_no_cc(self, grouper):
        drg = grouper.group("I50.9", ["I10"], [])
        assert drg.drg_code == "293"

    def test_pneumonia_no_cc(self, grouper):
        drg = grouper.group("J18.9", ["I10"], [])
        assert drg.drg_code == "195"

    def test_pneumonia_with_mcc(self, grouper):
        drg = grouper.group("J18.9", ["A41.9", "R65.20"], [])
        assert drg.drg_code == "193"

    def test_tka_no_mcc(self, grouper):
        drg = grouper.group("M17.11", ["I10"], ["27447"])
        assert drg.drg_code == "470"
        assert drg.is_surgical is True

    def test_tka_with_mcc(self, grouper):
        drg = grouper.group("M17.11", ["I50.21"], ["27447"])
        assert drg.drg_code == "469"

    def test_appendectomy_uncomplicated(self, grouper):
        drg = grouper.group("K35.80", ["I10"], ["44970"])
        assert drg.drg_code == "343"

    def test_appendectomy_complicated(self, grouper):
        drg = grouper.group("K35.20", ["I10"], ["44970"])
        assert drg.drg_code == "340"  # Complicated appendicitis, no CC/MCC

    def test_pre_mdc_tracheostomy(self, grouper):
        drg = grouper.group("J18.9", ["A41.9"], ["31600"])
        assert drg.mdc == "PRE"


class TestWhatIf:
    def test_what_if_adds_mcc(self, grouper):
        result = grouper.what_if_analysis("J18.9", ["I10"], [], ["A41.9"])
        assert result["drg_changed"] is True
        assert result["weight_delta"] > 0

    def test_what_if_no_change(self, grouper):
        result = grouper.what_if_analysis("J18.9", ["I10"], [], ["I10"])
        assert result["drg_changed"] is False


class TestPOA:
    def test_poa_excludes_non_poa(self, grouper):
        # With POA=N, MCC should not count
        drg = grouper.group("J18.9", ["A41.9"], [], poa_indicators={"A41.9": "N"})
        assert drg.cc_mcc_tier == "NonCC"

    def test_poa_includes_poa_y(self, grouper):
        drg = grouper.group("J18.9", ["A41.9"], [], poa_indicators={"A41.9": "Y"})
        assert drg.cc_mcc_tier == "MCC"
