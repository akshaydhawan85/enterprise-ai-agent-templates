"""Tests for the compliance engine service (20+ tests)."""

from __future__ import annotations

import pytest

from backend.app.models import ComplianceArea, ComplianceStatus, RiskLevel
from backend.app.services.compliance_engine import ComplianceEngine


@pytest.fixture
def engine():
    return ComplianceEngine()


# ---------- Financial Management ----------

class TestFinancialManagement:
    def test_no_system_non_compliant(self, engine):
        result = engine.check_financial_management(False)
        assert result.status == ComplianceStatus.NON_COMPLIANT

    def test_has_system_compliant(self, engine):
        result = engine.check_financial_management(True)
        assert result.status == ComplianceStatus.COMPLIANT

    def test_missing_features_needs_review(self, engine):
        result = engine.check_financial_management(True, {"fund_accounting": True, "internal_controls": False})
        assert result.status == ComplianceStatus.NEEDS_REVIEW

    def test_all_features_compliant(self, engine):
        details = {"fund_accounting": True, "internal_controls": True, "budget_tracking": True, "cash_management": True}
        result = engine.check_financial_management(True, details)
        assert result.status == ComplianceStatus.COMPLIANT


# ---------- Internal Controls ----------

class TestInternalControls:
    def test_no_controls_non_compliant(self, engine):
        result = engine.check_internal_controls(False)
        assert result.status == ComplianceStatus.NON_COMPLIANT

    def test_has_controls_compliant(self, engine):
        result = engine.check_internal_controls(True)
        assert result.status == ComplianceStatus.COMPLIANT


# ---------- Records Retention ----------

class TestRecordsRetention:
    def test_no_policy_needs_review(self, engine):
        result = engine.check_records_retention(None)
        assert result.status == ComplianceStatus.NEEDS_REVIEW

    def test_insufficient_non_compliant(self, engine):
        result = engine.check_records_retention(1)
        assert result.status == ComplianceStatus.NON_COMPLIANT

    def test_adequate_compliant(self, engine):
        result = engine.check_records_retention(5)
        assert result.status == ComplianceStatus.COMPLIANT


# ---------- Property Management ----------

class TestPropertyManagement:
    def test_no_equipment_na(self, engine):
        result = engine.check_property_management(False, None)
        assert result.status == ComplianceStatus.NOT_APPLICABLE

    def test_equipment_no_tracking_non_compliant(self, engine):
        result = engine.check_property_management(False, [{"item": "server"}])
        assert result.status == ComplianceStatus.NON_COMPLIANT

    def test_equipment_with_tracking_compliant(self, engine):
        result = engine.check_property_management(True, [{"item": "server"}])
        assert result.status == ComplianceStatus.COMPLIANT


# ---------- Cost Allowability ----------

class TestCostAllowability:
    def test_no_unallowable_compliant(self, engine):
        result = engine.check_cost_allowability([])
        assert result.status == ComplianceStatus.COMPLIANT

    def test_has_unallowable_non_compliant(self, engine):
        result = engine.check_cost_allowability([{"description": "Entertainment", "amount": 5000}])
        assert result.status == ComplianceStatus.NON_COMPLIANT
        assert result.cfr_reference == "2 CFR 200.403"


# ---------- Single Audit ----------

class TestSingleAudit:
    def test_below_threshold_na(self, engine):
        result = engine.check_single_audit_requirement(500_000, False)
        assert result.status == ComplianceStatus.NOT_APPLICABLE

    def test_above_threshold_no_audit_non_compliant(self, engine):
        result = engine.check_single_audit_requirement(1_000_000, False)
        assert result.status == ComplianceStatus.NON_COMPLIANT

    def test_clean_audit_compliant(self, engine):
        result = engine.check_single_audit_requirement(1_000_000, True, 0)
        assert result.status == ComplianceStatus.COMPLIANT

    def test_findings_needs_review(self, engine):
        result = engine.check_single_audit_requirement(1_000_000, True, 3)
        assert result.status == ComplianceStatus.NEEDS_REVIEW


# ---------- Procurement ----------

class TestProcurement:
    def test_no_contractual_na(self, engine):
        result = engine.check_procurement_standards([])
        assert result.status == ComplianceStatus.NOT_APPLICABLE

    def test_large_contract_no_policy_needs_review(self, engine):
        items = [{"description": "Major consulting", "amount": 300_000}]
        result = engine.check_procurement_standards(items)
        assert result.status == ComplianceStatus.NEEDS_REVIEW


# ---------- Reporting ----------

class TestReporting:
    def test_can_report_compliant(self, engine):
        result = engine.check_reporting_capability(True, True)
        assert result.status == ComplianceStatus.COMPLIANT

    def test_cannot_report_non_compliant(self, engine):
        result = engine.check_reporting_capability(False, False)
        assert result.status == ComplianceStatus.NON_COMPLIANT


# ---------- Subaward Monitoring ----------

class TestSubawardMonitoring:
    def test_no_subawards_na(self, engine):
        result = engine.check_subaward_monitoring(False)
        assert result.status == ComplianceStatus.NOT_APPLICABLE

    def test_subawards_no_plan_non_compliant(self, engine):
        result = engine.check_subaward_monitoring(True, has_monitoring_plan=False)
        assert result.status == ComplianceStatus.NON_COMPLIANT

    def test_subawards_with_plan_compliant(self, engine):
        result = engine.check_subaward_monitoring(True, has_monitoring_plan=True)
        assert result.status == ComplianceStatus.COMPLIANT


# ---------- Risk Assessment ----------

class TestRiskAssessment:
    def test_all_compliant_low_risk(self, engine):
        from backend.app.services.compliance_engine import ComplianceCheckResult
        checks = [
            ComplianceCheckResult(ComplianceArea.ADMINISTRATIVE, "Test", ComplianceStatus.COMPLIANT, "2 CFR", "OK")
            for _ in range(5)
        ]
        assert engine.assess_risk_level(checks) == RiskLevel.LOW

    def test_non_compliant_moderate_risk(self, engine):
        from backend.app.services.compliance_engine import ComplianceCheckResult
        checks = [
            ComplianceCheckResult(ComplianceArea.ADMINISTRATIVE, "Test", ComplianceStatus.NON_COMPLIANT, "2 CFR", "Fail"),
        ]
        assert engine.assess_risk_level(checks) == RiskLevel.MODERATE

    def test_many_non_compliant_high_risk(self, engine):
        from backend.app.services.compliance_engine import ComplianceCheckResult
        checks = [
            ComplianceCheckResult(ComplianceArea.ADMINISTRATIVE, "Test", ComplianceStatus.NON_COMPLIANT, "2 CFR", "Fail")
            for _ in range(4)
        ]
        assert engine.assess_risk_level(checks) == RiskLevel.HIGH
