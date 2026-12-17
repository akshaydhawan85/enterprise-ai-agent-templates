"""
Shared fixtures for the M&A Due Diligence Agent test suite.

Provides:
- In-memory async SQLite database (overrides Postgres for tests)
- Mock Bedrock / S3 / KMS / OpenSearch clients
- Factory helpers for DealRoom, Document, Finding, etc.
- JWT token generator for auth-gated endpoints
- FastAPI test client
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone, timedelta
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from jose import jwt
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from config import Settings
from models.schemas import (
    Base,
    Chunk,
    DealAccess,
    DealRoom,
    DealStatus,
    Document,
    DocumentStatus,
    Finding,
    FindingSeverity,
    FindingStatus,
    RedFlagCategory,
)

# ---------------------------------------------------------------------------
# Settings override
# ---------------------------------------------------------------------------

TEST_JWT_SECRET = "test-jwt-secret"
TEST_SETTINGS = Settings(
    database_url="sqlite+aiosqlite:///:memory:",
    jwt_secret=TEST_JWT_SECRET,
    jwt_algorithm="HS256",
    aws_region="us-east-1",
    s3_bucket="test-bucket",
    opensearch_host="localhost",
    opensearch_port=9200,
    opensearch_use_ssl=False,
    bedrock_model_id="anthropic.claude-sonnet-4-20250514-v1:0",
    bedrock_embedding_model_id="amazon.titan-embed-text-v2:0",
    embedding_dimensions=1024,
    chunk_max_tokens=800,
    chunk_overlap_tokens=100,
    max_extraction_batch_size=5,
    red_flag_search_top_k=10,
    hybrid_vector_weight=0.6,
    hybrid_keyword_weight=0.4,
    rrf_k=60,
)


@pytest.fixture(autouse=True)
def _patch_settings(monkeypatch):
    """Replace global settings with test settings everywhere."""
    import config

    original = config.settings
    monkeypatch.setattr("config.settings", TEST_SETTINGS)
    # Modules that did `from config import settings` hold their own reference; swap those too
    for module in list(sys.modules.values()):
        if module is not config and getattr(module, "settings", None) is original:
            monkeypatch.setattr(module, "settings", TEST_SETTINGS)


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def db_engine():
    """Create an async in-memory SQLite engine with pgvector stubs."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)

    # SQLite doesn't have Vector type or pgvector; skip that column in tests
    async with engine.begin() as conn:
        # Create all tables, but the Vector column will raise; we handle it
        # by patching the Chunk model to use Text instead of Vector for tests
        await conn.run_sync(Base.metadata.create_all)

    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional async session that rolls back after each test."""
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# Mock AWS clients
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_bedrock():
    """Mock Bedrock client with converse() and invoke_model() stubs."""
    client = MagicMock()

    # Default converse response (single text block, end_turn)
    client.converse.return_value = {
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": "Mock response"}],
            }
        },
        "stopReason": "end_turn",
    }

    # Default embedding response
    client.invoke_model.return_value = {
        "body": FakeStreamBody(
            json.dumps({"embedding": [0.1] * 1024}).encode()
        ),
    }

    return client


@pytest.fixture
def mock_s3():
    """Mock S3 client."""
    client = MagicMock()
    client.put_object.return_value = {}
    client.get_object.return_value = {
        "Body": FakeStreamBody(b"fake pdf content"),
    }
    return client


@pytest.fixture
def mock_opensearch():
    """Mock async OpenSearch client."""
    client = AsyncMock()
    client.index.return_value = {"result": "created"}
    client.search.return_value = {
        "hits": {"hits": [], "total": {"value": 0}},
    }
    client.indices.exists.return_value = False
    client.indices.create.return_value = {"acknowledged": True}
    client.close.return_value = None
    return client


@pytest.fixture
def mock_kms():
    """Mock KMS client."""
    client = MagicMock()
    client.create_key.return_value = {
        "KeyMetadata": {"Arn": "arn:aws:kms:us-east-1:123456789012:key/test-key-id"}
    }
    client.create_alias.return_value = {}
    client.schedule_key_deletion.return_value = {}
    return client


# ---------------------------------------------------------------------------
# JWT helper
# ---------------------------------------------------------------------------

def make_auth_token(
    user_id: str = "test-user-1",
    email: str = "attorney@example.com",
    name: str = "Test Attorney",
    roles: list[str] | None = None,
    expires_hours: int = 24,
) -> str:
    """Generate a valid JWT for test requests."""
    payload = {
        "sub": user_id,
        "email": email,
        "name": name,
        "roles": roles or ["attorney", "admin"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=expires_hours),
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


@pytest.fixture
def auth_token() -> str:
    return make_auth_token()


@pytest.fixture
def auth_headers(auth_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {auth_token}"}


# ---------------------------------------------------------------------------
# Factory helpers
# ---------------------------------------------------------------------------

def make_deal_room(**overrides) -> DealRoom:
    """Create a DealRoom ORM object with sensible defaults."""
    deal_id = overrides.pop("id", str(uuid.uuid4()))
    defaults = {
        "id": deal_id,
        "name": "Project Alpha",
        "deal_type": "stock_purchase",
        "target_company": "TargetCo Inc.",
        "acquirer_company": "AcquireCorp LLC",
        "status": DealStatus.ACTIVE,
        "kms_key_arn": "arn:aws:kms:us-east-1:123:key/test-key",
        "s3_prefix": f"deals/{deal_id}/",
        "vector_namespace": f"deal_{deal_id[:16].replace('-', '')}",
        "opensearch_index": f"deal-{deal_id}",
        # Set what the database would on insert, for rooms returned from mocks without being saved
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    defaults.update(overrides)
    return DealRoom(**defaults)


def make_deal_access(deal_room_id: str, user_id: str = "test-user-1", **overrides) -> DealAccess:
    defaults = {
        "deal_room_id": deal_room_id,
        "user_id": user_id,
        "role": "admin",
        "granted_by": user_id,
        "is_active": True,
    }
    defaults.update(overrides)
    return DealAccess(**defaults)


def make_document(deal_room_id: str, **overrides) -> Document:
    doc_id = overrides.pop("id", str(uuid.uuid4()))
    defaults = {
        "id": doc_id,
        "deal_room_id": deal_room_id,
        "filename": "Contract_ABC.pdf",
        "original_path": "/legal/contracts/Contract_ABC.pdf",
        "s3_key": f"deals/{deal_room_id}/raw/{doc_id}/Contract_ABC.pdf",
        "content_type": "application/pdf",
        "file_size_bytes": 102400,
        "status": DocumentStatus.PENDING,
    }
    defaults.update(overrides)
    return Document(**defaults)


def make_finding(deal_room_id: str, **overrides) -> Finding:
    defaults = {
        "deal_room_id": deal_room_id,
        "title": "Change of Control Consent Required",
        "description": "The ABC License Agreement requires written consent for any change of control.",
        "category": RedFlagCategory.CHANGE_OF_CONTROL,
        "severity": FindingSeverity.HIGH,
        "status": FindingStatus.DRAFT,
        "current_version": 1,
        "citations": [
            {
                "document_id": "doc-1",
                "filename": "ABC_License.pdf",
                "page": 12,
                "exact_quote": "Licensee shall obtain written consent from Licensor prior to any change of control.",
                "chunk_id": "chunk-1",
            }
        ],
        "financial_impact_low": 500_000,
        "financial_impact_high": 2_000_000,
        "recommended_action": "Obtain written consent from ABC Corp prior to signing.",
        "created_by": "agent",
        # Set what the database would on insert, for findings returned from mocks without being saved
        "id": str(uuid.uuid4()),
        "cross_references": [],
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    defaults.update(overrides)
    return Finding(**defaults)


def make_chunk(document_id: str, deal_room_id: str, **overrides) -> Chunk:
    defaults = {
        "id": str(uuid.uuid4()),
        "document_id": document_id,
        "deal_room_id": deal_room_id,
        "chunk_index": 0,
        "content": "This Agreement is entered into between Party A and Party B...",
        "page_start": 1,
        "page_end": 1,
        "paragraph_start": 0,
        "paragraph_end": 2,
        "char_offset_start": 0,
        "char_offset_end": 500,
        "section_title": "ARTICLE 1 - DEFINITIONS",
        "chunk_type": "semantic",
        "token_count": 100,
        "metadata": {},
    }
    defaults.update(overrides)
    return Chunk(**defaults)


# ---------------------------------------------------------------------------
# FastAPI test client
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def api_client(db_session, auth_headers, mock_s3):
    """Provide an httpx AsyncClient wired to the FastAPI app with test overrides."""
    from main import app, get_db

    async def _override_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=auth_headers) as client:
        yield client

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Bedrock response helpers
# ---------------------------------------------------------------------------

def bedrock_json_response(data: dict, stop_reason: str = "end_turn") -> dict:
    """Build a mock Bedrock converse() return value containing JSON text."""
    return {
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": json.dumps(data)}],
            }
        },
        "stopReason": stop_reason,
    }


def bedrock_tool_use_response(tool_name: str, tool_input: dict, tool_use_id: str = "tu-1") -> dict:
    """Build a mock Bedrock converse() return value requesting tool use."""
    return {
        "output": {
            "message": {
                "role": "assistant",
                "content": [
                    {
                        "toolUse": {
                            "toolUseId": tool_use_id,
                            "name": tool_name,
                            "input": tool_input,
                        }
                    }
                ],
            }
        },
        "stopReason": "tool_use",
    }


# ---------------------------------------------------------------------------
# Utility classes
# ---------------------------------------------------------------------------

class FakeStreamBody:
    """Simulates a streaming response body from boto3."""

    def __init__(self, data: bytes):
        self._data = data

    def read(self) -> bytes:
        return self._data
