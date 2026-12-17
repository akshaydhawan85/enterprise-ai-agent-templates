"""Tool: forecast_load — Generate load forecast for a zone and time period."""

from __future__ import annotations

from datetime import datetime

from ..services.agent import ToolDefinition
from ..services.load_forecaster import LoadForecaster


async def handle_forecast_load(
    zone_name: str,
    temperature_f: float,
    forecast_hour: int = 12,
    day_type: str = "weekday",
    base_load_mw: float = 5000.0,
    peak_load_mw: float = 12000.0,
    **kwargs,
) -> dict:
    """Generate a load forecast for a specific zone, temperature, and hour."""
    forecaster = LoadForecaster(
        base_load_mw=base_load_mw,
        peak_load_mw=peak_load_mw,
    )

    dt = datetime.utcnow().replace(hour=forecast_hour, minute=0, second=0, microsecond=0)
    result = forecaster.forecast_single_hour(dt, temperature_f)

    return {
        "zone_name": zone_name,
        "timestamp": result.timestamp.isoformat(),
        "load_mw": result.load_mw,
        "confidence_lower_mw": result.confidence_lower_mw,
        "confidence_upper_mw": result.confidence_upper_mw,
        "temperature_f": result.temperature_f,
        "hdd": result.hdd,
        "cdd": result.cdd,
        "day_type": result.day_type.value,
        "components": result.components,
    }


forecast_load_tool = ToolDefinition(
    name="forecast_load",
    description=(
        "Generate a load forecast for a specific zone. Provide zone name, temperature "
        "in Fahrenheit, and optionally the hour of day (0-23) and day type. Returns "
        "load in MW with confidence interval and component breakdown."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "zone_name": {
                "type": "string",
                "description": "Name of the load zone",
            },
            "temperature_f": {
                "type": "number",
                "description": "Temperature in Fahrenheit",
            },
            "forecast_hour": {
                "type": "integer",
                "description": "Hour of day (0-23), defaults to 12",
                "minimum": 0,
                "maximum": 23,
            },
            "day_type": {
                "type": "string",
                "enum": ["weekday", "weekend", "holiday"],
                "description": "Type of day for load shape",
            },
            "base_load_mw": {
                "type": "number",
                "description": "Base load of the zone in MW",
            },
            "peak_load_mw": {
                "type": "number",
                "description": "Peak load capacity of the zone in MW",
            },
        },
        "required": ["zone_name", "temperature_f"],
    },
    handler=handle_forecast_load,
)
