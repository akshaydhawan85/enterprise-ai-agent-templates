"""FastAPI application for the Tax Compliance & Filing Agent."""

from __future__ import annotations

import hashlib
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import date, datetime
from decimal import Decimal
from typing import Any, AsyncGenerator

import redis.asyncio as aioredis
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from agent.orchestrator import AgentOrchestrator
from approval.four_eyes import FourEyesApproval, FourEyesError
from filing_calendar.deadlines import DeadlineTracker
from config import Settings, get_settings
from evidence.chain import EvidenceChain
from integrations.document_store import DocumentStore, DocumentStoreError
from models.schemas import (
    ApprovalRequest,
    Base,
    EvidenceChainOut,
    EvidenceDocument,
    EvidenceLink,
    EvidenceOut,
    EvidenceUpload,
    FilingDeadline,
    FilingDeadlineOut,
    HealthCheck,
    Jurisdiction,
    JurisdictionOut,
    JurisdictionRequirementsOut,
    ResearchRequest,
    ResearchResponse,
    ReviewSubmit,
    TaxPosition,
    Workpaper,
    WorkpaperCreate,
    WorkpaperOut,
    WorkpaperStatus,
    create_db_engine,
    create_session_factory,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Application state
# ---------------------------------------------------------------------------
_engine = None
_session_factory = None
_redis: aioredis.Redis | None = None
_orchestrator: AgentOrchestrator | None = None
_four_eyes: FourEyesApproval | None = None
_deadline_tracker: DeadlineTracker | None = None
_document_store: DocumentStore | None = None
_evidence_chain: EvidenceChain | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup and shutdown lifecycle."""
    global _engine, _session_factory, _redis, _orchestrator
    global _four_eyes, _deadline_tracker, _document_store, _evidence_chain

    settings = get_settings()

    # Database
    _engine = create_db_engine(
        settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
    )
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    _session_factory = create_session_factory(_engine)

    # Redis
    _redis = aioredis.from_url(settings.redis_url, decode_responses=True)

    # Services
    _orchestrator = AgentOrchestrator()
    _four_eyes = FourEyesApproval()
    _deadline_tracker = DeadlineTracker()
    _document_store = DocumentStore()
    _evidence_chain = EvidenceChain()

    logger.info("Tax Compliance Agent started — version %s", settings.app_version)
    yield

    # Shutdown
    if _redis:
        await _redis.close()
    if _engine:
        await _engine.dispose()
    logger.info("Tax Compliance Agent shut down")


app = FastAPI(
    title="Tax Compliance & Filing Agent",
    version="1.0.0",
    description=(
        "AI-powered tax compliance research, document gathering, return preparation "
        "support, and multi-jurisdiction filing coordination with four-eyes approval."
    ),
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    assert _session_factory is not None
    async with _session_factory() as session:
        async with session.begin():
            yield session


# ---------------------------------------------------------------------------
# Health Check
# ---------------------------------------------------------------------------
@app.get("/health", response_model=HealthCheck, tags=["System"])
async def health_check() -> HealthCheck:
    """Health check endpoint for liveness/readiness probes."""
    settings = get_settings()
    hc = HealthCheck(version=settings.app_version)

    # DB check
    try:
        assert _session_factory is not None
        async with _session_factory() as session:
            await session.execute(text("SELECT 1"))
        hc.database = "ok"
    except Exception as exc:
        hc.database = f"error: {exc}"

    # Redis check
    try:
        assert _redis is not None
        await _redis.ping()
        hc.redis = "ok"
    except Exception as exc:
        hc.redis = f"error: {exc}"

    # Bedrock check (just config presence)
    hc.bedrock = "configured" if settings.aws_region else "not_configured"

    overall = "ok" if hc.database == "ok" and hc.redis == "ok" else "degraded"
    hc.status = overall
    return hc


# ---------------------------------------------------------------------------
# Tax Research
# ---------------------------------------------------------------------------
@app.post("/research", response_model=ResearchResponse, tags=["Research"])
async def research_tax_query(request: ResearchRequest) -> ResearchResponse:
    """Submit a tax research query to the AI agent."""
    assert _orchestrator is not None
    result = await _orchestrator.run(
        request.query,
        jurisdiction_codes=request.jurisdiction_codes,
        engagement_id=request.engagement_id,
    )
    return ResearchResponse(
        id=result["request_id"],
        query=request.query,
        analysis=result["analysis"],
        citations=result["citations"],
        risk_level=result["risk_level"],
        disclaimer="See analysis for full disclaimer.",
        jurisdiction_codes=request.jurisdiction_codes,
    )


# ---------------------------------------------------------------------------
# Jurisdictions
# ---------------------------------------------------------------------------
@app.get("/jurisdictions", response_model=list[JurisdictionOut], tags=["Jurisdictions"])
async def list_jurisdictions(
    session: AsyncSession = Depends(get_session),
) -> list[JurisdictionOut]:
    """List all supported tax jurisdictions."""
    result = await session.execute(
        select(Jurisdiction).order_by(Jurisdiction.code)
    )
    jurisdictions = result.scalars().all()

    if not jurisdictions:
        # Return built-in reference data if DB is empty
        from rules.engine import TaxRulesEngine
        engine = TaxRulesEngine()
        return [
            JurisdictionOut(
                code=code,
                name=info["name"],
                country_code=info["country_code"],
                parent_code=info.get("parent_code"),
                tax_types=info.get("tax_types", {}),
            )
            for code, info in engine._jurisdictions.items()
        ]
    return [JurisdictionOut.model_validate(j) for j in jurisdictions]


@app.get(
    "/jurisdictions/{code}/requirements",
    response_model=JurisdictionRequirementsOut,
    tags=["Jurisdictions"],
)
async def get_jurisdiction_requirements(code: str) -> JurisdictionRequirementsOut:
    """Get filing requirements for a specific jurisdiction."""
    from rules.engine import TaxRulesEngine
    engine = TaxRulesEngine()
    info = engine.get_jurisdiction_info(code.upper())
    if "error" in info:
        raise HTTPException(status_code=404, detail=info["error"])
    return JurisdictionRequirementsOut(
        code=info["code"],
        name=info["name"],
        filing_requirements=info.get("filing_requirements", {}),
        tax_types=info.get("tax_types", {}),
    )


# ---------------------------------------------------------------------------
# Workpapers
# ---------------------------------------------------------------------------
@app.post("/workpapers", response_model=WorkpaperOut, status_code=201, tags=["Workpapers"])
async def create_workpaper(
    body: WorkpaperCreate,
    session: AsyncSession = Depends(get_session),
) -> WorkpaperOut:
    """Create a new tax workpaper."""
    wp = Workpaper(
        title=body.title,
        engagement_id=body.engagement_id,
        entity_name=body.entity_name,
        tax_year=body.tax_year,
        jurisdiction_code=body.jurisdiction_code,
        status=WorkpaperStatus.DRAFT,
        purpose=body.purpose,
        preparer_id=body.preparer_id,
        materiality_amount=body.materiality_amount,
    )
    session.add(wp)
    await session.flush()
    await session.refresh(wp)
    return WorkpaperOut.model_validate(wp)


@app.get("/workpapers/{workpaper_id}", response_model=WorkpaperOut, tags=["Workpapers"])
async def get_workpaper(
    workpaper_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> WorkpaperOut:
    """Get a workpaper by ID."""
    wp = await session.get(Workpaper, workpaper_id)
    if wp is None:
        raise HTTPException(status_code=404, detail="Workpaper not found")
    return WorkpaperOut.model_validate(wp)


@app.post(
    "/workpapers/{workpaper_id}/review",
    response_model=WorkpaperOut,
    tags=["Workpapers"],
)
async def submit_workpaper_for_review(
    workpaper_id: uuid.UUID,
    body: ReviewSubmit,
    session: AsyncSession = Depends(get_session),
) -> WorkpaperOut:
    """Submit a workpaper for four-eyes review."""
    assert _four_eyes is not None
    try:
        # Prepare if still draft
        wp = await session.get(Workpaper, workpaper_id)
        if wp is None:
            raise HTTPException(status_code=404, detail="Workpaper not found")

        if wp.status == WorkpaperStatus.DRAFT:
            wp = await _four_eyes.prepare(session, workpaper_id, body.submitter_id)

        if wp.status == WorkpaperStatus.RETURNED:
            wp.status = WorkpaperStatus.PREPARED
            await session.flush()

        wp = await _four_eyes.submit_for_review(
            session, workpaper_id, body.submitter_id, body.comment
        )
        # Reload columns the database set on update (updated_at); reading them lazily fails under asyncio
        await session.refresh(wp)
        return WorkpaperOut.model_validate(wp)
    except FourEyesError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post(
    "/workpapers/{workpaper_id}/approve",
    response_model=WorkpaperOut,
    tags=["Workpapers"],
)
async def approve_workpaper(
    workpaper_id: uuid.UUID,
    body: ApprovalRequest,
    session: AsyncSession = Depends(get_session),
) -> WorkpaperOut:
    """Approve or return a workpaper (four-eyes decision)."""
    assert _four_eyes is not None
    try:
        wp = await session.get(Workpaper, workpaper_id)
        if wp is None:
            raise HTTPException(status_code=404, detail="Workpaper not found")

        # Begin review if submitted
        if wp.status == WorkpaperStatus.SUBMITTED:
            wp = await _four_eyes.begin_review(session, workpaper_id, body.reviewer_id)

        if body.decision == "approve":
            wp = await _four_eyes.approve(session, workpaper_id, body.reviewer_id, body.comment)
        else:
            if not body.comment:
                raise HTTPException(
                    status_code=400,
                    detail="Comment is required when returning a workpaper.",
                )
            wp = await _four_eyes.return_for_revision(
                session, workpaper_id, body.reviewer_id, body.comment
            )
        await session.refresh(wp)  # see submit_workpaper_for_review
        return WorkpaperOut.model_validate(wp)
    except FourEyesError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Filing Calendar
# ---------------------------------------------------------------------------
@app.get("/filing-calendar", response_model=list[dict[str, Any]], tags=["Filing Calendar"])
async def get_filing_calendar(
    jurisdiction_code: str | None = Query(None),
    days_ahead: int = Query(90, ge=1, le=365),
    tax_year: int | None = Query(None),
) -> list[dict[str, Any]]:
    """Get upcoming filing deadlines."""
    assert _deadline_tracker is not None
    result = _deadline_tracker.get_upcoming(
        jurisdiction_code=jurisdiction_code,
        days_ahead=days_ahead,
        tax_year=tax_year,
    )
    return result.get("deadlines", [])


# ---------------------------------------------------------------------------
# Evidence Documents
# ---------------------------------------------------------------------------
@app.post("/evidence", response_model=EvidenceOut, status_code=201, tags=["Evidence"])
async def upload_evidence(
    file: UploadFile = File(...),
    engagement_id: str = Query(...),
    uploaded_by: str = Query(...),
    tax_position_id: uuid.UUID | None = Query(None),
    link_type: str = Query("supporting"),
    session: AsyncSession = Depends(get_session),
) -> EvidenceOut:
    """Upload an evidence document and optionally link to a tax position."""
    assert _document_store is not None
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Empty file")

    try:
        doc = await _document_store.upload(
            session,
            engagement_id=engagement_id,
            filename=file.filename or "unnamed",
            content=content,
            content_type=file.content_type or "application/octet-stream",
            uploaded_by=uploaded_by,
        )

        if tax_position_id:
            await _document_store.link_to_position(
                session,
                document_id=doc.id,
                tax_position_id=tax_position_id,
                link_type=link_type,
            )

        return EvidenceOut.model_validate(doc)
    except DocumentStoreError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# Evidence Chain
# ---------------------------------------------------------------------------
@app.get(
    "/positions/{position_id}/evidence-chain",
    response_model=dict[str, Any],
    tags=["Evidence"],
)
async def get_evidence_chain(
    position_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Get the full evidence chain for a tax position."""
    assert _evidence_chain is not None
    result = await _evidence_chain.get_chain(session, position_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# ---------------------------------------------------------------------------
# Run with uvicorn
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
