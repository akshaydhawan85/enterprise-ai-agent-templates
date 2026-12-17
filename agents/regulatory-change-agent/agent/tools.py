"""Tool definitions in Bedrock Converse toolSpec format and their execution handlers."""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from integrations import compliance_db as db
from integrations.regulatory_feed import search_regulatory_sources

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Bedrock Converse tool specifications
# ---------------------------------------------------------------------------

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "toolSpec": {
            "name": "search_regulations",
            "description": (
                "Search regulatory databases by jurisdiction, topic, date range, and authority. "
                "Returns a list of matching regulatory filings and notices."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Free-text search query (e.g. 'climate risk disclosure')",
                        },
                        "jurisdiction": {
                            "type": "string",
                            "enum": ["US", "UK", "EU", "SG", "AU", "HK", "GLOBAL"],
                            "description": "Filter by jurisdiction",
                        },
                        "authority": {
                            "type": "string",
                            "enum": ["SEC", "FCA", "ESMA", "MAS", "APRA", "HKMA", "OTHER"],
                            "description": "Filter by regulatory authority",
                        },
                        "date_from": {
                            "type": "string",
                            "description": "Start date in ISO format (YYYY-MM-DD)",
                        },
                        "date_to": {
                            "type": "string",
                            "description": "End date in ISO format (YYYY-MM-DD)",
                        },
                    },
                    "required": ["query"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "assess_impact",
            "description": (
                "Score the impact of a regulation on a specific business area. "
                "Produces a structured reasoning chain with evidence and confidence levels."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "regulation_id": {
                            "type": "string",
                            "description": "UUID of the regulation being assessed",
                        },
                        "business_area": {
                            "type": "string",
                            "description": "Business area being assessed (e.g. 'Wealth Management', 'Trading')",
                        },
                        "impact_score": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 5,
                            "description": "Impact severity score: 1=informational, 5=critical",
                        },
                        "reasoning_chain": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "step": {"type": "integer"},
                                    "description": {"type": "string"},
                                    "evidence": {"type": "string"},
                                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                                },
                                "required": ["step", "description", "confidence"],
                            },
                            "description": "Ordered reasoning steps with evidence and confidence",
                        },
                        "analyst": {
                            "type": "string",
                            "description": "Username of the analyst creating this assessment",
                        },
                    },
                    "required": ["regulation_id", "business_area", "impact_score", "reasoning_chain", "analyst"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "get_product_exposure",
            "description": (
                "Find which products and business lines are exposed to a specific regulatory topic. "
                "Returns a mapping of products to their exposure level."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "topic": {
                            "type": "string",
                            "description": "Regulatory topic (e.g. 'capital requirements', 'AML')",
                        },
                        "jurisdiction": {
                            "type": "string",
                            "enum": ["US", "UK", "EU", "SG", "AU", "HK", "GLOBAL"],
                            "description": "Jurisdiction to check exposure in",
                        },
                    },
                    "required": ["topic"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "create_action_item",
            "description": (
                "Create a compliance action item (task) with owner, deadline, and priority. "
                "Must be linked to an existing assessment."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "assessment_id": {
                            "type": "string",
                            "description": "UUID of the parent assessment",
                        },
                        "description": {
                            "type": "string",
                            "description": "Clear description of the compliance task",
                        },
                        "owner": {
                            "type": "string",
                            "description": "Role or person responsible (e.g. 'Head of Compliance — APAC')",
                        },
                        "deadline": {
                            "type": "string",
                            "description": "Task deadline in ISO format (YYYY-MM-DD)",
                        },
                        "priority": {
                            "type": "string",
                            "enum": ["critical", "high", "medium", "low"],
                            "description": "Task priority level",
                        },
                    },
                    "required": ["assessment_id", "description", "owner", "deadline", "priority"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "get_compliance_status",
            "description": (
                "Get a dashboard view of pending compliance actions grouped by jurisdiction. "
                "Shows totals, open items, overdue items, and critical items."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {},
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "get_regulatory_timeline",
            "description": (
                "Get upcoming regulatory effective dates and compliance deadlines. "
                "Helps prioritise action items based on urgency."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "days_ahead": {
                            "type": "integer",
                            "description": "Number of days to look ahead (default 180)",
                            "minimum": 1,
                            "maximum": 730,
                        },
                    },
                }
            },
        }
    },
]


def get_tool_config() -> dict[str, Any]:
    """Return the ``toolConfig`` block for the Bedrock Converse API call."""
    return {"tools": TOOL_SPECS}


# ---------------------------------------------------------------------------
# Product exposure lookup (in-memory reference data)
# ---------------------------------------------------------------------------

