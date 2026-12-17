"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import close_db, init_db
from .routes import applications, reviews, inspections, fees, audit
from .auth import (
    authenticate_user,
    create_access_token,
    create_refresh_token,
    hash_password,
)
from .schemas import LoginRequest, TokenResponse, UserCreate, UserResponse
from .models import User
from .database import get_db

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle."""
    await init_db()
    yield
    await close_db()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="AI-powered permit processing system for government agencies",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(applications.router, prefix="/api")
    app.include_router(reviews.router, prefix="/api")
    app.include_router(inspections.router, prefix="/api")
    app.include_router(fees.router, prefix="/api")
    app.include_router(audit.router, prefix="/api")

    # Auth endpoints
    @app.post("/api/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
    async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
        existing = await db.execute(select(User).where(User.email == data.email))
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already registered")
        user = User(
            email=data.email,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
            role=data.role,
            department=data.department,
        )
        db.add(user)
        await db.flush()
        return user

    @app.post("/api/auth/login", response_model=TokenResponse)
    async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
        user = await authenticate_user(db, data.email, data.password)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        access = create_access_token(str(user.id), user.role.value, user.email)
        refresh = create_refresh_token(str(user.id))
        return TokenResponse(
            access_token=access,
            refresh_token=refresh,
            expires_in=settings.auth.access_token_expire_minutes * 60,
        )

    @app.get("/api/health")
    async def health_check():
        return {"status": "healthy", "version": "1.0.0"}

    return app


app = create_app()
