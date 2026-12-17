"""Shared test fixtures for the quality inspection agent test suite."""

from __future__ import annotations

import asyncio
import os
import sys
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.models import Base, User, UserRole
from app.auth import hash_password, create_access_token
from app.database import get_db
from app.main import app

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    user = User(
        username="testinspector",
        email="test@example.com",
        hashed_password=hash_password("testpass123"),
        full_name="Test Inspector",
        role=UserRole.ADMIN,
    )
    db_session.add(user)
    # Commit, not flush: the app's request sessions must see this user, and closing one
    # would otherwise roll the uncommitted insert back
    await db_session.commit()
    return user


@pytest_asyncio.fixture
async def auth_token(test_user: User) -> str:
    return create_access_token({"sub": test_user.id, "role": test_user.role.value})


@pytest_asyncio.fixture
async def client(db_engine, test_user, auth_token) -> AsyncGenerator[AsyncClient, None]:
    session_factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        # Commit like app.database.get_db, so data from one request is there for the next
        async with session_factory() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {auth_token}"
        yield ac

    app.dependency_overrides.clear()


# ---------- Sample data fixtures ----------

@pytest.fixture
def sample_subgroups_stable():
    """Stable process subgroup data for X-bar R chart (n=5, 20 subgroups)."""
    import random
    random.seed(42)
    return [[round(25.0 + random.gauss(0, 0.01), 4) for _ in range(5)] for _ in range(20)]


@pytest.fixture
def sample_subgroups_shifted():
    """Process with a mean shift at subgroup 11."""
    import random
    random.seed(42)
    data = [[round(25.0 + random.gauss(0, 0.01), 4) for _ in range(5)] for _ in range(10)]
    data += [[round(25.05 + random.gauss(0, 0.01), 4) for _ in range(5)] for _ in range(10)]
    return data


@pytest.fixture
def sample_measurements_capable():
    """Capable process measurements (Cpk > 1.33)."""
    import random
    random.seed(42)
    return [round(25.0 + random.gauss(0, 0.008), 4) for _ in range(50)]


@pytest.fixture
def sample_measurements_incapable():
    """Incapable process measurements (Cpk < 1.0)."""
    import random
    random.seed(42)
    return [round(25.0 + random.gauss(0, 0.025), 4) for _ in range(50)]


@pytest.fixture
def sample_defect_counts():
    """Sample defect counts for Pareto analysis."""
    return {
        "Solder Bridge": 45,
        "Cold Joint": 32,
        "Missing Component": 28,
        "Tombstone": 15,
        "Wrong Part": 12,
        "Trace Break": 8,
        "Reversed": 5,
        "Other": 3,
    }
