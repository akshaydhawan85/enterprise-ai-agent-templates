"""Central registry of all agent tools with Bedrock Converse tool definitions."""

from __future__ import annotations

from typing import Any, Callable, Coroutine

from app.tools.plan_assortment import plan_assortment
from app.tools.optimize_price import optimize_price
from app.tools.schedule_markdown import schedule_markdown
from app.tools.allocate_shelf_space import allocate_shelf_space
from app.tools.analyze_category import analyze_category
from app.tools.detect_trends import detect_trends
from app.tools.calculate_elasticity import calculate_elasticity
from app.tools.recommend_assortment import recommend_assortment

# Type alias for async tool functions
ToolFunction = Callable[..., Coroutine[Any, Any, dict[str, Any]]]

# ---------------------------------------------------------------------------
# Tool registry: name -> async callable
# ---------------------------------------------------------------------------

TOOL_REGISTRY: dict[str, ToolFunction] = {
    "plan_assortment": plan_assortment,
    "optimize_price": optimize_price,
    "schedule_markdown": schedule_markdown,
    "allocate_shelf_space": allocate_shelf_space,
    "analyze_category": analyze_category,
    "detect_trends": detect_trends,
    "calculate_elasticity": calculate_elasticity,
    "recommend_assortment": recommend_assortment,
}


# ---------------------------------------------------------------------------
# Bedrock Converse tool definitions
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "toolSpec": {
            "name": "plan_assortment",
            "description": (
                "Generate an assortment plan for a category and optional store cluster. "
                "Uses Pareto analysis, store clustering, space-to-sales optimization, and localization. "
                "Returns recommended SKUs, deletion candidates, and key metrics."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "category_id": {
                            "type": "string",
                            "description": "UUID of the target category",
                        },
                        "cluster_id": {
                            "type": "string",
                            "description": "Optional UUID of the store cluster for localized assortment",
                        },
                        "max_skus": {
                            "type": "integer",
                            "description": "Maximum number of SKUs in the assortment (default 100)",
                        },
                        "min_margin_pct": {
                            "type": "number",
                            "description": "Minimum margin percentage for SKU inclusion (default 20)",
                        },
                        "localization_preferences": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Localization preferences e.g. ['organic', 'hispanic', 'premium']",
                        },
                    },
                    "required": ["category_id"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "optimize_price",
            "description": (
                "Calculate the optimal price point for a product using price elasticity, "
                "competitive indexing, zone pricing, and KVI constraints. "
                "Optionally includes promotional price recommendation."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "product_id": {
                            "type": "string",
                            "description": "UUID of the product to price-optimize",
                        },
                        "price_zone": {
                            "type": "string",
                            "description": "Price zone identifier (default 'standard')",
                        },
                        "competitor_prices": {
                            "type": "array",
                            "items": {"type": "object"},
                            "description": "List of competitor price objects e.g. [{'Walmart': 3.99}]",
                        },
                        "target_margin_pct": {
                            "type": "number",
                            "description": "Target margin percentage",
                        },
                        "include_promo": {
                            "type": "boolean",
                            "description": "Whether to include promotional price recommendation",
                        },
                    },
                    "required": ["product_id"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "schedule_markdown",
            "description": (
                "Generate a markdown schedule for a product to achieve sell-through targets "
                "by the season exit date. Optimizes cadence (initial -> deeper -> clearance) "
                "to minimize total markdowns while hitting sell-through goals."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "product_id": {
                            "type": "string",
                            "description": "UUID of the product",
                        },
                        "current_inventory_units": {
                            "type": "integer",
                            "description": "Current inventory in units",
                        },
                        "original_price": {
                            "type": "number",
                            "description": "Original retail price",
                        },
                        "season_exit_date": {
                            "type": "string",
                            "description": "Season exit date in ISO format (YYYY-MM-DD)",
                        },
                        "target_sell_through_pct": {
                            "type": "number",
                            "description": "Target sell-through percentage (default 80)",
                        },
                        "max_markdown_pct": {
                            "type": "number",
                            "description": "Maximum markdown percentage allowed (default 75)",
                        },
                    },
                    "required": ["product_id", "current_inventory_units", "original_price", "season_exit_date"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "allocate_shelf_space",
            "description": (
                "Optimize planogram shelf space allocation for a store/category combination. "
                "Assigns products to shelves based on velocity, margin, and adjacency rules. "
                "Returns product placements with facings, shelf position, and space-to-sales metrics."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "store_id": {
                            "type": "string",
                            "description": "UUID of the store",
                        },
                        "category_id": {
                            "type": "string",
                            "description": "UUID of the category",
                        },
                        "fixture_type": {
                            "type": "string",
                            "description": "Fixture type: gondola, endcap, wing, clip_strip, dump_bin",
                        },
                        "total_linear_feet": {
                            "type": "number",
                            "description": "Total linear feet of shelf space available",
                        },
                        "num_shelves": {
                            "type": "integer",
                            "description": "Number of shelves (default 5)",
                        },
                        "blocking_strategy": {
                            "type": "string",
                            "description": "Blocking strategy: 'vertical' (by brand) or 'horizontal' (by size)",
                        },
                    },
                    "required": ["store_id", "category_id"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "analyze_category",
            "description": (
                "Generate a comprehensive category performance scorecard including sales, "
                "margin, turns, GMROI, market share, penetration, basket analysis, "
                "cross-shop metrics, and fair share index."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "category_id": {
                            "type": "string",
                            "description": "UUID of the category to analyze",
                        },
                        "department_sales": {
                            "type": "number",
                            "description": "Total department sales for fair share calculation",
                        },
                        "market_total_sales": {
                            "type": "number",
                            "description": "Total category market size for share calculation",
                        },
                    },
                    "required": ["category_id"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "detect_trends",
            "description": (
                "Identify emerging product trends, lifecycle stage transitions, and "
                "cannibalization risks within a category. Detects growing attributes "
                "like 'organic' or 'plant-based' and flags products changing lifecycle stage."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "category_id": {
                            "type": "string",
                            "description": "UUID of the category",
                        },
                    },
                    "required": ["category_id"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "calculate_elasticity",
            "description": (
                "Compute own-price elasticity and cross-price elasticity for a product "
                "from historical price-quantity data. Classifies as inelastic (<1) or "
                "elastic (>1) and provides confidence scores."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "product_id": {
                            "type": "string",
                            "description": "UUID of the product",
                        },
                        "price_quantity_history": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "price": {"type": "number"},
                                    "quantity": {"type": "number"},
                                },
                            },
                            "description": "Historical price-quantity data points",
                        },
                        "cross_product_ids": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "UUIDs of products to calculate cross-elasticity against",
                        },
                    },
                    "required": ["product_id"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "recommend_assortment",
            "description": (
                "AI-powered assortment recommendations that combine Pareto analysis, "
                "trend detection, price optimization, and category performance into "
                "a holistic assortment strategy with specific SKU actions."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "category_id": {
                            "type": "string",
                            "description": "UUID of the category",
                        },
                        "cluster_id": {
                            "type": "string",
                            "description": "Optional UUID of the store cluster",
                        },
                        "max_skus": {
                            "type": "integer",
                            "description": "Maximum SKUs in assortment",
                        },
                        "optimization_goal": {
                            "type": "string",
                            "description": "Optimization goal: 'margin', 'revenue', 'balanced', 'traffic'",
                        },
                    },
                    "required": ["category_id"],
                },
            },
        },
    },
]


def get_tool_definitions() -> list[dict[str, Any]]:
    """Return the Bedrock Converse tool definitions."""
    return TOOL_DEFINITIONS
