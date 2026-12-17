"""
KYC/AML Agent — Tool Definitions and Dispatcher
8 tools in Bedrock toolSpec format with execute_tool dispatcher.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from typing import Any

from auth.audit_trail import audit_trail
from auth.case_workflow import case_workflow
from config import settings
from integrations.adverse_media import AdverseMediaClient
from integrations.pep_database import PEPClient
from integrations.sanctions import SanctionsClient
from integrations.screening_db import db
from integrations.transaction_monitor import TransactionMonitor
from models.schemas import (
    Alert,
    AlertStatus,
    Customer,
    RiskLevel,
    Screening,
    ScreeningResult,
    ScreeningStatus,
)
from risk.sar_generator import sar_generator
from risk.scoring import risk_engine


# ── Tool Specifications (Bedrock toolSpec format) ───────────────────────────

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "toolSpec": {
            "name": "screen_customer",
            "description": (
                "Run a full KYC screening on a customer. This performs sanctions checks "
                "(OFAC SDN, EU, UN), PEP database search, adverse media scan, transaction "
                "analysis, and risk scoring. Returns a comprehensive screening result."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "full_name": {
                            "type": "string",
                            "description": "Customer's full legal name",
                        },
                        "date_of_birth": {
                            "type": "string",
                            "description": "Date of birth in YYYY-MM-DD format (optional)",
                        },
                        "nationality": {
                            "type": "string",
                            "description": "ISO 3166-1 alpha-2 country code (optional)",
                        },
                        "country_of_residence": {
                            "type": "string",
                            "description": "ISO 3166-1 alpha-2 country code (optional)",
                        },
                        "industry": {
                            "type": "string",
                            "description": "Customer's industry (optional)",
                        },
                        "business_type": {
                            "type": "string",
                            "description": "Type of business (optional)",
                        },
                    },
                    "required": ["full_name"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "check_sanctions",
            "description": (
                "Search OFAC SDN, EU, and UN sanctions lists for a given name. "
                "Returns all matches above the configured threshold with confidence scores, "
                "list type, programs, and aliases."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name to search against sanctions lists",
                        },
                        "country": {
                            "type": "string",
                            "description": "ISO 3166-1 alpha-2 country code to narrow search (optional)",
                        },
                    },
                    "required": ["name"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "check_pep",
            "description": (
                "Search the Politically Exposed Persons (PEP) database. "
                "Returns matches including position, country, level, status, "
                "associates, and family members."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name to search in PEP database",
                        },
                        "country": {
                            "type": "string",
                            "description": "ISO 3166-1 alpha-2 country code (optional)",
                        },
                        "include_associates": {
                            "type": "boolean",
                            "description": "Whether to check associates (default: true)",
                        },
                        "include_family": {
                            "type": "boolean",
                            "description": "Whether to check family members (default: true)",
                        },
                    },
                    "required": ["name"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "search_adverse_media",
            "description": (
                "Search for adverse media coverage about a person or entity. "
                "Returns relevant news articles with categories (fraud, corruption, "
                "money laundering, sanctions evasion, etc.), sentiment scores, and sources."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name to search in adverse media",
                        },
                        "categories": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Filter by categories (optional)",
                        },
                        "max_results": {
                            "type": "integer",
                            "description": "Maximum number of results (default: 20)",
                        },
                    },
                    "required": ["name"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "analyze_transactions",
            "description": (
                "Analyze transaction patterns for a customer. Detects structuring, "
                "velocity anomalies, high-risk geography transactions, layering, "
                "and other suspicious patterns."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "customer_id": {
                            "type": "string",
                            "description": "Customer ID for transaction analysis",
                        },
                        "risk_profile": {
                            "type": "string",
                            "description": "Expected risk profile: normal, suspicious, structuring, high_risk (default: normal)",
                            "enum": ["normal", "suspicious", "structuring", "high_risk"],
                        },
                        "period_days": {
                            "type": "integer",
                            "description": "Analysis period in days (default: 90)",
                        },
                    },
                    "required": ["customer_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "calculate_risk_score",
            "description": (
                "Calculate a comprehensive weighted risk score (0-100) for a customer "
                "based on sanctions matches, PEP status, adverse media, transaction "
                "patterns, geography, and industry risk. Returns a full breakdown."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "customer_id": {
                            "type": "string",
                            "description": "Customer ID to score",
                        },
                        "screening_id": {
                            "type": "string",
                            "description": "Screening ID with results to use for scoring",
                        },
                    },
                    "required": ["customer_id", "screening_id"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "create_case",
            "description": (
                "Open an investigation case for a customer with evidence from "
                "screening results. Cases follow a workflow: new -> investigating -> "
                "escalated -> resolved/sar_filed."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "customer_id": {
                            "type": "string",
                            "description": "Customer ID",
                        },
                        "customer_name": {
                            "type": "string",
                            "description": "Customer full name",
                        },
                        "risk_level": {
                            "type": "string",
                            "description": "Risk level: low, medium, high, critical",
                            "enum": ["low", "medium", "high", "critical"],
                        },
                        "summary": {
                            "type": "string",
                            "description": "Case summary describing the reason for investigation",
                        },
                        "screening_ids": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Related screening IDs (optional)",
                        },
                        "alert_ids": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Related alert IDs (optional)",
                        },
                    },
                    "required": ["customer_id", "customer_name", "risk_level", "summary"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "generate_sar",
            "description": (
                "Generate a FinCEN Suspicious Activity Report (SAR) for a case. "
                "Produces a structured narrative with Who/What/When/Where/Why/How "
                "sections based on screening evidence."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "case_id": {
                            "type": "string",
                            "description": "Case ID to generate SAR for",
                        },
                        "filing_type": {
                            "type": "string",
                            "description": "Filing type: initial, continuing, joint (default: initial)",
                            "enum": ["initial", "continuing", "joint"],
                        },
                        "amount_involved": {
                            "type": "number",
                            "description": "Total amount involved in suspicious activity (optional)",
                        },
                        "activity_start_date": {
                            "type": "string",
                            "description": "Activity start date YYYY-MM-DD (optional)",
                        },
                        "activity_end_date": {
                            "type": "string",
                            "description": "Activity end date YYYY-MM-DD (optional)",
                        },
                        "suspicious_activity_types": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "FinCEN activity categories (optional)",
                        },
                    },
                    "required": ["case_id"],
                },
            },
        }
    },
]


# ── Tool Execution Dispatcher ───────────────────────────────────────────────

async def execute_tool(tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    """Execute a tool by name with the given input. Returns serializable result."""

    if tool_name == "screen_customer":
        return await _screen_customer(tool_input)
    elif tool_name == "check_sanctions":
        return await _check_sanctions(tool_input)
    elif tool_name == "check_pep":
        return await _check_pep(tool_input)
    elif tool_name == "search_adverse_media":
        return await _search_adverse_media(tool_input)
    elif tool_name == "analyze_transactions":
        return await _analyze_transactions(tool_input)
    elif tool_name == "calculate_risk_score":
        return await _calculate_risk_score(tool_input)
    elif tool_name == "create_case":
        return await _create_case(tool_input)
    elif tool_name == "generate_sar":
        return await _generate_sar(tool_input)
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


# ── Tool Implementations ────────────────────────────────────────────────────

async def _screen_customer(input: dict[str, Any]) -> dict[str, Any]:
    """Run full KYC screening pipeline."""
    # Create customer
    dob = None
    if input.get("date_of_birth"):
        dob = date.fromisoformat(input["date_of_birth"])

    customer = Customer(
        full_name=input["full_name"],
        date_of_birth=dob,
        nationality=input.get("nationality"),
        country_of_residence=input.get("country_of_residence"),
        industry=input.get("industry"),
        business_type=input.get("business_type"),
    )
    await db.create_customer(customer)

    # Create screening record
    screening = Screening(customer=customer, status=ScreeningStatus.IN_PROGRESS)
    await db.create_screening(screening)

    await audit_trail.record(
        entity_type="screening",
        entity_id=screening.id,
        action="created",
        actor="agent",
        new_state={"status": "in_progress", "customer_name": customer.full_name},
    )

    # Run all checks
    sanctions_client = SanctionsClient(threshold=settings.sanctions_match_threshold)
    pep_client = PEPClient(threshold=settings.pep_match_threshold)
    media_client = AdverseMediaClient(relevance_threshold=settings.adverse_media_relevance_threshold)
    txn_monitor = TransactionMonitor()

    sanctions_matches = await sanctions_client.search_all(
        customer.full_name, customer.nationality
    )
    pep_matches = await pep_client.search(
        customer.full_name, customer.nationality
    )
    media_hits = await media_client.search(customer.full_name)

    # Determine risk profile for transactions based on other findings
    risk_profile = "normal"
    if sanctions_matches:
        risk_profile = "high_risk"
    elif pep_matches:
        risk_profile = "suspicious"

    txn_analysis = await txn_monitor.analyze(
        customer.id, risk_profile=risk_profile
    )

    # Calculate risk score
    risk_breakdown = await risk_engine.calculate(
        customer=customer,
        sanctions_matches=sanctions_matches,
        pep_matches=pep_matches,
        adverse_media_hits=media_hits,
        transaction_pattern=txn_analysis,
    )

    # Save screening result
    result = ScreeningResult(
        screening_id=screening.id,
        customer=customer,
        status=ScreeningStatus.COMPLETED,
        sanctions_matches=sanctions_matches,
        pep_matches=pep_matches,
        adverse_media_hits=media_hits,
        transaction_analysis=txn_analysis,
        risk_breakdown=risk_breakdown,
        completed_at=datetime.utcnow(),
    )
    await db.save_screening_result(result)

    # Update screening status
    await db.update_screening(
        screening.id,
        status=ScreeningStatus.COMPLETED,
        risk_level=risk_breakdown.risk_level,
        risk_score=risk_breakdown.overall_score,
    )

    # Auto-generate alerts for high/critical risk
    alerts_created = []
    if risk_breakdown.overall_score >= settings.high_risk_score_threshold:
        alert_type = "high_risk_score"
        if sanctions_matches:
            alert_type = "sanctions_match"
        elif pep_matches:
            alert_type = "pep_match"

        alert = Alert(
            screening_id=screening.id,
            customer_id=customer.id,
            customer_name=customer.full_name,
            risk_level=risk_breakdown.risk_level,
            risk_score=risk_breakdown.overall_score,
            alert_type=alert_type,
            summary=f"KYC screening flagged {risk_breakdown.risk_level.value.upper()} risk "
                    f"(score: {risk_breakdown.overall_score}/100) for {customer.full_name}. "
                    f"{risk_breakdown.recommended_action}",
        )
        await db.create_alert(alert)
        alerts_created.append(alert.id)

        await audit_trail.record(
            entity_type="alert",
            entity_id=alert.id,
            action="created",
            actor="agent",
            new_state={"risk_level": alert.risk_level.value, "alert_type": alert_type},
        )

    await audit_trail.record(
        entity_type="screening",
        entity_id=screening.id,
        action="completed",
        actor="agent",
        new_state={
            "status": "completed",
            "risk_score": risk_breakdown.overall_score,
            "risk_level": risk_breakdown.risk_level.value,
        },
    )

    return _serialize({
        "screening_id": screening.id,
        "customer_id": customer.id,
        "customer_name": customer.full_name,
        "status": "completed",
        "risk_score": risk_breakdown.overall_score,
        "risk_level": risk_breakdown.risk_level.value,
        "sanctions_matches": len(sanctions_matches),
        "pep_matches": len(pep_matches),
        "adverse_media_hits": len(media_hits),
        "transaction_flags": [f.value for f in txn_analysis.flags],
        "recommended_action": risk_breakdown.recommended_action,
        "alerts_created": alerts_created,
        "risk_factors": risk_breakdown.factors[:10],
    })


async def _check_sanctions(input: dict[str, Any]) -> dict[str, Any]:
    """Search all sanctions lists."""
    client = SanctionsClient(threshold=settings.sanctions_match_threshold)
    matches = await client.search_all(input["name"], input.get("country"))

    return _serialize({
        "query_name": input["name"],
        "total_matches": len(matches),
        "matches": [m.model_dump() for m in matches],
    })


async def _check_pep(input: dict[str, Any]) -> dict[str, Any]:
    """Search PEP database."""
    client = PEPClient(threshold=settings.pep_match_threshold)
    matches = await client.search(
        name=input["name"],
        country=input.get("country"),
        include_associates=input.get("include_associates", True),
        include_family=input.get("include_family", True),
    )

    return _serialize({
        "query_name": input["name"],
        "total_matches": len(matches),
        "matches": [m.model_dump() for m in matches],
    })


async def _search_adverse_media(input: dict[str, Any]) -> dict[str, Any]:
    """Search adverse media."""
    client = AdverseMediaClient(relevance_threshold=settings.adverse_media_relevance_threshold)
    hits = await client.search(
        name=input["name"],
        categories=input.get("categories"),
        max_results=input.get("max_results", 20),
    )

    return _serialize({
        "query_name": input["name"],
        "total_hits": len(hits),
        "hits": [h.model_dump() for h in hits],
    })


async def _analyze_transactions(input: dict[str, Any]) -> dict[str, Any]:
    """Analyze transaction patterns."""
    monitor = TransactionMonitor()
    pattern = await monitor.analyze(
        customer_id=input["customer_id"],
        risk_profile=input.get("risk_profile", "normal"),
        period_days=input.get("period_days", 90),
    )

    return _serialize(pattern.model_dump())


async def _calculate_risk_score(input: dict[str, Any]) -> dict[str, Any]:
    """Calculate risk score from screening results."""
    customer = await db.get_customer(input["customer_id"])
    if customer is None:
        return {"error": f"Customer '{input['customer_id']}' not found"}

    result = await db.get_screening_result(input["screening_id"])
    if result is None:
        return {"error": f"Screening '{input['screening_id']}' not found"}

    breakdown = await risk_engine.calculate(
        customer=customer,
        sanctions_matches=result.sanctions_matches,
        pep_matches=result.pep_matches,
        adverse_media_hits=result.adverse_media_hits,
        transaction_pattern=result.transaction_analysis,
    )

    return _serialize(breakdown.model_dump())


async def _create_case(input: dict[str, Any]) -> dict[str, Any]:
    """Create an investigation case."""
    risk_level = RiskLevel(input["risk_level"])

    case = await case_workflow.create_case(
        customer_id=input["customer_id"],
        customer_name=input["customer_name"],
        risk_level=risk_level,
        summary=input["summary"],
        alert_ids=input.get("alert_ids"),
        screening_ids=input.get("screening_ids"),
        actor="agent",
    )

    return _serialize({
        "case_id": case.id,
        "customer_id": case.customer_id,
        "status": case.status.value,
        "risk_level": case.risk_level.value,
        "summary": case.summary,
    })


async def _generate_sar(input: dict[str, Any]) -> dict[str, Any]:
    """Generate a SAR."""
    activity_start = None
    if input.get("activity_start_date"):
        activity_start = date.fromisoformat(input["activity_start_date"])
    activity_end = None
    if input.get("activity_end_date"):
        activity_end = date.fromisoformat(input["activity_end_date"])

    sar = await sar_generator.generate(
        case_id=input["case_id"],
        filing_type=input.get("filing_type", "initial"),
        analyst_id="agent",
        amount_involved=input.get("amount_involved"),
        activity_start_date=activity_start,
        activity_end_date=activity_end,
        suspicious_activity_types=input.get("suspicious_activity_types"),
    )

    return _serialize({
        "sar_id": sar.id,
        "case_id": sar.case_id,
        "status": sar.status.value,
        "filing_type": sar.filing_type,
        "amount_involved": sar.amount_involved,
        "suspicious_activity_types": sar.suspicious_activity_types,
        "narrative_preview": sar.narrative.full_narrative[:500] if sar.narrative else None,
    })