PRODUCT_EXPOSURE_MAP: dict[str, dict[str, list[dict[str, str]]]] = {
    "capital requirements": {
        "US": [
            {"product": "Commercial Lending", "exposure": "high", "reason": "Direct capital charge impact under Basel III.5 / SCB"},
            {"product": "Trading (Market Making)", "exposure": "high", "reason": "FRTB implementation affects trading book capital"},
            {"product": "Wealth Management", "exposure": "low", "reason": "Advisory business has minimal balance-sheet exposure"},
            {"product": "Custody", "exposure": "medium", "reason": "Operational risk capital for AUC"},
        ],
        "UK": [
            {"product": "Commercial Lending", "exposure": "high", "reason": "PRA PS9/24 Basel 3.1 implementation"},
            {"product": "Insurance", "exposure": "medium", "reason": "Solvency UK divergence from Solvency II"},
        ],
        "EU": [
            {"product": "Commercial Lending", "exposure": "high", "reason": "CRR3 / CRD6 implementation"},
            {"product": "Asset Management", "exposure": "medium", "reason": "AIFMD II liquidity tools"},
        ],
    },
    "AML": {
        "US": [
            {"product": "Payments", "exposure": "high", "reason": "FinCEN beneficial ownership requirements"},
            {"product": "Correspondent Banking", "exposure": "critical", "reason": "Enhanced due diligence requirements"},
            {"product": "Wealth Management", "exposure": "high", "reason": "CDD/EDD for high-net-worth clients"},
        ],
        "UK": [
            {"product": "Payments", "exposure": "high", "reason": "MLR 2017 amendments and FCA priorities"},
            {"product": "Trade Finance", "exposure": "high", "reason": "Sanctions screening complexity"},
        ],
    },
    "climate risk disclosure": {
        "US": [
            {"product": "Asset Management", "exposure": "high", "reason": "SEC climate disclosure rule (S7-10-22)"},
            {"product": "Commercial Lending", "exposure": "medium", "reason": "OCC climate risk management guidance"},
            {"product": "Insurance", "exposure": "medium", "reason": "NAIC climate risk disclosure requirements"},
        ],
        "EU": [
            {"product": "Asset Management", "exposure": "critical", "reason": "SFDR and EU Taxonomy alignment"},
            {"product": "Commercial Lending", "exposure": "high", "reason": "Pillar 3 ESG disclosures (EBA ITS)"},
        ],
    },
    "consumer protection": {
        "US": [
            {"product": "Retail Banking", "exposure": "high", "reason": "CFPB Section 1033 open banking"},
            {"product": "Wealth Management", "exposure": "medium", "reason": "Reg BI and fiduciary considerations"},
            {"product": "Credit Cards", "exposure": "high", "reason": "CFPB late-fee cap rulemaking"},
        ],
        "UK": [
            {"product": "Retail Banking", "exposure": "critical", "reason": "FCA Consumer Duty (PS22/9)"},
            {"product": "Insurance", "exposure": "high", "reason": "FCA Consumer Duty fair value assessments"},
        ],
    },
    "data privacy": {
        "GLOBAL": [
            {"product": "Retail Banking", "exposure": "high", "reason": "Cross-border data transfer requirements"},
            {"product": "Wealth Management", "exposure": "high", "reason": "Client data handling obligations"},
            {"product": "Payments", "exposure": "medium", "reason": "Transaction data retention rules"},
        ],
    },
}


# ---------------------------------------------------------------------------
# Tool execution dispatcher
# ---------------------------------------------------------------------------

async def execute_tool(
    tool_name: str,
    tool_input: dict[str, Any],
    session: AsyncSession,
) -> dict[str, Any]:
    """Execute a tool by name and return the result as a JSON-serialisable dict."""
    handler = _TOOL_HANDLERS.get(tool_name)
    if handler is None:
        return {"error": f"Unknown tool: {tool_name}"}
    try:
        return await handler(tool_input, session)
    except Exception as exc:
        logger.exception("Tool %s failed", tool_name)
        return {"error": f"Tool execution failed: {exc}"}


# ---- Individual handlers ----

async def _handle_search_regulations(
    inp: dict[str, Any], session: AsyncSession
) -> dict[str, Any]:
    query = inp["query"]
    jurisdiction = inp.get("jurisdiction")
    authority = inp.get("authority")
    date_from = _parse_date(inp.get("date_from"))
    date_to = _parse_date(inp.get("date_to"))

    # Search external feeds
    external_results = await search_regulatory_sources(
        query,
        authority=authority,
        jurisdiction=jurisdiction,
        date_from=date_from,
        date_to=date_to,
    )

    # Also search internal database
    db_results = await db.search_regulations(
        session,
        jurisdiction=jurisdiction,
        authority=authority,
        topic=query,
        date_from=date_from,
        date_to=date_to,
    )

    internal = [
        {
            "source": "internal_db",
            "id": str(r.id),
            "title": r.title,
            "authority": r.authority,
            "jurisdiction": r.jurisdiction,
            "effective_date": r.effective_date.isoformat() if r.effective_date else None,
            "summary": r.summary,
        }
        for r in db_results
    ]

    return {
        "query": query,
        "total_results": len(external_results) + len(internal),
        "external_results": external_results,
        "internal_results": internal,
    }


