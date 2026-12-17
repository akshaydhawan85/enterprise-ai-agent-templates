"""
Insurance Claims Agent — FastAPI Application
Enterprise AI agent for claims processing, fraud detection, reserve estimation,
and adjudication workflow management.
"""

from __future__ import annotations

import math
import time
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from models.schemas import (
    ApprovalRequest,
    ApprovalResponse,
    AuditEntry,
    AuditListResponse,
    ClaimCreate,
    ClaimDetail,
    ClaimListResponse,
    ClaimResponse,
    ClaimStatus,
    ClaimType,
    DocumentResponse,
    DocumentType,
    FraudAnalysisResponse,
    FraudRisk,
    HealthResponse,
    PaymentCreate,
    PaymentResponse,
    PaymentStatus,
    ReserveEstimateResponse,
    SettlementCreate,
    SettlementResponse,
)

settings = get_settings()

# ── App Startup Time ──────────────────────────────────────────
APP_START_TIME = time.time()

# ── FastAPI App ───────────────────────────────────────────────

app = FastAPI(
    title="Insurance Claims Agent",
    description=(
        "Enterprise AI agent for insurance claims processing. "
        "Reads claim documents, detects fraud, estimates reserves, "
        "and routes claims through adjudication workflows."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Dependency ────────────────────────────────────────────────


async def get_db() -> AsyncSession:
    from integrations.claims_db import async_session_factory

    async with async_session_factory() as session:
        yield session


# ── Helper: Client IP ─────────────────────────────────────────


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


# ═══════════════════════════════════════════════════════════════
# CLAIMS ENDPOINTS
# ═══════════════════════════════════════════════════════════════


@app.post("/claims", response_model=ClaimResponse, status_code=201, tags=["Claims"])
async def create_claim(
    body: ClaimCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    """
    File a new claim (First Notice of Loss).
    Validates the policy, creates the claim, and sets initial reserves.
    """
    from integrations.claims_db import create_claim as db_create_claim, get_policy_by_number
    from auth.audit_trail import log_audit, AuditAction

    # Verify policy exists
    policy = await get_policy_by_number(session, body.policy_number)
    if not policy:
        raise HTTPException(status_code=404, detail=f"Policy {body.policy_number} not found")

    claim = await db_create_claim(session, {
        "policy_id": policy.id,
        "claim_type": body.claim_type.value,
        "date_of_loss": body.date_of_loss,
        "location": body.location,
        "description": body.description,
        "claimant_name": body.claimant_name,
        "claimant_phone": body.claimant_phone,
        "claimant_email": body.claimant_email,
        "state": policy.state,
        "claim_metadata": body.metadata,
    })

    # Audit
    await log_audit(
        session,
        entity_type="claim",
        entity_id=claim.id,
        action=AuditAction.CLAIM_CREATED,
        actor="system",
        new_values={"claim_number": claim.claim_number, "policy_number": body.policy_number},
        ip_address=get_client_ip(request),
    )

    return claim


@app.get("/claims", response_model=ClaimListResponse, tags=["Claims"])
async def list_claims(
    status: Optional[str] = Query(None, description="Filter by claim status"),
    claim_type: Optional[str] = Query(None, alias="type", description="Filter by claim type"),
    adjuster: Optional[str] = Query(None, description="Filter by assigned adjuster"),
    fraud_risk: Optional[str] = Query(None, description="Filter by fraud risk level"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
):
    """List claims with pagination and optional filters."""
    from integrations.claims_db import list_claims as db_list_claims

    claims, total = await db_list_claims(
        session,
        status=status,
        claim_type=claim_type,
        adjuster=adjuster,
        fraud_risk=fraud_risk,
        page=page,
        page_size=page_size,
    )

    return ClaimListResponse(
        claims=claims,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total > 0 else 0,
    )


@app.get("/claims/{claim_id}", response_model=ClaimDetail, tags=["Claims"])
async def get_claim_detail(
    claim_id: UUID,
    session: AsyncSession = Depends(get_db),
):
    """Get full claim detail including documents, assessments, fraud indicators, reserves, payments, and timeline."""
    from integrations.claims_db import (
        get_claim,
        get_documents_for_claim,
        get_assessments_for_claim,
        get_fraud_indicators_for_claim,
        get_reserves_for_claim,
        get_payments_for_claim,
        get_audit_trail,
    )

    claim = await get_claim(session, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    documents = await get_documents_for_claim(session, claim_id)
    assessments = await get_assessments_for_claim(session, claim_id)
    fraud_indicators = await get_fraud_indicators_for_claim(session, claim_id)
    reserves = await get_reserves_for_claim(session, claim_id)
    payments = await get_payments_for_claim(session, claim_id)
    audit = await get_audit_trail(session, "claim", claim_id, limit=50)

    return ClaimDetail(
        **{c.key: getattr(claim, c.key) for c in claim.__table__.columns},
        documents=documents,
        assessments=assessments,
        fraud_indicators=fraud_indicators,
        reserves=reserves,
        payments=payments,
        timeline=audit,
    )


# ═══════════════════════════════════════════════════════════════
# DOCUMENT ENDPOINTS
# ═══════════════════════════════════════════════════════════════


@app.post("/claims/{claim_id}/documents", response_model=DocumentResponse, status_code=201, tags=["Documents"])
async def upload_document(
    claim_id: UUID,
    file: UploadFile = File(...),
    document_type: str = Form(...),
    uploaded_by: Optional[str] = Form(None),
    request: Request = None,
    session: AsyncSession = Depends(get_db),
):
    """Upload and parse a claim document."""
    from integrations.claims_db import get_claim, create_document
    from integrations.document_parser import parse_document
    from auth.audit_trail import log_audit, AuditAction

    claim = await get_claim(session, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    # Read file content
    content = await file.read()
    if len(content) > settings.storage.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.storage.max_upload_size_mb}MB limit")

    # Parse the document
    parsed = await parse_document(file.filename, content, file.content_type)

    # Store document record
    doc = await create_document(session, {
        "claim_id": claim_id,
        "document_type": document_type,
        "file_name": file.filename,
        "file_path": f"{settings.storage.s3_prefix}{claim_id}/{file.filename}",
        "file_size": len(content),
        "mime_type": file.content_type,
        "extracted_text": parsed["extracted_text"],
        "extracted_data": parsed["extracted_data"],
        "classification": {
            "detected_type": parsed["document_type"],
            "confidence": parsed["classification_confidence"],
        },
        "uploaded_by": uploaded_by,
    })

    # Audit
    await log_audit(
        session,
        entity_type="document",
        entity_id=doc.id,
        action=AuditAction.DOCUMENT_UPLOADED,
        actor=uploaded_by or "system",
        new_values={"file_name": file.filename, "document_type": document_type},
        ip_address=get_client_ip(request) if request else None,
    )

    return doc


# ═══════════════════════════════════════════════════════════════
# AI ASSESSMENT ENDPOINT
# ═══════════════════════════════════════════════════════════════


@app.post("/claims/{claim_id}/assess", tags=["Assessment"])
async def trigger_assessment(
    claim_id: UUID,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    """Trigger a comprehensive AI assessment of the claim."""
    from integrations.claims_db import get_claim, update_claim, create_assessment
    from agent.orchestrator import run_claim_assessment
    from auth.audit_trail import log_audit, AuditAction

    claim = await get_claim(session, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    # Build claim context for the AI
    claim_context = {
        "claim_id": str(claim.id),
        "claim_number": claim.claim_number,
        "claim_type": claim.claim_type,
        "status": claim.status,
        "date_of_loss": str(claim.date_of_loss),
        "date_reported": str(claim.date_reported),
        "description": claim.description,
        "claimant_name": claim.claimant_name,
        "location": claim.location,
        "state": claim.state,
    }

    # Run the AI assessment
    result = await run_claim_assessment(
        session,
        claim_data=claim_context,
        instruction=(
            "Perform a comprehensive assessment of this claim. "
            "Verify policy coverage, assess damages, run fraud detection, "
            "estimate reserves, and provide a recommendation."
        ),
    )

    # Save assessment
    assessment = await create_assessment(session, {
        "claim_id": claim_id,
        "assessment_type": "ai_comprehensive",
        "notes": result["response"][:5000],
        "assessed_by": "ai_agent",
        "confidence_score": 0.75,
    })

    # Update claim status if still FNOL
    if claim.status == "fnol":
        await update_claim(session, claim_id, {"status": "under_investigation"})

    # Audit
    await log_audit(
        session,
        entity_type="claim",
        entity_id=claim_id,
        action=AuditAction.AI_ASSESSMENT_RUN,
        actor="ai_agent",
        new_values={
            "rounds": result["rounds"],
            "tool_calls_count": len(result["tool_calls"]),
            "stop_reason": result["stop_reason"],
        },
        ip_address=get_client_ip(request),
    )

    return {
        "assessment_id": str(assessment.id),
        "claim_id": str(claim_id),
        "response": result["response"],
        "tool_calls": result["tool_calls"],
        "rounds": result["rounds"],
        "stop_reason": result["stop_reason"],
    }


# ═══════════════════════════════════════════════════════════════
# FRAUD ANALYSIS ENDPOINT
# ═══════════════════════════════════════════════════════════════


@app.get("/claims/{claim_id}/fraud", response_model=FraudAnalysisResponse, tags=["Fraud"])
async def get_fraud_analysis(
    claim_id: UUID,
    session: AsyncSession = Depends(get_db),
):
    """Get fraud analysis results for a claim."""
    from integrations.claims_db import get_claim, get_fraud_indicators_for_claim

    claim = await get_claim(session, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    indicators = await get_fraud_indicators_for_claim(session, claim_id)

    if not indicators:
        # Run fraud detection on the fly
        from analysis.fraud_detector import detect_fraud
        from integrations.claims_db import bulk_create_fraud_indicators, update_claim

        result = await detect_fraud(
            claim_type=claim.claim_type,
            date_of_loss=claim.date_of_loss,
            date_reported=claim.date_reported or datetime.utcnow(),
            description=claim.description,
            location=claim.location or "",
        )

        # Save indicators
        indicator_records = []
        for ind in result.indicators:
            indicator_records.append({
                "claim_id": claim_id,
                "indicator_name": ind["indicator_name"],
                "indicator_code": ind["indicator_code"],
                "score": Decimal(ind["score"]),
                "severity": ind["severity"],
                "description": ind["description"],
                "evidence": ind["evidence"],
                "flagged": ind["flagged"],
            })

        if indicator_records:
            indicators = await bulk_create_fraud_indicators(session, indicator_records)

        # Update claim fraud score
        await update_claim(session, claim_id, {
            "fraud_score": result.overall_score,
            "fraud_risk": result.risk_level.value,
        })

        return FraudAnalysisResponse(
            claim_id=claim_id,
            overall_score=result.overall_score,
            risk_level=result.risk_level,
            indicators=indicators,
            recommendation=result.recommendation,
            auto_refer=result.auto_refer,
        )

    # Return existing indicators
    overall_score = claim.fraud_score or Decimal("0")
    risk_level = FraudRisk(claim.fraud_risk) if claim.fraud_risk else FraudRisk.LOW

    return FraudAnalysisResponse(
        claim_id=claim_id,
        overall_score=overall_score,
        risk_level=risk_level,
        indicators=indicators,
        recommendation="See individual indicators for details.",
        auto_refer=overall_score >= Decimal(str(settings.fraud.auto_refer_threshold)),
    )


# ═══════════════════════════════════════════════════════════════
# RESERVES ENDPOINT
# ═══════════════════════════════════════════════════════════════


@app.get("/claims/{claim_id}/reserves", response_model=ReserveEstimateResponse, tags=["Reserves"])
async def get_reserve_estimates(
    claim_id: UUID,
    session: AsyncSession = Depends(get_db),
):
    """Get reserve estimates for a claim."""
    from integrations.claims_db import get_claim, get_reserves_for_claim, bulk_create_reserves, update_claim

    claim = await get_claim(session, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    reserves = await get_reserves_for_claim(session, claim_id)

    if not reserves:
        # Estimate reserves
        from analysis.reserve_estimator import estimate_reserves

        months_since = max(0, (datetime.utcnow().date() - claim.date_of_loss).days // 30)

        result = await estimate_reserves(
            claim_type=claim.claim_type,
            injury_severity=2,  # Default moderate
            months_since_loss=months_since,
        )

        # Save reserves
        reserve_records = []
        for r in result["reserves"]:
            reserve_records.append({
                "claim_id": claim_id,
                "reserve_type": r["reserve_type"],
                "amount": Decimal(r["amount"]),
                "case_reserve": Decimal(r["case_reserve"]),
                "ibnr_reserve": Decimal(r["ibnr_reserve"]),
                "loss_development": Decimal(r["loss_development"]),
                "confidence_level": Decimal(r["confidence_level"]),
                "methodology": r["methodology"],
                "notes": r.get("notes", ""),
            })

        reserves = await bulk_create_reserves(session, reserve_records)

        total_reserve = Decimal(result["total_reserve"])
        await update_claim(session, claim_id, {"total_reserve": total_reserve})

        return ReserveEstimateResponse(
            claim_id=claim_id,
            reserves=reserves,
            total_reserve=total_reserve,
            total_case_reserve=Decimal(result["total_case_reserve"]),
            total_ibnr=Decimal(result["total_ibnr"]),
            adequacy_rating=result["adequacy_rating"],
            notes=result["notes"],
        )

    # Return existing reserves
    total_reserve = sum(Decimal(str(r.amount)) for r in reserves)
    total_case = sum(Decimal(str(r.case_reserve or 0)) for r in reserves)
    total_ibnr = sum(Decimal(str(r.ibnr_reserve or 0)) for r in reserves)

    return ReserveEstimateResponse(
        claim_id=claim_id,
        reserves=reserves,
        total_reserve=total_reserve,
        total_case_reserve=total_case,
        total_ibnr=total_ibnr,
        adequacy_rating="under_review",
        notes="Reserves previously established.",
    )


# ═══════════════════════════════════════════════════════════════
# SETTLEMENT & PAYMENT ENDPOINTS
# ═══════════════════════════════════════════════════════════════


@app.post("/claims/{claim_id}/settle", response_model=SettlementResponse, status_code=201, tags=["Settlement"])
async def create_settlement(
    claim_id: UUID,
    body: SettlementCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    """Create a settlement offer for a claim."""
    from integrations.claims_db import get_claim, create_settlement as db_create_settlement, get_assessments_for_claim
    from auth.adjudication_workflow import determine_authority_level, calculate_settlement_offer
    from auth.audit_trail import log_audit, AuditAction

    claim = await get_claim(session, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    # Get latest assessment for damage total
    assessments = await get_assessments_for_claim(session, claim_id)
    total_damages = Decimal("0")
    if assessments:
        total_damages = assessments[0].total_estimated or Decimal("0")

    if total_damages <= 0:
        total_damages = claim.total_reserve or Decimal("10000")

    # Calculate settlement
    offer = calculate_settlement_offer(total_damages=total_damages)
    offer_amount = Decimal(offer["offer_amount"])
    authority = determine_authority_level(offer_amount)

    settlement = await db_create_settlement(session, {
        "claim_id": claim_id,
        "offer_amount": offer_amount,
        "itemized_breakdown": offer,
        "authority_required": authority.value,
        "notes": body.notes,
    })

    # Audit
    await log_audit(
        session,
        entity_type="settlement",
        entity_id=settlement.id,
        action=AuditAction.SETTLEMENT_CREATED,
        actor="system",
        new_values={"offer_amount": str(offer_amount), "authority_required": authority.value},
        ip_address=get_client_ip(request),
    )

    return settlement


@app.post("/claims/{claim_id}/approve", response_model=ApprovalResponse, tags=["Settlement"])
async def approve_claim(
    claim_id: UUID,
    body: ApprovalRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    """Approve a claim for settlement/payment. Checks authority limits."""
    from integrations.claims_db import get_claim, get_settlements_for_claim, update_claim, update_settlement
    from auth.adjudication_workflow import check_authority, validate_status_transition
    from auth.audit_trail import log_audit, AuditAction

    claim = await get_claim(session, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    settlements = await get_settlements_for_claim(session, claim_id)
    if not settlements:
        raise HTTPException(status_code=400, detail="No settlement offer exists for this claim")

    latest_settlement = settlements[0]
    offer_amount = latest_settlement.offer_amount

    # Check authority
    auth_check = check_authority(amount=offer_amount, approver_level=body.authority_level)
    if not auth_check["authorized"]:
        raise HTTPException(status_code=403, detail=auth_check["reason"])

    # Validate status transition
    current_status = ClaimStatus(claim.status)
    transition = validate_status_transition(current_status, ClaimStatus.APPROVED)
    if not transition["valid"]:
        raise HTTPException(status_code=400, detail=transition["reason"])

    # Approve
    await update_settlement(session, latest_settlement.id, {
        "approved": True,
        "approved_by": body.approved_by,
        "approved_at": datetime.utcnow(),
    })

    await update_claim(session, claim_id, {
        "status": ClaimStatus.APPROVED.value,
        "authority_level": body.authority_level.value,
    })

    # Audit
    await log_audit(
        session,
        entity_type="claim",
        entity_id=claim_id,
        action=AuditAction.APPROVAL_GRANTED,
        actor=body.approved_by,
        new_values={
            "settlement_amount": str(offer_amount),
            "authority_level": body.authority_level.value,
        },
        ip_address=get_client_ip(request),
        notes=body.notes,
    )

    return ApprovalResponse(
        claim_id=claim_id,
        approved=True,
        authority_level=body.authority_level,
        approved_by=body.approved_by,
        settlement_amount=offer_amount,
        notes=f"Approved by {body.approved_by} at {body.authority_level.value} level.",
    )


@app.post("/claims/{claim_id}/pay", response_model=PaymentResponse, status_code=201, tags=["Payment"])
async def issue_payment(
    claim_id: UUID,
    body: PaymentCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    """Issue a payment for an approved claim."""
    from integrations.claims_db import get_claim, create_payment, update_claim
    from auth.audit_trail import log_audit, log_payment_action, AuditAction
    import random, string

    claim = await get_claim(session, claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    if claim.status not in ("approved", "settled"):
        raise HTTPException(
            status_code=400,
            detail=f"Claim must be approved or settled to issue payment. Current status: {claim.status}",
        )

    # Generate check/reference number
    ref_number = "PAY-" + "".join(random.choices(string.digits, k=8))

    payment = await create_payment(session, {
        "claim_id": claim_id,
        "payment_status": PaymentStatus.PENDING.value,
        "amount": body.amount,
        "payment_type": body.payment_type,
        "payee_name": body.payee_name,
        "payee_address": body.payee_address,
        "reference_number": ref_number,
        "notes": body.notes,
    })

    # Update claim total paid
    new_total_paid = (claim.total_paid or Decimal("0")) + body.amount
    await update_claim(session, claim_id, {"total_paid": new_total_paid})

    # Audit
    await log_payment_action(
        session,
        payment_id=payment.id,
        claim_id=claim_id,
        action=AuditAction.PAYMENT_CREATED,
        amount=str(body.amount),
        actor="system",
        ip_address=get_client_ip(request),
    )

    return payment


# ═══════════════════════════════════════════════════════════════
# AUDIT ENDPOINT
# ═══════════════════════════════════════════════════════════════


@app.get("/audit/{entity_type}/{entity_id}", response_model=AuditListResponse, tags=["Audit"])
async def get_audit(
    entity_type: str,
    entity_id: UUID,
    limit: int = Query(100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
):
    """Retrieve audit trail for any entity."""
    from auth.audit_trail import get_entity_audit_trail

    entries = await get_entity_audit_trail(session, entity_type, entity_id, limit)
    return AuditListResponse(
        entries=[AuditEntry(**e) for e in entries],
        total=len(entries),
    )


# ═══════════════════════════════════════════════════════════════
# HEALTH CHECK
# ═══════════════════════════════════════════════════════════════


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """Application health check."""
    from integrations.claims_db import check_db_health, count_active_claims, async_session_factory

    db_status = await check_db_health()

    active_claims = 0
    try:
        async with async_session_factory() as session:
            active_claims = await count_active_claims(session)
    except Exception:
        pass

    return HealthResponse(
        status="healthy" if "connected" in db_status else "degraded",
        version="1.0.0",
        database=db_status,
        uptime_seconds=round(time.time() - APP_START_TIME, 2),
        active_claims=active_claims,
    )


# ═══════════════════════════════════════════════════════════════
# STARTUP
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.app_port,
        reload=settings.is_development,
        log_level=settings.log_level.lower(),
    )
