"""Statistical time-series forecasting models.

Implements SMA, EMA, Holt's Linear, Holt-Winters (additive & multiplicative),
Croston's method for intermittent demand, and automatic model selection.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ForecastResult:
    """Container for a forecasted series plus metadata."""

    values: list[float]
    lower: list[float]
    upper: list[float]
    method: str
    fitted: list[float] = field(default_factory=list)
    residuals: list[float] = field(default_factory=list)
    params: dict = field(default_factory=dict)


# ── Helpers ──────────────────────────────────────────────────────────────

def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _std(xs: list[float], ddof: int = 1) -> float:
    if len(xs) <= ddof:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - ddof))


def _z_score(confidence: float) -> float:
    """Approximate z-score for symmetric normal CI."""
    lookup = {
        0.80: 1.282, 0.85: 1.440, 0.90: 1.645,
        0.95: 1.960, 0.975: 2.241, 0.99: 2.576,
    }
    # closest key
    best = min(lookup.keys(), key=lambda k: abs(k - confidence))
    return lookup[best]


def _residual_std(actual: list[float], fitted: list[float]) -> float:
    residuals = [a - f for a, f in zip(actual, fitted) if f is not None]
    return _std(residuals, ddof=2) if len(residuals) > 2 else 0.0


def _prediction_intervals(
    forecast: list[float],
    residual_sd: float,
    confidence: float,
    horizon: int,
) -> tuple[list[float], list[float]]:
    z = _z_score(confidence)
    lower, upper = [], []
    for h, val in enumerate(forecast, start=1):
        width = z * residual_sd * math.sqrt(h)
        lower.append(max(0.0, val - width))
        upper.append(val + width)
    return lower, upper


# ── Simple Moving Average ────────────────────────────────────────────────

def sma(data: list[float], window: int = 3, horizon: int = 1, confidence: float = 0.95) -> ForecastResult:
    """Simple Moving Average forecast."""
    if len(data) < window:
        raise ValueError(f"Need at least {window} data points for SMA({window})")

    fitted: list[float] = [None] * window  # type: ignore[list-item]
    for i in range(window, len(data)):
        fitted.append(_mean(data[i - window: i]))

    last_avg = _mean(data[-window:])
    forecast = [last_avg] * horizon

    residual_sd = _residual_std(data[window:], fitted[window:])
    lower, upper = _prediction_intervals(forecast, residual_sd, confidence, horizon)
    residuals = [
        data[i] - fitted[i] for i in range(window, len(data))
    ]

    return ForecastResult(
        values=forecast, lower=lower, upper=upper, method="sma",
        fitted=fitted, residuals=residuals, params={"window": window},
    )


# ── Exponential Moving Average ───────────────────────────────────────────

def ema(data: list[float], span: int = 12, horizon: int = 1, confidence: float = 0.95) -> ForecastResult:
    """Exponential Moving Average (single exponential smoothing)."""
    if len(data) < 2:
        raise ValueError("Need at least 2 data points for EMA")

    alpha = 2.0 / (span + 1)
    fitted: list[float] = [data[0]]
    for i in range(1, len(data)):
        fitted.append(alpha * data[i] + (1 - alpha) * fitted[-1])

    forecast = [fitted[-1]] * horizon
    residual_sd = _residual_std(data, fitted)
    lower, upper = _prediction_intervals(forecast, residual_sd, confidence, horizon)
    residuals = [data[i] - fitted[i] for i in range(len(data))]

    return ForecastResult(
        values=forecast, lower=lower, upper=upper, method="ema",
        fitted=fitted, residuals=residuals, params={"alpha": alpha, "span": span},
    )


# ── Holt's Linear (Double Exponential Smoothing) ────────────────────────

def holt_linear(
    data: list[float],
    alpha: float = 0.3,
    beta: float = 0.1,
    horizon: int = 1,
    confidence: float = 0.95,
) -> ForecastResult:
    """Holt's double exponential smoothing (level + trend)."""
    if len(data) < 3:
        raise ValueError("Need at least 3 data points for Holt's linear")

    level = data[0]
    trend = data[1] - data[0]
    fitted: list[float] = [level + trend]

    for i in range(1, len(data)):
        new_level = alpha * data[i] + (1 - alpha) * (level + trend)
        new_trend = beta * (new_level - level) + (1 - beta) * trend
        level, trend = new_level, new_trend
        fitted.append(level + trend)

    # remove last (it's one-step-ahead past end of data)
    fitted = fitted[:-1]

    forecast = [level + (h + 1) * trend for h in range(horizon)]
    residual_sd = _residual_std(data, fitted)
    lower, upper = _prediction_intervals(forecast, residual_sd, confidence, horizon)
    residuals = [data[i] - fitted[i] for i in range(len(fitted))]

    return ForecastResult(
        values=forecast, lower=lower, upper=upper, method="holt",
        fitted=fitted, residuals=residuals,
        params={"alpha": alpha, "beta": beta},
    )


