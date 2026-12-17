"""FastAPI application for the Regulatory Change Impact Agent."""

from __future__ import annotations

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from typing import Any

import redis.asyncio as aioredis
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from agent.orchestrator import run_agent
from auth.audit_trail import get_audit_history, log_action, verify_chain
from auth.four_eyes import approve as four_eyes_approve
from auth.four_eyes import get_pending_reviews, submit_for_review
from config import settings
from integrations.compliance_db import (
    AssessmentStatusEnum,
    async_session_factory,
    close_db,
    create_regulation,
    get_assessment,
    get_session,
    init_db,
    list_assessments,
    search_regulations as db_search_regulations,
)
from models.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ApproveRequest,
    AssessmentOut,
    AuditEntryOut,
    ComplianceStatusOut,
    HealthResponse,
    PaginatedResponse,
    RegulationOut,
    RegulationSearchParams,
    RegulatoryTimelineEntry,
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("regulatory_agent")

# ---------------------------------------------------------------------------
# Redis
# ---------------------------------------------------------------------------

redis_client: aioredis.Redis | None = None

# ---------------------------------------------------------------------------
# Background tasks registry (for tracking in-flight analyses)
# ---------------------------------------------------------------------------

_background_tasks: dict[str, asyncio.Task[Any]] = {}

# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    """Startup / shutdown lifecycle events."""
    global redis_client
    logger.info("Starting Regulatory Change Impact Agent")

    # Init database tables (dev convenience — production uses Alembic migrations)
    await init_db()
    logger.info("Database initialised")

    # Connect Redis
    try:
        redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        await redis_client.ping()
        logger.info("Redis connected")
    except Exception as exc:
        logger.warning("Redis unavailable — caching disabled: %s", exc)
        redis_client = None

    yield

    # Shutdown
    logger.info("Shutting down")

    # Cancel any in-flight background analyses
    for task_id, task in _background_tasks.items():
        if not task.done():
            task.cancel()
            logger.info("Cancelled background task %s", task_id)
    _background_tasks.clear()

    if redis_client:
        await redis_client.aclose()
    await close_db()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Regulatory Change Impact Agent",
    description="AI-powered regulatory change monitoring, impact assessment, and compliance action routing.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------

@app.exception_handler(ValueError)
async def value_error_handler(request: Any, exc: ValueError) -> Any:
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=422, content={"detail": str(exc)})


# ---------------------------------------------------------------------------
# Background analysis runner
# ---------------------------------------------------------------------------

async def _run_analysis_background(
    request_id: str,
    analyze_req: AnalyzeRequest,
    regulation_id: uuid.UUID,
) -> None:
    """Run the full agent loop in the background and update the assessment."""
    async with async_session_factory() as session:
        try:
            prompt_parts = [
                f"Analyze the following regulatory change for impact on our financial institution.",
                f"\nTitle: {analyze_req.title}",
                f"Authority: {analyze_req.authority.value}",
                f"Jurisdiction: {analyze_req.jurisdiction.value}",
            ]
            if analyze_req.regulation_url:
                prompt_parts.append(f"URL: {analyze_req.regulation_url}")
            if analyze_req.regulation_text:
                prompt_parts.append(f"\nRegulation text:\n{analyze_req.regulation_text}")
            if analyze_req.focus_areas:
                prompt_parts.append(f"\nFocus areas: {', '.join(analyze_req.focus_areas)}")

            prompt_parts.append(
                "\n\nPlease:\n"
                "1. Search for this regulation and related filings.\n"
                "2. Identify which products and business lines are exposed.\n"
                "3. Create impact assessments for each affected business area.\n"
                "4. Create action items for the compliance team.\n"
                "5. Check the regulatory timeline for upcoming deadlines.\n"
                f"\nUse regulation_id={regulation_id} when creating assessments.\n"
                f"Use analyst='{analyze_req.user}' for assessments."
            )

            user_prompt = "\n".join(prompt_parts)

            result = await run_agent(
                user_prompt,
                session,
                request_id=request_id,
            )

            # Cache the result in Redis if available
            if redis_client:
                import json
                await redis_client.setex(
                    f"analysis:{request_id}",
                    3600,
                    json.dumps({
                        "status": "completed" if not result.error else "error",
                        "rounds": result.rounds,
                        "final_text": result.final_text,
                        "tool_calls_count": len(result.tool_calls),
                        "tokens": result.token_usage.total_tokens,
                        "error": result.error,
                    }),
                )

            logger.info(
                "Background analysis complete: request=%s rounds=%d tokens=%d",
                request_id,
                result.rounds,
                result.token_usage.total_tokens,
            )

        except Exception as exc:
            logger.exception("Background analysis failed: request=%s", request_id)
            if redis_client:
                import json
                await redis_client.setex(
                    f"analysis:{request_id}",
                    3600,
                    json.dumps({"status": "error", "error": str(exc)}),
                )
        finally:
            _background_tasks.pop(request_id, None)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/analyze", response_model=AnalyzeResponse, status_code=202)
