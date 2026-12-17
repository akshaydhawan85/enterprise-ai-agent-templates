"""FastAPI application with CORS, lifespan, and error handlers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import close_db, init_db

settings = get_settings()

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup / shutdown lifecycle."""
    logger.info(f"Starting {settings.app_name} [{settings.environment}]")
    await init_db()
    logger.info("Database tables created / verified")
    yield
    await close_db()
    logger.info("Application shut down")


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="AI-powered contract review, clause extraction, risk scoring, and redline generation",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    return JSONResponse(status_code=400, content={"error": str(exc)})


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

from app.routes.contracts import router as contracts_router
from app.routes.analysis import router as analysis_router
from app.routes.playbook import router as playbook_router
from app.routes.redlines import router as redlines_router
from app.routes.audit import router as audit_router

app.include_router(contracts_router, prefix="/api/v1")
app.include_router(analysis_router, prefix="/api/v1")
app.include_router(playbook_router, prefix="/api/v1")
app.include_router(redlines_router, prefix="/api/v1")
app.include_router(audit_router, prefix="/api/v1")


# ---------------------------------------------------------------------------
# Auth endpoints (inline for simplicity)
# ---------------------------------------------------------------------------

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import create_access_token, hash_password, verify_password
from app.database import get_db
from app.models import User
from app.schemas import TokenRequest, TokenResponse, UserCreate, UserResponse


@app.post("/api/v1/auth/register", response_model=UserResponse, status_code=201, tags=["auth"])
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user."""
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
    )
    db.add(user)
    await db.flush()
    return user


@app.post("/api/v1/auth/login", response_model=TokenResponse, tags=["auth"])
async def login(payload: TokenRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and return a JWT."""
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    token = create_access_token(user.id, user.role)
    return TokenResponse(
        access_token=token,
        role=user.role,
        expires_in=settings.jwt_expiry_minutes * 60,
    )


@app.get("/health", tags=["system"])
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": settings.app_name, "environment": settings.environment}
