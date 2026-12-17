"""FastAPI application entry-point for the Demand Forecasting Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import authenticate_user, create_token
from .config import settings
from .database import close_db, init_db
from .routes import analytics, audit, forecasts, inventory, products
from .schemas import TokenRequest, TokenResponse

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    logger.info("Initialising database...")
    await init_db()
    logger.info("Demand Forecasting Agent ready.")
    yield
    await close_db()
    logger.info("Shutdown complete.")


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="AI-powered demand forecasting agent for supply chain planning",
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

# Routers
app.include_router(products.router, prefix="/api")
app.include_router(forecasts.router, prefix="/api")
app.include_router(inventory.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(audit.router, prefix="/api")


@app.get("/health")
async def health():
    """Liveness probe."""
    return {"status": "healthy", "service": settings.app_name}


@app.post("/api/auth/token", response_model=TokenResponse)
async def login(body: TokenRequest):
    """Authenticate and return a JWT."""
    user = authenticate_user(body.username, body.password)
    if not user:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token, expires = create_token(user["username"], user["role"])
    return TokenResponse(
        access_token=token,
        role=user["role"],
        expires_in=expires,
    )
