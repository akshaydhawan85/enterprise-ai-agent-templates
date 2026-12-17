"""Remaining Useful Life (RUL) prediction and health index computation.

Combines degradation models, anomaly signals, and maintenance history to
produce probabilistic RUL estimates with confidence intervals.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Optional

from .anomaly_detector import AnomalyResult
from .degradation_modeler import (
    DegradationModel,
    fit_best_model,
    fit_weibull,
    weibull_cdf,
    weibull_reliability,
    weibull_time_to_probability,
)


@dataclass
class RULPrediction:
    """Remaining Useful Life prediction for an asset."""

    rul_days: float
    rul_lower_bound: float  # lower bound at specified confidence
    rul_upper_bound: float  # upper bound at specified confidence
    confidence: float
    failure_probability_7d: float
    failure_probability_30d: float
    failure_probability_90d: float
    health_index: float  # 0-100
    failure_mode: str
    degradation_model: str
    risk_score: float  # 0-100


@dataclass
class SensorChannel:
    """A single sensor's time series for prediction."""

    sensor_id: str
    sensor_type: str
    values: list[float]
    times_hours: list[float]
    failure_threshold: float
    weight: float = 1.0


# ---------------------------------------------------------------------------
# Health index
# ---------------------------------------------------------------------------


def compute_health_index(
    channels: list[SensorChannel],
    anomalies: list[AnomalyResult] | None = None,
    weights: dict[str, float] | None = None,
) -> float:
    """Compute a composite 0-100 health index from multiple sensor channels.

    Each channel contributes based on how close its latest value is to the
    failure threshold, weighted by importance.
    """
    if not channels:
        return 100.0

    default_weights = {
        "vibration": 0.30,
        "temperature": 0.25,
        "pressure": 0.20,
        "current": 0.15,
        "flow_rate": 0.10,
    }
    w = weights or default_weights

    total_weight = 0.0
    weighted_health = 0.0

    for ch in channels:
        if not ch.values:
            continue
        current = ch.values[-1]
        threshold = ch.failure_threshold
        channel_weight = w.get(ch.sensor_type, ch.weight)

        # Health fraction: 100 when at baseline (first value or 0), 0 at threshold
        baseline = ch.values[0] if ch.values else 0.0
        range_val = abs(threshold - baseline)
        if range_val == 0:
            channel_health = 50.0
        else:
            distance_from_baseline = abs(current - baseline)
            channel_health = max(0.0, min(100.0, 100.0 * (1 - distance_from_baseline / range_val)))

        weighted_health += channel_weight * channel_health
        total_weight += channel_weight

    base_health = weighted_health / total_weight if total_weight > 0 else 100.0

    # Anomaly penalty
    if anomalies:
        max_anomaly = max(a.anomaly_score for a in anomalies)
        penalty = max_anomaly * 0.15
        base_health = max(0.0, base_health - penalty)

    return round(base_health, 2)


# ---------------------------------------------------------------------------
# RUL estimation
# ---------------------------------------------------------------------------


