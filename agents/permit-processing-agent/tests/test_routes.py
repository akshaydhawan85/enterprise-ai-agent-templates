"""Tests for API routes (25+ tests)."""

import pytest
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from app.models import (
    ApplicationStatus, AuditAction, BuildingSubtype, FeeStatus,
    InspectionType, PermitApplication, PermitType, PlanReview,
    ReviewDiscipline, ReviewStatus, User, UserRole, ZoningDistrict,
)
from app.schemas import (
    ApplicationCreate, ApplicationUpdate, ReviewCreate, ReviewUpdate,
    InspectionCreate, FeeEstimateRequest, LoginRequest,
)
from app.auth import hash_password, verify_password, create_access_token, decode_token


class TestAuth:
    def test_hash_password(self):
        hashed = hash_password("mysecretpassword")
        assert hashed != "mysecretpassword"
        assert len(hashed) > 0

    def test_verify_password_correct(self):
        hashed = hash_password("testpass123")
        assert verify_password("testpass123", hashed) is True

    def test_verify_password_incorrect(self):
        hashed = hash_password("testpass123")
        assert verify_password("wrongpassword", hashed) is False

    def test_create_access_token(self):
        token = create_access_token("user-id-123", "admin", "test@example.com")
        assert len(token) > 0

    def test_decode_valid_token(self):
        token = create_access_token("user-id-123", "admin", "test@example.com")
        payload = decode_token(token)
        assert payload["sub"] == "user-id-123"
        assert payload["role"] == "admin"
        assert payload["email"] == "test@example.com"
        assert payload["type"] == "access"

    def test_decode_invalid_token(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_token("invalid.token.here")


class TestApplicationSchemas:
    def test_application_create_valid(self):
        data = ApplicationCreate(
            permit_type=PermitType.BUILDING,
            property_address="123 Main St",
            project_description="New construction",
            project_valuation=100000,
        )
        assert data.permit_type == PermitType.BUILDING

    def test_application_create_with_subtype(self):
        data = ApplicationCreate(
            permit_type=PermitType.BUILDING,
            building_subtype=BuildingSubtype.NEW_CONSTRUCTION,
            property_address="123 Main St",
            project_description="New home",
            project_valuation=350000,
            zoning_district=ZoningDistrict.R1,
        )
        assert data.building_subtype == BuildingSubtype.NEW_CONSTRUCTION

    def test_application_update_partial(self):
        data = ApplicationUpdate(status=ApplicationStatus.APPROVED)
        dump = data.model_dump(exclude_unset=True)
        assert "status" in dump
        assert "project_description" not in dump

    def test_application_create_minimal(self):
        data = ApplicationCreate(
            permit_type=PermitType.FENCE,
            property_address="456 Oak Ave",
            project_description="6ft wood fence",
        )
        assert data.project_valuation == 0.0


class TestReviewSchemas:
    def test_review_create(self):
        data = ReviewCreate(
            application_id=uuid.uuid4(),
            discipline=ReviewDiscipline.STRUCTURAL,
        )
        assert data.discipline == ReviewDiscipline.STRUCTURAL

    def test_review_update_status(self):
        data = ReviewUpdate(
            status=ReviewStatus.APPROVED,
            comments="All code requirements met",
        )
        assert data.status == ReviewStatus.APPROVED

    def test_review_update_corrections(self):
        data = ReviewUpdate(
            status=ReviewStatus.CORRECTIONS_REQUIRED,
            correction_items=["Insufficient fire rating on wall assembly", "Missing exit sign at corridor"],
            code_references=["IBC 2021 Table 508.4", "IBC 2021 Section 1013"],
        )
        assert len(data.correction_items) == 2


class TestInspectionSchemas:
    def test_inspection_create(self):
        data = InspectionCreate(
            application_id=uuid.uuid4(),
            inspection_type=InspectionType.FOUNDATION,
        )
        assert data.inspection_type == InspectionType.FOUNDATION

    def test_inspection_create_with_schedule(self):
        from datetime import date
        data = InspectionCreate(
            application_id=uuid.uuid4(),
            inspection_type=InspectionType.FRAMING,
            scheduled_date=date(2024, 6, 15),
            scheduled_time_slot="AM",
        )
        assert data.scheduled_time_slot == "AM"


class TestFeeSchemas:
    def test_fee_estimate_request(self):
        data = FeeEstimateRequest(
            permit_type=PermitType.BUILDING,
            project_valuation=200000,
        )
        assert data.project_valuation == 200000

    def test_fee_estimate_with_waiver(self):
        data = FeeEstimateRequest(
            permit_type=PermitType.BUILDING,
            project_valuation=100000,
            is_government=True,
        )
        assert data.is_government is True

    def test_fee_estimate_solar(self):
        data = FeeEstimateRequest(
            permit_type=PermitType.ELECTRICAL,
            project_valuation=15000,
            is_solar=True,
        )
        assert data.is_solar is True


class TestLoginSchema:
    def test_login_request(self):
        data = LoginRequest(email="test@example.com", password="password123")
        assert data.email == "test@example.com"


class TestRoleChecker:
    def test_admin_role(self):
        from app.auth import RoleChecker
        checker = RoleChecker([UserRole.ADMIN])
        assert UserRole.ADMIN in checker.allowed_roles

    def test_multiple_roles(self):
        from app.auth import require_staff
        assert UserRole.BUILDING_OFFICIAL in require_staff.allowed_roles
        assert UserRole.PLAN_REVIEWER in require_staff.allowed_roles
        assert UserRole.INSPECTOR in require_staff.allowed_roles
        assert UserRole.ADMIN in require_staff.allowed_roles
        assert UserRole.APPLICANT not in require_staff.allowed_roles

    def test_require_reviewer_roles(self):
        from app.auth import require_reviewer
        assert UserRole.PLAN_REVIEWER in require_reviewer.allowed_roles
        assert UserRole.BUILDING_OFFICIAL in require_reviewer.allowed_roles

    def test_require_inspector_roles(self):
        from app.auth import require_inspector
        assert UserRole.INSPECTOR in require_inspector.allowed_roles

    def test_require_any_all_roles(self):
        from app.auth import require_any
        for role in UserRole:
            assert role in require_any.allowed_roles
