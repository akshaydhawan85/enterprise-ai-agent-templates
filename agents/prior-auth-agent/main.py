"""
Prior Authorization Agent — FastAPI Application
Enterprise prior auth management, clinical review, and payer submission.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from agent.orchestrator import PriorAuthOrchestrator
from analysis.appeal_generator import appeal_generator
from analysis.medical_necessity import medical_necessity_engine
from analysis.rule_matcher import rule_matcher
from auth.audit_trail import audit_trail
from auth.review_workflow import review_workflow
from compliance.turnaround import turnaround_tracker
from config import settings
from integrations.auth_db import db
from integrations.fhir_client import FHIRClient
from integrations.payer_rules import payer_rules_engine
from integrations.x12_client import x12_client
from models.schemas import (
    AppealRequest,
    AuthRequest,
    AuthRequestCreate,
    AuthRequestListResponse,
    AuthStatus,
    ClinicalEvidence,
    Condition,
    Coverage,
    DenialReason,
    HealthResponse,
    Medication,
    Patient,
    PayerDecision,
    Procedure,
    ServiceType,
    Urgency,
)

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown."""
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    logger.info(f"Environment: {settings.environment}")
    yield
    logger.info("Shutting down Prior Authorization Agent")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Enterprise Prior Authorization Agent for healthcare providers. "
        "Reads payer rules, matches against patient records, auto-submits "
        "prior auth requests, tracks approvals, and generates appeals."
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

orchestrator = PriorAuthOrchestrator()


# -- Health ------------------------------------------------------------------

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version=settings.app_version,
        database="connected",
        redis="connected",
    )


# -- Auth Requests -----------------------------------------------------------

@app.post("/auth-requests")
async def create_auth_request(request: AuthRequestCreate):
    """Submit a new prior authorization request."""
    try:
        # Build patient
        patient = Patient(
            first_name=request.patient_first_name,
            last_name=request.patient_last_name,
            date_of_birth=request.patient_date_of_birth,
            gender=request.patient_gender,
            mrn=request.patient_mrn,
        )
        await db.create_patient(patient)

        # Build coverage
        coverage = Coverage(
            payer_id=request.payer_id,
            payer_name=request.payer_name,
            member_id=request.member_id,
            group_number=request.group_number,
            plan_type=request.plan_type,
        )

        # Build diagnoses
        diagnoses = []
        for code in request.icd10_codes:
            diagnoses.append(Condition(
                icd10_code=code,
                description=f"Diagnosis {code}",
            ))

        # Build procedures
        procedures = []
        for code in request.cpt_codes:
            procedures.append(Procedure(
                cpt_code=code,
                description=f"Procedure {code}",
            ))

        # Build medications
        medications = []
        for name in request.medication_names:
            medications.append(Medication(name=name))

        # Create auth request
        auth_req = AuthRequest(
            patient=patient,
            coverage=coverage,
            service_type=request.service_type,
            urgency=request.urgency,
            requesting_provider_npi=request.requesting_provider_npi,
            requesting_provider_name=request.requesting_provider_name,
            diagnoses=diagnoses,
            procedures=procedures,
            medications=medications,
            clinical_notes=request.clinical_notes,
            status=AuthStatus.DRAFT,
        )
        await db.create_auth_request(auth_req)

        # Run agent analysis
        prompt = (
            f"Please review this prior authorization request:\n"
            f"- Patient: {patient.first_name} {patient.last_name}\n"
            f"- Payer: {request.payer_name}\n"
            f"- Service Type: {request.service_type.value}\n"
            f"- Urgency: {request.urgency.value}\n"
        )
        if request.icd10_codes:
            prompt += f"- Diagnoses: {', '.join(request.icd10_codes)}\n"
        if request.cpt_codes:
            prompt += f"- Procedures: {', '.join(request.cpt_codes)}\n"
        if request.medication_names:
            prompt += f"- Medications: {', '.join(request.medication_names)}\n"
        if request.clinical_notes:
            prompt += f"- Clinical Notes: {request.clinical_notes}\n"
        prompt += "\nEvaluate medical necessity and payer rule compliance."

        result = await orchestrator.run(prompt)

        await audit_trail.record(
            entity_type="auth_request",
            entity_id=auth_req.id,
            action="created",
            actor=request.analyst_id or "system",
            new_state={"status": "draft", "service_type": request.service_type.value},
        )

        return {
            "auth_request_id": auth_req.id,
            "status": "draft",
            "analysis": result["response"],
            "rounds": result["rounds"],
            "tool_use_log": result["tool_use_log"],
        }
    except Exception as e:
        logger.error(f"Auth request creation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/auth-requests")
async def list_auth_requests(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    urgency: Optional[str] = None,
    payer_id: Optional[str] = None,
):
    """List all prior auth requests with pagination and filtering."""
    items, total = await db.list_auth_requests(
        page=page, page_size=page_size, status=status, urgency=urgency, payer_id=payer_id
    )
    return AuthRequestListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(page * page_size) < total,
    )


