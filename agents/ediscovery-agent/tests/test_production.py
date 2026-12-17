"""Tests for production management -- 17 tests."""

import uuid
import pytest

from app.tools.assess_confidentiality import assess_confidentiality, _redact_value, PII_PATTERNS
from app.tools.calculate_tar_metrics import calculate_tar_metrics, _wilson_ci, _generate_recommendation


class TestBatesNumbering:
    def test_bates_format_basic(self):
        prefix = "PROD"
        number = 1
        bates = f"{prefix}{str(number).zfill(7)}"
        assert bates == "PROD0000001"

    def test_bates_format_large(self):
        prefix = "ABC"
        number = 123456
        bates = f"{prefix}{str(number).zfill(7)}"
        assert bates == "ABC0123456"

    def test_bates_range(self):
        prefix = "PROD"
        start = 100
        pages = 5
        begin = f"{prefix}{str(start).zfill(7)}"
        end = f"{prefix}{str(start + pages - 1).zfill(7)}"
        assert begin == "PROD0000100"
        assert end == "PROD0000104"


class TestRedaction:
    def test_redact_ssn(self):
        result = _redact_value("123-45-6789", "ssn")
        assert result == "***-**-6789"

    def test_redact_phone(self):
        result = _redact_value("555-123-4567", "phone")
        assert result == "***-***-4567"

    def test_redact_email(self):
        result = _redact_value("john@acmecorp.com", "email")
        assert "***" in result
        assert "acmecorp.com" in result

    def test_redact_credit_card(self):
        result = _redact_value("4111-1111-1111-1234", "credit_card")
        assert result == "****-****-****-1234"


class TestConfidentialityAssessment:
    @pytest.mark.asyncio
    async def test_pii_ssn_detection(self):
        result = await assess_confidentiality(
            document_id=str(uuid.uuid4()),
            text="Employee SSN: 123-45-6789",
        )
        assert result["pii_count"] >= 1
        assert any(p["type"] == "ssn" for p in result["pii_found"])

    @pytest.mark.asyncio
    async def test_pii_phone_detection(self):
        result = await assess_confidentiality(
            document_id=str(uuid.uuid4()),
            text="Call me at 555-123-4567.",
        )
        assert any(p["type"] == "phone" for p in result["pii_found"])

    @pytest.mark.asyncio
    async def test_trade_secret_detection(self):
        result = await assess_confidentiality(
            document_id=str(uuid.uuid4()),
            text="This proprietary algorithm is a trade secret.",
        )
        assert result["trade_secret_count"] >= 1

    @pytest.mark.asyncio
    async def test_confidential_marker(self):
        result = await assess_confidentiality(
            document_id=str(uuid.uuid4()),
            text="CONFIDENTIAL - Internal Only. Do not distribute.",
        )
        assert result["confidentiality_level"] == "confidential"

    @pytest.mark.asyncio
    async def test_attorneys_eyes_only(self):
        result = await assess_confidentiality(
            document_id=str(uuid.uuid4()),
            text="ATTORNEYS' EYES ONLY - Highly Confidential",
        )
        assert result["confidentiality_level"] == "attorneys_eyes_only"

    @pytest.mark.asyncio
    async def test_no_sensitive_info(self):
        result = await assess_confidentiality(
            document_id=str(uuid.uuid4()),
            text="Regular meeting notes about project timeline.",
        )
        assert result["confidentiality_level"] == "public"
        assert result["pii_count"] == 0

    @pytest.mark.asyncio
    async def test_needs_special_handling(self):
        result = await assess_confidentiality(
            document_id=str(uuid.uuid4()),
            text="This trade secret pricing model is highly confidential.",
        )
        assert result["needs_special_handling"] is True


class TestTARMetricsCalculation:
    @pytest.mark.asyncio
    async def test_basic_metrics(self):
        result = await calculate_tar_metrics(
            total_documents=10000, total_reviewed=2000, total_relevant_found=500,
        )
        assert result["richness"] == 0.25
        assert result["precision"] == 0.25

    @pytest.mark.asyncio
    async def test_with_control_set(self):
        result = await calculate_tar_metrics(
            total_documents=10000, total_reviewed=2000, total_relevant_found=500,
            control_set_size=300, control_set_relevant=30,
        )
        assert result["recall_estimate"] > 0
        assert result["estimated_total_relevant"] > 0

    @pytest.mark.asyncio
    async def test_is_defensible(self):
        result = await calculate_tar_metrics(
            total_documents=10000, total_reviewed=5000, total_relevant_found=800,
            control_set_size=300, control_set_relevant=18,
        )
        # Check defensibility criteria
        assert isinstance(result["is_defensible"], bool)
