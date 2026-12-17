"""
FastAPI application for the M&A Due Diligence Agent.

Provides endpoints for:
- Deal room management
- Document upload and processing
- Analysis execution
- Finding CRUD and review workflow
- Report generation
- Interactive agent conversations
"""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import boto3
import structlog
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from agent.orchestrator import DiligenceOrchestrator
from auth.deal_isolation import (
    DealIsolationContext,
    DealIsolationService,
    extract_user_from_token,
    require_deal_access,
)
from config import settings
from models.schemas import (
    AnalysisRequest,
    Base,
    DealRoom,
    DealRoomCreate,
    DealRoomResponse,
    DealStatus,
    Document,
    DocumentResponse,
    DocumentStatus,
    Finding,
    FindingCreate,
    FindingResponse,
    FindingStatus,
    FindingUpdate,
    RedFlagCategory,
    ReviewCreate,
)
from pipeline.embeddings import EmbeddingService, create_hnsw_index
from reports.generator import ReportGenerator
from review.versioning import FindingVersionService
from review.workflow import ReviewWorkflowService

logger = structlog.get_logger()

# Database setup
# SQLite (used by the tests) runs without a connection pool and rejects the pool sizing options.
_pool_options = (
    {} if settings.database_url.startswith("sqlite")
    else {"pool_size": settings.db_pool_size, "max_overflow": settings.db_max_overflow}
)
engine = create_async_engine(settings.database_url, **_pool_options)
async_session = async_sessionmaker(engine, expire_on_commit=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown."""
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Create pgvector HNSW index
    async with async_session() as db:
        await create_hnsw_index(db)

    logger.info("application_started")
    yield
    await engine.dispose()
    logger.info("application_shutdown")


app = FastAPI(
    title="M&A Due Diligence Agent",
    description="AI-powered due diligence document analysis platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Lock down in production
    allow_methods=["*"],
    allow_headers=["*"],
)


async def get_db() -> AsyncSession:
    async with async_session() as session:
        yield session


# ---------------------------------------------------------------------------
# Deal Room Endpoints
# ---------------------------------------------------------------------------


@app.post("/api/v1/deals", response_model=DealRoomResponse)
async def create_deal_room(
    payload: DealRoomCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Create a new deal room with isolated resources."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)

    deal_room = await svc.create_deal_room(
        name=payload.name,
        deal_type=payload.deal_type,
        target_company=payload.target_company,
        acquirer_company=payload.acquirer_company,
        data_room_provider=payload.data_room_provider,
        data_room_project_id=payload.data_room_project_id,
        access_expires_at=payload.access_expires_at,
    )

    # Grant admin access to the creator
    await svc.grant_access(
        deal_room_id=deal_room.id,
        user_id=user["user_id"],
        role="admin",
        granted_by=user["user_id"],
    )

    return deal_room


@app.get("/api/v1/deals/{deal_room_id}", response_model=DealRoomResponse)
async def get_deal_room(
    deal_room_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Get deal room details."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    context = await svc.get_isolation_context(deal_room_id, user["user_id"])

    deal_room = await db.get(DealRoom, deal_room_id)
    if not deal_room:
        raise HTTPException(status_code=404, detail="Deal room not found.")

    # Attach counts
    doc_count = await db.scalar(
        select(func.count(Document.id)).where(Document.deal_room_id == deal_room_id)
    )
    finding_count = await db.scalar(
        select(func.count(Finding.id)).where(Finding.deal_room_id == deal_room_id)
    )

    response = DealRoomResponse.model_validate(deal_room)
    response.document_count = doc_count
    response.finding_count = finding_count
    return response


# ---------------------------------------------------------------------------
# Document Endpoints
# ---------------------------------------------------------------------------


@app.post("/api/v1/deals/{deal_room_id}/documents", response_model=DocumentResponse)
async def upload_document(
    deal_room_id: str,
    file: UploadFile = File(...),
    original_path: str = Query("/uploads/", description="Original data room path"),
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """Upload a document to a deal room."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    context = await svc.get_isolation_context(deal_room_id, user["user_id"])
    context.validate_access()

    # Upload to S3 within deal scope
    doc_id = str(uuid.uuid4())
    s3_key = f"{context.s3_raw_prefix}{doc_id}/{file.filename}"

    s3_client = boto3.client("s3")
    file_bytes = await file.read()

    upload_params = {
        "Bucket": settings.s3_bucket,
        "Key": s3_key,
        "Body": file_bytes,
        "ContentType": file.content_type or "application/octet-stream",
    }
    if context.kms_key_arn:
        upload_params["ServerSideEncryption"] = "aws:kms"
        upload_params["SSEKMSKeyId"] = context.kms_key_arn

    s3_client.put_object(**upload_params)

    # Create document record
    document = Document(
        id=doc_id,
        deal_room_id=deal_room_id,
        filename=file.filename,
        original_path=original_path,
        s3_key=s3_key,
        content_type=file.content_type or "application/octet-stream",
        file_size_bytes=len(file_bytes),
        status=DocumentStatus.PENDING,
    )

    db.add(document)
    await db.commit()
    await db.refresh(document)

    logger.info(
        "document_uploaded",
        document_id=doc_id,
        deal_room_id=deal_room_id,
        filename=file.filename,
        size=len(file_bytes),
    )

    return document


@app.get(
    "/api/v1/deals/{deal_room_id}/documents",
    response_model=list[DocumentResponse],
)
async def list_documents(
    deal_room_id: str,
    doc_type: str | None = None,
    status: DocumentStatus | None = None,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """List documents in a deal room."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    await svc.get_isolation_context(deal_room_id, user["user_id"])

    query = select(Document).where(Document.deal_room_id == deal_room_id)
    if doc_type:
        query = query.where(Document.doc_type == doc_type)
    if status:
        query = query.where(Document.status == status)
    query = query.order_by(Document.created_at.desc())

    result = await db.execute(query)
    return list(result.scalars())


# ---------------------------------------------------------------------------
# Analysis Endpoints
# ---------------------------------------------------------------------------


@app.post("/api/v1/deals/{deal_room_id}/analyze")
async def run_analysis(
    deal_room_id: str,
    payload: AnalysisRequest,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """Run the full analysis pipeline on a deal room."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    context = await svc.get_isolation_context(deal_room_id, user["user_id"])
    context.validate_access()

    categories = None
    if payload.categories:
        categories = payload.categories

    orchestrator = DiligenceOrchestrator(db, context)
    result = await orchestrator.run_full_pipeline(
        document_ids=payload.document_ids,
        categories=categories,
    )

    return result


@app.post("/api/v1/deals/{deal_room_id}/chat")
async def chat_with_agent(
    deal_room_id: str,
    body: dict,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """Interactive chat with the diligence agent."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    context = await svc.get_isolation_context(deal_room_id, user["user_id"])

    orchestrator = DiligenceOrchestrator(db, context)
    result = await orchestrator.run_agent_conversation(
        user_message=body["message"],
        conversation_history=body.get("history"),
    )

    return result


# ---------------------------------------------------------------------------
# Findings Endpoints
# ---------------------------------------------------------------------------


@app.get(
    "/api/v1/deals/{deal_room_id}/findings",
    response_model=list[FindingResponse],
)
async def list_findings(
    deal_room_id: str,
    category: RedFlagCategory | None = None,
    severity: str | None = None,
    status: FindingStatus | None = None,
    approved_only: bool = False,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """List findings for a deal room with optional filters."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    await svc.get_isolation_context(deal_room_id, user["user_id"])

    query = select(Finding).where(Finding.deal_room_id == deal_room_id)

    if category:
        query = query.where(Finding.category == category)
    if severity:
        query = query.where(Finding.severity == severity)
    if status:
        query = query.where(Finding.status == status)
    if approved_only:
        query = query.where(
            Finding.status.in_([FindingStatus.APPROVED, FindingStatus.FINAL])
        )

    query = query.order_by(Finding.severity, Finding.created_at.desc())
    result = await db.execute(query)
    return list(result.scalars())


@app.post(
    "/api/v1/deals/{deal_room_id}/findings",
    response_model=FindingResponse,
)
async def create_finding_endpoint(
    deal_room_id: str,
    payload: FindingCreate,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """Create a new finding manually."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    context = await svc.get_isolation_context(deal_room_id, user["user_id"])

    finding = Finding(
        deal_room_id=deal_room_id,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        severity=payload.severity,
        status=FindingStatus.DRAFT,
        current_version=1,
        citations=[c.model_dump() for c in payload.citations],
        financial_impact_low=payload.financial_impact_low,
        financial_impact_high=payload.financial_impact_high,
        recommended_action=payload.recommended_action,
        created_by=user["user_id"],
    )
    db.add(finding)
    await db.commit()
    await db.refresh(finding)
    return finding


@app.put(
    "/api/v1/deals/{deal_room_id}/findings/{finding_id}",
    response_model=FindingResponse,
)
async def update_finding(
    deal_room_id: str,
    finding_id: str,
    payload: FindingUpdate,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """Update a finding (creates a new version)."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    await svc.get_isolation_context(deal_room_id, user["user_id"])

    finding = await db.get(Finding, finding_id)
    if not finding or finding.deal_room_id != deal_room_id:
        raise HTTPException(status_code=404, detail="Finding not found.")

    # Create version snapshot before update
    version_svc = FindingVersionService(db)
    await version_svc.create_version(
        finding=finding,
        change_reason=payload.change_reason,
        changed_by=user["user_id"],
    )

    # Apply updates
    if payload.title is not None:
        finding.title = payload.title
    if payload.description is not None:
        finding.description = payload.description
    if payload.severity is not None:
        finding.severity = payload.severity
    if payload.citations is not None:
        finding.citations = [c.model_dump() for c in payload.citations]
    if payload.financial_impact_low is not None:
        finding.financial_impact_low = payload.financial_impact_low
    if payload.financial_impact_high is not None:
        finding.financial_impact_high = payload.financial_impact_high
    if payload.recommended_action is not None:
        finding.recommended_action = payload.recommended_action

    finding.current_version += 1
    await db.commit()
    await db.refresh(finding)
    return finding


# ---------------------------------------------------------------------------
# Review Endpoints
# ---------------------------------------------------------------------------


@app.post("/api/v1/deals/{deal_room_id}/findings/{finding_id}/review")
async def review_finding(
    deal_room_id: str,
    finding_id: str,
    payload: ReviewCreate,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """Submit a review action on a finding."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    await svc.get_isolation_context(deal_room_id, user["user_id"])

    review_svc = ReviewWorkflowService(db)

    if payload.action == "submitted":
        finding = await review_svc.submit_for_review(
            finding_id, user["user_id"], payload.comments
        )
    elif payload.action == "approved":
        finding = await review_svc.approve(
            finding_id, user["user_id"], user["name"], payload.comments
        )
    elif payload.action == "revision_requested":
        if not payload.revision_instructions:
            raise HTTPException(
                status_code=400, detail="Revision instructions required."
            )
        finding = await review_svc.request_revision(
            finding_id,
            user["user_id"],
            user["name"],
            payload.revision_instructions,
            payload.comments,
        )
    elif payload.action == "rejected":
        if not payload.comments:
            raise HTTPException(status_code=400, detail="Rejection reason required.")
        finding = await review_svc.reject(
            finding_id, user["user_id"], user["name"], payload.comments
        )
    elif payload.action == "finalized":
        finding = await review_svc.finalize(
            finding_id, user["user_id"], user["name"], payload.comments
        )
    else:
        raise HTTPException(status_code=400, detail=f"Unknown action: {payload.action}")

    return FindingResponse.model_validate(finding)


@app.get("/api/v1/deals/{deal_room_id}/findings/{finding_id}/history")
async def get_finding_history(
    deal_room_id: str,
    finding_id: str,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """Get the complete version and review history for a finding."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    await svc.get_isolation_context(deal_room_id, user["user_id"])

    version_svc = FindingVersionService(db)
    versions = await version_svc.get_version_history(finding_id)

    review_svc = ReviewWorkflowService(db)
    reviews = await review_svc.get_review_history(finding_id)

    return {
        "versions": [
            {
                "version_number": v.version_number,
                "title": v.title,
                "severity": v.severity.value,
                "status": v.status.value,
                "change_reason": v.change_reason,
                "changed_by": v.changed_by,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ],
        "reviews": [
            {
                "action": r.action.value,
                "reviewer_name": r.reviewer_name,
                "comments": r.comments,
                "revision_instructions": r.revision_instructions,
                "version_reviewed": r.version_reviewed,
                "created_at": r.created_at.isoformat(),
            }
            for r in reviews
        ],
    }


# ---------------------------------------------------------------------------
# Report Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/v1/deals/{deal_room_id}/report")
async def get_report(
    deal_room_id: str,
    format: str = Query("json", description="Output format: json or markdown"),
    include_draft: bool = Query(False, description="Include draft findings"),
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    """Generate a due diligence report."""
    user = extract_user_from_token(request)
    svc = DealIsolationService(db)
    context = await svc.get_isolation_context(deal_room_id, user["user_id"])

    generator = ReportGenerator(db)

    if format == "markdown":
        markdown = await generator.generate_markdown_report(context)
        return {"format": "markdown", "content": markdown}
    else:
        report = await generator.generate_full_report(context, include_draft=include_draft)
        return report


# ---------------------------------------------------------------------------
# Health Check
# ---------------------------------------------------------------------------


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "mna-diligence-agent"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
