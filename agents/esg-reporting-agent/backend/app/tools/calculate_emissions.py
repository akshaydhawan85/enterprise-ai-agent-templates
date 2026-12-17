"""Tool: Calculate GHG emissions by scope."""

from __future__ import annotations

from typing import Any

from ..services.carbon_calculator import CarbonCalculator

EMISSIONS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "scope": {
            "type": "string",
            "enum": ["scope_1", "scope_2", "scope_3"],
            "description": "GHG Protocol emission scope to calculate.",
        },
        "activities": {
            "type": "array",
            "items": {"type": "object"},
            "description": "List of activity data for the scope. Structure depends on scope.",
        },
        "reporting_year": {
            "type": "integer",
            "description": "Year for which emissions are being calculated.",
        },
    },
    "required": ["scope", "activities"],
}


async def calculate_emissions_handler(input_data: dict[str, Any]) -> dict[str, Any]:
    """Execute emissions calculation tool."""
    calculator = CarbonCalculator()
    scope = input_data["scope"]
    activities = input_data["activities"]
    reporting_year = input_data.get("reporting_year", 2024)

    if scope == "scope_1":
        result = calculator.calculate_scope_1(activities)
    elif scope == "scope_2":
        result = calculator.calculate_scope_2(activities)
    elif scope == "scope_3":
        result = calculator.calculate_scope_3(activities)
    else:
        raise ValueError(f"Invalid scope: {scope}")

    breakdown = []
    for b in result.breakdown:
        breakdown.append({
            "source": b.source,
            "co2e_tonnes": b.co2e_tonnes,
            "co2_tonnes": b.co2_tonnes,
            "ch4_tonnes": b.ch4_tonnes,
            "n2o_tonnes": b.n2o_tonnes,
            "details": b.details,
        })

    return {
        "scope": result.scope,
        "total_co2e_tonnes": result.total_co2e_tonnes,
        "breakdown": breakdown,
        "methodology": result.methodology,
        "reporting_year": reporting_year,
        "unit": "metric tonnes CO2e",
    }
