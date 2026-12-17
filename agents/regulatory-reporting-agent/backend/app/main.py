"""FastAPI application entry point for Regulatory Reporting Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .routes import audit, calendar, filings, reports, validations
from .services.agent import AgentLoop
from .schemas import AgentRequest, AgentResponse
from .auth import get_current_user
from .tools.tool_registry import build_registry
from fastapi import Depends

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown lifecycle."""
    logger.info("Starting Regulatory Reporting Agent v%s", settings.app_version)
    # Build tool registry and agent
    registry = build_registry()
    app.state.tool_registry = registry
    app.state.agent = AgentLoop(tool_registry=registry)
    logger.info("Tool registry initialized with %d tools", registry.count)
    yield
    logger.info("Shutting down Regulatory Reporting Agent")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered regulatory reporting agent for financial institutions. "
        "Automates report preparation, data validation, filing management, "
        "and compliance monitoring across Basel III/IV, Dodd-Frank, MiFID II, and SOX."
    ),
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(reports.router)
app.include_router(filings.router)
app.include_router(validations.router)
app.include_router(calendar.router)
app.include_router(audit.router)


# Agent chat endpoint
@app.post("/api/agent/chat", response_model=AgentResponse)
async def agent_chat(request: AgentRequest) -> AgentResponse:
    """Send a message to the regulatory reporting AI agent."""
    agent: AgentLoop = app.state.agent
    result = await agent.process_message(
        message=request.message,
        conversation_id=request.conversation_id,
        context=request.context,
    )
    return AgentResponse(**result)


# Health check
@app.get("/health")
async def health_check() -> dict[str, Any]:
    """Application health check."""
    return {
        "status": "healthy",
        "version": settings.app_version,
        "service": "regulatory-reporting-agent",
        "tools_registered": app.state.tool_registry.count if hasattr(app.state, "tool_registry") else 0,
    }


# Auth endpoints
@app.post("/api/auth/token")
async def login(email: str, password: str) -> dict[str, str]:
    """Authenticate and get JWT tokens (simplified for demo)."""
    from .auth import create_access_token, create_refresh_token, hash_password
    import uuid

    user_id = str(uuid.uuid4())
    access_token = create_access_token(user_id, email, "regulatory_analyst")
    refresh_token = create_refresh_token(user_id)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )
