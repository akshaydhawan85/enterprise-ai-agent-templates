"""Tool: Analyze spend by category, vendor, business unit."""
from __future__ import annotations

from typing import Any

from app.services.spend_analyzer import (
    SpendItem,
    build_spend_cube,
    detect_maverick_spend,
    analyze_tail_spend,
    identify_savings_opportunities,
    calculate_spend_under_management,
)

TOOL_DEFINITION = {
    "name": "analyze_spend",
    "description": (
        "Analyze procurement spend data across multiple dimensions: category, vendor, "
        "business unit, geography. Detects maverick spend, tail spend, and identifies "
        "savings opportunities. Input is a list of spend transactions."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "transactions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "vendor_id": {"type": "string"},
                        "vendor_name": {"type": "string"},
                        "amount": {"type": "number"},
                        "category": {"type": "string"},
                        "business_unit": {"type": "string"},
                        "geography": {"type": "string"},
                        "is_contracted": {"type": "boolean"},
                        "is_preferred_vendor": {"type": "boolean"},
                        "fiscal_year": {"type": "integer"},
                        "fiscal_quarter": {"type": "integer"},
                    },
                    "required": ["vendor_name", "amount", "category"],
                },
                "description": "List of spend transactions",
            },
            "include_maverick": {"type": "boolean", "description": "Include maverick spend analysis (default true)"},
            "include_tail": {"type": "boolean", "description": "Include tail spend analysis (default true)"},
        },
        "required": ["transactions"],
    },
}


async def execute(params: dict[str, Any]) -> dict[str, Any]:
    """Execute spend analysis tool."""
    items = []
    for txn in params.get("transactions", []):
        items.append(SpendItem(
            vendor_id=txn.get("vendor_id", txn.get("vendor_name", "")),
            vendor_name=txn.get("vendor_name", ""),
            amount=txn.get("amount", 0.0),
            category=txn.get("category", "other"),
            business_unit=txn.get("business_unit", ""),
            geography=txn.get("geography", ""),
            is_contracted=txn.get("is_contracted", False),
            is_preferred_vendor=txn.get("is_preferred_vendor", False),
            fiscal_year=txn.get("fiscal_year", 0),
            fiscal_quarter=txn.get("fiscal_quarter", 0),
        ))

    cube = build_spend_cube(items)

    result: dict[str, Any] = {
        "total_spend": cube.total_spend,
        "spend_by_category": cube.by_category,
        "spend_by_vendor": cube.by_vendor,
        "spend_by_business_unit": cube.by_business_unit,
        "top_vendors": cube.top_vendors,
        "top_categories": cube.top_categories,
    }

    if params.get("include_maverick", True):
        maverick = detect_maverick_spend(items, cube.total_spend)
        result["maverick_spend"] = {
            "total": maverick.total_maverick,
            "pct": maverick.maverick_pct,
            "by_category": maverick.by_category,
            "recommendations": maverick.recommendations,
        }
    else:
        maverick = detect_maverick_spend([], 0)

    if params.get("include_tail", True):
        tail = analyze_tail_spend(items)
        result["tail_spend"] = {
            "total": tail.total_tail_spend,
            "pct": tail.tail_spend_pct,
            "vendor_count": tail.tail_vendor_count,
            "consolidation_opportunities": tail.consolidation_opportunities,
            "recommendations": tail.recommendations,
        }
    else:
        tail = analyze_tail_spend([])

    # Savings
    opportunities = identify_savings_opportunities(items, cube, maverick, tail)
    result["savings_opportunities"] = [
        {
            "type": o.opportunity_type,
            "description": o.description,
            "category": o.category,
            "estimated_savings": o.estimated_savings,
            "confidence": o.confidence,
            "effort": o.effort,
        }
        for o in opportunities[:10]
    ]
    result["total_potential_savings"] = round(sum(o.estimated_savings for o in opportunities), 2)

    # Spend under management
    sum_data = calculate_spend_under_management(items)
    result["spend_under_management"] = sum_data

    return result
