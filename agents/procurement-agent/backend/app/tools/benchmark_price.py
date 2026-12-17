"""Tool: Compare price against market benchmarks and should-cost model."""
from __future__ import annotations

from typing import Any

from app.services.price_benchmarker import (
    benchmark_price,
    build_should_cost,
    calculate_landed_cost,
    get_commodity_trend,
)

TOOL_DEFINITION = {
    "name": "benchmark_price",
    "description": (
        "Benchmark a vendor's price against market data and a should-cost model. "
        "Returns percentile ranking, savings potential, and cost breakdown. "
        "Can also compute total landed cost and commodity trends."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "current_price": {"type": "number", "description": "Current vendor price per unit"},
            "market_prices": {
                "type": "array",
                "items": {"type": "number"},
                "description": "List of comparable market prices",
            },
            "materials": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "commodity_key": {"type": "string"},
                        "quantity": {"type": "number"},
                        "unit": {"type": "string"},
                    },
                },
                "description": "Materials for should-cost model",
            },
            "labor_hours": {"type": "number", "description": "Labor hours for production"},
            "geography": {"type": "string", "description": "Manufacturing geography for labor rate"},
            "industry": {"type": "string", "description": "Industry for margin range"},
            "include_landed_cost": {"type": "boolean", "description": "Calculate total landed cost"},
            "quantity": {"type": "number", "description": "Order quantity"},
            "origin_country": {"type": "string", "description": "Country of origin for landed cost"},
            "duty_rate": {"type": "number", "description": "Customs duty rate as decimal"},
            "commodity_key": {"type": "string", "description": "Commodity key for trend info"},
        },
        "required": ["current_price"],
    },
}


async def execute(params: dict[str, Any]) -> dict[str, Any]:
    """Execute price benchmarking tool."""
    current_price = params["current_price"]
    market_prices = params.get("market_prices", [])

    # Build should-cost model if materials provided
    should_cost_model = None
    if params.get("materials"):
        should_cost_model = build_should_cost(
            materials=params["materials"],
            labor_hours=params.get("labor_hours", 0.0),
            geography=params.get("geography", "US"),
            industry=params.get("industry", "manufacturing"),
        )

    # Benchmark
    result = benchmark_price(current_price, market_prices, should_cost_model)

    output: dict[str, Any] = {
        "current_price": result.current_price,
        "market_25th_percentile": result.market_25th,
        "market_median": result.market_median,
        "market_75th_percentile": result.market_75th,
        "should_cost": result.should_cost,
        "position": result.position,
        "percentile_rank": result.percentile_rank,
        "savings_potential": result.savings_potential,
        "cost_breakdown": result.cost_breakdown,
        "recommendation": result.recommendation,
    }

    # Landed cost
    if params.get("include_landed_cost") and params.get("quantity"):
        landed = calculate_landed_cost(
            unit_price=current_price,
            quantity=params["quantity"],
            origin_country=params.get("origin_country", "China"),
            destination_country="US",
            duty_rate=params.get("duty_rate", 0.0),
        )
        output["landed_cost"] = {
            "freight": landed.freight_cost,
            "customs_duty": landed.customs_duty,
            "insurance": landed.insurance,
            "handling": landed.handling,
            "total_landed": landed.total_landed,
            "landed_premium_pct": landed.landed_premium_pct,
        }

    # Commodity trend
    if params.get("commodity_key"):
        output["commodity_trend"] = get_commodity_trend(params["commodity_key"])

    return output
