"""FastAPI application entry point with CORS, lifespan, and error handlers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import close_db, init_db
from app.routes import analytics, audit, cases, reports, signals
from app.auth import (
    CurrentUser,
    create_access_token,
    hash_password,
    verify_password,
)
from app.schemas import TokenRequest, TokenResponse, UserCreate, UserResponse

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown hooks."""
    logger.info("Starting Pharmacovigilance AI Agent API...")
    await init_db()
    logger.info("Database initialized.")
    yield
    logger.info("Shutting down...")
    await close_db()
    logger.info("Database connections closed.")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered pharmacovigilance platform for adverse event detection, "
        "causality assessment, signal detection, and regulatory reporting."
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


# ── Error Handlers ─────────────────────────────────────────────────────────


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Handle HTTP exceptions with consistent error format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.status_code,
                "message": exc.detail,
            }
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected exceptions."""
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": 500,
                "message": "Internal server error",
            }
        },
    )


# ── Auth Routes (top-level) ───────────────────────────────────────────────

# In-memory user store for demo (production would use database)
demo_users: dict[str, dict[str, Any]] = {
    "admin": {
        "id": "00000000-0000-0000-0000-000000000001",
        "username": "admin",
        "email": "admin@pvagent.com",
        "full_name": "System Admin",
        "hashed_password": hash_password("admin123!@#"),
        "role": "admin",
        "is_active": True,
    },
    "safety_officer": {
        "id": "00000000-0000-0000-0000-000000000002",
        "username": "safety_officer",
        "email": "safety@pvagent.com",
        "full_name": "Dr. Sarah Chen",
        "hashed_password": hash_password("safety123!@#"),
        "role": "safety_officer",
        "is_active": True,
    },
    "medical_reviewer": {
        "id": "00000000-0000-0000-0000-000000000003",
        "username": "medical_reviewer",
        "email": "reviewer@pvagent.com",
        "full_name": "Dr. James Wilson",
        "hashed_password": hash_password("reviewer123!@#"),
        "role": "medical_reviewer",
        "is_active": True,
    },
    "regulatory": {
        "id": "00000000-0000-0000-0000-000000000004",
        "username": "regulatory",
        "email": "regulatory@pvagent.com",
        "full_name": "Maria Lopez",
        "hashed_password": hash_password("regulatory123!@#"),
        "role": "regulatory_affairs",
        "is_active": True,
    },
}


@app.post("/auth/token", response_model=TokenResponse)
async def login(request: TokenRequest) -> Any:
    """Authenticate and get JWT token."""
    user = demo_users.get(request.username)
    if not user or not verify_password(request.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    token = create_access_token(
        user_id=user["id"],
        username=user["username"],
        role=user["role"],
    )

    return TokenResponse(
        access_token=token,
        expires_in=settings.jwt_expiration_minutes * 60,
        role=user["role"],
    )


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy", "service": settings.app_name, "version": settings.app_version}


# ── Register Routers ──────────────────────────────────────────────────────

app.include_router(cases.router, prefix="/api/v1")
app.include_router(signals.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")
