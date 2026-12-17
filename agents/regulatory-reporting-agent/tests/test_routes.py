"""Tests for API routes (25+ tests)."""

import pytest
from unittest.mock import MagicMock, patch
from app.services.report_generator import ReportGenerator
from app.services.capital_calculator import CapitalCalculator
from app.services.liquidity_analyzer import LiquidityAnalyzer
from app.services.data_validator import DataValidator
from app.services.calendar_engine import CalendarEngine
from app.services.filing_manager import FilingManager
from app.auth import (
    hash_password, verify_password, create_access_token, create_refresh_token,
    decode_token, CurrentUser, ROLE_HIERARCHY,
)
from app.models import UserRole


class TestAuthHelpers:
    def test_hash_and_verify_password(self):
        hashed = hash_password("test_password_123")
        assert verify_password("test_password_123", hashed) is True
        assert verify_password("wrong_password", hashed) is False

    def test_create_access_token(self):
        token = create_access_token("user-1", "test@test.com", "admin")
        assert len(token) > 0

    def test_decode_access_token(self):
        token = create_access_token("user-1", "test@test.com", "admin")
        payload = decode_token(token)
        assert payload["sub"] == "user-1"
        assert payload["email"] == "test@test.com"
        assert payload["role"] == "admin"
        assert payload["type"] == "access"

    def test_create_refresh_token(self):
        token = create_refresh_token("user-1")
        payload = decode_token(token)
        assert payload["type"] == "refresh"

    def test_expired_token_raises(self):
        from datetime import timedelta
        token = create_access_token("user-1", "test@test.com", "admin",
                                    expires_delta=timedelta(seconds=-1))
        with pytest.raises(Exception):
            decode_token(token)

    def test_role_hierarchy(self):
        assert ROLE_HIERARCHY[UserRole.ADMIN] > ROLE_HIERARCHY[UserRole.REGULATORY_ANALYST]
        assert ROLE_HIERARCHY[UserRole.CHIEF_COMPLIANCE] > ROLE_HIERARCHY[UserRole.REVIEWER]

    def test_current_user(self):
        user = CurrentUser("user-1", "test@test.com", UserRole.ADMIN)
        assert user.user_id == "user-1"
        assert user.role == UserRole.ADMIN


class TestReportRouteLogic:
    def test_generate_call_report(self, large_bank_data):
        gen = ReportGenerator()
        result = gen.generate_report("FFIEC_031", large_bank_data)
        assert "schedules" in result
        assert result["report_type"] == "FFIEC_031" or result.get("form_type") == "031"

    def test_generate_y9c(self, large_bank_data):
        gen = ReportGenerator()
        result = gen.generate_report("FR_Y9C", large_bank_data)
        assert result["report_type"] == "FR_Y9C"

    def test_capital_ratios_route(self, large_bank_data):
        calc = CapitalCalculator()
        result = calc.calculate_from_dict(large_bank_data)
        assert result.cet1_ratio > 0

    def test_liquidity_route(self, liquidity_data):
        analyzer = LiquidityAnalyzer()
        result = analyzer.calculate_from_dict(liquidity_data)
        assert "lcr" in result
        assert "nsfr" in result


class TestValidationRouteLogic:
    def test_run_validation(self, large_bank_data):
        validator = DataValidator()
        report = validator.run_all(large_bank_data, categories=["intra_report"])
        assert report.total > 0

    def test_balance_sheet_validation(self, large_bank_data):
        validator = DataValidator()
        findings = validator.validate_balance_sheet_totals(large_bank_data)
        assert len(findings) > 0

    def test_reasonableness_validation(self, large_bank_data):
        validator = DataValidator()
        findings = validator.validate_reasonableness(large_bank_data)
        assert len(findings) > 0

    def test_trend_validation(self, large_bank_data, prior_period_data):
        validator = DataValidator()
        findings = validator.validate_trend(large_bank_data, prior_period_data)
        assert len(findings) > 0


class TestCalendarRouteLogic:
    def test_upcoming_deadlines(self):
        engine = CalendarEngine()
        upcoming = engine.get_upcoming_deadlines(days_ahead=365)
        assert len(upcoming) > 0

    def test_overdue_deadlines(self):
        engine = CalendarEngine()
        overdue = engine.get_overdue_deadlines()
        assert isinstance(overdue, list)

    def test_next_deadline(self):
        engine = CalendarEngine()
        next_dl = engine.get_next_deadline("FFIEC_031")
        # May or may not exist depending on timing
        assert next_dl is None or next_dl.days_remaining >= 0


class TestFilingRouteLogic:
    def test_create_filing(self):
        mgr = FilingManager()
        filing = mgr.create_filing("rpt-1", "inst-1", "XBRL")
        assert filing["status"] == "draft"

    def test_get_filing(self):
        mgr = FilingManager()
        filing = mgr.create_filing("rpt-1", "inst-1", "XBRL")
        retrieved = mgr.get_filing(filing["id"])
        assert retrieved is not None
        assert retrieved["id"] == filing["id"]

    def test_update_status(self):
        mgr = FilingManager()
        filing = mgr.create_filing("rpt-1", "inst-1", "XBRL")
        updated = mgr.transition_status(filing["id"], "under_review")
        assert updated["status"] == "under_review"

    def test_list_filings(self):
        mgr = FilingManager()
        mgr.create_filing("rpt-1", "inst-1", "XBRL")
        filings = mgr.list_filings()
        assert len(filings) >= 1


class TestAuditRouteLogic:
    def test_audit_detail_creation(self):
        from app.services.audit_service import create_audit_detail
        detail = create_audit_detail("Generated report", after={"quality_score": 94.2})
        assert detail["description"] == "Generated report"
        assert detail["after"]["quality_score"] == 94.2
        assert "timestamp" in detail


class TestPeriodComparisonLogic:
    def test_compare_periods(self, large_bank_data, prior_period_data):
        gen = ReportGenerator()
        variances = gen.compare_periods(large_bank_data, prior_period_data)
        assert len(variances) > 0
        for v in variances:
            assert "field" in v
            assert "percentage_change" in v

    def test_compare_identifies_material(self):
        gen = ReportGenerator()
        current = {"total_assets": 12000}
        prior = {"total_assets": 10000}
        variances = gen.compare_periods(current, prior, ["total_assets"])
        assert variances[0]["requires_explanation"] is True
