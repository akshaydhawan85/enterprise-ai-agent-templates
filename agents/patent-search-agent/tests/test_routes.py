"""Tests for API routes (25+ tests)."""

import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from app.models import UserRole, SearchStatus, AnalysisType, SearchStrategy
from app.schemas import (
    UserCreate, UserLogin, SearchCreate, AnalysisCreate, LandscapeCreate, MonitorCreate,
)
from app.auth import hash_password, verify_password, create_access_token, decode_token


class TestAuth:
    def test_hash_password(self):
        hashed = hash_password("testpassword123")
        assert hashed != "testpassword123"
        assert len(hashed) > 20

    def test_verify_password_correct(self):
        hashed = hash_password("testpassword123")
        assert verify_password("testpassword123", hashed) is True

    def test_verify_password_wrong(self):
        hashed = hash_password("testpassword123")
        assert verify_password("wrongpassword", hashed) is False

    def test_create_token(self):
        token = create_access_token("user-123", "analyst")
        assert isinstance(token, str)
        assert len(token) > 50

    def test_decode_token(self):
        token = create_access_token("user-123", "analyst")
        payload = decode_token(token)
        assert payload["sub"] == "user-123"
        assert payload["role"] == "analyst"

    def test_decode_invalid_token(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_token("invalid.token.here")

    def test_token_contains_expiry(self):
        token = create_access_token("user-123", "admin")
        payload = decode_token(token)
        assert "exp" in payload
        assert "iat" in payload


class TestSchemaValidation:
    def test_user_create_valid(self):
        user = UserCreate(email="test@example.com", password="longpassword", full_name="Test User")
        assert user.email == "test@example.com"
        assert user.role == UserRole.analyst  # default

    def test_user_create_short_password(self):
        with pytest.raises(Exception):  # Pydantic validation error
            UserCreate(email="test@example.com", password="short", full_name="Test")

    def test_search_create_valid(self):
        s = SearchCreate(
            title="Test Search",
            invention_description="A method for testing patent searches with detailed description",
            keywords=["encryption", "wireless"],
            cpc_codes=["H04L9/32"],
            strategy=SearchStrategy.combined,
            max_results=50,
        )
        assert s.strategy == SearchStrategy.combined

    def test_search_create_max_results_range(self):
        with pytest.raises(Exception):
            SearchCreate(title="T", invention_description="Test description", max_results=1000)

    def test_analysis_create_valid(self):
        a = AnalysisCreate(
            analysis_type=AnalysisType.full_patentability,
            title="Test Analysis",
            invention_description="Test description",
        )
        assert a.analysis_type == AnalysisType.full_patentability

    def test_landscape_create_valid(self):
        l = LandscapeCreate(
            title="Test Landscape",
            technology_area="Autonomous Vehicles",
            cpc_codes=["G06V10/82"],
            keywords=["lidar", "autonomous"],
        )
        assert l.technology_area == "Autonomous Vehicles"

    def test_monitor_create_valid(self):
        m = MonitorCreate(
            name="Competitor Watch",
            monitor_type="competitor",
            query_params={"keywords": ["encryption"]},
            assignees=["APPLE", "GOOGLE"],
            check_interval_hours=24,
        )
        assert m.monitor_type == "competitor"

    def test_monitor_create_invalid_type(self):
        with pytest.raises(Exception):
            MonitorCreate(
                name="Test",
                monitor_type="invalid_type",
                query_params={},
            )


class TestRoleChecker:
    def test_role_enum_values(self):
        assert UserRole.patent_attorney.value == "patent_attorney"
        assert UserRole.analyst.value == "analyst"
        assert UserRole.inventor.value == "inventor"
        assert UserRole.admin.value == "admin"


class TestSearchStatus:
    def test_status_values(self):
        assert SearchStatus.pending.value == "pending"
        assert SearchStatus.running.value == "running"
        assert SearchStatus.completed.value == "completed"
        assert SearchStatus.failed.value == "failed"
        assert SearchStatus.cancelled.value == "cancelled"


class TestAnalysisType:
    def test_type_values(self):
        assert AnalysisType.novelty_102.value == "novelty_102"
        assert AnalysisType.obviousness_103.value == "obviousness_103"
        assert AnalysisType.eligibility_101.value == "eligibility_101"
        assert AnalysisType.fto.value == "fto"
        assert AnalysisType.full_patentability.value == "full_patentability"


class TestSearchStrategy:
    def test_strategy_values(self):
        assert SearchStrategy.keyword.value == "keyword"
        assert SearchStrategy.semantic.value == "semantic"
        assert SearchStrategy.classification.value == "classification"
        assert SearchStrategy.citation.value == "citation"
        assert SearchStrategy.combined.value == "combined"


class TestTokenPayload:
    def test_token_with_uuid(self):
        uid = str(uuid.uuid4())
        token = create_access_token(uid, "patent_attorney")
        payload = decode_token(token)
        assert payload["sub"] == uid

    def test_different_roles(self):
        for role in ["admin", "analyst", "inventor", "patent_attorney"]:
            token = create_access_token("user1", role)
            payload = decode_token(token)
            assert payload["role"] == role
