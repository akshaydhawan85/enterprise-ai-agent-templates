"""
KYC/AML Compliance Agent — FastAPI Application
Enterprise screening, case management, and SAR generation.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from agent.orchestrator import KYCAMLOrchestrator
from auth.audit_trail import audit_trail
from auth.case_workflow import case_workflow
from config import settings
from integrations.screening_db import db
from models.schemas import (
    Alert,
    AlertAcknowledgeRequest,
    AlertStatus,
    CaseEscalateRequest,
    CaseResolveRequest,
    CaseStatus,
    CustomerScreeningRequest,
    HealthResponse,
    RiskLevel,
    SARCreateRequest,
    SARStatus,
    ScreeningListResponse,
    ScreeningStatus,
)
from risk.sar_generator import sar_generator

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown."""
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    logger.info(f"Environment: {settings.environment}")
    yield
    logger.info("Shutting down KYC/AML Agent")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Enterprise KYC/AML compliance agent for customer screening, "
        "sanctions list checking, PEP database search, adverse media monitoring, "
        "transaction analysis, risk scoring, case management, and SAR generation."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = KYCAMLOrchestrator()


# ── Health ──────────────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version=settings.app_version,
        database="connected",
        redis="connected",
    )


# ── Screening ──────────────────────────────────────────────────────────────

@app.post("/screen")
async def submit_screening(request: CustomerScreeningRequest):
    """Submit a customer for full KYC screening via the AI agent."""
    try:
        prompt = (
            f"Please conduct a full KYC/AML screening for the following customer:\n"
            f"- Full Name: {request.full_name}\n"
        )
        if request.date_of_birth:
            prompt += f"- Date of Birth: {request.date_of_birth}\n"
        if request.nationality:
            prompt += f"- Nationality: {request.nationality}\n"
        if request.country_of_residence:
            prompt += f"- Country of Residence: {request.country_of_residence}\n"
        if request.industry:
            prompt += f"- Industry: {request.industry}\n"
        if request.business_type:
            prompt += f"- Business Type: {request.business_type}\n"
        if request.source_of_funds:
            prompt += f"- Source of Funds: {request.source_of_funds}\n"

        prompt += "\nRun all screening checks and provide a comprehensive risk assessment."

        result = await orchestrator.run(prompt)

        return {
            "status": "completed",
            "analysis": result["response"],
            "rounds": result["rounds"],
            "tool_use_log": result["tool_use_log"],
        }
    except Exception as e:
        logger.error(f"Screening error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/screenings")
async def list_screenings(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    risk_level: Optional[str] = None,
):
    """List all screenings with pagination and filtering."""
    items, total = await db.list_screenings(
        page=page, page_size=page_size, status=status, risk_level=risk_level
    )

    return ScreeningListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(page * page_size) < total,
    )


@app.get("/screenings/{screening_id}")
async def get_screening_detail(screening_id: str):
    """Get detailed screening result."""
    result = await db.get_screening_result(screening_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Screening not found")
    return result


# ── Alerts ──────────────────────────────────────────────────────────────────

@app.get("/alerts")
async def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    risk_level: Optional[str] = None,
):
    """List all alerts with pagination and filtering."""
    items, total = await db.list_alerts(
        page=page, page_size=page_size, status=status, risk_level=risk_level
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_next": (page * page_size) < total,
    }


