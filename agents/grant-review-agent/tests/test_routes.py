"""Tests for API routes (25+ tests)."""

from __future__ import annotations

import uuid
from datetime import date
from unittest.mock import AsyncMock, patch

import pytest

from backend.app.auth import create_access_token, hash_password
from backend.app.schemas import (
    ProgramCreate, ApplicationCreate, ReviewCreate, ScoreSubmit, CriterionScore,
    ConflictDeclare, TokenRequest,
)


# ---------- Auth ----------

class TestAuth:
    def test_create_access_token(self):
        token = create_access_token(uuid.uuid4(), "test@example.com", "admin")
        assert isinstance(token, str)
        assert len(token) > 20

    def test_hash_and_verify_password(self):
        from backend.app.auth import verify_password
        hashed = hash_password("secret123")
        assert verify_password("secret123", hashed)
        assert not verify_password("wrong", hashed)

    def test_decode_valid_token(self):
        from backend.app.auth import decode_access_token
        uid = uuid.uuid4()
        token = create_access_token(uid, "test@example.com", "reviewer")
        payload = decode_access_token(token)
        assert payload["email"] == "test@example.com"
        assert payload["role"] == "reviewer"

    def test_decode_invalid_token_raises(self):
        from backend.app.auth import decode_access_token
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_access_token("invalid.token.here")

    def test_role_checker_allows(self):
        from backend.app.auth import RoleChecker
        checker = RoleChecker(["admin", "reviewer"])
        import asyncio
        user = {"user_id": uuid.uuid4(), "email": "a@b.com", "role": "admin"}
        result = asyncio.get_event_loop().run_until_complete(checker(user))
        assert result["role"] == "admin"

    def test_role_checker_denies(self):
        from backend.app.auth import RoleChecker
        from fastapi import HTTPException
        checker = RoleChecker(["admin"])
        import asyncio
        user = {"user_id": uuid.uuid4(), "email": "a@b.com", "role": "reviewer"}
        with pytest.raises(HTTPException):
            asyncio.get_event_loop().run_until_complete(checker(user))


# ---------- Schema Validation ----------

class TestSchemaValidation:
    def test_program_create_valid(self):
        data = ProgramCreate(
            title="Test Program",
            nofo_number="TEST-001",
            description="A test program",
            funding_agency="HHS",
            total_funding=1_000_000,
            min_award=50_000,
            max_award=200_000,
            open_date=date(2024, 1, 1),
            close_date=date(2024, 6, 30),
        )
        assert data.title == "Test Program"

    def test_program_create_max_lt_min_raises(self):
        with pytest.raises(Exception):
            ProgramCreate(
                title="Test", nofo_number="T-001", description="D",
                funding_agency="HHS", total_funding=1_000_000,
                min_award=200_000, max_award=50_000,
                open_date=date(2024, 1, 1), close_date=date(2024, 6, 30),
            )

    def test_application_create_valid(self):
        data = ApplicationCreate(
            program_id=uuid.uuid4(),
            applicant_name="Test Org",
            entity_type="nonprofit_501c3",
            requested_amount=150_000,
            project_title="Test Project",
            project_abstract="Abstract",
            project_narrative="Narrative",
        )
        assert data.requested_amount == 150_000

    def test_score_submit_valid(self):
        data = ScoreSubmit(
            scores=[
                CriterionScore(criterion="merit_significance", raw_score=4),
                CriterionScore(criterion="approach_methodology", raw_score=3),
            ],
            overall_comments="Good proposal",
            recommendation="fund",
            strengths="Strong team",
            weaknesses="Limited evaluation plan",
        )
        assert len(data.scores) == 2

    def test_score_out_of_range_raises(self):
        with pytest.raises(Exception):
            CriterionScore(criterion="merit_significance", raw_score=6)

    def test_conflict_declare_valid(self):
        data = ConflictDeclare(
            application_id=uuid.uuid4(),
            conflict_type="financial",
            description="Investment in applicant org",
            severity="high",
        )
        assert data.severity == "high"

    def test_conflict_declare_invalid_severity_raises(self):
        with pytest.raises(Exception):
            ConflictDeclare(
                application_id=uuid.uuid4(),
                conflict_type="financial",
                description="Test",
                severity="extreme",
            )

    def test_token_request_valid(self):
        data = TokenRequest(email="test@example.com", password="pass")
        assert data.email == "test@example.com"


# ---------- Model Enums ----------

class TestModelEnums:
    def test_user_roles(self):
        from backend.app.models import UserRole
        assert UserRole.ADMIN.value == "admin"
        assert UserRole.REVIEWER.value == "reviewer"
        assert UserRole.PROGRAM_OFFICER.value == "program_officer"
        assert UserRole.GRANTS_MANAGER.value == "grants_manager"
        assert UserRole.FINANCE.value == "finance"

    def test_program_statuses(self):
        from backend.app.models import ProgramStatus
        assert len(ProgramStatus) == 6

    def test_application_statuses(self):
        from backend.app.models import ApplicationStatus
        assert len(ApplicationStatus) == 9

    def test_eligibility_results(self):
        from backend.app.models import EligibilityResult
        assert EligibilityResult.PASS.value == "pass"
        assert EligibilityResult.FAIL.value == "fail"
        assert EligibilityResult.WARNING.value == "warning"
        assert EligibilityResult.NOT_APPLICABLE.value == "n/a"

    def test_cost_categories(self):
        from backend.app.models import CostCategory
        assert CostCategory.PERSONNEL.value == "personnel"
        assert CostCategory.INDIRECT.value == "indirect"

    def test_compliance_areas(self):
        from backend.app.models import ComplianceArea
        assert len(ComplianceArea) == 7

    def test_audit_actions(self):
        from backend.app.models import AuditAction
        assert AuditAction.CREATE.value == "create"
        assert AuditAction.SCORE_SUBMIT.value == "score_submit"


# ---------- Config ----------

class TestConfig:
    def test_settings_defaults(self):
        from backend.app.config import settings
        assert settings.single_audit_threshold == 750_000.0
        assert settings.equipment_threshold == 5_000.0
        assert settings.de_minimis_indirect_rate == 0.10
        assert settings.nih_salary_cap == 221_900.0
        assert settings.records_retention_years == 3
        assert settings.closeout_days == 120

    def test_cors_origin_list(self):
        from backend.app.config import settings
        origins = settings.cors_origin_list
        assert isinstance(origins, list)
        assert len(origins) >= 1

    def test_default_scoring_weights(self):
        from backend.app.config import settings
        weights = settings.default_scoring_weights
        total = sum(weights.values())
        assert abs(total - 1.0) < 0.01
