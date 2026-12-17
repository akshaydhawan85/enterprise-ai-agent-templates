"""Tool: Recommend order consolidation and timing optimization."""
from __future__ import annotations

from typing import Any

from app.services.po_optimizer import (
    POItem,
    VolumeBreak,
    optimize_orders,
    optimize_payment_terms,
    optimize_volume_discounts,
    analyze_split_award,
)

TOOL_DEFINITION = {
    "name": "optimize_order",
    "description": (
        "Analyze purchase orders for optimization opportunities: consolidation, "
        "blanket orders, payment term discounts, volume discounts, and timing. "
        "Also supports split award analysis for risk vs. savings tradeoff."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "orders": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "po_id": {"type": "string"},
                        "vendor_id": {"type": "string"},
                        "vendor_name": {"type": "string"},
                        "category": {"type": "string"},
                        "total_amount": {"type": "number"},
                        "payment_terms": {"type": "string"},
                        "business_unit": {"type": "string"},
                    },
                    "required": ["vendor_name", "total_amount"],
                },
                "description": "List of purchase orders to analyze",
            },
            "payment_vendors": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "vendor_name": {"type": "string"},
                        "discount_pct": {"type": "number"},
                        "discount_days": {"type": "integer"},
                        "full_term_days": {"type": "integer"},
                        "annual_spend": {"type": "number"},
                    },
                },
                "description": "Vendors with early payment discount terms",
            },
            "cost_of_capital": {"type": "number", "description": "Company cost of capital (%, default 8)"},
            "split_award": {
                "type": "object",
                "properties": {
                    "total_volume": {"type": "number"},
                    "vendors": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "unit_price": {"type": "number"},
                                "quality_score": {"type": "number"},
                                "risk_score": {"type": "number"},
                            },
                        },
                    },
                    "risk_tolerance": {"type": "string", "enum": ["low", "medium", "high"]},
                },
                "description": "Split award analysis parameters",
            },
        },
        "required": [],
    },
}


async def execute(params: dict[str, Any]) -> dict[str, Any]:
    """Execute order optimization tool."""
    result: dict[str, Any] = {}

    # PO optimization
    if params.get("orders"):
        po_items = []
        for o in params["orders"]:
            po_items.append(POItem(
                po_id=o.get("po_id", ""),
                vendor_id=o.get("vendor_id", o.get("vendor_name", "")),
                vendor_name=o.get("vendor_name", ""),
                category=o.get("category", "other"),
                items=[],
                total_amount=o.get("total_amount", 0.0),
                payment_terms=o.get("payment_terms", "net 30"),
                business_unit=o.get("business_unit", ""),
            ))

        optimization = optimize_orders(po_items)
        result["consolidation"] = [
            {
                "vendor": c.vendor_name,
                "po_count": len(c.po_ids),
                "current_total": c.current_total,
                "consolidated_total": c.consolidated_total,
                "savings": c.estimated_savings,
                "rationale": c.rationale,
            }
            for c in optimization.consolidation_opportunities
        ]
        result["blanket_orders"] = [
            {
                "vendor": b.vendor_name,
                "category": b.category,
                "annual_spend": b.annual_spend,
                "frequency": b.order_frequency,
                "savings": b.estimated_savings,
                "rationale": b.rationale,
            }
            for b in optimization.blanket_recommendations
        ]
        result["timing"] = optimization.timing_recommendations
        result["total_savings"] = optimization.total_estimated_savings
        result["summary"] = optimization.summary

    # Payment term optimization
    if params.get("payment_vendors"):
        payment_opts = optimize_payment_terms(
            params["payment_vendors"],
            cost_of_capital=params.get("cost_of_capital", 8.0),
        )
        result["payment_optimizations"] = [
            {
                "vendor": p.vendor_name,
                "terms": p.discount_terms,
                "annualized_rate": p.annualized_rate,
                "annual_savings": p.annual_discount_value,
                "recommendation": p.recommendation,
            }
            for p in payment_opts
        ]

    # Split award
    if params.get("split_award"):
        sa = params["split_award"]
        split_result = analyze_split_award(
            total_volume=sa.get("total_volume", 0),
            vendors=sa.get("vendors", []),
            risk_tolerance=sa.get("risk_tolerance", "medium"),
        )
        result["split_award_analysis"] = split_result

    return result
