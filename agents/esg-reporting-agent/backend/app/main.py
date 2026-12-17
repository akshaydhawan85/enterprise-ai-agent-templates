"""FastAPI application entrypoint for ESG Reporting Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import close_db, init_db
from .routes import audit, frameworks, metrics, reports, targets
from .services.agent import ESGAgent
from .schemas import AgentRequest, AgentResponse

logging.basicConfig(level=getattr(logging, settings.log_level))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialize and tear down resources."""
    logger.info("Starting ESG Reporting Agent v%s", settings.app_version)
    await init_db()
    yield
    await close_db()
    logger.info("ESG Reporting Agent shut down")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered ESG Reporting Agent for automated data collection, "
        "metric calculation, framework alignment (GRI, SASB, TCFD, CDP, EU CSRD), "
        "and sustainability report generation."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount route modules
app.include_router(metrics.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(frameworks.router, prefix="/api/v1")
app.include_router(targets.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")

# Agent instance
agent = ESGAgent()


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "version": settings.app_version}


@app.post("/api/v1/agent/chat", response_model=AgentResponse)
async def agent_chat(body: AgentRequest):
    """Send a message to the ESG agent."""
    result = await agent.process_message(
        message=body.message,
        conversation_id=body.conversation_id,
        context=body.context,
    )
    return AgentResponse(**result)


@app.post("/api/v1/agent/clear/{conversation_id}")
async def clear_conversation(conversation_id: str):
    """Clear a conversation history."""
    agent.clear_conversation(conversation_id)
    return {"status": "cleared"}
