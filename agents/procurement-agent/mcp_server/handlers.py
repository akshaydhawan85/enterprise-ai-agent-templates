"""MCP tool handler implementations.

Each handler wraps the corresponding backend service function for MCP consumption.
"""
from __future__ import annotations

import sys
import os
from typing import Any, Awaitable, Callable

# Add backend to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.tools.evaluate_vendor import execute as evaluate_vendor_exec
from app.tools.compare_proposals import execute as compare_proposals_exec
from app.tools.analyze_spend import execute as analyze_spend_exec
from app.tools.benchmark_price import execute as benchmark_price_exec
from app.tools.assess_supplier_risk import execute as assess_risk_exec
from app.tools.optimize_order import execute as optimize_order_exec
from app.tools.calculate_tco import execute as calculate_tco_exec
from app.tools.recommend_strategy import execute as recommend_strategy_exec


# ── Tool schemas for MCP tools/list ────────────────────────────────────

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "evaluate_vendor",
        "description": "Evaluate a vendor using multi-criteria scoring (quality, cost, delivery, risk, ESG). Returns composite score and classification.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "defect_rate_ppm": {"type": "number", "description": "Defect rate in PPM"},
                "returns_rate": {"type": "number", "description": "Returns rate as decimal"},
                "quality_certifications": {"type": "array", "items": {"type": "string"}},
                "audit_score": {"type": "number"},
                "unit_price": {"type": "number"},
                "market_avg_price": {"type": "number"},
                "on_time_delivery_rate": {"type": "number"},
                "altman_z_score": {"type": "number"},
                "country_risk_score": {"type": "number"},
                "has_bcp": {"type": "boolean"},
                "diversity_certified": {"type": "boolean"},
                "sustainability_report": {"type": "boolean"},
            },
        },
    },
    {
        "name": "compare_proposals",
        "description": "Compare vendor proposals for an RFP. Scores technical, commercial, compliance. Returns ranked comparison.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "requirements": {"type": "array", "items": {"type": "object"}},
                "proposals": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["requirements", "proposals"],
        },
    },
    {
        "name": "analyze_spend",
        "description": "Analyze procurement spend by category, vendor, business unit. Detects maverick and tail spend.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "transactions": {"type": "array", "items": {"type": "object"}},
                "include_maverick": {"type": "boolean"},
                "include_tail": {"type": "boolean"},
            },
            "required": ["transactions"],
        },
    },
    {
        "name": "benchmark_price",
        "description": "Benchmark price against market data and should-cost model. Returns percentile and savings potential.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "current_price": {"type": "number"},
                "market_prices": {"type": "array", "items": {"type": "number"}},
                "materials": {"type": "array", "items": {"type": "object"}},
                "labor_hours": {"type": "number"},
                "geography": {"type": "string"},
                "industry": {"type": "string"},
            },
            "required": ["current_price"],
        },
    },
    {
        "name": "assess_supplier_risk",
        "description": "Assess supplier risk: financial (Z-score), geopolitical, concentration, operational, ESG.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "vendor_name": {"type": "string"},
                "country": {"type": "string"},
                "altman_z_score": {"type": "number"},
                "spend_share_pct": {"type": "number"},
                "is_sole_source": {"type": "boolean"},
                "environmental_violations": {"type": "integer"},
            },
            "required": ["vendor_name", "country"],
        },
    },
    {
        "name": "optimize_order",
        "description": "Analyze purchase orders for consolidation, blanket orders, payment term and timing optimization.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "orders": {"type": "array", "items": {"type": "object"}},
                "payment_vendors": {"type": "array", "items": {"type": "object"}},
                "cost_of_capital": {"type": "number"},
            },
        },
    },
    {
        "name": "calculate_tco",
        "description": "Calculate Total Cost of Ownership with NPV. Includes acquisition, operating, disposal costs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_description": {"type": "string"},
                "acquisition_costs": {"type": "object"},
                "annual_operating_costs": {"type": "object"},
                "disposal_costs": {"type": "object"},
                "useful_life_years": {"type": "integer"},
                "discount_rate": {"type": "number"},
            },
            "required": ["item_description", "acquisition_costs", "annual_operating_costs", "useful_life_years"],
        },
    },
    {
        "name": "recommend_strategy",
        "description": "Recommend category strategy using Kraljic matrix. Provides sourcing approach and negotiation tactics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category_name": {"type": "string"},
                "annual_spend": {"type": "number"},
                "supply_risk": {"type": "number"},
                "profit_impact": {"type": "number"},
                "current_vendor_count": {"type": "integer"},
                "market_vendor_count": {"type": "integer"},
            },
            "required": ["category_name", "annual_spend", "supply_risk", "profit_impact"],
        },
    },
]


# ── Handler mapping ────────────────────────────────────────────────────

TOOL_HANDLERS: dict[str, Callable[..., Awaitable[dict[str, Any]]]] = {
    "evaluate_vendor": evaluate_vendor_exec,
    "compare_proposals": compare_proposals_exec,
    "analyze_spend": analyze_spend_exec,
    "benchmark_price": benchmark_price_exec,
    "assess_supplier_risk": assess_risk_exec,
    "optimize_order": optimize_order_exec,
    "calculate_tco": calculate_tco_exec,
    "recommend_strategy": recommend_strategy_exec,
}
