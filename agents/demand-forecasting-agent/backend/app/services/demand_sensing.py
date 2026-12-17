"""Demand sensing: short-term signal detection, structural breaks,
leading indicators, new product launch modelling, and end-of-life detection.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class DemandSignal:
    """Detected demand signal."""

    signal_type: str  # structural_break, trend_change, outlier, regime_change, eol, new_product
    period_index: int
    severity: str  # low, medium, high
    description: str
    recommended_action: str
    confidence: float  # 0-1


@dataclass
class SensingResult:
    """Aggregate demand sensing output."""

    signals: list[DemandSignal]
    adjusted_forecast: list[float] | None
    overall_confidence: float


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _std(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def _std_floor(std: float, level: float) -> float:
    """Keep a z-score finite when history is perfectly flat: use 1% of the level as the spread,
    so any real departure from a flat series still stands out."""
    return std if std > 0 else max(abs(level) * 0.01, 1e-9)


# ── CUSUM (Cumulative Sum Control Chart) ─────────────────────────────────

def cusum(
    data: list[float],
    target: float | None = None,
    threshold: float = 5.0,
    drift: float = 0.5,
) -> list[dict]:
    """Page's CUSUM test for structural breaks.

    Returns list of break points (index, direction, cumulative_sum).
    """
    if not data or len(data) < 3:
        return []

    if target is None:
        target = _mean(data)

    std = _std(data) if _std(data) > 0 else 1.0
    k = drift * std  # allowance

    s_pos = 0.0
    s_neg = 0.0
    breaks = []

    for i, x in enumerate(data):
        s_pos = max(0, s_pos + (x - target) - k)
        s_neg = max(0, s_neg - (x - target) - k)

        if s_pos > threshold * std:
            breaks.append({"index": i, "direction": "upward", "cusum": round(s_pos, 2)})
            s_pos = 0.0

        if s_neg > threshold * std:
            breaks.append({"index": i, "direction": "downward", "cusum": round(s_neg, 2)})
            s_neg = 0.0

    return breaks


# ── Regime Change Detection ──────────────────────────────────────────────

def detect_regime_change(
    data: list[float],
    min_segment: int = 6,
    significance_factor: float = 2.0,
) -> list[dict]:
    """Detect regime changes by comparing mean/variance of segments.

    Slides a split point across the series and finds where segment means
    differ most relative to pooled variance.
    """
    n = len(data)
    if n < 2 * min_segment:
        return []

    best_score = 0.0
    best_split = -1

    for split in range(min_segment, n - min_segment):
        left = data[:split]
        right = data[split:]
        diff = abs(_mean(left) - _mean(right))
        # Spread within the segments; the whole series' std would include the shift itself
        pooled_std = math.sqrt((_std(left) ** 2 + _std(right) ** 2) / 2)
        score = diff / _std_floor(pooled_std, _mean(data))

        if score > best_score:
            best_score = score
            best_split = split

    regimes = []
    if best_score > significance_factor and best_split > 0:
        left_mean = _mean(data[:best_split])
        right_mean = _mean(data[best_split:])
        direction = "increase" if right_mean > left_mean else "decrease"
        regimes.append({
            "split_index": best_split,
            "score": round(best_score, 2),
            "left_mean": round(left_mean, 2),
            "right_mean": round(right_mean, 2),
            "direction": direction,
            "magnitude_pct": round(abs(right_mean - left_mean) / left_mean * 100, 1) if left_mean != 0 else 0.0,
        })

    return regimes


# ── Outlier Detection ────────────────────────────────────────────────────

def detect_outliers(
    data: list[float],
    window: int = 6,
    threshold: float = 3.0,
) -> list[dict]:
    """Detect outliers using rolling mean/std deviation."""
    if len(data) < window + 1:
        return []

    outliers = []
    for i in range(window, len(data)):
        segment = data[i - window: i]
        seg_mean = _mean(segment)
        seg_std = _std_floor(_std(segment), seg_mean)

        z = abs(data[i] - seg_mean) / seg_std
        if z > threshold:
            direction = "spike" if data[i] > seg_mean else "drop"
            outliers.append({
                "index": i,
                "value": data[i],
                "expected": round(seg_mean, 2),
                "z_score": round(z, 2),
                "direction": direction,
            })

    return outliers


# ── Trend Change Detection ───────────────────────────────────────────────

def detect_trend_change(
    data: list[float],
    window: int = 6,
) -> list[dict]:
    """Detect inflection points where the trend reverses direction."""
    if len(data) < 2 * window:
        return []

    changes = []
    prev_slope = None

    for i in range(window, len(data) - window):
        left = data[i - window: i]
        right = data[i: i + window]

        # Simple slope via linear regression
        left_slope = _slope(left)
        right_slope = _slope(right)

        if prev_slope is not None:
            # Check for sign change
            if left_slope > 0 and right_slope < 0:
                changes.append({
                    "index": i,
                    "type": "peak",
                    "left_slope": round(left_slope, 3),
                    "right_slope": round(right_slope, 3),
                })
            elif left_slope < 0 and right_slope > 0:
                changes.append({
                    "index": i,
                    "type": "trough",
                    "left_slope": round(left_slope, 3),
                    "right_slope": round(right_slope, 3),
                })

        prev_slope = right_slope

    return changes


def _slope(data: list[float]) -> float:
    """Simple OLS slope."""
    n = len(data)
    if n < 2:
        return 0.0
    x_mean = (n - 1) / 2.0
    y_mean = _mean(data)
    num = sum((i - x_mean) * (data[i] - y_mean) for i in range(n))
    den = sum((i - x_mean) ** 2 for i in range(n))
    return num / den if den != 0 else 0.0


# ── Leading Indicator Correlation ────────────────────────────────────────

def correlate_leading_indicator(
    demand: list[float],
    indicator: list[float],
    max_lag: int = 6,
) -> dict:
    """Find the lag at which a leading indicator best correlates with demand."""
    if len(demand) != len(indicator) or len(demand) < max_lag + 3:
        return {"best_lag": 0, "correlation": 0.0}

    best_corr = 0.0
    best_lag = 0

    for lag in range(0, max_lag + 1):
        if lag >= len(demand):
            break
        d = demand[lag:]
        ind = indicator[:len(d)]

        if len(d) < 3:
            continue

        corr = _pearson(d, ind)
        if abs(corr) > abs(best_corr):
            best_corr = corr
            best_lag = lag

    return {
        "best_lag": best_lag,
        "correlation": round(best_corr, 4),
        "direction": "positive" if best_corr > 0 else "negative",
    }


def _pearson(x: list[float], y: list[float]) -> float:
    """Pearson correlation coefficient."""
    n = min(len(x), len(y))
    if n < 2:
        return 0.0
    mx, my = _mean(x[:n]), _mean(y[:n])
    num = sum((x[i] - mx) * (y[i] - my) for i in range(n))
    dx = math.sqrt(sum((x[i] - mx) ** 2 for i in range(n)))
    dy = math.sqrt(sum((y[i] - my) ** 2 for i in range(n)))
    if dx == 0 or dy == 0:
        return 0.0
    return num / (dx * dy)


# ── New Product Launch (Analogous Modelling) ─────────────────────────────

def analogous_product_forecast(
    similar_product_launches: list[list[float]],
    weights: list[float] | None = None,
    horizon: int = 12,
) -> list[float]:
    """Forecast new product demand based on similar past launches.

    Parameters
    ----------
    similar_product_launches : list of demand series from analogous products
    weights : importance weights for each analogous product (default: equal)
    horizon : forecast horizon
    """
    if not similar_product_launches:
        return [0.0] * horizon

    n_products = len(similar_product_launches)
    if weights is None:
        weights = [1.0 / n_products] * n_products
    else:
        total_w = sum(weights)
        weights = [w / total_w for w in weights]

    forecast = []
    for h in range(horizon):
        val = 0.0
        w_sum = 0.0
        for i, series in enumerate(similar_product_launches):
            if h < len(series):
                val += weights[i] * series[h]
                w_sum += weights[i]
        forecast.append(val / w_sum if w_sum > 0 else 0.0)

    return forecast


# ── End-of-Life Detection ────────────────────────────────────────────────

def detect_end_of_life(
    data: list[float],
    decline_threshold: float = -0.3,
    min_periods: int = 6,
) -> dict:
    """Detect if a product is approaching end-of-life.

    Looks for sustained declining trend in recent periods.
    """
    if len(data) < min_periods:
        return {"is_eol": False, "confidence": 0.0}

    recent = data[-min_periods:]
    slope = _slope(recent)

    # Normalize slope by mean demand
    avg = _mean(recent) if _mean(recent) != 0 else 1.0
    relative_slope = slope / avg * min_periods

    is_eol = relative_slope < decline_threshold

    # Check for consecutive decreases
    consecutive_drops = 0
    for i in range(1, len(recent)):
        if recent[i] < recent[i - 1]:
            consecutive_drops += 1

    decline_ratio = consecutive_drops / (len(recent) - 1)
    confidence = min(1.0, abs(relative_slope) * decline_ratio * 2)

    # Estimate last-time-buy quantity
    if is_eol and avg > 0:
        remaining_demand = max(0, avg * (1 + relative_slope) * 6)  # 6-month runway
    else:
        remaining_demand = 0.0

    return {
        "is_eol": is_eol,
        "confidence": round(confidence, 3),
        "decline_rate": round(relative_slope, 4),
        "consecutive_drops": consecutive_drops,
        "last_time_buy_qty": round(remaining_demand, 0),
    }


# ── Short-Term Forecast Adjustment ──────────────────────────────────────

def blend_forecast_with_signal(
    statistical_forecast: list[float],
    recent_demand: list[float],
    blend_weight: float = 0.3,
) -> list[float]:
    """Blend statistical forecast with recent demand signal.

    For short-term horizons, gives more weight to recent actuals.
    blend_weight = weight given to the signal (recent trend).
    """
    if not statistical_forecast:
        return []

    if len(recent_demand) < 2:
        return list(statistical_forecast)

    # Recent trend
    recent_avg = _mean(recent_demand[-3:]) if len(recent_demand) >= 3 else _mean(recent_demand)
    recent_slope = _slope(recent_demand) if len(recent_demand) >= 3 else 0.0

    adjusted = []
    for h, sf in enumerate(statistical_forecast):
        signal_value = recent_avg + recent_slope * (h + 1)
        # Blend weight decays with horizon
        effective_weight = blend_weight * math.exp(-0.1 * h)
        blended = (1 - effective_weight) * sf + effective_weight * signal_value
        adjusted.append(max(0.0, blended))

    return adjusted


# ── Comprehensive Sensing ────────────────────────────────────────────────

def sense_demand(
    data: list[float],
    statistical_forecast: list[float] | None = None,
    leading_indicators: dict[str, list[float]] | None = None,
) -> SensingResult:
    """Run all demand sensing checks and return aggregate results."""
    signals: list[DemandSignal] = []

    # 1) Structural breaks (CUSUM)
    breaks = cusum(data)
    for b in breaks:
        signals.append(DemandSignal(
            signal_type="structural_break",
            period_index=b["index"],
            severity="high",
            description=f"CUSUM {b['direction']} break at period {b['index']} (CUSUM={b['cusum']})",
            recommended_action="Review recent market events; consider model re-estimation",
            confidence=0.85,
        ))

    # 2) Regime changes
    regimes = detect_regime_change(data)
    for r in regimes:
        signals.append(DemandSignal(
            signal_type="regime_change",
            period_index=r["split_index"],
            severity="high" if r["magnitude_pct"] > 20 else "medium",
            description=f"Demand regime {r['direction']} of {r['magnitude_pct']}% at period {r['split_index']}",
            recommended_action="Update baseline and re-forecast using post-change data only",
            confidence=min(0.95, r["score"] / 5.0),
        ))

    # 3) Outliers
    outliers = detect_outliers(data)
    for o in outliers:
        signals.append(DemandSignal(
            signal_type="outlier",
            period_index=o["index"],
            severity="medium",
            description=f"Demand {o['direction']} at period {o['index']}: {o['value']} vs expected {o['expected']}",
            recommended_action="Investigate root cause; decide whether to include in model",
            confidence=min(0.95, o["z_score"] / 5.0),
        ))

    # 4) Trend changes
    trend_changes = detect_trend_change(data)
    for tc in trend_changes:
        signals.append(DemandSignal(
            signal_type="trend_change",
            period_index=tc["index"],
            severity="medium",
            description=f"Trend inflection ({tc['type']}) at period {tc['index']}",
            recommended_action="Monitor if temporary or permanent shift",
            confidence=0.7,
        ))

    # 5) End-of-life check
    eol = detect_end_of_life(data)
    if eol["is_eol"]:
        signals.append(DemandSignal(
            signal_type="eol",
            period_index=len(data) - 1,
            severity="high",
            description=f"Product may be approaching end-of-life (decline rate: {eol['decline_rate']:.1%})",
            recommended_action=f"Plan last-time-buy of ~{int(eol['last_time_buy_qty'])} units",
            confidence=eol["confidence"],
        ))

    # 6) Leading indicator correlations
    if leading_indicators:
        for name, indicator in leading_indicators.items():
            corr = correlate_leading_indicator(data, indicator)
            if abs(corr["correlation"]) > 0.5:
                signals.append(DemandSignal(
                    signal_type="leading_indicator",
                    period_index=len(data) - 1,
                    severity="low",
                    description=f"Leading indicator '{name}' correlates at r={corr['correlation']} with lag={corr['best_lag']}",
                    recommended_action=f"Incorporate '{name}' as a predictor at {corr['best_lag']}-period lead",
                    confidence=abs(corr["correlation"]),
                ))

    # Adjusted forecast
    adjusted = None
    if statistical_forecast:
        adjusted = blend_forecast_with_signal(statistical_forecast, data)

    overall = _mean([s.confidence for s in signals]) if signals else 1.0

    return SensingResult(
        signals=signals,
        adjusted_forecast=adjusted,
        overall_confidence=round(overall, 3),
    )
