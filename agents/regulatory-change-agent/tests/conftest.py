"""Shared pytest fixtures for the Regulatory Change Impact Agent test suite.

Provides:
- In-memory SQLite async database (no PostgreSQL needed)
- Mock Redis client
- Mock Bedrock client
- FastAPI test client wired to the test database
- Factory helpers for regulations, assessments, audit entries
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import date, datetime, timezone
from typing import Any, AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# ---------------------------------------------------------------------------
# Override settings BEFORE any application code imports them
# ---------------------------------------------------------------------------

import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["LOG_LEVEL"] = "WARNING"

from integrations.compliance_db import (
    ActionItem,
    ActionItemPriorityEnum,
    ActionItemStatusEnum,
    Assessment,
    AssessmentStatusEnum,
    AuditEntry,
    Base,
    Regulation,
)

# ---------------------------------------------------------------------------
# Async engine & session for SQLite in-memory
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)

TestSessionLocal = async_sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create tables, yield a session, then drop everything."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestSessionLocal() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# ---------------------------------------------------------------------------
# Override the FastAPI dependency for get_session
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def app_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an httpx.AsyncClient bound to the FastAPI app with test DB session."""
    from main import app
    from integrations.compliance_db import get_session

    async def _override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_session] = _override_get_session

    # Patch async_session_factory used in lifespan/background tasks
    with patch("main.async_session_factory", return_value=_FakeContextManager(db_session)):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client

    app.dependency_overrides.clear()


class _FakeContextManager:
    """Async context manager returning the same session."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def __aenter__(self) -> AsyncSession:
        return self._session

    async def __aexit__(self, *args: Any) -> None:
        pass


# ---------------------------------------------------------------------------
# Mock Redis
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_redis() -> MagicMock:
    """Return a mock Redis client."""
    redis = MagicMock()
    redis.ping = AsyncMock(return_value=True)
    redis.get = AsyncMock(return_value=None)
    redis.setex = AsyncMock(return_value=True)
    redis.aclose = AsyncMock()
    return redis


# ---------------------------------------------------------------------------
# Mock Bedrock client
# ---------------------------------------------------------------------------

def _make_bedrock_stream_response(
    text: str = "Analysis complete.",
    tool_uses: list[dict[str, Any]] | None = None,
    input_tokens: int = 100,
    output_tokens: int = 200,
) -> dict[str, Any]:
    """Build a fake converse_stream response dictionary.

    The response mimics the Bedrock Converse streaming format with
    contentBlockStart, contentBlockDelta, contentBlockStop, and metadata events.
    """
    stream_events: list[dict[str, Any]] = []

    # Text block
    if text:
        stream_events.append({"contentBlockStart": {"start": {}}})
        stream_events.append(
            {"contentBlockDelta": {"delta": {"text": text}}}
        )
        stream_events.append({"contentBlockStop": {}})

    # Tool use blocks
    if tool_uses:
        import json

        for tu in tool_uses:
            stream_events.append(
                {
                    "contentBlockStart": {
                        "start": {
                            "toolUse": {
                                "toolUseId": tu.get("toolUseId", str(uuid.uuid4())),
                                "name": tu["name"],
                            }
                        }
                    }
                }
            )
            stream_events.append(
                {
                    "contentBlockDelta": {
                        "delta": {
                            "toolUse": {
                                "input": json.dumps(tu.get("input", {}))
                            }
                        }
                    }
                }
            )
            stream_events.append({"contentBlockStop": {}})

    # Metadata (token usage)
    stream_events.append(
        {
            "metadata": {
                "usage": {
                    "inputTokens": input_tokens,
                    "outputTokens": output_tokens,
                }
            }
        }
    )

    return {"stream": stream_events}


@pytest.fixture
def mock_bedrock_client() -> MagicMock:
    """Return a mock Bedrock runtime client with a default text-only response."""
    client = MagicMock()
    client.converse_stream.return_value = _make_bedrock_stream_response()
    return client


@pytest.fixture
def bedrock_stream_factory():
    """Factory fixture to build custom Bedrock stream responses."""
    return _make_bedrock_stream_response


# ---------------------------------------------------------------------------
# Data factories
# ---------------------------------------------------------------------------

def make_regulation(
    *,
    authority: str = "SEC",
    jurisdiction: str = "US",
    title: str = "Test Regulation on Climate Risk",
    summary: str | None = "Summary of the regulation.",
    effective_date: date | None = None,
    full_text_url: str | None = "https://sec.gov/test-reg",
) -> Regulation:
    """Build a Regulation ORM instance (not yet added to session)."""
    return Regulation(
        id=uuid.uuid4(),
        authority=authority,
        jurisdiction=jurisdiction,
        title=title,
        summary=summary,
        effective_date=effective_date or date(2025, 6, 1),
        full_text_url=full_text_url,
    )


def make_assessment(
    regulation_id: uuid.UUID,
    *,
    business_area: str = "Wealth Management",
    impact_score: int = 3,
    status: AssessmentStatusEnum = AssessmentStatusEnum.DRAFT,
    created_by: str = "analyst_alice",
    reviewed_by: str | None = None,
) -> Assessment:
    """Build an Assessment ORM instance."""
    return Assessment(
        id=uuid.uuid4(),
        regulation_id=regulation_id,
        business_area=business_area,
        impact_score=impact_score,
        reasoning_chain=[
            {"step": 1, "description": "Initial analysis", "confidence": 0.8}
        ],
        status=status,
        created_by=created_by,
        reviewed_by=reviewed_by,
    )


def make_action_item(
    assessment_id: uuid.UUID,
    *,
    description: str = "Update compliance policy",
    owner: str = "Head of Compliance",
    deadline: date | None = None,
    priority: ActionItemPriorityEnum = ActionItemPriorityEnum.HIGH,
    status: ActionItemStatusEnum = ActionItemStatusEnum.OPEN,
) -> ActionItem:
    """Build an ActionItem ORM instance."""
    return ActionItem(
        id=uuid.uuid4(),
        assessment_id=assessment_id,
        description=description,
        owner=owner,
        deadline=deadline or date(2025, 5, 1),
        priority=priority,
        status=status,
    )


def make_audit_entry(
    entity_type: str = "regulation",
    entity_id: uuid.UUID | None = None,
    action: str = "submit_analysis",
    actor: str = "analyst_alice",
    previous_hash: str | None = None,
    current_hash: str = "abc123",
    details: dict[str, Any] | None = None,
) -> AuditEntry:
    """Build an AuditEntry ORM instance."""
    return AuditEntry(
        id=uuid.uuid4(),
        entity_type=entity_type,
        entity_id=entity_id or uuid.uuid4(),
        action=action,
        actor=actor,
        timestamp=datetime.now(timezone.utc),
        previous_hash=previous_hash,
        current_hash=current_hash,
        details=details,
    )


@pytest.fixture
def regulation_factory():
    return make_regulation


@pytest.fixture
def assessment_factory():
    return make_assessment


@pytest.fixture
def action_item_factory():
    return make_action_item


@pytest.fixture
def audit_entry_factory():
    return make_audit_entry
