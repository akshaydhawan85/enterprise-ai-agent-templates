"""FastAPI application entry point for the Merchandising AI Agent."""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    authenticate_user,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
)
from app.config import get_config
from app.database import close_db, get_session, init_db
from app.models import User, UserRole
from app.routes.assortment import router as assortment_router
from app.routes.audit import router as audit_router
from app.routes.markdown import router as markdown_router
from app.routes.performance import router as performance_router
from app.routes.pricing import router as pricing_router
from app.schemas import (
    AgentRequest,
    AgentResponse,
    TokenRequest,
    TokenResponse,
    UserCreate,
    UserOut,
)
from app.services.agent import clear_conversation, run_agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

_config = get_config()


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup / shutdown lifecycle manager."""
    logger.info("Starting %s", _config.app_name)
    await init_db()
    logger.info("Database tables initialized")
    yield
    await close_db()
    logger.info("Shutdown complete")


# ---------------------------------------------------------------------------
# App creation
# ---------------------------------------------------------------------------

app = FastAPI(
    title=_config.app_name,
    description=(
        "Enterprise Merchandising AI Agent for retail — assortment planning, "
        "pricing optimization, markdown management, planogram optimization, "
        "and category performance analysis. Powered by AWS Bedrock Claude."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_config.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Include route modules
# ---------------------------------------------------------------------------

app.include_router(assortment_router, prefix="/api")
app.include_router(pricing_router, prefix="/api")
app.include_router(markdown_router, prefix="/api")
app.include_router(performance_router, prefix="/api")
app.include_router(audit_router, prefix="/api")


# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------


@app.post("/api/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(body: UserCreate, session: AsyncSession = Depends(get_session)):
    """Register a new user account."""
    existing = await session.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role=UserRole(body.role) if body.role in [r.value for r in UserRole] else UserRole.PLANNER,
    )
    session.add(user)
    await session.flush()
    return user


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(body: TokenRequest, session: AsyncSession = Depends(get_session)):
    """Authenticate and receive JWT tokens."""
    user = await authenticate_user(body.email, body.password, session)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(str(user.id), user.role.value)
    refresh_token = create_refresh_token(str(user.id))

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=_config.auth.access_token_expire_minutes * 60,
    )


@app.post("/api/auth/refresh", response_model=TokenResponse)
async def refresh(refresh_token: str, session: AsyncSession = Depends(get_session)):
    """Exchange a refresh token for new access + refresh tokens."""
    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")

    user_id = payload.get("sub")
    result = await session.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    new_access = create_access_token(str(user.id), user.role.value)
    new_refresh = create_refresh_token(str(user.id))

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        expires_in=_config.auth.access_token_expire_minutes * 60,
    )


@app.get("/api/auth/me", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user)):
    """Get the current authenticated user's profile."""
    return user


# ---------------------------------------------------------------------------
# Agent chat endpoint
# ---------------------------------------------------------------------------


@app.post("/api/agent/chat", response_model=AgentResponse)
async def agent_chat(
    body: AgentRequest,
    user: User = Depends(get_current_user),
):
    """Send a message to the Merchandising AI Agent.

    The agent can autonomously invoke tools like plan_assortment, optimize_price,
    schedule_markdown, analyze_category, and detect_trends to provide data-driven
    merchandising recommendations.
    """
    result = await run_agent(
        user_message=body.message,
        conversation_id=body.conversation_id,
        context={
            "user_role": user.role.value,
            "user_name": user.full_name,
            **(body.context or {}),
        },
    )

    return AgentResponse(
        reply=result["reply"],
        conversation_id=result["conversation_id"],
        tool_calls=result.get("tool_calls", []),
        recommendations=result.get("recommendations", []),
    )


@app.post("/api/agent/clear/{conversation_id}")
async def clear_agent_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
):
    """Clear an agent conversation from memory."""
    clear_conversation(conversation_id)
    return {"status": "cleared", "conversation_id": conversation_id}


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "service": _config.app_name, "version": "1.0.0"}


# ---------------------------------------------------------------------------
# Uvicorn entry
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=_config.host,
        port=_config.port,
        reload=_config.debug,
    )