# ── Holt-Winters (Triple Exponential Smoothing) ─────────────────────────

def holt_winters(
    data: list[float],
    seasonal_period: int = 12,
    alpha: float = 0.3,
    beta: float = 0.1,
    gamma: float = 0.2,
    horizon: int = 1,
    confidence: float = 0.95,
    multiplicative: bool = True,
) -> ForecastResult:
    """Holt-Winters triple exponential smoothing."""
    n = len(data)
    m = seasonal_period
    if n < 2 * m:
        raise ValueError(f"Need at least {2 * m} data points for Holt-Winters with period {m}")

    # Initialize level & trend from first two complete seasons
    season1 = _mean(data[:m])
    season2 = _mean(data[m: 2 * m])
    level = season1
    trend = (season2 - season1) / m

    # Initialize seasonal indices
    seasonal: list[float] = []
    if multiplicative:
        for i in range(m):
            seasonal.append(data[i] / season1 if season1 != 0 else 1.0)
    else:
        for i in range(m):
            seasonal.append(data[i] - season1)

    fitted: list[float] = []

    for i in range(n):
        s_idx = i % m
        if multiplicative:
            fit_val = (level + trend) * seasonal[s_idx]
            new_level = alpha * (data[i] / seasonal[s_idx] if seasonal[s_idx] != 0 else data[i]) + (1 - alpha) * (level + trend)
            new_trend = beta * (new_level - level) + (1 - beta) * trend
            seasonal[s_idx] = gamma * (data[i] / new_level if new_level != 0 else 1.0) + (1 - gamma) * seasonal[s_idx]
        else:
            fit_val = level + trend + seasonal[s_idx]
            new_level = alpha * (data[i] - seasonal[s_idx]) + (1 - alpha) * (level + trend)
            new_trend = beta * (new_level - level) + (1 - beta) * trend
            seasonal[s_idx] = gamma * (data[i] - new_level) + (1 - gamma) * seasonal[s_idx]

        level, trend = new_level, new_trend
        fitted.append(fit_val)

    # Forecast
    forecast = []
    for h in range(1, horizon + 1):
        s_idx = (n + h - 1) % m
        if multiplicative:
            forecast.append((level + h * trend) * seasonal[s_idx])
        else:
            forecast.append(level + h * trend + seasonal[s_idx])

    # Ensure non-negative
    forecast = [max(0.0, v) for v in forecast]

    residual_sd = _residual_std(data, fitted)
    lower, upper = _prediction_intervals(forecast, residual_sd, confidence, horizon)
    residuals = [data[i] - fitted[i] for i in range(len(fitted))]

    method_name = "holt_winters_multiplicative" if multiplicative else "holt_winters_additive"
    return ForecastResult(
        values=forecast, lower=lower, upper=upper, method=method_name,
        fitted=fitted, residuals=residuals,
        params={"alpha": alpha, "beta": beta, "gamma": gamma, "seasonal_period": m},
    )


# ── Croston's Method (Intermittent Demand) ───────────────────────────────

