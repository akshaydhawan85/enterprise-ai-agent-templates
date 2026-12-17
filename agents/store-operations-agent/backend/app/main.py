"""FastAPI application entry point for the Store Operations AI Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import close_db, init_db
from app.routes.audit import router as audit_router
from app.routes.inventory import router as inventory_router
from app.routes.performance import agent_router, router as performance_router, task_router, traffic_router
from app.routes.scheduling import router as scheduling_router
from app.routes.stores import auth_router, router as stores_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler for startup/shutdown."""
    settings = get_settings()
    logger.info("Starting %s v%s in %s mode", settings.app_name, settings.app_version, settings.environment)
    await init_db()
    logger.info("Database initialized")
    yield
    await close_db()
    logger.info("Database connections closed")


def create_app() -> FastAPI:
    """Factory function to create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Enterprise AI Agent for retail store operations. "
            "Automates labor scheduling, inventory management, shrinkage analysis, "
            "store performance benchmarking, task management, and traffic analysis. "
            "Powered by AWS Bedrock Claude for operational insights."
        ),
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register routers
    app.include_router(auth_router)
    app.include_router(stores_router)
    app.include_router(scheduling_router)
    app.include_router(inventory_router)
    app.include_router(performance_router)
    app.include_router(task_router)
    app.include_router(traffic_router)
    app.include_router(agent_router)
    app.include_router(audit_router)

    # Global exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred. Please try again later."},
        )

    # Health check
    @app.get("/health", tags=["health"])
    async def health_check():
        return {
            "status": "healthy",
            "service": settings.app_name,
            "version": settings.app_version,
        }

    @app.get("/api/info", tags=["health"])
    async def api_info():
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "features": [
                "labor_scheduling",
                "inventory_management",
                "shrinkage_analysis",
                "performance_scoring",
                "task_management",
                "traffic_analysis",
                "ai_agent",
                "audit_logging",
            ],
        }

    return app


app = create_app()
