"""Tool: decompose_demand — decompose demand into trend + seasonal + residual."""

from __future__ import annotations

from ..services import demand_decomposer as dd


async def decompose_demand(
    demand_history: list[float],
    seasonal_period: int = 12,
    model_type: str = "auto",
) -> dict:
    """Decompose demand into trend, seasonality, and residual components.

    Parameters
    ----------
    demand_history : historical demand values
    seasonal_period : expected seasonal cycle length
    model_type : "additive", "multiplicative", or "auto"
    """
    result = dd.decompose(demand_history, period=seasonal_period, model_type=model_type)
    wn = dd.test_white_noise(result.residual)

    return {
        "model_type": result.model_type,
        "seasonal_period": result.seasonal_period,
        "trend_direction": result.trend_direction,
        "seasonality_strength": round(result.seasonality_strength, 3),
        "trend": [round(v, 2) for v in result.trend],
        "seasonal": [round(v, 4) for v in result.seasonal],
        "residual": [round(v, 4) for v in result.residual],
        "seasonal_indices": [round(v, 4) for v in result.seasonal_indices],
        "white_noise_test": wn,
    }


TOOL_DEF = {
    "name": "decompose_demand",
    "description": "Decompose historical demand into trend, seasonality, and residual components using STL-like seasonal decomposition. Helps understand demand drivers.",
    "parameters": {
        "type": "object",
        "properties": {
            "demand_history": {
                "type": "array",
                "items": {"type": "number"},
                "description": "Historical demand values",
            },
            "seasonal_period": {"type": "integer", "default": 12},
            "model_type": {
                "type": "string",
                "enum": ["additive", "multiplicative", "auto"],
                "default": "auto",
            },
        },
        "required": ["demand_history"],
    },
}