def croston(
    data: list[float],
    alpha: float = 0.15,
    horizon: int = 1,
    confidence: float = 0.95,
) -> ForecastResult:
    """Croston's method for intermittent / lumpy demand with many zeros."""
    if len(data) < 3:
        raise ValueError("Need at least 3 data points for Croston")

    # Separate non-zero demands and inter-demand intervals
    demands: list[float] = []
    intervals: list[int] = []
    q = 0
    for val in data:
        q += 1
        if val > 0:
            demands.append(val)
            intervals.append(q)
            q = 0

    if len(demands) < 2:
        # Too few non-zero values – fall back to simple mean
        avg = _mean(data)
        forecast = [avg] * horizon
        return ForecastResult(
            values=forecast,
            lower=[max(0.0, avg * 0.5)] * horizon,
            upper=[avg * 1.5] * horizon,
            method="croston",
            fitted=[avg] * len(data),
            residuals=[d - avg for d in data],
            params={"alpha": alpha, "note": "fallback_to_mean"},
        )

    # Smooth demand sizes and inter-arrival intervals
    z = demands[0]  # smoothed demand size
    p = float(intervals[0])  # smoothed inter-arrival interval

    fitted_rates: list[float] = [z / p if p > 0 else 0.0]

    for i in range(1, len(demands)):
        z = alpha * demands[i] + (1 - alpha) * z
        p = alpha * intervals[i] + (1 - alpha) * p
        fitted_rates.append(z / p if p > 0 else 0.0)

    rate = z / p if p > 0 else 0.0
    forecast = [max(0.0, rate)] * horizon

    # Build fitted values at each original time step
    fitted = []
    rate_idx = 0
    cnt = 0
    current_rate = fitted_rates[0] if fitted_rates else 0.0
    for val in data:
        cnt += 1
        if val > 0 and rate_idx < len(fitted_rates):
            current_rate = fitted_rates[rate_idx]
            rate_idx += 1
        fitted.append(current_rate)

    residual_sd = _residual_std(data, fitted)
    lower, upper = _prediction_intervals(forecast, residual_sd, confidence, horizon)
    residuals = [data[i] - fitted[i] for i in range(len(data))]

    return ForecastResult(
        values=forecast, lower=lower, upper=upper, method="croston",
        fitted=fitted, residuals=residuals,
        params={"alpha": alpha, "smoothed_demand": z, "smoothed_interval": p},
    )


# ── Auto Model Selection ────────────────────────────────────────────────

def _has_seasonality(data: list[float], period: int = 12) -> bool:
    """Simple autocorrelation test at the seasonal lag."""
    if len(data) < 2 * period:
        return False
    n = len(data)
    m = _mean(data)
    var = sum((x - m) ** 2 for x in data)
    if var == 0:
        return False
    autocorr = sum((data[i] - m) * (data[i - period] - m) for i in range(period, n)) / var
    return autocorr > 0.3


def _has_trend(data: list[float]) -> bool:
    """Simple linear regression slope significance test."""
    n = len(data)
    if n < 4:
        return False
    x_mean = (n - 1) / 2.0
    y_mean = _mean(data)
    num = sum((i - x_mean) * (data[i] - y_mean) for i in range(n))
    den = sum((i - x_mean) ** 2 for i in range(n))
    if den == 0:
        return False
    slope = num / den
    # Rough significance: slope is "meaningful" if it explains > 5% range
    data_range = max(data) - min(data) if max(data) != min(data) else 1.0
    return abs(slope * n) / data_range > 0.15


def _is_intermittent(data: list[float], threshold: float = 0.3) -> bool:
    """Check if more than threshold fraction of values are zero."""
    if not data:
        return False
    zero_frac = sum(1 for v in data if v == 0) / len(data)
    return zero_frac >= threshold


def auto_select(
    data: list[float],
    seasonal_period: int = 12,
    horizon: int = 1,
    confidence: float = 0.95,
) -> ForecastResult:
    """Automatically select the best forecasting method based on data characteristics."""
    if not data or len(data) < 3:
        raise ValueError("Need at least 3 data points")

    # Check for intermittent demand first
    if _is_intermittent(data):
        return croston(data, horizon=horizon, confidence=confidence)

    has_season = _has_seasonality(data, seasonal_period)
    has_trnd = _has_trend(data)

    if has_season and len(data) >= 2 * seasonal_period:
        # Check if multiplicative is appropriate (all positive, ratio variation)
        all_positive = all(v > 0 for v in data)
        if all_positive:
            return holt_winters(data, seasonal_period=seasonal_period, horizon=horizon,
                                confidence=confidence, multiplicative=True)
        else:
            return holt_winters(data, seasonal_period=seasonal_period, horizon=horizon,
                                confidence=confidence, multiplicative=False)

    if has_trnd:
        return holt_linear(data, horizon=horizon, confidence=confidence)

    # Default: EMA (more responsive than SMA for flat data)
    return ema(data, horizon=horizon, confidence=confidence)
