"""
Prior Authorization Agent — Tool Definitions and Dispatcher
8 tools in Bedrock toolSpec format with execute_tool dispatcher.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from typing import Any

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
    AuthRequest,
    AuthStatus,
    ClinicalEvidence,
    Condition,
    Coverage,
    DenialReason,
    Medication,
    Patient,
    PayerDecision,
    Procedure,
    Review,
    ServiceType,
    Urgency,
)


# -- Tool Specifications (Bedrock toolSpec format) ---------------------------

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "toolSpec": {
            "name": "get_patient_record",
            "description": (
                "Query FHIR R4 patient record including demographics, conditions (diagnoses), "
                "medications, procedures, and insurance coverage. Returns comprehensive patient data "
                "needed for prior authorization evaluation."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "patient_id": {
                            "type": "string",
                            "description": "Patient ID or MRN (e.g., PAT-001, MRN-2024-001)",
                        },
                    },
                    "required": ["patient_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "check_coverage",
            "description": (
                "Verify patient insurance coverage details including payer, plan, member ID, "
                "group number, coverage dates, and plan type. Essential for determining "
                "which payer rules apply."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "patient_id": {
                            "type": "string",
                            "description": "Patient ID to check coverage for",
                        },
                    },
                    "required": ["patient_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "match_payer_rules",
            "description": (
                "Match a prior authorization request against payer-specific medical necessity criteria. "
                "Checks step therapy requirements, quantity limits, age/gender restrictions, and "
                "required documentation. Returns pass/fail for each criterion."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "auth_request_id": {
                            "type": "string",
                            "description": "Auth request ID to match against payer rules",
                        },
                    },
                    "required": ["auth_request_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "check_step_therapy",
            "description": (
                "Verify step therapy requirements for a prior auth request. Checks whether "
                "the patient has tried and failed required prior medications/treatments "
                "before the requested service can be authorized."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "auth_request_id": {
                            "type": "string",
                            "description": "Auth request ID to check step therapy for",
                        },
                    },
                    "required": ["auth_request_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "assess_medical_necessity",
            "description": (
                "Assess medical necessity for a prior auth request using InterQual-style criteria, "
                "clinical guidelines (NCCN, ACR, ADA), and available clinical evidence. "
                "Returns a score (0-100), criteria met/not met, and recommendation."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "auth_request_id": {
                            "type": "string",
                            "description": "Auth request ID to assess medical necessity for",
                        },
                    },
                    "required": ["auth_request_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "submit_prior_auth",
            "description": (
                "Submit a prior authorization request to the payer via X12 278 EDI transaction. "
                "Returns the payer reference number and submission status. "
                "The request must be in draft or appeal status."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "auth_request_id": {
                            "type": "string",
                            "description": "Auth request ID to submit",
                        },
                    },
                    "required": ["auth_request_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "check_auth_status",
            "description": (
                "Check the payer response status for a submitted prior auth request. "
                "Returns the payer decision (approved, denied, pending, modified, partial), "
                "denial reasons if applicable, and authorization validity period."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "auth_request_id": {
                            "type": "string",
                            "description": "Auth request ID to check status for",
                        },
                    },
                    "required": ["auth_request_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "generate_appeal",
            "description": (
                "Generate an evidence-based appeal letter for a denied prior auth request. "
                "Cites clinical guidelines, peer-reviewed studies, and documented medical "
                "necessity arguments. Produces a formal appeal letter."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "auth_request_id": {
                            "type": "string",
                            "description": "Auth request ID to generate appeal for",
                        },
                        "additional_evidence": {
                            "type": "string",
                            "description": "Additional clinical evidence to include (optional)",
                        },
                        "additional_clinical_notes": {
                            "type": "string",
                            "description": "Additional clinical notes for the appeal (optional)",
                        },
                    },
                    "required": ["auth_request_id"],
                },
            },
        }
    },
]


# -- Tool Execution Dispatcher -----------------------------------------------

async def execute_tool(tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    """Execute a tool by name with the given input. Returns serializable result."""

    if tool_name == "get_patient_record":
        return await _get_patient_record(tool_input)
    elif tool_name == "check_coverage":
        return await _check_coverage(tool_input)
    elif tool_name == "match_payer_rules":
        return await _match_payer_rules(tool_input)
    elif tool_name == "check_step_therapy":
        return await _check_step_therapy(tool_input)
    elif tool_name == "assess_medical_necessity":
        return await _assess_medical_necessity(tool_input)
    elif tool_name == "submit_prior_auth":
        return await _submit_prior_auth(tool_input)
    elif tool_name == "check_auth_status":
        return await _check_auth_status(tool_input)
    elif tool_name == "generate_appeal":
        return await _generate_appeal(tool_input)
    else:
        return {"error": f"Unknown tool: {tool_name}"}


def _serialize(obj: Any) -> Any:
    """Recursively serialize Pydantic models and other objects to JSON-safe dicts."""
    if hasattr(obj, "model_dump"):
        return _serialize(obj.model_dump())
    elif isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_serialize(item) for item in obj]
    elif isinstance(obj, (datetime, date)):
        return obj.isoformat()
    elif isinstance(obj, uuid.UUID):
        return str(obj)
    elif hasattr(obj, "value"):  # Enum
        return obj.value
    return obj


# -- Tool Implementations ---------------------------------------------------

async def _get_patient_record(input: dict[str, Any]) -> dict[str, Any]:
    """Retrieve full patient record from FHIR."""
    fhir = FHIRClient()
    record = await fhir.get_full_record(input["patient_id"])

    if record is None:
        return {"error": f"Patient '{input['patient_id']}' not found"}

    return _serialize({
        "patient": record["patient"].model_dump(),
        "conditions": [c.model_dump() for c in record["conditions"]],
        "medications": [m.model_dump() for m in record["medications"]],
        "procedures": [p.model_dump() for p in record["procedures"]],
        "coverage": record["coverage"].model_dump() if record["coverage"] else None,
    })


async def _check_coverage(input: dict[str, Any]) -> dict[str, Any]:
    """Verify insurance coverage for a patient."""
    fhir = FHIRClient()
    coverage = await fhir.get_coverage(input["patient_id"])

    if coverage is None:
        return {"error": f"No coverage found for patient '{input['patient_id']}'"}

    return _serialize({
        "patient_id": input["patient_id"],
        "coverage": coverage.model_dump(),
        "active": True,
        "verification_date": datetime.utcnow().isoformat(),
    })


async def _match_payer_rules(input: dict[str, Any]) -> dict[str, Any]:
    """Match auth request against payer rules."""
    auth_req = await db.get_auth_request(input["auth_request_id"])
    if auth_req is None:
        return {"error": f"Auth request '{input['auth_request_id']}' not found"}

    result = await rule_matcher.match(auth_req)

    # Save result to auth request
    await db.update_auth_request(input["auth_request_id"], rule_match=result)

    return _serialize(result.model_dump())


async def _check_step_therapy(input: dict[str, Any]) -> dict[str, Any]:
    """Check step therapy compliance."""
    auth_req = await db.get_auth_request(input["auth_request_id"])
    if auth_req is None:
        return {"error": f"Auth request '{input['auth_request_id']}' not found"}

    # Run rule match to get step therapy result
    result = await rule_matcher.match(auth_req)

    if result.step_therapy:
        return _serialize(result.step_therapy.model_dump())
    else:
        return {
            "compliant": True,
            "notes": "No step therapy requirements found for this service/payer combination.",
        }


async def _assess_medical_necessity(input: dict[str, Any]) -> dict[str, Any]:
    """Assess medical necessity for an auth request."""
    auth_req = await db.get_auth_request(input["auth_request_id"])
    if auth_req is None:
        return {"error": f"Auth request '{input['auth_request_id']}' not found"}

    # Get payer rule for additional context
    payer_rule = None
    if auth_req.rule_match and auth_req.rule_match.matched_rule_id:
        payer_rule = payer_rules_engine.get_rule_by_id(auth_req.rule_match.matched_rule_id)

    result = await medical_necessity_engine.assess(auth_req, payer_rule)

    # Save to auth request
    await db.update_auth_request(input["auth_request_id"], medical_necessity=result)

    # Record review
    review = Review(
        auth_request_id=input["auth_request_id"],
        reviewer="agent",
        action=result.recommendation,
        reasoning=result.clinical_rationale,
        medical_necessity=result,
        confidence_score=result.score / 100.0,
    )
    await db.create_review(review)

    await audit_trail.record(
        entity_type="auth_request",
        entity_id=input["auth_request_id"],
        action="medical_necessity_assessed",
        actor="agent",
        new_state={
            "score": result.score,
            "recommendation": result.recommendation,
        },
    )

    return _serialize(result.model_dump())


async def _submit_prior_auth(input: dict[str, Any]) -> dict[str, Any]:
    """Submit a prior auth request to the payer."""
    auth_req = await db.get_auth_request(input["auth_request_id"])
    if auth_req is None:
        return {"error": f"Auth request '{input['auth_request_id']}' not found"}

    if auth_req.status not in (AuthStatus.DRAFT, AuthStatus.APPEAL):
        return {"error": f"Auth request cannot be submitted from status '{auth_req.status.value}'"}

    # Submit via X12 278
    submission_result = await x12_client.submit_prior_auth(auth_req)

    # Update auth request
    await db.update_auth_request(
        input["auth_request_id"],
        status=AuthStatus.SUBMITTED,
        payer_reference_number=submission_result["payer_reference_number"],
        submitted_at=datetime.utcnow(),
    )

    # Start turnaround tracking
    await turnaround_tracker.start_tracking(
        auth_request_id=input["auth_request_id"],
        urgency=auth_req.urgency,
        payer_id=auth_req.coverage.payer_id,
        payer_name=auth_req.coverage.payer_name,
    )

    await audit_trail.record(
        entity_type="auth_request",
        entity_id=input["auth_request_id"],
        action="submitted",
        actor="agent",
        new_state={
            "status": "submitted",
            "payer_reference_number": submission_result["payer_reference_number"],
        },
    )

    return _serialize(submission_result)


async def _check_auth_status(input: dict[str, Any]) -> dict[str, Any]:
    """Check payer response status for a submitted auth request."""
    auth_req = await db.get_auth_request(input["auth_request_id"])
    if auth_req is None:
        return {"error": f"Auth request '{input['auth_request_id']}' not found"}

    if not auth_req.payer_reference_number:
        return {"error": "Auth request has not been submitted yet (no payer reference number)"}

    status_result = await x12_client.check_status(auth_req.payer_reference_number)

    # Update auth request based on payer response
    decision_str = status_result.get("decision")
    if decision_str and decision_str != PayerDecision.PENDING.value:
        update_fields: dict[str, Any] = {
            "payer_response_date": datetime.utcnow(),
        }

        if decision_str == PayerDecision.APPROVED.value:
            update_fields["status"] = AuthStatus.APPROVED
            update_fields["payer_decision"] = PayerDecision.APPROVED
        elif decision_str == PayerDecision.DENIED.value:
            update_fields["status"] = AuthStatus.DENIED
            update_fields["payer_decision"] = PayerDecision.DENIED
            denial_reasons = [
                DenialReason(r) for r in status_result.get("denial_reasons", [])
            ]
            update_fields["denial_reasons"] = denial_reasons
        elif decision_str in (PayerDecision.MODIFIED.value, PayerDecision.PARTIAL.value):
            update_fields["status"] = AuthStatus.APPROVED
            update_fields["payer_decision"] = PayerDecision(decision_str)

        await db.update_auth_request(input["auth_request_id"], **update_fields)

        # Resolve turnaround tracking
        await turnaround_tracker.resolve(input["auth_request_id"])

        await audit_trail.record(
            entity_type="auth_request",
            entity_id=input["auth_request_id"],
            action="payer_response_received",
            actor="payer",
            new_state={
                "decision": decision_str,
                "denial_reasons": status_result.get("denial_reasons", []),
            },
        )

    return _serialize(status_result)


async def _generate_appeal(input: dict[str, Any]) -> dict[str, Any]:
    """Generate an appeal letter for a denied auth request."""
    try:
        appeal = await appeal_generator.generate(
            auth_request_id=input["auth_request_id"],
            additional_evidence=input.get("additional_evidence"),
            additional_clinical_notes=input.get("additional_clinical_notes"),
            analyst_id="agent",
        )

        return _serialize({
            "appeal_id": appeal.id,
            "auth_request_id": appeal.auth_request_id,
            "appeal_number": appeal.appeal_number,
            "denial_reasons": [r.value for r in appeal.denial_reasons],
            "cited_evidence_count": len(appeal.cited_evidence),
            "peer_reviewed_references_count": len(appeal.peer_reviewed_references),
            "letter_preview": appeal.full_letter[:800],
        })
    except ValueError as e:
        return {"error": str(e)}
