"""Tool: predict_failure — predict RUL and failure probability for an asset."""

from __future__ import annotations

from typing import Any

from ..services.failure_predictor import (
    RULPrediction,
    SensorChannel,
    evaluate_alert_thresholds,
    predict_rul,
)

DEFINITION = {
    "name": "predict_failure",
    "description": (
        "Predict Remaining Useful Life (RUL) and failure probability for an asset. "
        "Returns RUL in days with confidence intervals, failure probabilities for 7/30/90 day horizons, "
        "health index, and any triggered alerts."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "asset_id": {"type": "string", "description": "Asset identifier"},
            "sensor_channels": {
                "type": "array",
                "description": "Sensor channel data for prediction",
                "items": {
                    "type": "object",
                    "properties": {
                        "sensor_id": {"type": "string"},
                        "sensor_type": {"type": "string"},
                        "values": {"type": "array", "items": {"type": "number"}},
                        "times_hours": {"type": "array", "items": {"type": "number"}},
                        "failure_threshold": {"type": "number"},
                        "weight": {"type": "number"},
                    },
                    "required": ["sensor_id", "sensor_type", "values", "times_hours", "failure_threshold"],
                },
            },
            "maintenance_history": {
                "type": "array",
                "description": "Recent maintenance events",
                "items": {
                    "type": "object",
                    "properties": {
                        "date": {"type": "string"},
                        "type": {"type": "string"},
                        "days_ago": {"type": "number"},
                    },
                },
            },
        },
        "required": ["asset_id", "sensor_channels"],
    },
}


async def execute(params: dict, context: dict | None = None) -> dict:
    """Run failure prediction and return results."""
    channels = []
    for ch_data in params.get("sensor_channels", []):
        channels.append(
            SensorChannel(
                sensor_id=ch_data["sensor_id"],
                sensor_type=ch_data["sensor_type"],
                values=ch_data["values"],
                times_hours=ch_data["times_hours"],
                failure_threshold=ch_data["failure_threshold"],
                weight=ch_data.get("weight", 1.0),
            )
        )

    maintenance_history = params.get("maintenance_history", [])

    prediction = predict_rul(
        channels=channels,
        maintenance_history=maintenance_history,
    )

    alerts = evaluate_alert_thresholds(prediction)

    return {
        "asset_id": params["asset_id"],
        "rul_days": prediction.rul_days,
        "rul_lower_bound": prediction.rul_lower_bound,
        "rul_upper_bound": prediction.rul_upper_bound,
        "confidence": prediction.confidence,
        "failure_probability_7d": prediction.failure_probability_7d,
        "failure_probability_30d": prediction.failure_probability_30d,
        "failure_probability_90d": prediction.failure_probability_90d,
        "health_index": prediction.health_index,
        "failure_mode": prediction.failure_mode,
        "degradation_model": prediction.degradation_model,
        "risk_score": prediction.risk_score,
        "alerts": alerts,
    }
