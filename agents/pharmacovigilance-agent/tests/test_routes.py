"""Tests for all API endpoints, auth, and validation."""

import pytest
from app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
    CurrentUser,
)
from app.tools.check_labeling import handle_check_labeling, PRODUCT_LABELING
from app.tools.calculate_expectedness import handle_calculate_expectedness, RSI_DATABASE
from app.tools.triage_case import handle_triage_case
from app.tools.search_literature import handle_search_literature


class TestPasswordHashing:
    def test_hash_and_verify(self):
        password = "secure_password_123!"
        hashed = hash_password(password)
        assert verify_password(password, hashed) is True

    def test_wrong_password(self):
        hashed = hash_password("correct_password")
        assert verify_password("wrong_password", hashed) is False

    def test_hash_different_each_time(self):
        h1 = hash_password("same_password")
        h2 = hash_password("same_password")
        assert h1 != h2  # Different salts


class TestJWT:
    def test_create_and_decode_token(self):
        token = create_access_token("user-1", "admin", "admin")
        payload = decode_access_token(token)
        assert payload["sub"] == "user-1"
        assert payload["username"] == "admin"
        assert payload["role"] == "admin"

    def test_token_has_expiry(self):
        token = create_access_token("user-1", "admin", "admin")
        payload = decode_access_token(token)
        assert "exp" in payload

    def test_invalid_token_raises(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_access_token("invalid.token.here")


class TestCurrentUser:
    def test_admin_role(self):
        user = CurrentUser("id", "admin", "admin")
        assert user.is_admin is True
        assert user.is_safety_officer is False

    def test_safety_officer_role(self):
        user = CurrentUser("id", "officer", "safety_officer")
        assert user.is_safety_officer is True
        assert user.is_admin is False

    def test_medical_reviewer_role(self):
        user = CurrentUser("id", "reviewer", "medical_reviewer")
        assert user.is_medical_reviewer is True

    def test_regulatory_role(self):
        user = CurrentUser("id", "reg", "regulatory_affairs")
        assert user.is_regulatory_affairs is True


class TestCheckLabelingTool:
    @pytest.mark.asyncio
    async def test_labeled_event(self):
        result = await handle_check_labeling({"drug_name": "sertraline", "event_pt": "Hyponatraemia"})
        assert result["is_labeled"] is True

    @pytest.mark.asyncio
    async def test_unlabeled_event(self):
        result = await handle_check_labeling({"drug_name": "sertraline", "event_pt": "Rhabdomyolysis"})
        assert result["is_labeled"] is False

    @pytest.mark.asyncio
    async def test_unknown_drug(self):
        result = await handle_check_labeling({"drug_name": "unknown_drug_xyz", "event_pt": "Headache"})
        assert result["labeling_found"] is False

    @pytest.mark.asyncio
    async def test_boxed_warning(self):
        result = await handle_check_labeling({"drug_name": "lisinopril", "event_pt": "Angioedema"})
        assert result["is_labeled"] is True
        assert result["is_boxed_warning"] is True

    @pytest.mark.asyncio
    async def test_case_insensitive(self):
        result = await handle_check_labeling({"drug_name": "SERTRALINE", "event_pt": "nausea"})
        assert result["labeling_found"] is True

    @pytest.mark.asyncio
    async def test_frequency_info(self):
        result = await handle_check_labeling({"drug_name": "sertraline", "event_pt": "Nausea"})
        assert "frequency_category" in result


class TestCalculateExpectednessTool:
    @pytest.mark.asyncio
    async def test_expected_event(self):
        result = await handle_calculate_expectedness({
            "drug_name": "sertraline", "event_pt": "Hyponatraemia", "is_serious": True,
        })
        assert result["is_expected"] is True
        assert result["reporting_type"] == "periodic_90day"

    @pytest.mark.asyncio
    async def test_unexpected_event(self):
        result = await handle_calculate_expectedness({
            "drug_name": "sertraline", "event_pt": "Rhabdomyolysis", "is_serious": True,
        })
        assert result["is_expected"] is False
        assert result["reporting_type"] == "expedited_15day"

    @pytest.mark.asyncio
    async def test_non_serious_event(self):
        result = await handle_calculate_expectedness({
            "drug_name": "sertraline", "event_pt": "Nausea", "is_serious": False,
        })
        assert result["reporting_type"] == "periodic"

    @pytest.mark.asyncio
    async def test_unknown_drug(self):
        result = await handle_calculate_expectedness({
            "drug_name": "unknown_drug", "event_pt": "Headache",
        })
        assert result["rsi_found"] is False

    @pytest.mark.asyncio
    async def test_rsi_version_present(self):
        result = await handle_calculate_expectedness({
            "drug_name": "sertraline", "event_pt": "Nausea",
        })
        assert result.get("rsi_version") is not None


class TestTriageCaseTool:
    @pytest.mark.asyncio
    async def test_triage_serious(self):
        result = await handle_triage_case({
            "narrative": "Patient was hospitalized for rhabdomyolysis",
            "events": [{"meddra_pt": "Rhabdomyolysis", "is_serious": True, "seriousness": "hospitalization"}],
            "drugs": [{"drug_name": "atorvastatin"}],
        })
        assert result["seriousness"]["is_serious"] is True
        assert result["priority"] in ("critical", "high", "medium")

    @pytest.mark.asyncio
    async def test_triage_non_serious(self):
        result = await handle_triage_case({
            "narrative": "Patient had mild nausea",
            "events": [{"description": "nausea", "is_expected": True}],
        })
        assert result["priority"] == "low"

    @pytest.mark.asyncio
    async def test_triage_empty(self):
        result = await handle_triage_case({"narrative": "", "events": []})
        assert "error" in result


class TestSearchLiteratureTool:
    @pytest.mark.asyncio
    async def test_search_sertraline(self):
        result = await handle_search_literature({
            "drug_name": "sertraline", "event_term": "hyponatremia",
        })
        assert "results" in result
        assert result["total_found"] >= 0

    @pytest.mark.asyncio
    async def test_search_nivolumab(self):
        result = await handle_search_literature({
            "drug_name": "nivolumab", "event_term": "hepatitis",
        })
        assert result["total_found"] >= 1

    @pytest.mark.asyncio
    async def test_search_empty_terms(self):
        result = await handle_search_literature({"drug_name": "", "event_term": ""})
        assert "error" in result

    @pytest.mark.asyncio
    async def test_search_max_results(self):
        result = await handle_search_literature({
            "drug_name": "atorvastatin", "event_term": "rhabdomyolysis", "max_results": 5,
        })
        assert len(result.get("results", [])) <= 5
