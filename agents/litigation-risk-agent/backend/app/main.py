"""FastAPI application with CORS, lifespan, and error handlers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import init_db, close_db
from app.auth import authenticate_user, create_access_token, get_current_user
from app.schemas import TokenRequest, TokenResponse, UserInfo
from app.routes import cases, risk, damages, portfolio, audit

settings = get_settings()

logging.basicConfig(level=getattr(logging, settings.log_level))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown."""
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    await init_db()
    logger.info("Database initialized")
    yield
    await close_db()
    logger.info("Application shut down")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI-powered litigation risk assessment, damages estimation, and portfolio management",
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


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail, "status_code": exc.status_code},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "status_code": 500},
    )


# Auth endpoints
@app.post("/auth/token", response_model=TokenResponse)
async def login(request: TokenRequest):
    """Authenticate and receive a JWT token."""
    user = authenticate_user(request.username, request.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token, expires_in = create_access_token(user["user_id"], user["username"], user["role"])
    return TokenResponse(access_token=token, expires_in=expires_in, role=user["role"])


@app.get("/auth/me", response_model=UserInfo)
async def get_me(user: dict = Depends(get_current_user)):
    """Get current user info."""
    return UserInfo(
        user_id=user["user_id"],
        username=user["username"],
        role=user["role"],
        permissions=user.get("permissions", []),
    )


# Health check
@app.get("/health")
async def health():
    return {"status": "healthy", "version": settings.app_version}


# Include routers
app.include_router(cases.router, prefix="/api")
app.include_router(risk.router, prefix="/api")
app.include_router(damages.router, prefix="/api")
app.include_router(portfolio.router, prefix="/api")
app.include_router(audit.router, prefix="/api")


from fastapi import Depends  # noqa: E402 - already imported above, needed for /auth/me