@app.get("/auth-requests/{auth_id}")
async def get_auth_request_detail(auth_id: str):
    """Get detailed auth request with full timeline."""
    auth_req = await db.get_auth_request(auth_id)
    if auth_req is None:
        raise HTTPException(status_code=404, detail="Auth request not found")

    reviews = await db.get_reviews_for_auth(auth_id)
    appeals = await db.get_appeals_for_auth(auth_id)
    audit_entries = await audit_trail.get_trail("auth_request", auth_id)

    return {
        "auth_request": auth_req,
        "reviews": reviews,
        "appeals": appeals,
        "audit_trail": audit_entries,
    }


@app.post("/auth-requests/{auth_id}/submit")
async def submit_auth_request(auth_id: str):
    """Submit a prior auth request to the payer."""
    auth_req = await db.get_auth_request(auth_id)
    if auth_req is None:
        raise HTTPException(status_code=404, detail="Auth request not found")

    if auth_req.status not in (AuthStatus.DRAFT, AuthStatus.APPEAL):
        raise HTTPException(
            status_code=400,
            detail=f"Auth request cannot be submitted from status '{auth_req.status.value}'",
        )

    try:
        # Submit via X12 278
        submission_result = await x12_client.submit_prior_auth(auth_req)

        # Update status
        await db.update_auth_request(
            auth_id,
            status=AuthStatus.SUBMITTED,
            payer_reference_number=submission_result["payer_reference_number"],
            submitted_at=datetime.utcnow(),
        )

        # Track turnaround
        await turnaround_tracker.start_tracking(
            auth_request_id=auth_id,
            urgency=auth_req.urgency,
            payer_id=auth_req.coverage.payer_id,
            payer_name=auth_req.coverage.payer_name,
        )

        await audit_trail.record(
            entity_type="auth_request",
            entity_id=auth_id,
            action="submitted",
            actor="system",
            new_state={
                "status": "submitted",
                "payer_reference_number": submission_result["payer_reference_number"],
            },
        )

        return submission_result
    except Exception as e:
        logger.error(f"Submission error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/auth-requests/{auth_id}/status")
async def check_auth_status(auth_id: str):
    """Check payer response status for a submitted auth request."""
    auth_req = await db.get_auth_request(auth_id)
    if auth_req is None:
        raise HTTPException(status_code=404, detail="Auth request not found")

    if not auth_req.payer_reference_number:
        raise HTTPException(
            status_code=400,
            detail="Auth request has not been submitted yet",
        )

    status_result = await x12_client.check_status(auth_req.payer_reference_number)

    # Update auth request if decision received
    decision = status_result.get("decision")
    if decision and decision != PayerDecision.PENDING.value:
        update_fields: dict[str, Any] = {
            "payer_response_date": datetime.utcnow(),
        }
        if decision == PayerDecision.APPROVED.value:
            update_fields["status"] = AuthStatus.APPROVED
            update_fields["payer_decision"] = PayerDecision.APPROVED
        elif decision == PayerDecision.DENIED.value:
            update_fields["status"] = AuthStatus.DENIED
            update_fields["payer_decision"] = PayerDecision.DENIED
            denial_reasons = [DenialReason(r) for r in status_result.get("denial_reasons", [])]
            update_fields["denial_reasons"] = denial_reasons
        elif decision in (PayerDecision.MODIFIED.value, PayerDecision.PARTIAL.value):
            update_fields["status"] = AuthStatus.APPROVED
            update_fields["payer_decision"] = PayerDecision(decision)

        await db.update_auth_request(auth_id, **update_fields)
        await turnaround_tracker.resolve(auth_id)

    return status_result


@app.post("/auth-requests/{auth_id}/appeal")
async def generate_appeal(auth_id: str, request: AppealRequest):
    """Generate and submit an appeal for a denied auth request."""
    try:
        appeal = await appeal_generator.generate(
            auth_request_id=auth_id,
            additional_evidence=request.additional_evidence,
            additional_clinical_notes=request.additional_clinical_notes,
            analyst_id=request.analyst_id,
        )
        return {
            "appeal_id": appeal.id,
            "appeal_number": appeal.appeal_number,
            "letter_preview": appeal.full_letter[:1000],
            "cited_evidence": appeal.cited_evidence,
            "peer_reviewed_references": appeal.peer_reviewed_references,
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Appeal generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# -- Payer Rules -------------------------------------------------------------

@app.get("/payer-rules")
async def list_payer_rules():
    """List available payer rules."""
    return {"payers": payer_rules_engine.get_all_payers()}


@app.get("/payer-rules/{payer_id}")
async def get_payer_rules(payer_id: str):
    """Get rules for a specific payer."""
    rules = payer_rules_engine.get_payer_rules(payer_id)
    if not rules:
        raise HTTPException(status_code=404, detail=f"No rules found for payer '{payer_id}'")
    return {"payer_id": payer_id, "rules": rules}


# -- Turnaround Report ------------------------------------------------------

@app.get("/turnaround-report")
async def turnaround_report():
    """Get SLA compliance dashboard data."""
    return await turnaround_tracker.generate_report()


# -- Audit Trail -------------------------------------------------------------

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


# -- Agent Chat --------------------------------------------------------------

@app.post("/agent/chat")
async def agent_chat(body: dict[str, Any]):
    """Chat with the Prior Authorization agent."""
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
