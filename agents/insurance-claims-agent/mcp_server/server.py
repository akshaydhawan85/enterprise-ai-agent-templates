"""
MCP (Model Context Protocol) server for Insurance Claims Agent.
Exposes 8 tools via MCP for integration with Claude Desktop and other MCP clients.
Proxies each tool to the backend analysis and integration modules.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

logger = logging.getLogger(__name__)

# ── MCP Server Instance ──────────────────────────────────────

server = Server("insurance-claims-agent")


# ── JSON Serialization Helper ─────────────────────────────────


def _serialize(obj: Any) -> str:
    def default(o):
        if isinstance(o, (Decimal, date, datetime)):
            return str(o)
        if hasattr(o, "to_dict"):
            return o.to_dict()
        return str(o)
    return json.dumps(obj, indent=2, default=default)


# ── Tool Definitions ──────────────────────────────────────────


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="parse_claim_document",
            description=(
                "Parse an uploaded claim document (accident report, medical record, "
                "police report, photo). Extract text, classify document type, extract key fields."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "file_name": {"type": "string", "description": "Name of the file to parse"},
                    "content_base64": {"type": "string", "description": "Base64-encoded file content"},
                    "mime_type": {"type": "string", "description": "MIME type of the file"},
                },
                "required": ["file_name"],
            },
        ),
        Tool(
            name="verify_policy",
            description=(
                "Check policy coverage, limits, deductibles, exclusions, and effective dates. "
                "Verify the policy was active on date of loss."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "policy_number": {"type": "string"},
                    "claim_type": {"type": "string"},
                    "date_of_loss": {"type": "string", "description": "YYYY-MM-DD"},
                    "estimated_amount": {"type": "number"},
                },
                "required": ["policy_number", "claim_type", "date_of_loss"],
            },
        ),
        Tool(
            name="assess_damages",
            description=(
                "Estimate damages: vehicle repair vs total loss, property damage, "
                "bodily injury severity, pain & suffering calculation."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "claim_type": {"type": "string"},
                    "description": {"type": "string"},
                    "damage_areas": {"type": "array", "items": {"type": "string"}},
                    "vehicle_year": {"type": "integer"},
                    "vehicle_make": {"type": "string"},
                    "vehicle_model": {"type": "string"},
                    "actual_cash_value": {"type": "number"},
                    "injury_severity": {"type": "integer", "description": "1-5 scale"},
                    "medical_expenses": {"type": "number"},
                    "future_medical": {"type": "number"},
                    "lost_wages": {"type": "number"},
                    "state": {"type": "string"},
                },
                "required": ["claim_type", "description"],
            },
        ),
        Tool(
            name="detect_fraud",
            description=(
                "Run 10 fraud indicators: timing anomalies, prior claims frequency, "
                "inconsistent statements, staged accidents, phantom injuries, inflated damages, "
                "provider mills, material misrepresentation, policy inception proximity, geographic patterns."
            ),
            inputSchema={
                "type": "object",
                "properties": {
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
                "required": ["claim_type", "date_of_loss", "description"],
            },
        ),
        Tool(
            name="estimate_reserves",
            description=(
                "Calculate case reserves, IBNR, and loss development projections. "
                "Uses severity-based models."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "claim_type": {"type": "string"},
                    "injury_severity": {"type": "integer", "description": "1-5"},
                    "medical_costs_to_date": {"type": "number"},
                    "lost_wages_to_date": {"type": "number"},
                    "property_damage": {"type": "number"},
                    "months_since_loss": {"type": "integer"},
                },
                "required": ["claim_type", "injury_severity"],
            },
        ),
        Tool(
            name="check_medical_codes",
            description=(
                "Validate ICD-10/CPT codes, classify injury severity, estimate treatment costs."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "codes": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["codes"],
            },
        ),
        Tool(
            name="analyze_subrogation",
            description=(
                "Determine liability, apply state comparative negligence rules, "
                "calculate third-party recovery potential."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "accident_type": {"type": "string", "description": "e.g., rear_end, t_bone, left_turn"},
                    "total_claim_amount": {"type": "number"},
                    "state": {"type": "string"},
                    "police_report_fault": {"type": "string"},
                    "third_party_name": {"type": "string"},
                    "third_party_insurer": {"type": "string"},
                    "third_party_policy_limit": {"type": "number"},
                    "deductible_paid": {"type": "number"},
                },
                "required": ["accident_type", "total_claim_amount", "state"],
            },
        ),
        Tool(
            name="generate_settlement",
            description=(
                "Generate settlement offer with itemized breakdown. Applies liability, "
                "deductibles, coverage limits, subrogation credits. Checks authority levels."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "total_damages": {"type": "number"},
                    "liability_pct": {"type": "integer"},
                    "deductible": {"type": "number"},
                    "coverage_limit": {"type": "number"},
                    "subrogation_credit": {"type": "number"},
                    "state": {"type": "string"},
                },
                "required": ["total_damages"],
            },
        ),
    ]


# ── Tool Execution ────────────────────────────────────────────


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    try:
        if name == "parse_claim_document":
            result = await _mcp_parse_document(arguments)
        elif name == "verify_policy":
            result = await _mcp_verify_policy(arguments)
        elif name == "assess_damages":
            result = await _mcp_assess_damages(arguments)
        elif name == "detect_fraud":
            result = await _mcp_detect_fraud(arguments)
        elif name == "estimate_reserves":
            result = await _mcp_estimate_reserves(arguments)
        elif name == "check_medical_codes":
            result = await _mcp_check_medical_codes(arguments)
        elif name == "analyze_subrogation":
            result = await _mcp_analyze_subrogation(arguments)
        elif name == "generate_settlement":
            result = await _mcp_generate_settlement(arguments)
        else:
            result = {"error": f"Unknown tool: {name}"}

        return [TextContent(type="text", text=_serialize(result))]

    except Exception as e:
        logger.error(f"MCP tool error ({name}): {e}")
        return [TextContent(type="text", text=_serialize({"error": str(e)}))]


# ── Tool Implementations ─────────────────────────────────────


async def _mcp_parse_document(args: dict[str, Any]) -> dict[str, Any]:
    from integrations.document_parser import parse_document
    import base64

    file_name = args["file_name"]
    content_b64 = args.get("content_base64", "")
    mime_type = args.get("mime_type")

    if content_b64:
        content = base64.b64decode(content_b64)
    else:
        content = b"[No content provided - document analysis based on metadata only]"

    return await parse_document(file_name, content, mime_type)


async def _mcp_verify_policy(args: dict[str, Any]) -> dict[str, Any]:
    from integrations.policy_lookup import (
        PolicyVerificationResult,
        CLAIM_TYPE_TO_COVERAGE,
        check_exclusion_applicability,
    )

    # In MCP mode without DB, return a simulated policy check
    policy_number = args["policy_number"]
    claim_type = args["claim_type"]
    date_of_loss = args["date_of_loss"]

    coverage_keys = CLAIM_TYPE_TO_COVERAGE.get(claim_type, [])

    return {
        "policy_number": policy_number,
        "claim_type": claim_type,
        "date_of_loss": date_of_loss,
        "applicable_coverage_types": coverage_keys,
        "note": "Policy verification via MCP — connect to database for full verification",
        "status": "requires_db_connection",
    }


async def _mcp_assess_damages(args: dict[str, Any]) -> dict[str, Any]:
    from analysis.damage_assessor import assess_damages

    return await assess_damages(
        claim_type=args["claim_type"],
        description=args.get("description", ""),
        damage_areas=args.get("damage_areas"),
        vehicle_year=args.get("vehicle_year", 2020),
        vehicle_make=args.get("vehicle_make", ""),
        vehicle_model=args.get("vehicle_model", ""),
        actual_cash_value=Decimal(str(args.get("actual_cash_value", 25000))),
        state=args.get("state", "CA"),
        injury_severity=args.get("injury_severity", 1),
        medical_expenses=Decimal(str(args.get("medical_expenses", 0))),
        future_medical=Decimal(str(args.get("future_medical", 0))),
        lost_wages=Decimal(str(args.get("lost_wages", 0))),
    )


async def _mcp_detect_fraud(args: dict[str, Any]) -> dict[str, Any]:
    from analysis.fraud_detector import detect_fraud

    dol = date.fromisoformat(args["date_of_loss"])
    dr_str = args.get("date_reported")
    if dr_str:
        try:
            dr = datetime.fromisoformat(dr_str)
        except ValueError:
            dr = datetime.fromisoformat(dr_str + "T00:00:00")
    else:
        dr = datetime.utcnow()

    result = await detect_fraud(
        claim_type=args["claim_type"],
        date_of_loss=dol,
        date_reported=dr,
        description=args["description"],
        location=args.get("location", ""),
        prior_claim_count=args.get("prior_claim_count", 0),
        injury_severity=args.get("injury_severity", 1),
        damage_severity=args.get("damage_severity", 1),
        estimated_amount=Decimal(str(args.get("estimated_amount", 0))),
    )
    return result.to_dict()


async def _mcp_estimate_reserves(args: dict[str, Any]) -> dict[str, Any]:
    from analysis.reserve_estimator import estimate_reserves

    return await estimate_reserves(
        claim_type=args["claim_type"],
        injury_severity=args.get("injury_severity", 1),
        medical_costs_to_date=Decimal(str(args.get("medical_costs_to_date", 0))),
        lost_wages_to_date=Decimal(str(args.get("lost_wages_to_date", 0))),
        property_damage=Decimal(str(args.get("property_damage", 0))),
        months_since_loss=args.get("months_since_loss", 0),
    )


async def _mcp_check_medical_codes(args: dict[str, Any]) -> dict[str, Any]:
    from integrations.medical_codes import validate_codes, classify_injury_severity, get_treatment_plan_estimate

    codes = args["codes"]
    validation = validate_codes(codes)
    severity = classify_injury_severity(codes)
    icd_codes = [c for c in codes if not c.isdigit() or len(c) != 5]
    treatment_plan = get_treatment_plan_estimate(icd_codes) if icd_codes else {}

    return {
        "validation": validation,
        "severity_classification": severity,
        "treatment_plan": treatment_plan,
    }


async def _mcp_analyze_subrogation(args: dict[str, Any]) -> dict[str, Any]:
    from analysis.subrogation import analyze_subrogation

    return await analyze_subrogation(
        claim_type=args.get("claim_type", "auto_collision"),
        accident_type=args["accident_type"],
        total_claim_amount=Decimal(str(args["total_claim_amount"])),
        state=args.get("state", "CA"),
        police_report_fault=args.get("police_report_fault"),
        third_party_name=args.get("third_party_name"),
        third_party_insurer=args.get("third_party_insurer"),
        third_party_policy_limit=Decimal(str(args.get("third_party_policy_limit", 100000))),
        deductible_paid=Decimal(str(args.get("deductible_paid", 0))),
    )


async def _mcp_generate_settlement(args: dict[str, Any]) -> dict[str, Any]:
    from auth.adjudication_workflow import calculate_settlement_offer

    return calculate_settlement_offer(
        total_damages=Decimal(str(args["total_damages"])),
        liability_pct=args.get("liability_pct", 100),
        deductible=Decimal(str(args.get("deductible", 0))),
        coverage_limit=Decimal(str(args.get("coverage_limit", 999999999))),
        subrogation_credit=Decimal(str(args.get("subrogation_credit", 0))),
    )


# ── Entry Point ───────────────────────────────────────────────


async def main():
    """Run the MCP server via stdio transport."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
