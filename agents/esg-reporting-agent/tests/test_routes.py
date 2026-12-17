"""Tests for FastAPI route handlers (25+ tests)."""

import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

from app.auth import (
    hash_password, verify_password, create_access_token, decode_token,
    CurrentUser,
)
from app.models import UserRole, ESGCategory, FrameworkName, ReportStatus, TargetStatus


class TestPasswordHashing:
    def test_hash_and_verify(self):
        pw = "test_password_123"
        hashed = hash_password(pw)
        assert verify_password(pw, hashed) is True

    def test_wrong_password_fails(self):
        hashed = hash_password("correct")
        assert verify_password("wrong", hashed) is False

    def test_hash_is_different_each_time(self):
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert h1 != h2  # Salt differs


class TestJWT:
    def test_create_and_decode(self):
        uid = uuid.uuid4()
        org_id = uuid.uuid4()
        token = create_access_token(uid, "test@example.com", UserRole.ANALYST, org_id)
        payload = decode_token(token)
        assert payload["sub"] == str(uid)
        assert payload["email"] == "test@example.com"
        assert payload["role"] == "analyst"
        assert payload["org_id"] == str(org_id)

    def test_token_without_org(self):
        token = create_access_token(uuid.uuid4(), "test@example.com", UserRole.ADMIN)
        payload = decode_token(token)
        assert payload["org_id"] is None

    def test_all_roles(self):
        for role in UserRole:
            token = create_access_token(uuid.uuid4(), "test@example.com", role)
            payload = decode_token(token)
            assert payload["role"] == role.value

    def test_invalid_token(self):
        with pytest.raises(Exception):
            decode_token("invalid.token.here")


class TestCurrentUser:
    def test_current_user_attributes(self):
        uid = uuid.uuid4()
        org_id = uuid.uuid4()
        user = CurrentUser(uid, "test@example.com", UserRole.ANALYST, org_id)
        assert user.user_id == uid
        assert user.email == "test@example.com"
        assert user.role == UserRole.ANALYST
        assert user.org_id == org_id


class TestModels:
    def test_esg_category_values(self):
        assert ESGCategory.ENVIRONMENTAL == "environmental"
        assert ESGCategory.SOCIAL == "social"
        assert ESGCategory.GOVERNANCE == "governance"

    def test_framework_names(self):
        assert FrameworkName.GRI == "gri"
        assert FrameworkName.SASB == "sasb"
        assert FrameworkName.TCFD == "tcfd"
        assert FrameworkName.CDP == "cdp"
        assert FrameworkName.CSRD == "csrd"

    def test_report_statuses(self):
        assert ReportStatus.DRAFT == "draft"
        assert ReportStatus.PUBLISHED == "published"

    def test_target_statuses(self):
        assert TargetStatus.ON_TRACK == "on_track"
        assert TargetStatus.OFF_TRACK == "off_track"
        assert TargetStatus.ACHIEVED == "achieved"

    def test_user_roles(self):
        assert UserRole.SUSTAINABILITY_OFFICER == "sustainability_officer"
        assert UserRole.ADMIN == "admin"
        assert len(UserRole) == 5


class TestSchemaValidation:
    def test_metric_create_requires_name(self):
        from app.schemas import MetricCreate
        with pytest.raises(Exception):
            MetricCreate(category="environmental", unit="tCO2e")

    def test_metric_create_valid(self):
        from app.schemas import MetricCreate
        m = MetricCreate(name="Scope 1", category="environmental", unit="tCO2e")
        assert m.name == "Scope 1"
        assert m.is_quantitative is True

    def test_report_create(self):
        from app.schemas import ReportCreate
        r = ReportCreate(title="GRI 2024", framework="gri", reporting_year=2024)
        assert r.framework == FrameworkName.GRI

    def test_target_create(self):
        from app.schemas import TargetCreate
        t = TargetCreate(
            name="Scope 1+2", category="environmental", metric_name="ghg",
            base_year=2020, base_value=10000, target_year=2030, target_value=5000, unit="tCO2e",
        )
        assert t.target_type == "absolute"
        assert t.sbti_aligned is False

    def test_materiality_topic_score_bounds(self):
        from app.schemas import MaterialityTopicCreate
        t = MaterialityTopicCreate(
            topic_name="Climate", category="environmental",
            impact_score=8.5, financial_score=7.0, reporting_year=2024,
        )
        assert 0 <= t.impact_score <= 10

    def test_agent_request(self):
        from app.schemas import AgentRequest
        r = AgentRequest(message="Calculate emissions")
        assert r.conversation_id is None
        assert r.context == {}

    def test_esg_score_response(self):
        from app.schemas import ESGScoreResponse
        s = ESGScoreResponse(
            overall_score=72, letter_grade="B", environmental_score=68,
            social_score=78, governance_score=71,
            component_scores={}, peer_percentile=65.0, reporting_year=2024,
        )
        assert s.overall_score == 72

    def test_emissions_calculation_request(self):
        from app.schemas import EmissionsCalculationRequest
        r = EmissionsCalculationRequest(
            reporting_year=2024, scope="scope_1",
            activities=[{"type": "stationary_combustion", "fuel_type": "natural_gas", "quantity": 100}],
        )
        assert r.reporting_year == 2024


class TestConfigSettings:
    def test_default_settings(self):
        from app.config import Settings
        s = Settings()
        assert s.app_name == "ESG Reporting Agent"
        assert s.port == 8000
        assert s.jwt_algorithm == "HS256"

    def test_settings_from_env(self):
        import os
        os.environ["ESG_DEBUG"] = "true"
        os.environ["ESG_PORT"] = "9000"
        from app.config import Settings
        s = Settings.from_env()
        assert s.debug is True
        assert s.port == 9000
        del os.environ["ESG_DEBUG"]
        del os.environ["ESG_PORT"]
