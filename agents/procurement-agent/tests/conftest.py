"""Shared test fixtures for the procurement agent test suite."""
from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_procurement.db"
os.environ["JWT_SECRET"] = "test-secret-key-for-unit-tests"
os.environ["ENVIRONMENT"] = "test"

from app.auth import create_access_token, hash_password
from app.database import async_session_factory, drop_db, engine, init_db
from app.main import app
from app.models import User, UserRole


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    """Create and drop tables for each test."""
    await init_db()
    yield
    await drop_db()


@pytest_asyncio.fixture
async def db_session():
    async with async_session_factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def test_user(db_session):
    """Create a test user with CPO role."""
    user = User(
        email="test.cpo@company.com",
        hashed_password=hash_password("testpass123"),
        full_name="Test CPO",
        role=UserRole.CPO,
        department="Procurement",
    )
    db_session.add(user)
    # Commit, not flush: the app's request sessions must see this user, and closing one
    # would otherwise roll the uncommitted insert back
    await db_session.commit()
    return user


@pytest_asyncio.fixture
async def auth_token(test_user):
    """JWT token for test user."""
    return create_access_token(test_user.id, test_user.role.value)


@pytest_asyncio.fixture
async def client(auth_token) -> AsyncGenerator[AsyncClient, None]:
    """Authenticated async HTTP client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {auth_token}"
        yield ac


@pytest_asyncio.fixture
async def unauthed_client() -> AsyncGenerator[AsyncClient, None]:
    """Unauthenticated async HTTP client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
