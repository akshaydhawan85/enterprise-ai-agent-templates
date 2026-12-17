"""FastAPI application entry point for the Grant Review AI Agent."""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from .config import settings
from .database import close_db, get_session, init_db
from .models import User, UserRole
from .routes import applications, audit, compliance, programs, reviews
from .schemas import AgentRequest, AgentResponse, TokenRequest, TokenResponse, UserOut
from .services.agent import GrantReviewAgent

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle events."""
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    await init_db()
    yield
    await close_db()
    logger.info("Shutdown complete")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered grant application review system for government and nonprofit organizations. "
        "Automates eligibility verification, proposal scoring, budget analysis, compliance checking, "
        "conflict-of-interest detection, and narrative assessment using AWS Bedrock Claude."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route modules
app.include_router(programs.router, prefix="/api")
app.include_router(applications.router, prefix="/api")
app.include_router(reviews.router, prefix="/api")
app.include_router(compliance.router, prefix="/api")
app.include_router(audit.router, prefix="/api")


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "version": settings.app_version}


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(payload: TokenRequest, session: AsyncSession = Depends(get_session)):
    """Authenticate user and return JWT token."""
    from sqlalchemy import select

    query = select(User).where(User.email == payload.email)
    result = await session.execute(query)
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    token = create_access_token(user.id, user.email, user.role.value)
    return TokenResponse(
        access_token=token,
        role=user.role.value,
        user_id=str(user.id),
    )


@app.post("/api/auth/register", response_model=UserOut, status_code=201)
async def register(
    email: str,
    password: str,
    full_name: str,
    role: str = "reviewer",
    organization: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    """Register a new user."""
    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role=UserRole(role),
        organization=organization,
    )
    session.add(user)
    await session.flush()
    return user


@app.post("/api/agent/chat", response_model=AgentResponse)
async def agent_chat(
    payload: AgentRequest,
    user: dict = Depends(get_current_user),
):
    """Chat with the Grant Review AI Agent."""
    agent = GrantReviewAgent(session_context={"user": user, **(payload.context or {})})
    result = await agent.run(payload.message)
    return AgentResponse(
        response=result["response"],
        tool_calls=result.get("tool_calls", []),
        metadata=result.get("metadata", {}),
    )