async def analyze_regulation(
    req: AnalyzeRequest,
    session: AsyncSession = Depends(get_session),
) -> AnalyzeResponse:
    """Submit a regulation for automated impact analysis.

    Creates a regulation record and starts the agent analysis in the background.
    Poll GET /assessments or check Redis for results.
    """
    regulation = await create_regulation(
        session,
        authority=req.authority.value,
        jurisdiction=req.jurisdiction.value,
        title=req.title,
        summary=req.regulation_text[:500] if req.regulation_text else None,
        full_text_url=req.regulation_url,
    )

    await log_action(
        session,
        entity_type="regulation",
        entity_id=regulation.id,
        action="submit_analysis",
        actor=req.user,
        details={"title": req.title, "jurisdiction": req.jurisdiction.value},
    )

    request_id = str(uuid.uuid4())
    task = asyncio.create_task(
        _run_analysis_background(request_id, req, regulation.id)
    )
    _background_tasks[request_id] = task

    return AnalyzeResponse(
        assessment_id=regulation.id,
        status="processing",
        message=f"Analysis initiated (request_id={request_id}). Poll GET /assessments for results.",
    )


@app.get("/assessments", response_model=PaginatedResponse)
async def get_assessments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> PaginatedResponse:
    """List all impact assessments with pagination."""
    offset = (page - 1) * page_size
    assessments, total = await list_assessments(session, limit=page_size, offset=offset)

    items = [
        AssessmentOut.model_validate(a)
        for a in assessments
    ]

    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@app.get("/assessments/{assessment_id}", response_model=AssessmentOut)
async def get_assessment_detail(
    assessment_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> AssessmentOut:
    """Get a single assessment by ID."""
    assessment = await get_assessment(session, assessment_id)
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found")
    return AssessmentOut.model_validate(assessment)


@app.post("/assessments/{assessment_id}/approve")
async def approve_assessment(
    assessment_id: uuid.UUID,
    req: ApproveRequest,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Approve an assessment (four-eyes maker-checker workflow).

    The reviewer must not be the same user who created the assessment.
    High-impact assessments (score >= 4) require a senior reviewer.
    """
    # First ensure it's in pending_review state; submit if still draft
    assessment = await get_assessment(session, assessment_id)
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found")

    if assessment.status == AssessmentStatusEnum.DRAFT:
        submit_result = await submit_for_review(session, assessment_id, assessment.created_by)
        if not submit_result.success:
            raise HTTPException(status_code=400, detail=submit_result.message)

    result = await four_eyes_approve(session, assessment_id, req.reviewer, req.comment)

    if not result.success:
        raise HTTPException(status_code=400, detail=result.message)

    return {
        "assessment_id": str(result.assessment_id),
        "status": result.new_status,
        "message": result.message,
    }


@app.get("/regulations/search", response_model=list[RegulationOut])
async def search_regulations(
    jurisdiction: str | None = Query(None),
    authority: str | None = Query(None),
    topic: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
) -> list[RegulationOut]:
    """Search regulations by jurisdiction, authority, topic, or date range."""
    from datetime import date as date_type

    df = date_type.fromisoformat(date_from) if date_from else None
    dt = date_type.fromisoformat(date_to) if date_to else None

    results = await db_search_regulations(
        session,
        jurisdiction=jurisdiction,
        authority=authority,
        topic=topic,
        date_from=df,
        date_to=dt,
    )
    return [RegulationOut.model_validate(r) for r in results]


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint for load balancers and orchestration."""
    db_status = "connected"
    redis_status = "connected"

    # Check database
    try:
        async with async_session_factory() as session:
            from sqlalchemy import text
            await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "disconnected"

    # Check Redis
    try:
        if redis_client:
            await redis_client.ping()
        else:
            redis_status = "disconnected"
    except Exception:
        redis_status = "disconnected"

    return HealthResponse(
        status="ok" if db_status == "connected" else "degraded",
        database=db_status,
        redis=redis_status,
    )


@app.get("/audit/{entity_type}/{entity_id}", response_model=list[AuditEntryOut])
async def get_audit_trail(
    entity_type: str,
    entity_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> list[AuditEntryOut]:
    """Get the hash-chained audit trail for an entity."""
    entries = await get_audit_history(session, entity_type, entity_id)
    return [AuditEntryOut.model_validate(e) for e in entries]


@app.post("/audit/verify")
async def verify_audit_chain(
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Verify the integrity of the entire audit hash chain."""
    is_valid, errors = await verify_chain(session)
    return {
        "valid": is_valid,
        "errors": errors,
    }


@app.get("/reviews/pending")
async def list_pending_reviews(
    reviewer: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
) -> list[AssessmentOut]:
    """List assessments pending four-eyes review."""
    assessments = await get_pending_reviews(session, reviewer=reviewer)
    return [AssessmentOut.model_validate(a) for a in assessments]


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True,
        log_level=settings.LOG_LEVEL.lower(),
    )
