"""FastAPI application entry point for Patent Search & Analysis Agent."""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import create_access_token, get_current_user, hash_password, verify_password
from .config import get_settings
from .database import close_db, get_session, init_db
from .models import User, UserRole
from .schemas import TokenResponse, UserCreate, UserLogin, UserOut

settings = get_settings()
logging.basicConfig(level=logging.DEBUG if settings.debug else logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle management."""
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    await init_db()
    yield
    await close_db()
    logger.info("Shutdown complete")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered patent search and analysis agent. Performs prior art searches, "
        "patentability analysis (101/102/103), FTO assessments, and landscape mapping "
        "using AWS Bedrock Claude for semantic analysis."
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

# --- Register routers ---
from .routes.searches import router as searches_router
from .routes.analysis import router as analysis_router
from .routes.landscapes import router as landscapes_router
from .routes.monitoring import router as monitoring_router
from .routes.audit import router as audit_router

app.include_router(searches_router, prefix="/api")
app.include_router(analysis_router, prefix="/api")
app.include_router(landscapes_router, prefix="/api")
app.include_router(monitoring_router, prefix="/api")
app.include_router(audit_router, prefix="/api")


# --- Auth endpoints ---
@app.post("/api/auth/register", response_model=TokenResponse, status_code=201)
async def register(body: UserCreate, session: AsyncSession = Depends(get_session)):
    """Register a new user."""
    existing = await session.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role=body.role,
        organization=body.organization,
    )
    session.add(user)
    await session.flush()

    token = create_access_token(str(user.id), user.role.value)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(body: UserLogin, session: AsyncSession = Depends(get_session)):
    """Authenticate and return JWT token."""
    result = await session.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is inactive")

    token = create_access_token(str(user.id), user.role.value)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@app.get("/api/auth/me", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user)):
    """Get current authenticated user."""
    return user


# --- Health ---
@app.get("/health")
async def health(session: AsyncSession = Depends(get_session)):
    """Health check."""
    await session.execute(text("SELECT 1"))
    return {"status": "healthy", "version": settings.app_version}
