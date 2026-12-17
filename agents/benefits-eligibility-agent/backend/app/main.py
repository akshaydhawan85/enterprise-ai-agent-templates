"""FastAPI application entry-point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import init_db

from .routes.applications import router as applications_router
from .routes.eligibility import router as eligibility_router
from .routes.cases import router as cases_router
from .routes.analytics import router as analytics_router
from .routes.audit import router as audit_router

logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown."""
    logger.info("Starting Benefits Eligibility Agent API")
    await init_db()
    yield
    logger.info("Shutting down Benefits Eligibility Agent API")


app = FastAPI(
    title="Benefits Eligibility AI Agent",
    description=(
        "Government social services eligibility determination system. "
        "Automates SNAP, Medicaid, TANF, Housing, LIHEAP, and WIC "
        "eligibility screening, benefit calculation, and case management."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(applications_router, prefix="/api")
app.include_router(eligibility_router, prefix="/api")
app.include_router(cases_router, prefix="/api")
app.include_router(analytics_router, prefix="/api")
app.include_router(audit_router, prefix="/api")


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "benefits-eligibility-agent"}
