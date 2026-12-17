"""Tool: generate_forecast — run a statistical forecast for a product."""

from __future__ import annotations

from ..services import statistical_forecaster as sf


async def generate_forecast(
    demand_history: list[float],
    horizon: int = 12,
    method: str = "auto",
    seasonal_period: int = 12,
    confidence_level: float = 0.95,
) -> dict:
    """Generate a statistical demand forecast.

    Parameters
    ----------
    demand_history : historical demand values (oldest first)
    horizon : number of future periods to forecast
    method : sma | ema | holt | holt_winters_additive | holt_winters_multiplicative | croston | auto
    seasonal_period : for Holt-Winters methods
    confidence_level : for prediction intervals
    """
    method_map = {
        "sma": lambda: sf.sma(demand_history, window=min(6, len(demand_history)), horizon=horizon, confidence=confidence_level),
        "ema": lambda: sf.ema(demand_history, horizon=horizon, confidence=confidence_level),
        "holt": lambda: sf.holt_linear(demand_history, horizon=horizon, confidence=confidence_level),
        "holt_winters_additive": lambda: sf.holt_winters(demand_history, seasonal_period=seasonal_period, horizon=horizon, confidence=confidence_level, multiplicative=False),
        "holt_winters_multiplicative": lambda: sf.holt_winters(demand_history, seasonal_period=seasonal_period, horizon=horizon, confidence=confidence_level, multiplicative=True),
        "croston": lambda: sf.croston(demand_history, horizon=horizon, confidence=confidence_level),
        "auto": lambda: sf.auto_select(demand_history, seasonal_period=seasonal_period, horizon=horizon, confidence=confidence_level),
    }

    func = method_map.get(method, method_map["auto"])
    result = func()

    return {
        "method": result.method,
        "forecast": [round(v, 2) for v in result.values],
        "lower_bound": [round(v, 2) for v in result.lower],
        "upper_bound": [round(v, 2) for v in result.upper],
        "horizon": horizon,
        "confidence_level": confidence_level,
        "params": result.params,
    }


TOOL_DEF = {
    "name": "generate_forecast",
    "description": "Generate a statistical demand forecast for a product using SMA, EMA, Holt-Winters, Croston, or auto-selection. Provide historical demand data and desired forecast horizon.",
    "parameters": {
        "type": "object",
        "properties": {
            "demand_history": {
                "type": "array",
                "items": {"type": "number"},
                "description": "Historical demand values ordered from oldest to newest",
            },
            "horizon": {"type": "integer", "description": "Number of periods to forecast", "default": 12},
            "method": {
                "type": "string",
                "enum": ["sma", "ema", "holt", "holt_winters_additive", "holt_winters_multiplicative", "croston", "auto"],
                "default": "auto",
            },
            "seasonal_period": {"type": "integer", "default": 12},
            "confidence_level": {"type": "number", "default": 0.95},
        },
        "required": ["demand_history"],
    },
}
