"""Shared pytest fixtures for the Tax Compliance Agent test suite."""

from __future__ import annotations

import os
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

# Ensure test settings are used (SQLite in-memory, no real AWS calls)
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("AWS_REGION", "us-east-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("S3_BUCKET_NAME", "test-bucket")
os.environ.setdefault("ONESOURCE_API_KEY", "test-key")
os.environ.setdefault("ERP_API_KEY", "test-key")

from models.schemas import (
    ApprovalTier,
    AuthorityCitation,
    AuthorityType,
    Base,
    EvidenceDocument,
    EvidenceLink,
    FilingDeadline,
    Jurisdiction,
    ReviewEvent,
    RiskLevel,
    TaxPosition,
    TaxType,
    Workpaper,
    WorkpaperStatus,
)


# ---------------------------------------------------------------------------
# Database session (in-memory SQLite for speed)
# ---------------------------------------------------------------------------
@pytest_asyncio.fixture
async def db_engine():
    """Create an in-memory async SQLite engine and provision all tables."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional async session that rolls back after each test."""
    factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with factory() as session:
        async with session.begin():
            yield session
        # Implicit rollback if the test didn't commit


# ---------------------------------------------------------------------------
# Domain object factories
# ---------------------------------------------------------------------------
@pytest.fixture
def make_jurisdiction():
    """Factory for Jurisdiction ORM objects."""

    def _make(**overrides: Any) -> Jurisdiction:
        defaults = dict(
            id=uuid.uuid4(),
            code="US-FED",
            name="United States - Federal",
            country_code="US",
            parent_code=None,
            tax_types={"corporate_income": {"rate": "21%"}},
            filing_requirements={},
        )
        defaults.update(overrides)
        return Jurisdiction(**defaults)

    return _make


@pytest.fixture
def make_workpaper():
    """Factory for Workpaper ORM objects."""

    def _make(**overrides: Any) -> Workpaper:
        defaults = dict(
            id=uuid.uuid4(),
            title="Test Workpaper",
            engagement_id="ENG-TEST-001",
            entity_name="Test Corp",
            tax_year=2025,
            jurisdiction_code="US-FED",
            status=WorkpaperStatus.DRAFT,
            purpose="Testing the four-eyes approval workflow.",
            facts="",
            analysis="",
            conclusion="",
            preparer_id="preparer_a",
            reviewer_id=None,
            materiality_amount=Decimal("50000"),
            approval_tier=None,
            content={},
        )
        defaults.update(overrides)
        return Workpaper(**defaults)

    return _make


@pytest.fixture
def make_tax_position():
    """Factory for TaxPosition ORM objects."""

    def _make(workpaper_id: uuid.UUID, **overrides: Any) -> TaxPosition:
        defaults = dict(
            id=uuid.uuid4(),
            workpaper_id=workpaper_id,
            jurisdiction_code="US-FED",
            tax_type=TaxType.CORPORATE_INCOME,
            description="Federal corporate income tax position",
            amount=Decimal("500000"),
            currency="USD",
            risk_level=RiskLevel.LOW,
            analysis="Analysis with IRC Sec. 11(b) citation.",
            disclaimer="AI-generated preliminary analysis.",
            calculation_details={},
        )
        defaults.update(overrides)
        return TaxPosition(**defaults)

    return _make


@pytest.fixture
def make_citation():
    """Factory for AuthorityCitation ORM objects."""

    def _make(position_id: uuid.UUID, **overrides: Any) -> AuthorityCitation:
        defaults = dict(
            id=uuid.uuid4(),
            tax_position_id=position_id,
            authority_type=AuthorityType.STATUTE,
            citation_ref="IRC Sec. 11(b)",
            title="Corporate Tax Rate",
            excerpt=None,
            url=None,
            jurisdiction_code="US-FED",
        )
        defaults.update(overrides)
        return AuthorityCitation(**defaults)

    return _make


@pytest.fixture
def make_evidence_document():
    """Factory for EvidenceDocument ORM objects."""

    def _make(**overrides: Any) -> EvidenceDocument:
        defaults = dict(
            id=uuid.uuid4(),
            engagement_id="ENG-TEST-001",
            filename="trial_balance.xlsx",
            content_type="application/vnd.ms-excel",
            s3_key="evidence/ENG-TEST-001/doc/trial_balance.xlsx",
            s3_bucket="test-bucket",
            s3_version_id="v1",
            file_hash_sha256="a" * 64,
            file_size_bytes=1024,
            tags={},
            uploaded_by="tester",
        )
        defaults.update(overrides)
        return EvidenceDocument(**defaults)

    return _make


@pytest.fixture
def make_evidence_link():
    """Factory for EvidenceLink ORM objects."""

    def _make(position_id: uuid.UUID, document_id: uuid.UUID, **overrides: Any) -> EvidenceLink:
        defaults = dict(
            id=uuid.uuid4(),
            tax_position_id=position_id,
            document_id=document_id,
            link_type="supporting",
            description=None,
        )
        defaults.update(overrides)
        return EvidenceLink(**defaults)

    return _make


# ---------------------------------------------------------------------------
# Mock AWS / external services
# ---------------------------------------------------------------------------
@pytest.fixture
def mock_boto3_client():
    """Patch boto3.client so no real AWS calls are made."""
    with patch("boto3.client") as mock_client:
        s3_mock = MagicMock()
        s3_mock.put_object.return_value = {"VersionId": "test-version-1"}
        s3_mock.get_object.return_value = {
            "Body": MagicMock(read=lambda: b"test content"),
        }
        s3_mock.list_object_versions.return_value = {"Versions": []}
        s3_mock.generate_presigned_url.return_value = "https://example.com/presigned"

        bedrock_mock = MagicMock()
        bedrock_mock.converse.return_value = {
            "stopReason": "end_turn",
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "text": (
                                "Based on IRC Sec. 951A, the GILTI inclusion is computed as follows...\n\n"
                                "DISCLAIMER: This analysis is produced by an AI system."
                            )
                        }
                    ],
                }
            },
        }

        def side_effect(service, **kwargs):
            if service == "s3":
                return s3_mock
            if service == "bedrock-runtime":
                return bedrock_mock
            return MagicMock()

        mock_client.side_effect = side_effect
        yield {"s3": s3_mock, "bedrock": bedrock_mock, "client_factory": mock_client}


@pytest.fixture
def mock_redis():
    """Provide a mock async Redis client."""
    redis = AsyncMock()
    redis.ping.return_value = True
    redis.get.return_value = None
    redis.set.return_value = True
    redis.close.return_value = None
    return redis
