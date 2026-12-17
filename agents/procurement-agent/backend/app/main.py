"""FastAPI application entry point for the Procurement AI Agent."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    hash_password,
)
from app.config import get_settings
from app.database import get_db, init_db
from app.models import User
from app.routes import analytics, audit, orders, rfps, vendors
from app.schemas import (
    ChatRequest,
    ChatResponse,
    TokenRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
)
from app.services.agent import run_agent
from app.tools.tool_registry import list_tools

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle."""
    await init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Intelligent Procurement AI Agent for vendor selection, RFP analysis, spend analytics, and purchase order optimization.",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(vendors.router, prefix="/api")
app.include_router(rfps.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(audit.router, prefix="/api")


# ── Auth endpoints ──────────────────────────────────────────────────────

@app.post("/api/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(body: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user."""
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=body.email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role=body.role,
        department=body.department,
    )
    db.add(user)
    await db.flush()
    return user


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(body: TokenRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and get JWT token."""
    user = await authenticate_user(db, body.email, body.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_access_token(user.id, user.role.value)
    return TokenResponse(
        access_token=token,
        role=user.role.value,
        user_id=user.id,
    )


# ── Agent chat endpoint ────────────────────────────────────────────────

@app.post("/api/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    """Chat with the procurement AI agent."""
    history = [{"role": m.role, "content": m.content} for m in body.conversation_history]
    context = body.context or {}
    context["user_role"] = current_user.role.value
    context["user_name"] = current_user.full_name

    result = await run_agent(body.message, history, context)
    return ChatResponse(
        reply=result["reply"],
        tool_calls=result.get("tool_calls", []),
        data=result.get("data"),
    )


# ── Utility endpoints ──────────────────────────────────────────────────

@app.get("/api/tools")
async def get_tools(current_user: User = Depends(get_current_user)):
    """List available AI agent tools."""
    return list_tools()


@app.get("/api/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "version": settings.app_version}
