"""Tests for API routes – 26 tests."""

import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.auth import create_access_token, hash_password, verify_password, decode_token, CurrentUser
from app.config import Settings
from app.models import UserRole, ApplicationStatus, ProgramType


class TestAuth:
    def test_hash_password(self):
        hashed = hash_password("testpass123")
        assert hashed != "testpass123"
        assert len(hashed) > 20

    def test_verify_password_correct(self):
        hashed = hash_password("testpass123")
        assert verify_password("testpass123", hashed)

    def test_verify_password_wrong(self):
        hashed = hash_password("testpass123")
        assert not verify_password("wrongpass", hashed)

    def test_create_access_token(self):
        token = create_access_token("user-id", "testuser", UserRole.CASE_WORKER)
        assert isinstance(token, str)
        assert len(token) > 20

    def test_decode_token(self):
        token = create_access_token("user-id", "testuser", UserRole.ADMIN)
        payload = decode_token(token)
        assert payload["sub"] == "user-id"
        assert payload["username"] == "testuser"
        assert payload["role"] == "admin"

    def test_decode_invalid_token(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_token("invalid.token.here")

    def test_current_user(self):
        user = CurrentUser("id-1", "admin", UserRole.ADMIN)
        assert user.role == UserRole.ADMIN


class TestAuthRoles:
    def test_all_roles_defined(self):
        roles = list(UserRole)
        assert len(roles) == 5
        assert UserRole.CASE_WORKER in roles
        assert UserRole.ADMIN in roles

    def test_token_contains_role(self):
        token = create_access_token("id", "user", UserRole.SUPERVISOR)
        payload = decode_token(token)
        assert payload["role"] == "supervisor"


class TestConfigSettings:
    def test_fpl_for_size_1(self):
        s = Settings()
        assert s.fpl_for_size(1) == 15060

    def test_fpl_for_size_4(self):
        s = Settings()
        assert s.fpl_for_size(4) == 31200

    def test_fpl_monthly(self):
        s = Settings()
        monthly = s.fpl_monthly(1, 130)
        assert monthly == pytest.approx(15060 * 1.30 / 12, rel=0.01)

    def test_snap_standard_deduction(self):
        s = Settings()
        assert s.snap_standard_deduction(1) == 198
        assert s.snap_standard_deduction(4) == 208

    def test_snap_max_allotment(self):
        s = Settings()
        assert s.snap_max_allotment(1) == 292
        assert s.snap_max_allotment(4) == 975

    def test_snap_max_allotment_large(self):
        s = Settings()
        result = s.snap_max_allotment(10)
        assert result == 1766 + 2 * 221

    def test_fpl_invalid_size(self):
        s = Settings()
        with pytest.raises(ValueError):
            s.fpl_for_size(0)


class TestSchemas:
    def test_applicant_create_schema(self):
        from app.schemas import ApplicantCreate
        data = ApplicantCreate(
            first_name="John",
            last_name="Doe",
            date_of_birth=date(1990, 1, 1),
        )
        assert data.first_name == "John"

    def test_application_create_schema(self):
        from app.schemas import ApplicationCreate
        data = ApplicationCreate(
            applicant_id=uuid4(),
            programs_requested=[ProgramType.SNAP, ProgramType.MEDICAID],
        )
        assert len(data.programs_requested) == 2

    def test_eligibility_request_schema(self):
        from app.schemas import EligibilityRequest
        data = EligibilityRequest(application_id=uuid4())
        assert data.programs is None

    def test_program_eligibility_result(self):
        from app.schemas import ProgramEligibilityResult
        result = ProgramEligibilityResult(
            program=ProgramType.SNAP,
            is_eligible=True,
            household_size_used=3,
            gross_income_monthly=1500,
            income_limit_used=2796,
        )
        assert result.is_eligible

    def test_income_breakdown_schema(self):
        from app.schemas import IncomeBreakdown
        ib = IncomeBreakdown(
            total_earned=1500, total_unearned=0, total_excluded=0,
            gross_income=1500, earned_income_deduction=300,
            standard_deduction=198, dependent_care_deduction=0,
            medical_deduction=0, excess_shelter_deduction=0,
            child_support_deduction=0, total_deductions=498, net_income=1002,
        )
        assert ib.net_income == 1002


class TestModels:
    def test_program_type_enum(self):
        assert ProgramType.SNAP.value == "SNAP"
        assert ProgramType.MEDICAID.value == "Medicaid"

    def test_application_status_enum(self):
        assert ApplicationStatus.DRAFT.value == "draft"
        assert ApplicationStatus.APPROVED.value == "approved"

    def test_user_role_enum(self):
        assert UserRole.CASE_WORKER.value == "case_worker"

    def test_all_program_types(self):
        assert len(list(ProgramType)) == 6

    def test_all_statuses(self):
        assert len(list(ApplicationStatus)) == 8