async def _handle_assess_impact(
    inp: dict[str, Any], session: AsyncSession
) -> dict[str, Any]:
    regulation_id = uuid.UUID(inp["regulation_id"])
    regulation = await db.get_regulation(session, regulation_id)
    if regulation is None:
        return {"error": f"Regulation {regulation_id} not found in database."}

    assessment = await db.create_assessment(
        session,
        regulation_id=regulation_id,
        business_area=inp["business_area"],
        impact_score=inp["impact_score"],
        reasoning_chain=inp["reasoning_chain"],
        created_by=inp.get("analyst", "agent"),
    )

    return {
        "assessment_id": str(assessment.id),
        "regulation_id": str(regulation_id),
        "business_area": inp["business_area"],
        "impact_score": inp["impact_score"],
        "status": assessment.status.value,
        "message": "Impact assessment created successfully.",
    }


async def _handle_get_product_exposure(
    inp: dict[str, Any], session: AsyncSession
) -> dict[str, Any]:
    topic = inp["topic"].lower()
    jurisdiction = inp.get("jurisdiction")

    results: list[dict[str, str]] = []

    # Try exact match first, then partial
    matched_topic: str | None = None
    for key in PRODUCT_EXPOSURE_MAP:
        if key in topic or topic in key:
            matched_topic = key
            break

    if matched_topic is None:
        return {
            "topic": inp["topic"],
            "jurisdiction": jurisdiction,
            "exposures": [],
            "message": f"No product exposure data found for topic '{inp['topic']}'. Consider refining the topic.",
        }

    topic_data = PRODUCT_EXPOSURE_MAP[matched_topic]

    if jurisdiction and jurisdiction in topic_data:
        results = topic_data[jurisdiction]
    elif "GLOBAL" in topic_data:
        results = topic_data["GLOBAL"]
    else:
        # Aggregate all jurisdictions
        for jur, products in topic_data.items():
            for prod in products:
                results.append({**prod, "jurisdiction": jur})

    return {
        "topic": matched_topic,
        "jurisdiction": jurisdiction,
        "exposures": results,
    }


async def _handle_create_action_item(
    inp: dict[str, Any], session: AsyncSession
) -> dict[str, Any]:
    assessment_id = uuid.UUID(inp["assessment_id"])
    assessment = await db.get_assessment(session, assessment_id)
    if assessment is None:
        return {"error": f"Assessment {assessment_id} not found."}

    deadline = _parse_date(inp["deadline"])
    if deadline is None:
        return {"error": "Invalid deadline format. Use YYYY-MM-DD."}

    item = await db.create_action_item(
        session,
        assessment_id=assessment_id,
        description=inp["description"],
        owner=inp["owner"],
        deadline=deadline,
        priority=inp["priority"],
    )

    return {
        "action_item_id": str(item.id),
        "assessment_id": str(assessment_id),
        "description": inp["description"],
        "owner": inp["owner"],
        "deadline": deadline.isoformat(),
        "priority": inp["priority"],
        "status": item.status.value,
        "message": "Action item created successfully.",
    }


async def _handle_get_compliance_status(
    inp: dict[str, Any], session: AsyncSession
) -> dict[str, Any]:
    status_data = await db.get_compliance_status_by_jurisdiction(session)
    return {
        "jurisdictions": status_data,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


async def _handle_get_regulatory_timeline(
    inp: dict[str, Any], session: AsyncSession
) -> dict[str, Any]:
    days = inp.get("days_ahead", 180)
    regulations = await db.get_regulatory_timeline(session, days_ahead=days)
    today = date.today()

    timeline = []
    for reg in regulations:
        days_until = (reg.effective_date - today).days if reg.effective_date else None
        timeline.append(
            {
                "regulation_id": str(reg.id),
                "title": reg.title,
                "authority": reg.authority,
                "jurisdiction": reg.jurisdiction,
                "effective_date": reg.effective_date.isoformat() if reg.effective_date else None,
                "days_until_effective": days_until,
            }
        )

    return {
        "days_ahead": days,
        "upcoming_regulations": timeline,
        "total": len(timeline),
    }


# ---- Helpers ----

def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


_TOOL_HANDLERS = {
    "search_regulations": _handle_search_regulations,
    "assess_impact": _handle_assess_impact,
    "get_product_exposure": _handle_get_product_exposure,
    "create_action_item": _handle_create_action_item,
    "get_compliance_status": _handle_get_compliance_status,
    "get_regulatory_timeline": _handle_get_regulatory_timeline,
}
