"""FastAPI application serving the CrewAI multi-agent research pipeline."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import create_access_token, hash_password, verify_password
from .config import get_settings
from .database import get_db, init_db, shutdown_db
from .models import User
from .routes import audit, crews, projects, reports
from .schemas import LoginRequest, TokenResponse, UserCreate, UserResponse

settings = get_settings()


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle events."""
    await init_db()

    # Seed a default admin user if the database is empty
    from .database import async_session_factory

    async with async_session_factory() as session:
        result = await session.execute(select(User).limit(1))
        if not result.scalar_one_or_none():
            admin = User(
                email="admin@example.com",
                hashed_password=hash_password("admin1234"),
                full_name="System Admin",
                role="admin",
            )
            session.add(admin)

            # Seed a demo researcher
            researcher = User(
                email="researcher@example.com",
                hashed_password=hash_password("research1234"),
                full_name="Jane Researcher",
                role="researcher",
            )
            session.add(researcher)

            # Seed a demo analyst
            analyst = User(
                email="analyst@example.com",
                hashed_password=hash_password("analyst1234"),
                full_name="John Analyst",
                role="analyst",
            )
            session.add(analyst)

            await session.commit()

    yield
    await shutdown_db()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "CrewAI-based Multi-Agent Research & Analysis system. Orchestrates "
        "specialized AI agents for enterprise market research, competitive "
        "intelligence, strategic advisory, and M&A due diligence."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Auth endpoints (top-level, not behind a router prefix)
# ---------------------------------------------------------------------------


@app.post("/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED, tags=["auth"])
async def register(body: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user account."""
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role=body.role,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


@app.post("/auth/login", response_model=TokenResponse, tags=["auth"])
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and obtain a JWT access token."""
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    token, expires_in = create_access_token(user.id, user.role.value if hasattr(user.role, "value") else user.role)

    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@app.get("/health", tags=["system"])
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
        "llm_provider": settings.llm_provider.value,
    }


# ---------------------------------------------------------------------------
# Mount routers
# ---------------------------------------------------------------------------

app.include_router(projects.router, prefix="/api")
app.include_router(crews.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(audit.router, prefix="/api")
