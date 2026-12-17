"""FastAPI application for Well Planning AI Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Annotated, AsyncGenerator

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    authenticate_user,
    create_access_token,
    create_user,
    get_current_user,
)
from app.config import get_settings
from app.database import close_db, get_db, init_db
from app.models import User
from app.routes.audit import router as audit_router
from app.routes.costs import router as costs_router
from app.routes.engineering import router as engineering_router
from app.routes.trajectory import router as trajectory_router
from app.routes.wells import router as wells_router
from app.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.agent import WellPlanningAgent

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: initialize DB on start, clean up on shutdown."""
    logger.info("Starting %s v%s [%s]", settings.app_name, settings.app_version, settings.environment)
    await init_db()
    logger.info("Database initialized")
    yield
    await close_db()
    logger.info("Database connections closed")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered well planning agent for oil & gas drilling operations. "
        "Automates trajectory design, casing analysis, mud engineering, "
        "cost estimation, risk assessment, and regulatory compliance."
    ),
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route modules
app.include_router(wells_router, prefix="/api")
app.include_router(trajectory_router, prefix="/api")
app.include_router(engineering_router, prefix="/api")
app.include_router(costs_router, prefix="/api")
app.include_router(audit_router, prefix="/api")


# ---------------------------------------------------------------------------
# Auth endpoints (not in a separate router for simplicity)
# ---------------------------------------------------------------------------


@app.post("/api/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, tags=["Auth"])
async def register(
    payload: RegisterRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    """Register a new user and return a JWT token."""
    user = await create_user(db, payload.email, payload.password, payload.full_name, payload.role)
    token, expires_in = create_access_token(user.id, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@app.post("/api/auth/login", response_model=TokenResponse, tags=["Auth"])
async def login(
    payload: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    """Authenticate a user and return a JWT token."""
    user = await authenticate_user(db, payload.email, payload.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token, expires_in = create_access_token(user.id, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@app.get("/api/auth/me", response_model=UserResponse, tags=["Auth"])
async def me(current_user: Annotated[User, Depends(get_current_user)]) -> UserResponse:
    """Return the current authenticated user."""
    return UserResponse.model_validate(current_user)


# ---------------------------------------------------------------------------
# Agent chat endpoint (top-level, not well-specific)
# ---------------------------------------------------------------------------


@app.post("/api/chat", response_model=AgentChatResponse, tags=["Agent"])
async def chat_with_agent(
    payload: AgentChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AgentChatResponse:
    """Chat with the Well Planning AI Agent."""
    agent = WellPlanningAgent(db)
    response = await agent.chat(
        message=payload.message,
        well_id=payload.well_id,
        user_id=current_user.id,
        context=payload.context,
    )
    return response


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@app.get("/health", tags=["System"])
async def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy", "service": settings.app_name, "version": settings.app_version}


@app.get("/", tags=["System"])
async def root() -> dict[str, str]:
    """Root endpoint with API info."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
    }
