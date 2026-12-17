"""Tool: detect_anomalies — run anomaly detection on sensor time series."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from ..services.anomaly_detector import (
    AnomalyResult,
    SensorStream,
    compute_composite_anomaly_score,
    detect_contextual_anomalies,
    detect_iqr_anomalies,
    detect_multi_sensor_anomalies,
    detect_rate_of_change_anomalies,
    detect_zscore_anomalies,
)

DEFINITION = {
    "name": "detect_anomalies",
    "description": (
        "Detect anomalies in sensor time-series data for an asset. "
        "Runs Z-score, IQR, rate-of-change, and multi-sensor correlation methods. "
        "Returns detected anomalies with severity, score, and method."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "asset_id": {"type": "string", "description": "Asset identifier"},
            "sensor_data": {
                "type": "array",
                "description": "Array of sensor streams",
                "items": {
                    "type": "object",
                    "properties": {
                        "sensor_id": {"type": "string"},
                        "sensor_type": {"type": "string"},
                        "values": {"type": "array", "items": {"type": "number"}},
                        "timestamps": {"type": "array", "items": {"type": "string"}},
                        "operating_loads": {"type": "array", "items": {"type": "number"}},
                    },
                    "required": ["sensor_id", "values", "timestamps"],
                },
            },
            "zscore_threshold": {"type": "number", "description": "Z-score threshold (default 3.0)"},
            "iqr_multiplier": {"type": "number", "description": "IQR multiplier (default 1.5)"},
        },
        "required": ["asset_id", "sensor_data"],
    },
}


def _parse_timestamps(ts_strings: list[str]) -> list[datetime]:
    result = []
    for s in ts_strings:
        try:
            result.append(datetime.fromisoformat(s.replace("Z", "+00:00")))
        except (ValueError, AttributeError):
            result.append(datetime.now(timezone.utc))
    return result


async def execute(params: dict, context: dict | None = None) -> list[dict]:
    """Run anomaly detection and return results."""
    sensor_data = params.get("sensor_data", [])
    zscore_threshold = params.get("zscore_threshold", 3.0)
    iqr_multiplier = params.get("iqr_multiplier", 1.5)

    all_anomalies: list[dict] = []
    streams: list[SensorStream] = []

    for sd in sensor_data:
        sid = sd["sensor_id"]
        values = sd["values"]
        timestamps = _parse_timestamps(sd["timestamps"])
        loads = sd.get("operating_loads", [])

        # Z-score
        z_anoms = detect_zscore_anomalies(sid, values, timestamps, zscore_threshold)
        for a in z_anoms:
            all_anomalies.append(_to_dict(a))

        # IQR
        iqr_anoms = detect_iqr_anomalies(sid, values, timestamps, iqr_multiplier)
        for a in iqr_anoms:
            all_anomalies.append(_to_dict(a))

        # Rate of change
        roc_anoms = detect_rate_of_change_anomalies(sid, values, timestamps)
        for a in roc_anoms:
            all_anomalies.append(_to_dict(a))

        # Contextual (if load data available)
        ctx_anoms: list[AnomalyResult] = []
        if loads and len(loads) == len(values):
            ctx_anoms = detect_contextual_anomalies(sid, values, timestamps, loads, zscore_threshold=zscore_threshold)
            for a in ctx_anoms:
                all_anomalies.append(_to_dict(a))

        streams.append(SensorStream(sensor_id=sid, values=values, timestamps=timestamps))

    # Multi-sensor correlation
    if len(streams) >= 2:
        multi_anoms = detect_multi_sensor_anomalies(streams, zscore_threshold)
        for a in multi_anoms:
            all_anomalies.append(_to_dict(a))

    return all_anomalies


def _to_dict(a: AnomalyResult) -> dict:
    return {
        "sensor_id": a.sensor_id,
        "timestamp": a.timestamp.isoformat(),
        "value": a.value,
        "expected_value": a.expected_value,
        "anomaly_score": a.anomaly_score,
        "severity": a.severity,
        "detection_method": a.detection_method,
        "description": a.description,
    }
