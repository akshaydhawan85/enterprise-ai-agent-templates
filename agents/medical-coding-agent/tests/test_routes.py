"""Tests for API routes: 25 tests covering all endpoints, auth, validation."""

import pytest
from unittest.mock import patch, MagicMock
from app.auth import hash_password, verify_password, create_access_token, decode_token, CurrentUser
from app.schemas import (
    EncounterCreate, CodingRequest, ReviewCreate, AuditReportRequest,
    EncounterOut, CodingResponse, AnalyticsResponse,
)
import uuid
from datetime import datetime, timezone


class TestAuth:
    def test_hash_password(self):
        hashed = hash_password("mypassword123")
        assert hashed != "mypassword123"
        assert len(hashed) > 0

    def test_verify_password_correct(self):
        hashed = hash_password("mypassword123")
        assert verify_password("mypassword123", hashed) is True

    def test_verify_password_incorrect(self):
        hashed = hash_password("mypassword123")
        assert verify_password("wrongpassword", hashed) is False

    def test_create_access_token(self):
        token = create_access_token(
            user_id=uuid.uuid4(), email="test@example.com", role="coder",
        )
        assert isinstance(token, str)
        assert len(token) > 0

    def test_decode_valid_token(self):
        user_id = uuid.uuid4()
        token = create_access_token(user_id=user_id, email="test@example.com", role="coder")
        payload = decode_token(token)
        assert payload["sub"] == str(user_id)
        assert payload["email"] == "test@example.com"
        assert payload["role"] == "coder"

    def test_decode_invalid_token(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_token("invalid-token-string")

    def test_current_user_is_admin(self):
        user = CurrentUser(user_id=uuid.uuid4(), email="admin@test.com", role="admin")
        assert user.is_admin is True
        assert user.is_reviewer is True
        assert user.is_auditor is True

    def test_current_user_is_coder(self):
        user = CurrentUser(user_id=uuid.uuid4(), email="coder@test.com", role="coder")
        assert user.is_admin is False
        assert user.is_reviewer is False

    def test_current_user_is_reviewer(self):
        user = CurrentUser(user_id=uuid.uuid4(), email="rev@test.com", role="reviewer")
        assert user.is_reviewer is True
        assert user.is_admin is False


class TestSchemaValidation:
    def test_encounter_create_valid(self):
        data = EncounterCreate(
            patient_mrn="MRN001", patient_name="John Doe",
            encounter_number="ENC001", encounter_type="inpatient",
            service_date=datetime.now(timezone.utc),
            attending_physician="Dr. Smith", facility_npi="1234567890",
            clinical_text="Patient presents with chest pain.",
        )
        assert data.patient_mrn == "MRN001"

    def test_encounter_create_invalid_npi(self):
        with pytest.raises(Exception):
            EncounterCreate(
                patient_mrn="MRN001", patient_name="John Doe",
                encounter_number="ENC001", encounter_type="inpatient",
                service_date=datetime.now(timezone.utc),
                attending_physician="Dr. Smith", facility_npi="123",  # Too short
                clinical_text="Patient presents with chest pain.",
            )

    def test_coding_request_schema(self):
        req = CodingRequest(encounter_id=uuid.uuid4())
        assert req.force_recode is False

    def test_coding_request_force_recode(self):
        req = CodingRequest(encounter_id=uuid.uuid4(), force_recode=True)
        assert req.force_recode is True

    def test_review_create_schema(self):
        rev = ReviewCreate(encounter_id=uuid.uuid4(), decision="approved")
        assert rev.comments is None

    def test_review_create_with_comments(self):
        rev = ReviewCreate(encounter_id=uuid.uuid4(), decision="rejected", comments="Incorrect principal diagnosis")
        assert "Incorrect" in rev.comments

    def test_audit_report_request(self):
        req = AuditReportRequest(
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 12, 31, tzinfo=timezone.utc),
        )
        assert req.encounter_id is None


class TestAPIStructure:
    """Test API app structure and configuration."""

    def test_app_creation(self):
        from app.main import create_app
        app = create_app()
        assert app is not None
        assert app.title == "Medical Coding AI Agent"

    def test_app_has_routes(self):
        from app.main import create_app
        app = create_app()
        routes = [r.path for r in app.routes]
        assert "/health" in routes

    def test_health_endpoint_exists(self):
        from app.main import create_app
        app = create_app()
        routes = [r.path for r in app.routes]
        assert "/health" in routes

    def test_tools_endpoint_exists(self):
        from app.main import create_app
        app = create_app()
        routes = [r.path for r in app.routes]
        assert "/api/v1/tools" in routes

    def test_encounters_routes(self):
        from app.main import create_app
        app = create_app()
        paths = [r.path for r in app.routes]
        assert any("/encounters" in p for p in paths)

    def test_coding_routes(self):
        from app.main import create_app
        app = create_app()
        paths = [r.path for r in app.routes]
        assert any("/coding" in p for p in paths)

    def test_reviews_routes(self):
        from app.main import create_app
        app = create_app()
        paths = [r.path for r in app.routes]
        assert any("/reviews" in p for p in paths)

    def test_analytics_routes(self):
        from app.main import create_app
        app = create_app()
        paths = [r.path for r in app.routes]
        assert any("/analytics" in p for p in paths)

    def test_audit_routes(self):
        from app.main import create_app
        app = create_app()
        paths = [r.path for r in app.routes]
        assert any("/audit" in p for p in paths)
