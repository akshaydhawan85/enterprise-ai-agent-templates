"""FastAPI application entry point for the Customer 360 AI Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    hash_password,
    require_any_role,
)
from app.config import get_config
from app.database import close_db, get_db, init_db
from app.models import User
from app.routes import audit, campaigns, customers, predictions, segments
from app.schemas import (
    AgentRequest,
    AgentResponse,
    HealthResponse,
    TokenRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
)
from app.services.agent import run_agent
from app.services.audit_service import AuditService
from app.models import AuditAction

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
_cfg = get_config()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    logger.info("Initializing database tables...")
    await init_db()

    # Seed a default admin user if none exists
    from app.database import async_session_factory

    async with async_session_factory() as db:
        result = await db.execute(select(User).where(User.role == "admin").limit(1))
        if result.scalar_one_or_none() is None:
            admin = User(
                email="admin@customer360.local",
                hashed_password=hash_password("admin123456"),
                full_name="System Admin",
                role="admin",
            )
            db.add(admin)
            await db.commit()
            logger.info("Seeded default admin user: admin@customer360.local")

    yield

    logger.info("Shutting down database connections...")
    await close_db()


app = FastAPI(
    title=_cfg.app_name,
    description=(
        "AI-powered Customer 360 platform for retail/CRM. "
        "Provides customer segmentation, lifetime value prediction, "
        "churn risk scoring, next-best-action recommendations, "
        "campaign optimization, and sentiment analysis."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cfg.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount route modules
app.include_router(customers.router, prefix="/api")
app.include_router(segments.router, prefix="/api")
app.include_router(predictions.router, prefix="/api")
app.include_router(campaigns.router, prefix="/api")
app.include_router(audit.router, prefix="/api")


# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------
@app.post("/api/auth/login", response_model=TokenResponse)
async def login(body: TokenRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and receive JWT access token."""
    user = await authenticate_user(body.email, body.password, db)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(
        user_id=str(user.id), email=user.email, role=user.role
    )
    return TokenResponse(
        access_token=token,
        expires_in=_cfg.auth.access_token_expire_minutes * 60,
        role=user.role,
    )


@app.post("/api/auth/register", response_model=UserResponse, status_code=201)
async def register(body: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user account."""
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    if body.role not in _cfg.auth.ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid role. Allowed: {_cfg.auth.ROLES}",
        )

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role=body.role,
    )
    db.add(user)
    await db.flush()
    return UserResponse.model_validate(user)


@app.get("/api/auth/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)):
    """Get current authenticated user."""
    return UserResponse.model_validate(user)


# ---------------------------------------------------------------------------
# Agent endpoint
# ---------------------------------------------------------------------------
@app.post("/api/agent/chat", response_model=AgentResponse)
async def agent_chat(
    body: AgentRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_any_role),
):
    """Send a message to the Customer 360 AI Agent."""
    audit_svc = AuditService(db)
    await audit_svc.log(
        action=AuditAction.agent_query,
        resource_type="agent",
        user_id=str(user.id),
        details={"message_preview": body.message[:200]},
    )

    result = await run_agent(
        message=body.message,
        db=db,
        conversation_id=body.conversation_id,
        user_context={"user_id": str(user.id), "role": user.role},
    )

    return AgentResponse(
        response=result["response"],
        conversation_id=result["conversation_id"],
        tool_calls=result["tool_calls"],
        data=result.get("data"),
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Application health check."""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        timestamp=datetime.now(timezone.utc),
    )
