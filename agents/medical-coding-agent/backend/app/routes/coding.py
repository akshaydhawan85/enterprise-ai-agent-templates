"""Auto-coding endpoints: submit document and receive code suggestions."""

from __future__ import annotations

import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import CurrentUser, get_current_user
from app.database import get_db
from app.models import (
    AssignedCode, CDIQuery as CDIQueryModel, CodeRole, CodeType,
    ComplianceResult, Encounter, EncounterStatus, AuditAction,
)
from app.schemas import CodingRequest, CodingResponse, DiagnosisResult, ProcedureResult, DRGResult
from app.services.agent import run_coding_agent
from app.services.audit_service import AuditService
from app.tools.extract_diagnoses import extract_diagnoses
from app.tools.extract_procedures import extract_procedures
from app.tools.assign_drg import assign_drg
from app.tools.calculate_reimbursement import calculate_reimbursement
from app.tools.query_cdi import query_cdi
from app.services.compliance_checker import get_compliance_checker

router = APIRouter(prefix="/coding", tags=["coding"])


@router.post("/auto-code", response_model=CodingResponse)
async def auto_code_encounter(
    body: CodingRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Submit an encounter for AI-powered auto-coding.

    Runs the full coding agent loop: NLP extraction, code assignment,
    DRG grouping, compliance checks, and CDI analysis.
    """
    start_ms = time.monotonic()

    result = await db.execute(
        select(Encounter).where(Encounter.id == body.encounter_id)
    )
    encounter = result.scalar_one_or_none()
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")

    if encounter.status == EncounterStatus.CODED and not body.force_recode:
        raise HTTPException(status_code=409, detail="Encounter already coded. Set force_recode=true to recode.")

    # Update status
    encounter.status = EncounterStatus.PROCESSING
    await db.flush()

    audit = AuditService(db)
    await audit.log(AuditAction.CODING_STARTED, encounter.id, user.user_id)

    try:
        enc_type = encounter.encounter_type.value

        # Step 1: Extract diagnoses
        dx_result = await extract_diagnoses(encounter.clinical_text, enc_type)
        diagnoses = dx_result["diagnoses"]

        # Step 2: Extract procedures
        proc_result = await extract_procedures(encounter.clinical_text, enc_type)
        procedures = proc_result["procedures"]

        # Step 3: Compliance checks
        proc_codes = [p["code"] for p in procedures]
        dx_codes = [d["code"] for d in diagnoses]
        checker = get_compliance_checker()
        compliance_issues = checker.check_all(
            procedure_codes=proc_codes,
            diagnosis_codes=dx_codes,
        )

        # Step 4: DRG (for inpatient)
        drg_result_data = None
        if enc_type == "inpatient" and diagnoses:
            principal = diagnoses[0]["code"]
            secondary = [d["code"] for d in diagnoses[1:]]
            drg_data = await assign_drg(principal, secondary, proc_codes)
            drg_result_data = DRGResult(
                drg_code=drg_data["drg_code"],
                description=drg_data["description"],
                mdc=drg_data["mdc"],
                relative_weight=drg_data["relative_weight"],
                geometric_mean_los=drg_data["geometric_mean_los"],
                arithmetic_mean_los=drg_data["arithmetic_mean_los"],
                is_surgical=drg_data["is_surgical"],
                cc_mcc_tier=drg_data["cc_mcc_tier"],
            )
            encounter.drg_code = drg_data["drg_code"]
            encounter.drg_weight = drg_data["relative_weight"]
            encounter.drg_description = drg_data["description"]

        # Step 5: CDI queries
        cdi_result = None
        if diagnoses:
            cdi_data = await query_cdi(
                diagnosis_codes=dx_codes,
                principal_diagnosis=diagnoses[0]["code"],
                procedure_codes=proc_codes,
            )
            # Save CDI queries to DB
            for q in cdi_data.get("generated_queries", []):
                cdi_model = CDIQueryModel(
                    encounter_id=encounter.id,
                    query_type=q["query_type"],
                    query_text=q["query_text"],
                    clinical_indicator=q.get("related_codes", [""])[0] if q.get("related_codes") else "",
                    priority=q["priority"],
                    impact_description=q.get("impact_description"),
                )
                db.add(cdi_model)

        # Step 6: Reimbursement
        reimb_data = await calculate_reimbursement(
            procedure_codes=proc_codes,
            drg_code=drg_result_data.drg_code if drg_result_data else None,
            encounter_type=enc_type,
        )

        # Save assigned codes to DB
        if body.force_recode:
            existing = await db.execute(
                select(AssignedCode).where(AssignedCode.encounter_id == encounter.id)
            )
            for code in existing.scalars().all():
                await db.delete(code)

        for i, dx in enumerate(diagnoses):
            code = AssignedCode(
                encounter_id=encounter.id,
                code=dx["code"],
                code_type=CodeType.ICD10_CM,
                role=CodeRole.PRINCIPAL_DX if i == 0 else CodeRole.SECONDARY_DX,
                description=dx["description"],
                sequence_number=i + 1,
                confidence=dx["confidence"],
                ai_suggested=True,
                poa_indicator=dx.get("poa_indicator"),
                supporting_text=dx.get("supporting_text", ""),
            )
            db.add(code)

        for i, proc in enumerate(procedures):
            code_type = CodeType.CPT if proc.get("code_type") == "CPT" else CodeType.HCPCS
            code = AssignedCode(
                encounter_id=encounter.id,
                code=proc["code"],
                code_type=code_type,
                role=CodeRole.PRINCIPAL_PROC if i == 0 else CodeRole.SECONDARY_PROC,
                description=proc["description"],
                sequence_number=i + 1,
                modifiers=proc.get("modifiers"),
                confidence=proc["confidence"],
                ai_suggested=True,
                supporting_text=proc.get("supporting_text", ""),
            )
            db.add(code)

        # Save compliance results
        for issue in compliance_issues:
            cr = ComplianceResult(
                encounter_id=encounter.id,
                check_type=issue.check_type,
                code1=issue.code1,
                code2=issue.code2,
                result=issue.result,
                description=issue.description,
                modifier_override=issue.modifier_override,
            )
            db.add(cr)

        # Update encounter
        overall_confidence = (
            sum(d["confidence"] for d in diagnoses) / len(diagnoses) if diagnoses else 0.0
        )
        encounter.ai_confidence = round(overall_confidence, 3)
        encounter.status = EncounterStatus.CODED
        encounter.estimated_reimbursement = reimb_data.get("estimated_total_payment")
        encounter.extracted_data = {
            "diagnoses_count": len(diagnoses),
            "procedures_count": len(procedures),
            "compliance_issues_count": len(compliance_issues),
        }

        await audit.log(AuditAction.CODING_COMPLETED, encounter.id, user.user_id, {
            "diagnoses": len(diagnoses), "procedures": len(procedures),
        })

        processing_time = int((time.monotonic() - start_ms) * 1000)

        return CodingResponse(
            encounter_id=encounter.id,
            diagnoses=[DiagnosisResult(
                code=d["code"], description=d["description"], confidence=d["confidence"],
                role=d["role"], poa_indicator=d.get("poa_indicator"),
                supporting_text=d.get("supporting_text"),
            ) for d in diagnoses],
            procedures=[ProcedureResult(
                code=p["code"], description=p["description"], code_type=p.get("code_type", "CPT"),
                confidence=p["confidence"], modifiers=p.get("modifiers", []),
                supporting_text=p.get("supporting_text"),
            ) for p in procedures],
            drg=drg_result_data,
            compliance_issues=[{
                "check_type": ci.check_type, "code1": ci.code1,
                "code2": ci.code2, "result": ci.result, "description": ci.description,
            } for ci in compliance_issues],
            overall_confidence=round(overall_confidence, 3),
            processing_time_ms=processing_time,
            reimbursement=None,
        )

    except Exception as e:
        encounter.status = EncounterStatus.UPLOADED
        raise HTTPException(status_code=500, detail=f"Coding failed: {str(e)}")


@router.post("/agent-code", response_model=dict)
async def agent_code_encounter(
    body: CodingRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    """Submit an encounter for full agent-loop coding via Bedrock Converse."""
    result = await db.execute(select(Encounter).where(Encounter.id == body.encounter_id))
    encounter = result.scalar_one_or_none()
    if not encounter:
        raise HTTPException(status_code=404, detail="Encounter not found")

    coding_result = await run_coding_agent(
        encounter_text=encounter.clinical_text,
        encounter_type=encounter.encounter_type.value,
    )

    return {
        "encounter_id": str(encounter.id),
        "diagnoses": coding_result.diagnoses,
        "procedures": coding_result.procedures,
        "drg": coding_result.drg,
        "compliance_issues": coding_result.compliance_issues,
        "cdi_queries": coding_result.cdi_queries,
        "reimbursement": coding_result.reimbursement,
        "overall_confidence": coding_result.overall_confidence,
        "processing_time_ms": coding_result.processing_time_ms,
        "tool_calls_made": coding_result.tool_calls_made,
        "agent_reasoning": coding_result.agent_reasoning,
    }