@app.get("/alerts/{alert_id}")
async def get_alert(alert_id: str):
    """Get alert details."""
    alert = await db.get_alert(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


@app.post("/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str, request: AlertAcknowledgeRequest):
    """Acknowledge an alert."""
    alert = await db.get_alert(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    if alert.status != AlertStatus.NEW:
        raise HTTPException(
            status_code=400,
            detail=f"Alert cannot be acknowledged from status '{alert.status.value}'",
        )

    await db.update_alert(
        alert_id,
        status=AlertStatus.ACKNOWLEDGED,
        acknowledged_by=request.analyst_id,
        acknowledged_at=datetime.utcnow(),
    )

    await audit_trail.record(
        entity_type="alert",
        entity_id=alert_id,
        action="acknowledged",
        actor=request.analyst_id,
        previous_state={"status": "new"},
        new_state={"status": "acknowledged"},
        metadata={"notes": request.notes} if request.notes else {},
    )

    return await db.get_alert(alert_id)


# ── Cases ───────────────────────────────────────────────────────────────────

@app.get("/cases")
async def list_cases(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    risk_level: Optional[str] = None,
):
    """List investigation cases."""
    items, total = await db.list_cases(
        page=page, page_size=page_size, status=status, risk_level=risk_level
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_next": (page * page_size) < total,
    }


@app.get("/cases/{case_id}")
async def get_case(case_id: str):
    """Get case details."""
    case = await db.get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@app.post("/cases/{case_id}/escalate")
async def escalate_case(case_id: str, request: CaseEscalateRequest):
    """Escalate a case."""
    try:
        case = await case_workflow.escalate(
            case_id=case_id,
            escalated_to=request.escalated_to,
            reason=request.reason,
            actor=request.analyst_id,
        )
        return case
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/cases/{case_id}/resolve")
async def resolve_case(case_id: str, request: CaseResolveRequest):
    """Resolve a case."""
    try:
        if request.file_sar:
            # Auto-generate SAR before resolving
            sar = await sar_generator.generate(
                case_id=case_id,
                analyst_id=request.analyst_id,
            )
            case = await case_workflow.file_sar(
                case_id=case_id, sar_id=sar.id, actor=request.analyst_id
            )
        else:
            case = await case_workflow.resolve(
                case_id=case_id,
                resolution=request.resolution,
                actor=request.analyst_id,
            )
        return case
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── SARs ────────────────────────────────────────────────────────────────────

@app.post("/sars")
async def create_sar(request: SARCreateRequest):
    """Generate a Suspicious Activity Report."""
    try:
        sar = await sar_generator.generate(
            case_id=request.case_id,
            filing_type=request.filing_type,
            analyst_id=request.analyst_id,
            amount_involved=request.amount_involved,
            activity_start_date=request.activity_start_date,
            activity_end_date=request.activity_end_date,
            suspicious_activity_types=request.suspicious_activity_types,
            law_enforcement_contact=request.law_enforcement_contact,
        )
        return sar
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"SAR generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/sars")
async def list_sars(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
):
    """List SARs."""
    items, total = await db.list_sars(page=page, page_size=page_size, status=status)
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_next": (page * page_size) < total,
    }


@app.get("/sars/{sar_id}")
async def get_sar(sar_id: str):
    """Get SAR details."""
    sar = await db.get_sar(sar_id)
    if sar is None:
        raise HTTPException(status_code=404, detail="SAR not found")
    return sar


# ── Audit Trail ─────────────────────────────────────────────────────────────

@app.get("/audit/{entity_type}/{entity_id}")
async def get_audit_trail(entity_type: str, entity_id: str):
    """Get the audit trail for an entity."""
    entries = await audit_trail.get_trail(entity_type, entity_id)
    verification = await audit_trail.verify_chain(entity_type, entity_id)
    return {
        "entries": entries,
        "verification": verification,
    }


@app.get("/audit/verify/{entity_type}/{entity_id}")
async def verify_audit_chain(entity_type: str, entity_id: str):
    """Verify the integrity of an entity's audit chain."""
    return await audit_trail.verify_chain(entity_type, entity_id)


@app.get("/audit/recent")
async def recent_audit_activity(limit: int = Query(50, ge=1, le=200)):
    """Get recent audit activity across all entities."""
    entries = await audit_trail.get_recent_activity(limit=limit)
    return {"entries": entries, "count": len(entries)}


# ── Agent Chat ──────────────────────────────────────────────────────────────

@app.post("/agent/chat")
async def agent_chat(body: dict[str, Any]):
    """Chat with the KYC/AML compliance agent."""
    message = body.get("message", "")
    history = body.get("history", [])

    if not message:
        raise HTTPException(status_code=400, detail="Message is required")

    try:
        result = await orchestrator.run(message, conversation_history=history)
        return result
    except Exception as e:
        logger.error(f"Agent error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
