"""Statistical anomaly detection for sensor time-series data.

Supports Z-score, IQR, rate-of-change, multi-sensor correlation, and contextual
anomaly detection.  Each method returns a list of ``AnomalyResult`` dicts that
can be persisted or surfaced to the agent.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class AnomalyResult:
    """Single detected anomaly."""

    sensor_id: str
    timestamp: datetime
    value: float
    expected_value: float
    anomaly_score: float  # 0-100
    severity: str  # info, warning, critical, emergency
    detection_method: str
    description: str


def _classify_severity(score: float) -> str:
    """Map a 0-100 anomaly score to a severity label."""
    if score >= 90:
        return "emergency"
    if score >= 70:
        return "critical"
    if score >= 40:
        return "warning"
    return "info"


# ---------------------------------------------------------------------------
# Z-score detection
# ---------------------------------------------------------------------------


def detect_zscore_anomalies(
    sensor_id: str,
    values: list[float],
    timestamps: list[datetime],
    threshold: float = 3.0,
    window_size: int | None = None,
) -> list[AnomalyResult]:
    """Detect anomalies where the value exceeds *threshold* standard deviations
    from the rolling mean.

    Parameters
    ----------
    sensor_id : str
        Identifier for the sensor.
    values : list[float]
        Ordered sensor readings.
    timestamps : list[datetime]
        Corresponding timestamps.
    threshold : float
        Number of standard deviations to flag (default 3.0).
    window_size : int or None
        Rolling window length.  ``None`` uses the full series.
    """
    if len(values) < 3:
        return []

    anomalies: list[AnomalyResult] = []
    n = len(values)
    win = window_size or n

    for i in range(n):
        start = max(0, i - win + 1)
        window = values[start : i + 1]
        if len(window) < 2:
            continue
        mean = statistics.mean(window)
        std = statistics.pstdev(window)
        if std == 0:
            continue
        z = abs(values[i] - mean) / std
        if z >= threshold:
            score = min(100.0, (z / threshold) * 50 + 25)
            anomalies.append(
                AnomalyResult(
                    sensor_id=sensor_id,
                    timestamp=timestamps[i],
                    value=values[i],
                    expected_value=round(mean, 4),
                    anomaly_score=round(score, 2),
                    severity=_classify_severity(score),
                    detection_method="zscore",
                    description=f"Z-score {z:.2f} exceeds threshold {threshold}",
                )
            )
    return anomalies


# ---------------------------------------------------------------------------
# IQR detection
# ---------------------------------------------------------------------------


def detect_iqr_anomalies(
    sensor_id: str,
    values: list[float],
    timestamps: list[datetime],
    multiplier: float = 1.5,
) -> list[AnomalyResult]:
    """Flag values outside *Q1 - multiplier*IQR* .. *Q3 + multiplier*IQR*."""
    if len(values) < 4:
        return []

    sorted_vals = sorted(values)
    n = len(sorted_vals)
    q1 = sorted_vals[n // 4]
    q3 = sorted_vals[(3 * n) // 4]
    iqr = q3 - q1
    if iqr == 0:
        return []

    lower = q1 - multiplier * iqr
    upper = q3 + multiplier * iqr
    median = statistics.median(values)

    anomalies: list[AnomalyResult] = []
    for i, v in enumerate(values):
        if v < lower or v > upper:
            distance = max(abs(v - lower), abs(v - upper))
            score = min(100.0, (distance / iqr) * 30 + 20)
            anomalies.append(
                AnomalyResult(
                    sensor_id=sensor_id,
                    timestamp=timestamps[i],
                    value=v,
                    expected_value=round(median, 4),
                    anomaly_score=round(score, 2),
                    severity=_classify_severity(score),
                    detection_method="iqr",
                    description=f"Value {v:.2f} outside IQR bounds [{lower:.2f}, {upper:.2f}]",
                )
            )
    return anomalies


# ---------------------------------------------------------------------------
# Rate-of-change detection
# ---------------------------------------------------------------------------


def detect_rate_of_change_anomalies(
    sensor_id: str,
    values: list[float],
    timestamps: list[datetime],
    multiplier: float = 5.0,
) -> list[AnomalyResult]:
    """Detect sudden spikes/drops where the change between consecutive readings
    exceeds *multiplier* times the average absolute change."""
    if len(values) < 3:
        return []

    deltas = [abs(values[i] - values[i - 1]) for i in range(1, len(values))]
    avg_delta = statistics.mean(deltas) if deltas else 0
    if avg_delta == 0:
        return []

    threshold = multiplier * avg_delta
    anomalies: list[AnomalyResult] = []
    for i in range(1, len(values)):
        delta = abs(values[i] - values[i - 1])
        if delta >= threshold:
            ratio = delta / avg_delta
            score = min(100.0, ratio * 10 + 20)
            anomalies.append(
                AnomalyResult(
                    sensor_id=sensor_id,
                    timestamp=timestamps[i],
                    value=values[i],
                    expected_value=round(values[i - 1], 4),
                    anomaly_score=round(score, 2),
                    severity=_classify_severity(score),
                    detection_method="rate_of_change",
                    description=f"Rate of change {delta:.2f} exceeds threshold {threshold:.2f} (ratio {ratio:.1f}x)",
                )
            )
    return anomalies


# ---------------------------------------------------------------------------
# Multi-sensor correlation
# ---------------------------------------------------------------------------


@dataclass
class SensorStream:
    sensor_id: str
    values: list[float]
    timestamps: list[datetime]


def detect_multi_sensor_anomalies(
    streams: list[SensorStream],
    zscore_threshold: float = 3.0,
    min_simultaneous: int = 2,
    time_tolerance_seconds: float = 60.0,
) -> list[AnomalyResult]:
    """Detect anomalies that appear simultaneously across multiple sensors,
    increasing confidence.

    For each timestamp bucket (within *time_tolerance_seconds*), if at least
    *min_simultaneous* sensors show z-score anomalies, emit a correlated anomaly
    with boosted score.
    """
    per_sensor: dict[str, list[AnomalyResult]] = {}
    for s in streams:
        per_sensor[s.sensor_id] = detect_zscore_anomalies(
            s.sensor_id, s.values, s.timestamps, threshold=zscore_threshold
        )

    all_anomalies: list[tuple[datetime, AnomalyResult]] = []
    for sid, anoms in per_sensor.items():
        for a in anoms:
            all_anomalies.append((a.timestamp, a))

    all_anomalies.sort(key=lambda x: x[0])

    correlated: list[AnomalyResult] = []
    used: set[int] = set()

    for i, (t_i, a_i) in enumerate(all_anomalies):
        if i in used:
            continue
        group = [a_i]
        group_sensors = {a_i.sensor_id}
        used.add(i)
        for j in range(i + 1, len(all_anomalies)):
            if j in used:
                continue
            t_j, a_j = all_anomalies[j]
            diff = abs((t_j - t_i).total_seconds())
            if diff > time_tolerance_seconds:
                break
            if a_j.sensor_id not in group_sensors:
                group.append(a_j)
                group_sensors.add(a_j.sensor_id)
                used.add(j)

        if len(group) >= min_simultaneous:
            avg_score = statistics.mean([a.anomaly_score for a in group])
            boosted_score = min(100.0, avg_score * (1 + 0.2 * len(group)))
            sensor_ids = ", ".join(sorted(group_sensors))
            correlated.append(
                AnomalyResult(
                    sensor_id=group[0].sensor_id,
                    timestamp=group[0].timestamp,
                    value=group[0].value,
                    expected_value=group[0].expected_value,
                    anomaly_score=round(boosted_score, 2),
                    severity=_classify_severity(boosted_score),
                    detection_method="multi_sensor_correlation",
                    description=f"Correlated anomaly across {len(group)} sensors: {sensor_ids}",
                )
            )
    return correlated


# ---------------------------------------------------------------------------
# Contextual anomaly detection
# ---------------------------------------------------------------------------


def detect_contextual_anomalies(
    sensor_id: str,
    values: list[float],
    timestamps: list[datetime],
    operating_loads: list[float],
    load_buckets: int = 3,
    zscore_threshold: float = 3.0,
) -> list[AnomalyResult]:
    """Detect contextual anomalies: a value that is normal at one operating load
    may be anomalous at another.

    Readings are bucketed by operating load (low / medium / high).  Z-score
    detection runs within each bucket.
    """
    if len(values) < 4 or len(operating_loads) != len(values):
        return []

    min_load = min(operating_loads)
    max_load = max(operating_loads)
    load_range = max_load - min_load
    if load_range == 0:
        return detect_zscore_anomalies(sensor_id, values, timestamps, zscore_threshold)

    bucket_size = load_range / load_buckets
    buckets: dict[int, tuple[list[float], list[datetime]]] = {b: ([], []) for b in range(load_buckets)}

    for i, load in enumerate(operating_loads):
        b = min(int((load - min_load) / bucket_size), load_buckets - 1)
        buckets[b][0].append(values[i])
        buckets[b][1].append(timestamps[i])

    anomalies: list[AnomalyResult] = []
    bucket_labels = {0: "low", 1: "medium", 2: "high"}
    for b, (bvals, btimes) in buckets.items():
        if len(bvals) < 3:
            continue
        results = detect_zscore_anomalies(sensor_id, bvals, btimes, zscore_threshold)
        label = bucket_labels.get(b, f"bucket_{b}")
        for r in results:
            r.detection_method = "contextual"
            r.description = f"Anomaly at {label} load context: {r.description}"
        anomalies.extend(results)
    return anomalies


# ---------------------------------------------------------------------------
# Composite anomaly scoring
# ---------------------------------------------------------------------------


def compute_composite_anomaly_score(
    zscore_anomalies: list[AnomalyResult],
    iqr_anomalies: list[AnomalyResult],
    roc_anomalies: list[AnomalyResult],
    multi_anomalies: list[AnomalyResult],
    contextual_anomalies: list[AnomalyResult],
    weights: dict[str, float] | None = None,
) -> float:
    """Compute a single 0-100 composite anomaly score from multiple methods.

    Each method's max score is weighted and combined.
    """
    default_weights = {
        "zscore": 0.25,
        "iqr": 0.15,
        "rate_of_change": 0.20,
        "multi_sensor_correlation": 0.25,
        "contextual": 0.15,
    }
    w = weights or default_weights

    def _max_score(results: list[AnomalyResult]) -> float:
        return max((r.anomaly_score for r in results), default=0.0)

    composite = (
        w.get("zscore", 0) * _max_score(zscore_anomalies)
        + w.get("iqr", 0) * _max_score(iqr_anomalies)
        + w.get("rate_of_change", 0) * _max_score(roc_anomalies)
        + w.get("multi_sensor_correlation", 0) * _max_score(multi_anomalies)
        + w.get("contextual", 0) * _max_score(contextual_anomalies)
    )
    return round(min(100.0, composite), 2)
