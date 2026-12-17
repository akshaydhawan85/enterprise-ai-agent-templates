"""FastAPI application entry point."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import create_access_token, hash_password, verify_password
from .config import get_settings
from .database import close_db, get_session, init_db
from .models import UserRole
from .routes import audit, demand_response, dispatch, forecasting, generation
from .schemas import AgentMessage, AgentResponse, TokenRequest, TokenResponse, UserCreate, UserOut
from .services.agent import GridOptimizationAgent
from .tools.tool_registry import get_all_tools

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: init DB on startup, close on shutdown."""
    await init_db()
    yield
    await close_db()


app = FastAPI(
    title="Grid Optimization AI Agent",
    description="Enterprise AI agent for electric utility grid optimization",
    version="1.0.0",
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

# Register route modules
app.include_router(generation.router)
app.include_router(forecasting.router)
app.include_router(dispatch.router)
app.include_router(demand_response.router)
app.include_router(audit.router)


# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------

@app.post("/api/auth/login", response_model=TokenResponse)
async def login(body: TokenRequest):
    """Authenticate user and return JWT token.

    In production this would query the users table.
    For demo purposes we accept any user with password 'gridopt2024'.
    """
    if body.password != "gridopt2024":
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    role_map = {
        "operator": UserRole.GRID_OPERATOR,
        "dispatcher": UserRole.DISPATCHER,
        "analyst": UserRole.ANALYST,
        "engineer": UserRole.ENGINEER,
        "admin": UserRole.ADMIN,
    }
    role = role_map.get(body.username, UserRole.ANALYST)
    token = create_access_token(uuid.uuid4(), body.username, role)

    return TokenResponse(
        access_token=token,
        role=role.value,
        expires_in=settings.jwt_expiry_minutes * 60,
    )


# ---------------------------------------------------------------------------
# Agent endpoint
# ---------------------------------------------------------------------------

@app.post("/api/agent/chat", response_model=AgentResponse)
async def agent_chat(body: AgentMessage):
    """Send a message to the grid optimization AI agent."""
    agent = GridOptimizationAgent(tools=get_all_tools())

    try:
        result = await agent.run(body.message, context=body.context)
    except Exception as e:
        return AgentResponse(
            response=f"Agent error: {str(e)}",
            alerts=["Agent processing failed"],
        )

    return AgentResponse(
        response=result.get("response", ""),
        tool_calls=result.get("tool_calls", []),
        recommendations=result.get("recommendations", []),
        alerts=result.get("alerts", []),
    )


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/api/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "service": "grid-optimization-agent"}


@app.get("/api/grid/status")
async def grid_status():
    """Quick grid status overview for the dashboard."""
    return {
        "frequency_hz": 60.01,
        "total_load_mw": 8500,
        "total_generation_mw": 9200,
        "renewable_pct": 32.5,
        "reserve_margin_pct": 18.2,
        "active_alerts": 0,
        "status": "normal",
    }