def predict_rul(
    channels: list[SensorChannel],
    anomalies: list[AnomalyResult] | None = None,
    maintenance_history: list[dict] | None = None,
    confidence_levels: list[float] | None = None,
) -> RULPrediction:
    """Predict Remaining Useful Life for an asset given its sensor channels.

    Fits degradation models to each channel, takes the minimum predicted
    time-to-failure across channels, and applies adjustments based on
    anomalies and maintenance history.
    """
    confidence_levels = confidence_levels or [0.80, 0.95]
    anomalies = anomalies or []
    maintenance_history = maintenance_history or []

    models: list[DegradationModel] = []
    rul_estimates_hours: list[float] = []

    for ch in channels:
        if len(ch.values) < 3:
            continue
        model = fit_best_model(ch.times_hours, ch.values, ch.failure_threshold)
        models.append(model)
        if model.time_to_threshold is not None:
            # time_to_threshold is from t=0; remaining = ttf - current_time
            current_time = ch.times_hours[-1] if ch.times_hours else 0
            remaining = model.time_to_threshold - current_time
            if remaining > 0:
                rul_estimates_hours.append(remaining)

    # If no valid estimates, use a conservative default
    if not rul_estimates_hours:
        rul_hours = 2160.0  # 90 days default
    else:
        # Take the minimum (most conservative) RUL across channels
        rul_hours = min(rul_estimates_hours)

    rul_days = rul_hours / 24.0

    # Anomaly adjustment: recent anomalies reduce RUL
    if anomalies:
        max_severity_score = max(a.anomaly_score for a in anomalies)
        anomaly_factor = 1.0 - (max_severity_score / 100.0) * 0.3
        rul_days *= max(0.1, anomaly_factor)

    # Maintenance history adjustment: recent maintenance extends RUL
    if maintenance_history:
        recent_count = sum(1 for m in maintenance_history if m.get("days_ago", 999) < 30)
        if recent_count > 0:
            rul_days *= 1.0 + recent_count * 0.05

    # Confidence intervals
    model_uncertainties = [m.residual_std for m in models if m.residual_std > 0]
    avg_uncertainty = statistics.mean(model_uncertainties) if model_uncertainties else rul_days * 0.2

    r2_values = [m.r_squared for m in models]
    avg_r2 = statistics.mean(r2_values) if r2_values else 0.5
    confidence = min(0.99, max(0.1, avg_r2))

    # Bounds based on uncertainty spread
    spread_factor = 1 - confidence
    lower_bound = max(0.0, rul_days * (1 - spread_factor * 2))
    upper_bound = rul_days * (1 + spread_factor * 2)

    # Failure probabilities using Weibull if we have enough data
    if rul_estimates_hours and len(rul_estimates_hours) >= 2:
        wp = fit_weibull([h / 24.0 for h in rul_estimates_hours])
        fp_7 = weibull_cdf(7, wp.beta, wp.eta)
        fp_30 = weibull_cdf(30, wp.beta, wp.eta)
        fp_90 = weibull_cdf(90, wp.beta, wp.eta)
    else:
        # Simple exponential approximation
        rate = 1.0 / max(rul_days, 1.0)
        fp_7 = 1 - math.exp(-rate * 7)
        fp_30 = 1 - math.exp(-rate * 30)
        fp_90 = 1 - math.exp(-rate * 90)

    health_index = compute_health_index(channels, anomalies)

    # Risk score: inverse of health, boosted by anomalies
    risk_score = min(100.0, (100 - health_index) + len(anomalies) * 2)

    # Determine dominant failure mode from worst channel
    failure_mode = "unknown"
    if models and rul_estimates_hours:
        min_idx = rul_estimates_hours.index(min(rul_estimates_hours))
        if min_idx < len(channels):
            failure_mode = f"{channels[min_idx].sensor_type}_degradation"

    best_model_type = models[0].model_type if models else "none"

    return RULPrediction(
        rul_days=round(rul_days, 2),
        rul_lower_bound=round(lower_bound, 2),
        rul_upper_bound=round(upper_bound, 2),
        confidence=round(confidence, 4),
        failure_probability_7d=round(fp_7, 4),
        failure_probability_30d=round(fp_30, 4),
        failure_probability_90d=round(fp_90, 4),
        health_index=round(health_index, 2),
        failure_mode=failure_mode,
        degradation_model=best_model_type,
        risk_score=round(risk_score, 2),
    )


# ---------------------------------------------------------------------------
# Alert threshold evaluation
# ---------------------------------------------------------------------------


@dataclass
class AlertThreshold:
    metric: str
    warning_threshold: float
    critical_threshold: float
    emergency_threshold: float


DEFAULT_ALERT_THRESHOLDS = [
    AlertThreshold("rul_days", warning_threshold=30, critical_threshold=14, emergency_threshold=7),
    AlertThreshold("health_index", warning_threshold=60, critical_threshold=40, emergency_threshold=20),
    AlertThreshold("failure_probability_7d", warning_threshold=0.1, critical_threshold=0.3, emergency_threshold=0.6),
    AlertThreshold("risk_score", warning_threshold=40, critical_threshold=60, emergency_threshold=80),
]


def evaluate_alert_thresholds(
    prediction: RULPrediction,
    thresholds: list[AlertThreshold] | None = None,
) -> list[dict]:
    """Evaluate a prediction against alert thresholds.

    Returns a list of triggered alerts with severity.
    """
    thresholds = thresholds or DEFAULT_ALERT_THRESHOLDS
    alerts: list[dict] = []

    for t in thresholds:
        value = getattr(prediction, t.metric, None)
        if value is None:
            continue

        # For RUL and health_index, lower is worse; for probabilities and risk, higher is worse
        increasing_bad = t.metric in ("failure_probability_7d", "risk_score")

        severity = None
        if increasing_bad:
            if value >= t.emergency_threshold:
                severity = "emergency"
            elif value >= t.critical_threshold:
                severity = "critical"
            elif value >= t.warning_threshold:
                severity = "warning"
        else:
            if value <= t.emergency_threshold:
                severity = "emergency"
            elif value <= t.critical_threshold:
                severity = "critical"
            elif value <= t.warning_threshold:
                severity = "warning"

        if severity:
            alerts.append({
                "metric": t.metric,
                "value": value,
                "severity": severity,
                "threshold": (
                    t.emergency_threshold
                    if severity == "emergency"
                    else t.critical_threshold if severity == "critical" else t.warning_threshold
                ),
            })

    return alerts
