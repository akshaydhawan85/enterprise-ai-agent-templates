"""
Tool definitions for the Insurance Claims AI agent.
8 tools callable by the Bedrock Converse orchestrator.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any

# ── Tool Specifications for Bedrock Converse ──────────────────

TOOL_DEFINITIONS = [
    {
        "toolSpec": {
            "name": "parse_claim_document",
            "description": (
                "Parse an uploaded claim document (accident report, medical record, police report, "
                "repair estimate, photo, etc.). Extracts text, classifies the document type, and "
                "identifies key fields like dates, amounts, medical codes, and parties involved."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "document_id": {
                            "type": "string",
                            "description": "UUID of the uploaded document to parse",
                        },
                        "claim_id": {
                            "type": "string",
                            "description": "UUID of the claim this document belongs to",
                        },
                    },
                    "required": ["document_id", "claim_id"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "verify_policy",
            "description": (
                "Verify policy coverage for a claim. Checks that the policy was active on the date "
                "of loss, identifies applicable coverage limits and deductibles, lists exclusions, "
                "and confirms the claim type is covered under the policy."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "policy_number": {
                            "type": "string",
                            "description": "Policy number to verify",
                        },
                        "claim_type": {
                            "type": "string",
                            "description": "Type of claim (e.g., auto_collision, bodily_injury)",
                        },
                        "date_of_loss": {
                            "type": "string",
                            "description": "Date of loss in YYYY-MM-DD format",
                        },
                        "estimated_amount": {
                            "type": "number",
                            "description": "Optional estimated claim amount for coverage adequacy check",
                        },
                    },
                    "required": ["policy_number", "claim_type", "date_of_loss"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "assess_damages",
            "description": (
                "Assess damages for a claim. Evaluates vehicle damage (repair vs total loss), "
                "property damage, bodily injury severity, and calculates pain & suffering. "
                "Returns a comprehensive damage estimate with confidence scores."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "claim_id": {
                            "type": "string",
                            "description": "UUID of the claim to assess",
                        },
                        "claim_type": {
                            "type": "string",
                            "description": "Type of claim",
                        },
                        "damage_areas": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Areas of vehicle damage (e.g., bumper_replacement, fender_damage)",
                        },
                        "vehicle_year": {"type": "integer"},
                        "vehicle_make": {"type": "string"},
                        "vehicle_model": {"type": "string"},
                        "actual_cash_value": {"type": "number"},
                        "injury_severity": {
                            "type": "integer",
                            "description": "1-5 scale: 1=minor, 5=catastrophic",
                        },
                        "medical_expenses": {"type": "number"},
                        "future_medical": {"type": "number"},
                        "lost_wages": {"type": "number"},
                        "property_repair_estimate": {"type": "number"},
                        "state": {"type": "string"},
                    },
                    "required": ["claim_id", "claim_type"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "detect_fraud",
            "description": (
                "Run comprehensive fraud detection on a claim. Evaluates 10 fraud indicators: "
                "timing anomalies, prior claims frequency, inconsistent statements, staged accidents, "
                "phantom injuries, inflated damages, provider mills, material misrepresentation, "
                "policy inception proximity, and geographic patterns. Returns individual scores and "
                "overall fraud risk assessment."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "claim_id": {
                            "type": "string",
                            "description": "UUID of the claim to analyze",
                        },
                        "claim_type": {"type": "string"},
                        "date_of_loss": {"type": "string"},
                        "date_reported": {"type": "string"},
                        "description": {"type": "string"},
                        "location": {"type": "string"},
                        "prior_claim_count": {"type": "integer"},
                        "injury_severity": {"type": "integer"},
                        "damage_severity": {"type": "integer"},
                        "estimated_amount": {"type": "number"},
                    },
                    "required": ["claim_id", "claim_type", "date_of_loss", "description"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "estimate_reserves",
            "description": (
                "Calculate reserves for a claim. Produces case reserves based on injury severity, "
                "IBNR (Incurred But Not Reported) factors, and loss development projections. "
                "Provides reserve adequacy rating and confidence level."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "claim_id": {
                            "type": "string",
                            "description": "UUID of the claim",
                        },
                        "claim_type": {"type": "string"},
                        "injury_severity": {
                            "type": "integer",
                            "description": "1-5 severity scale",
                        },
                        "medical_costs_to_date": {"type": "number"},
                        "lost_wages_to_date": {"type": "number"},
                        "property_damage": {"type": "number"},
                        "months_since_loss": {"type": "integer"},
                    },
                    "required": ["claim_id", "claim_type", "injury_severity"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "check_medical_codes",
            "description": (
                "Validate ICD-10 and CPT medical codes, classify injury severity, and estimate "
                "treatment costs. Identifies invalid codes, checks for billing anomalies, and "
                "provides a treatment plan estimate."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "codes": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of ICD-10 and/or CPT codes to validate",
                        },
                        "claim_id": {"type": "string"},
                    },
                    "required": ["codes"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "analyze_subrogation",
            "description": (
                "Analyze subrogation potential for a claim. Determines liability allocation based "
                "on accident type, applies state comparative negligence rules, and calculates "
                "third-party recovery potential."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "claim_id": {"type": "string"},
                        "claim_type": {"type": "string"},
                        "accident_type": {
                            "type": "string",
                            "description": "Type of accident (rear_end, t_bone, left_turn, etc.)",
                        },
                        "total_claim_amount": {"type": "number"},
                        "state": {"type": "string"},
                        "police_report_fault": {"type": "string"},
                        "third_party_name": {"type": "string"},
                        "third_party_insurer": {"type": "string"},
                        "third_party_policy_limit": {"type": "number"},
                        "deductible_paid": {"type": "number"},
                    },
                    "required": ["claim_id", "accident_type", "total_claim_amount", "state"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "generate_settlement",
            "description": (
                "Generate a settlement offer with itemized breakdown. Applies liability percentage, "
                "deductibles, coverage limits, and subrogation credits. Determines required "
                "authority level and checks compliance with state regulations."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "claim_id": {
                            "type": "string",
                            "description": "UUID of the claim",
                        },
                        "total_damages": {
                            "type": "number",
                            "description": "Total assessed damages",
                        },
                        "liability_pct": {
                            "type": "integer",
                            "description": "Percentage of liability (0-100)",
                        },
                        "deductible": {"type": "number"},
                        "coverage_limit": {"type": "number"},
                        "subrogation_credit": {"type": "number"},
                        "state": {"type": "string"},
                    },
                    "required": ["claim_id", "total_damages"],
                },
            },
        },
    },
]


# ── Tool Execution Dispatch ───────────────────────────────────


async def execute_tool(tool_name: str, tool_input: dict[str, Any], session) -> dict[str, Any]:
    """
    Execute a tool by name with the given input. Routes to the appropriate
    backend function and returns the result.
    """
    try:
        if tool_name == "parse_claim_document":
            return await _exec_parse_document(tool_input, session)
        elif tool_name == "verify_policy":
            return await _exec_verify_policy(tool_input, session)
        elif tool_name == "assess_damages":
            return await _exec_assess_damages(tool_input)
        elif tool_name == "detect_fraud":
            return await _exec_detect_fraud(tool_input)
        elif tool_name == "estimate_reserves":
            return await _exec_estimate_reserves(tool_input)
        elif tool_name == "check_medical_codes":
            return await _exec_check_medical_codes(tool_input)
        elif tool_name == "analyze_subrogation":
            return await _exec_analyze_subrogation(tool_input)
        elif tool_name == "generate_settlement":
            return await _exec_generate_settlement(tool_input)
        else:
            return {"error": f"Unknown tool: {tool_name}"}
    except Exception as e:
        return {"error": f"Tool execution failed: {str(e)}"}


# ── Individual Tool Implementations ───────────────────────────


async def _exec_parse_document(input_data: dict[str, Any], session) -> dict[str, Any]:
    from integrations.claims_db import get_documents_for_claim
    from integrations.document_parser import parse_document, summarize_document
    from models.schemas import DocumentType
    from uuid import UUID

    claim_id = UUID(input_data["claim_id"])
    document_id = UUID(input_data["document_id"])

    # Get documents for the claim
    docs = await get_documents_for_claim(session, claim_id)
    target_doc = None
    for doc in docs:
        if doc.id == document_id:
            target_doc = doc
            break

    if not target_doc:
        return {"error": f"Document {document_id} not found for claim {claim_id}"}

    # If already parsed, return existing data
    if target_doc.extracted_text and target_doc.extracted_data:
        return {
            "document_id": str(document_id),
            "document_type": target_doc.document_type,
            "extracted_text_preview": target_doc.extracted_text[:500],
            "extracted_data": target_doc.extracted_data,
            "classification": target_doc.classification,
            "status": "already_parsed",
        }

    # Return document metadata (actual parsing happens at upload time)
    return {
        "document_id": str(document_id),
        "file_name": target_doc.file_name,
        "document_type": target_doc.document_type,
        "file_size": target_doc.file_size,
        "mime_type": target_doc.mime_type,
        "extracted_text_preview": (target_doc.extracted_text or "")[:500],
        "extracted_data": target_doc.extracted_data or {},
        "classification": target_doc.classification or {},
        "status": "parsed" if target_doc.extracted_text else "pending_content",
    }


async def _exec_verify_policy(input_data: dict[str, Any], session) -> dict[str, Any]:
    from integrations.policy_lookup import verify_policy

    date_of_loss = date.fromisoformat(input_data["date_of_loss"])
    estimated = Decimal(str(input_data["estimated_amount"])) if "estimated_amount" in input_data else None

    result = await verify_policy(
        session,
        policy_number=input_data["policy_number"],
        claim_type=input_data["claim_type"],
        date_of_loss=date_of_loss,
        estimated_amount=estimated,
    )
    return result.to_dict()


async def _exec_assess_damages(input_data: dict[str, Any]) -> dict[str, Any]:
    from analysis.damage_assessor import assess_damages

    result = await assess_damages(
        claim_type=input_data["claim_type"],
        description=input_data.get("description", ""),
        damage_areas=input_data.get("damage_areas"),
        vehicle_year=input_data.get("vehicle_year", 2020),
        vehicle_make=input_data.get("vehicle_make", ""),
        vehicle_model=input_data.get("vehicle_model", ""),
        actual_cash_value=Decimal(str(input_data.get("actual_cash_value", 25000))),
        state=input_data.get("state", "CA"),
        property_repair_estimate=Decimal(str(input_data.get("property_repair_estimate", 0))),
        property_replacement_cost=Decimal(str(input_data.get("property_replacement_cost", 0))),
        contents_damage=Decimal(str(input_data.get("contents_damage", 0))),
        injury_severity=input_data.get("injury_severity", 1),
        medical_expenses=Decimal(str(input_data.get("medical_expenses", 0))),
        future_medical=Decimal(str(input_data.get("future_medical", 0))),
        lost_wages=Decimal(str(input_data.get("lost_wages", 0))),
        future_lost_wages=Decimal(str(input_data.get("future_lost_wages", 0))),
        permanent_impairment_pct=Decimal(str(input_data.get("permanent_impairment_pct", 0))),
        claimant_age=input_data.get("claimant_age", 35),
        ps_factors=input_data.get("pain_suffering_factors"),
    )
    return result


async def _exec_detect_fraud(input_data: dict[str, Any]) -> dict[str, Any]:
    from analysis.fraud_detector import detect_fraud

    date_of_loss = date.fromisoformat(input_data["date_of_loss"])
    date_reported_str = input_data.get("date_reported")
    if date_reported_str:
        try:
            date_reported = datetime.fromisoformat(date_reported_str)
        except ValueError:
            date_reported = datetime.fromisoformat(date_reported_str + "T00:00:00")
    else:
        date_reported = datetime.utcnow()

    result = await detect_fraud(
        claim_type=input_data["claim_type"],
        date_of_loss=date_of_loss,
        date_reported=date_reported,
        description=input_data["description"],
        location=input_data.get("location", ""),
        prior_claim_count=input_data.get("prior_claim_count", 0),
        injury_severity=input_data.get("injury_severity", 1),
        damage_severity=input_data.get("damage_severity", 1),
        estimated_amount=Decimal(str(input_data.get("estimated_amount", 0))),
        typical_range_low=Decimal(str(input_data.get("typical_range_low", 0))),
        typical_range_high=Decimal(str(input_data.get("typical_range_high", 0))),
    )
    return result.to_dict()


async def _exec_estimate_reserves(input_data: dict[str, Any]) -> dict[str, Any]:
    from analysis.reserve_estimator import estimate_reserves

    result = await estimate_reserves(
        claim_type=input_data["claim_type"],
        injury_severity=input_data.get("injury_severity", 1),
        medical_costs_to_date=Decimal(str(input_data.get("medical_costs_to_date", 0))),
        lost_wages_to_date=Decimal(str(input_data.get("lost_wages_to_date", 0))),
        property_damage=Decimal(str(input_data.get("property_damage", 0))),
        months_since_loss=input_data.get("months_since_loss", 0),
    )
    return result


async def _exec_check_medical_codes(input_data: dict[str, Any]) -> dict[str, Any]:
    from integrations.medical_codes import validate_codes, get_treatment_plan_estimate, classify_injury_severity

    codes = input_data["codes"]

    validation = validate_codes(codes)
    severity = classify_injury_severity(codes)

    # Get ICD-10 codes only for treatment plan
    icd_codes = [c for c in codes if not c.isdigit() or len(c) != 5]
    treatment_plan = get_treatment_plan_estimate(icd_codes) if icd_codes else {}

    return {
        "validation": validation,
        "severity_classification": severity,
        "treatment_plan": treatment_plan,
    }


async def _exec_analyze_subrogation(input_data: dict[str, Any]) -> dict[str, Any]:
    from analysis.subrogation import analyze_subrogation

    result = await analyze_subrogation(
        claim_type=input_data.get("claim_type", "auto_collision"),
        accident_type=input_data["accident_type"],
        total_claim_amount=Decimal(str(input_data["total_claim_amount"])),
        state=input_data.get("state", "CA"),
        police_report_fault=input_data.get("police_report_fault"),
        third_party_name=input_data.get("third_party_name"),
        third_party_insurer=input_data.get("third_party_insurer"),
        third_party_policy=input_data.get("third_party_policy"),
        third_party_policy_limit=Decimal(str(input_data.get("third_party_policy_limit", 100000))),
        deductible_paid=Decimal(str(input_data.get("deductible_paid", 0))),
    )
    return result


async def _exec_generate_settlement(input_data: dict[str, Any]) -> dict[str, Any]:
    from auth.adjudication_workflow import calculate_settlement_offer
    from compliance.regulatory import check_prompt_pay_compliance

    settlement = calculate_settlement_offer(
        total_damages=Decimal(str(input_data["total_damages"])),
        liability_pct=input_data.get("liability_pct", 100),
        deductible=Decimal(str(input_data.get("deductible", 0))),
        coverage_limit=Decimal(str(input_data.get("coverage_limit", 999999999))),
        subrogation_credit=Decimal(str(input_data.get("subrogation_credit", 0))),
    )

    # Add compliance check
    state = input_data.get("state", "CA")
    compliance = check_prompt_pay_compliance(
        state=state,
        date_reported=datetime.utcnow(),
    )

    settlement["compliance"] = compliance
    settlement["claim_id"] = input_data["claim_id"]

    return settlement


def get_tool_config() -> dict[str, Any]:
    """Return the toolConfig block for Bedrock Converse API."""
    return {
        "tools": TOOL_DEFINITIONS,
    }
