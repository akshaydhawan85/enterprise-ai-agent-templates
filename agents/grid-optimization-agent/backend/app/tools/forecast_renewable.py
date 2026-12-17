"""Tool: forecast_renewable — Forecast solar or wind generation."""

from __future__ import annotations

from datetime import datetime

from ..services.agent import ToolDefinition
from ..services.renewable_forecaster import (
    CloudCover,
    SolarForecaster,
    WindForecaster,
)


async def handle_forecast_renewable(
    resource_type: str,
    capacity_mw: float,
    forecast_hour: int = 12,
    wind_speed_ms: float = 8.0,
    cloud_cover: str = "clear",
    ambient_temp_c: float = 25.0,
    **kwargs,
) -> dict:
    """Forecast solar or wind generation for a given hour."""
    dt = datetime.utcnow().replace(hour=forecast_hour, minute=0, second=0, microsecond=0)

    if resource_type.lower() == "solar":
        forecaster = SolarForecaster(capacity_mw=capacity_mw)
        try:
            cc = CloudCover(cloud_cover.lower())
        except ValueError:
            cc = CloudCover.CLEAR

        result = forecaster.forecast_hour(dt, cc, ambient_temp_c)
        return {
            "resource_type": "solar",
            "timestamp": result.timestamp.isoformat(),
            "power_mw": result.power_mw,
            "capacity_mw": result.capacity_mw,
            "capacity_factor": result.capacity_factor,
            "irradiance_ratio": result.irradiance_ratio,
            "temperature_factor": result.temperature_factor,
            "cloud_cover": result.cloud_cover.value,
            "confidence_lower_mw": result.confidence_lower_mw,
            "confidence_upper_mw": result.confidence_upper_mw,
        }

    elif resource_type.lower() == "wind":
        forecaster = WindForecaster(capacity_mw=capacity_mw)
        result = forecaster.forecast_hour(dt, wind_speed_ms)
        return {
            "resource_type": "wind",
            "timestamp": result.timestamp.isoformat(),
            "power_mw": result.power_mw,
            "capacity_mw": result.capacity_mw,
            "capacity_factor": result.capacity_factor,
            "wind_speed_ms": result.wind_speed_ms,
            "hub_height_speed_ms": result.hub_height_speed_ms,
            "ramp_severity": result.ramp_severity.value,
            "confidence_lower_mw": result.confidence_lower_mw,
            "confidence_upper_mw": result.confidence_upper_mw,
        }

    else:
        return {"error": f"Unsupported resource type: {resource_type}. Use 'solar' or 'wind'."}


forecast_renewable_tool = ToolDefinition(
    name="forecast_renewable",
    description=(
        "Forecast solar or wind generation. For solar, provide cloud cover and temperature. "
        "For wind, provide wind speed in m/s. Returns power output in MW with capacity factor "
        "and confidence interval."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "resource_type": {
                "type": "string",
                "enum": ["solar", "wind"],
                "description": "Type of renewable resource",
            },
            "capacity_mw": {
                "type": "number",
                "description": "Installed capacity in MW",
            },
            "forecast_hour": {
                "type": "integer",
                "description": "Hour of day (0-23), defaults to 12",
                "minimum": 0,
                "maximum": 23,
            },
            "wind_speed_ms": {
                "type": "number",
                "description": "Wind speed in m/s (for wind forecasts)",
            },
            "cloud_cover": {
                "type": "string",
                "enum": ["clear", "scattered", "broken", "overcast"],
                "description": "Cloud cover condition (for solar forecasts)",
            },
            "ambient_temp_c": {
                "type": "number",
                "description": "Ambient temperature in Celsius (for solar forecasts)",
            },
        },
        "required": ["resource_type", "capacity_mw"],
    },
    handler=handle_forecast_renewable,
)
