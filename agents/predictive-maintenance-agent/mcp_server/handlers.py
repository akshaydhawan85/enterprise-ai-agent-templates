"""MCP tool handlers that delegate to the backend service layer."""

from __future__ import annotations

import sys
import os

# Add backend to path so we can import services
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.anomaly_detector import (
    SensorStream,
    detect_iqr_anomalies,
    detect_multi_sensor_anomalies,
    detect_rate_of_change_anomalies,
    detect_zscore_anomalies,
)
from app.services.degradation_modeler import fit_best_model
from app.services.failure_predictor import SensorChannel, evaluate_alert_thresholds, predict_rul
from app.services.maintenance_scheduler import ScheduleInput, schedule_maintenance
from app.services.parts_optimizer import PartDemand, calculate_stockout_risk, check_reorder_needed, optimize_inventory
from app.services.root_cause_analyzer import SYMPTOM_CAUSE_MATRIX, analyze_root_cause

from datetime import datetime, timezone
import uuid


async def handle_detect_anomalies(params: dict) -> list[dict]:
    """Handle anomaly detection tool call."""
    sensor_data = params.get("sensor_data", [])
    threshold = params.get("zscore_threshold", 3.0)
    results = []

    streams = []
    for sd in sensor_data:
        sid = sd.get("sensor_id", "unknown")
        values = sd.get("values", [])
        ts_strings = sd.get("timestamps", [])
        timestamps = []
        for s in ts_strings:
            try:
                timestamps.append(datetime.fromisoformat(s.replace("Z", "+00:00")))
            except (ValueError, AttributeError):
                timestamps.append(datetime.now(timezone.utc))

        for a in detect_zscore_anomalies(sid, values, timestamps, threshold):
            results.append(_anomaly_dict(a))
        for a in detect_iqr_anomalies(sid, values, timestamps):
            results.append(_anomaly_dict(a))
        for a in detect_rate_of_change_anomalies(sid, values, timestamps):
            results.append(_anomaly_dict(a))

        streams.append(SensorStream(sensor_id=sid, values=values, timestamps=timestamps))

    if len(streams) >= 2:
        for a in detect_multi_sensor_anomalies(streams, threshold):
            results.append(_anomaly_dict(a))

    return results


def _anomaly_dict(a) -> dict:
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


async def handle_predict_failure(params: dict) -> dict:
    """Handle failure prediction tool call."""
    channels = []
    for ch in params.get("sensor_channels", []):
        channels.append(SensorChannel(
            sensor_id=ch.get("sensor_id", "unknown"),
            sensor_type=ch.get("sensor_type", "vibration"),
            values=ch.get("values", []),
            times_hours=ch.get("times_hours", []),
            failure_threshold=ch.get("failure_threshold", 100),
            weight=ch.get("weight", 1.0),
        ))

    prediction = predict_rul(channels, maintenance_history=params.get("maintenance_history", []))
    alerts = evaluate_alert_thresholds(prediction)

    return {
        "asset_id": params.get("asset_id", "unknown"),
        "rul_days": prediction.rul_days,
        "rul_lower_bound": prediction.rul_lower_bound,
        "rul_upper_bound": prediction.rul_upper_bound,
        "confidence": prediction.confidence,
        "failure_probability_7d": prediction.failure_probability_7d,
        "failure_probability_30d": prediction.failure_probability_30d,
        "failure_probability_90d": prediction.failure_probability_90d,
        "health_index": prediction.health_index,
        "failure_mode": prediction.failure_mode,
        "risk_score": prediction.risk_score,
        "alerts": alerts,
    }


async def handle_analyze_root_cause(params: dict) -> dict:
    """Handle root cause analysis tool call."""
    return analyze_root_cause(
        equipment_type=params.get("equipment_type", "pump"),
        failure_mode=params.get("failure_mode", "unknown"),
        symptoms=params.get("symptoms", []),
        criticality=params.get("criticality", 3),
    )


