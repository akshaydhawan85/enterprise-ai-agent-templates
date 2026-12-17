"""FastAPI application entry point with CORS, lifespan, and error handlers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import close_db, init_db
from app.routes import encounters, coding, reviews, analytics, audit

logger = logging.getLogger("medical_coding_agent")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown tasks."""
    settings = get_settings()
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
    logger.info("Starting Medical Coding AI Agent v%s", settings.app_version)
    await init_db()
    logger.info("Database initialized")
    yield
    await close_db()
    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    """Factory function to create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "AI-powered medical coding agent that automates ICD-10, CPT, and HCPCS "
            "code assignment from clinical documentation using AWS Bedrock Claude."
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

    # Include routers
    app.include_router(encounters.router, prefix="/api/v1")
    app.include_router(coding.router, prefix="/api/v1")
    app.include_router(reviews.router, prefix="/api/v1")
    app.include_router(analytics.router, prefix="/api/v1")
    app.include_router(audit.router, prefix="/api/v1")

    # ---- Error handlers ----

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.detail, "status_code": exc.status_code},
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError):
        return JSONResponse(
            status_code=422,
            content={"error": str(exc), "status_code": 422},
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"error": "Internal server error", "status_code": 500},
        )

    # ---- Health check ----

    @app.get("/health", tags=["health"])
    async def health_check():
        return {
            "status": "healthy",
            "version": settings.app_version,
            "environment": settings.environment,
        }

    @app.get("/api/v1/tools", tags=["tools"])
    async def list_tools():
        """List all available coding agent tools."""
        from app.tools.tool_registry import get_tool_definitions
        tools = get_tool_definitions()
        return {
            "tools": [
                {
                    "name": t["toolSpec"]["name"],
                    "description": t["toolSpec"]["description"],
                }
                for t in tools
            ],
            "count": len(tools),
        }

    return app


app = create_app()
