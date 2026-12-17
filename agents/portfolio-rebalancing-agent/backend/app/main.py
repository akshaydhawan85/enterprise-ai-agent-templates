"""FastAPI application entrypoint for the Portfolio Rebalancing Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import authenticate_user, create_access_token, hash_password
from app.config import get_settings
from app.database import close_db, get_db, init_db
from app.models import User, UserRole
from app.routes import audit, compliance, portfolios, rebalancing, risk
from app.schemas import TokenRequest, TokenResponse, UserCreate, UserResponse

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown lifecycle."""
    logger.info("Starting Portfolio Rebalancing Agent")
    await init_db()
    yield
    await close_db()
    logger.info("Shut down Portfolio Rebalancing Agent")


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="AI-powered portfolio rebalancing, tax optimisation, and compliance monitoring",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route modules
app.include_router(portfolios.router, prefix="/api")
app.include_router(rebalancing.router, prefix="/api")
app.include_router(risk.router, prefix="/api")
app.include_router(compliance.router, prefix="/api")
app.include_router(audit.router, prefix="/api")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": settings.app_name, "version": "1.0.0"}


@app.post("/api/auth/register", response_model=UserResponse, status_code=201)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new user."""
    from sqlalchemy import select
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=UserRole(payload.role),
    )
    db.add(user)
    await db.flush()
    return user


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(payload: TokenRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and return a JWT token."""
    user = await authenticate_user(db, payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token({"sub": user.id, "role": user.role.value})
    return TokenResponse(
        access_token=token,
        role=user.role.value,
        user_id=user.id,
    )