async def handle_schedule_maintenance(params: dict) -> dict:
    """Handle maintenance scheduling tool call."""
    inp = ScheduleInput(
        asset_id=params.get("asset_id", "unknown"),
        rul_days=params.get("rul_days", 30),
        health_index=params.get("health_index", 50),
        failure_cost_per_hour=params.get("failure_cost_per_hour", 10000),
        maintenance_cost=params.get("maintenance_cost", 5000),
        failure_probability_30d=params.get("failure_probability_30d", 0.1),
    )
    window = schedule_maintenance(inp)
    return {
        "optimal_start": window.start.isoformat(),
        "optimal_end": window.end.isoformat(),
        "strategy": window.strategy,
        "estimated_cost": window.estimated_cost,
        "rationale": window.rationale,
    }


async def handle_check_parts(params: dict) -> dict:
    """Handle parts inventory check tool call."""
    parts = params.get("parts", [])
    results = []
    alerts = []
    for p in parts:
        demand = PartDemand(
            part_id=p.get("part_id", str(uuid.uuid4())),
            part_number=p.get("part_number", "UNKNOWN"),
            annual_demand=p.get("annual_demand", 10),
            demand_std_dev=p.get("demand_std_dev", 0.5),
            unit_cost=p.get("unit_cost", 100),
            order_cost=150,
            holding_cost_rate=0.25,
            lead_time_days=p.get("lead_time_days", 7),
            service_level=params.get("service_level", 0.95),
            criticality=p.get("criticality", "essential"),
            current_stock=p.get("current_stock", 0),
        )
        inv = optimize_inventory(demand)
        reorder = check_reorder_needed(demand.current_stock, inv.reorder_point)
        results.append({
            "part_number": demand.part_number,
            "eoq": inv.eoq,
            "safety_stock": inv.safety_stock,
            "reorder_point": inv.reorder_point,
            "needs_reorder": reorder["needs_reorder"],
        })
        if reorder["needs_reorder"]:
            alerts.append({"part_number": demand.part_number, "urgency": reorder["urgency"]})

    return {"parts": results, "reorder_alerts": alerts}


async def handle_estimate_downtime(params: dict) -> dict:
    """Handle downtime cost estimation tool call."""
    hours = params.get("downtime_hours", 8)
    cost_per_hour = params.get("failure_cost_per_hour", 10000)
    is_planned = params.get("is_planned", True)
    multiplier = 0.3 if is_planned else 1.0
    direct = hours * cost_per_hour * multiplier
    indirect = hours * 5 * 35 * (0.2 if is_planned else 0.8)
    lost_revenue = hours * 100 * 50 * (0.5 if is_planned else 1.0)
    return {
        "asset_id": params.get("asset_id", "unknown"),
        "direct_cost": round(direct, 2),
        "indirect_cost": round(indirect, 2),
        "lost_production_revenue": round(lost_revenue, 2),
        "total_cost": round(direct + indirect + lost_revenue, 2),
    }


async def handle_get_maintenance_history(params: dict) -> dict:
    """Handle maintenance history retrieval."""
    return {
        "asset_id": params.get("asset_id", "unknown"),
        "history": [],
        "summary": {"total_work_orders": 0, "total_cost": 0, "total_downtime_hours": 0},
    }


async def handle_generate_work_order(params: dict) -> dict:
    """Handle work order generation."""
    wo_id = str(uuid.uuid4())
    return {
        "work_order": {
            "id": wo_id,
            "asset_id": params.get("asset_id", "unknown"),
            "title": params.get("title", "Maintenance"),
            "priority": params.get("priority", "medium"),
            "status": "draft",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        "status": "created",
    }


def get_failure_modes_knowledge() -> dict:
    """Return the failure modes knowledge base for the MCP resource."""
    return {
        "equipment_types": list(SYMPTOM_CAUSE_MATRIX.keys()),
        "symptom_cause_matrix": {
            eq_type: {
                symptom: [{"cause": c, "probability": p} for c, p in causes]
                for symptom, causes in symptoms.items()
            }
            for eq_type, symptoms in SYMPTOM_CAUSE_MATRIX.items()
        },
    }
