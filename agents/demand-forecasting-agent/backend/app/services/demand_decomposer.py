"""Demand decomposition: trend, seasonality, residual separation.

Implements an STL-like iterative decomposition with support for both
additive (Y = T + S + R) and multiplicative (Y = T * S * R) models.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class DecompositionResult:
    """Container for decomposed demand components."""

    original: list[float]
    trend: list[float]
    seasonal: list[float]
    residual: list[float]
    model_type: str  # "additive" | "multiplicative"
    seasonal_period: int
    trend_direction: str  # "increasing" | "decreasing" | "flat"
    seasonality_strength: float  # 0-1
    seasonal_indices: list[float] = field(default_factory=list)


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _moving_average(data: list[float], window: int) -> list[float]:
    """Centered moving average. Returns same-length list with None-equivalent=NaN padding."""
    n = len(data)
    result = [float("nan")] * n
    half = window // 2

    if window % 2 == 0:
        # For even window, use 2xMA approach
        for i in range(half, n - half):
            avg1 = sum(data[i - half: i + half]) / window
            if i + half < n:
                avg2 = sum(data[i - half + 1: i + half + 1]) / window
                result[i] = (avg1 + avg2) / 2.0
            else:
                result[i] = avg1
    else:
        for i in range(half, n - half):
            result[i] = sum(data[i - half: i + half + 1]) / window

    return result


def _fill_nan_edges(data: list[float]) -> list[float]:
    """Fill NaN values at edges using nearest valid value."""
    result = list(data)
    n = len(result)

    # Find first valid
    first_valid = 0
    for i in range(n):
        if not math.isnan(result[i]):
            first_valid = i
            break

    # Fill leading NaN
    for i in range(first_valid):
        result[i] = result[first_valid]

    # Find last valid
    last_valid = n - 1
    for i in range(n - 1, -1, -1):
        if not math.isnan(result[i]):
            last_valid = i
            break

    # Fill trailing NaN
    for i in range(last_valid + 1, n):
        result[i] = result[last_valid]

    return result


def _linear_trend(data: list[float]) -> tuple[float, float]:
    """Return (intercept, slope) from OLS on indices 0..n-1."""
    n = len(data)
    if n < 2:
        return (_mean(data), 0.0)
    x_mean = (n - 1) / 2.0
    y_mean = _mean(data)
    num = sum((i - x_mean) * (data[i] - y_mean) for i in range(n))
    den = sum((i - x_mean) ** 2 for i in range(n))
    slope = num / den if den != 0 else 0.0
    intercept = y_mean - slope * x_mean
    return intercept, slope


def extract_trend(data: list[float], period: int = 12) -> list[float]:
    """Extract trend using centered moving average with edge filling."""
    ma = _moving_average(data, period)
    return _fill_nan_edges(ma)


def extract_seasonal_indices(
    data: list[float],
    trend: list[float],
    period: int,
    multiplicative: bool = True,
) -> list[float]:
    """Calculate seasonal indices from detrended data."""
    n = len(data)

    # Detrend
    if multiplicative:
        detrended = [
            data[i] / trend[i] if trend[i] != 0 and not math.isnan(trend[i]) else 1.0
            for i in range(n)
        ]
    else:
        detrended = [
            data[i] - trend[i] if not math.isnan(trend[i]) else 0.0
            for i in range(n)
        ]

    # Average by season position
    indices = []
    for s in range(period):
        vals = [detrended[i] for i in range(s, n, period) if not math.isnan(detrended[i])]
        indices.append(_mean(vals) if vals else (1.0 if multiplicative else 0.0))

    # Normalize: multiplicative indices should average to 1.0
    if multiplicative:
        avg = _mean(indices) if indices else 1.0
        if avg != 0:
            indices = [idx / avg for idx in indices]
    else:
        avg = _mean(indices)
        indices = [idx - avg for idx in indices]

    return indices


def compute_seasonality_strength(
    data: list[float],
    trend: list[float],
    seasonal: list[float],
    residual: list[float],
    multiplicative: bool,
) -> float:
    """Compute seasonality strength metric (0-1).

    Strength = 1 - Var(residual) / Var(detrended)
    """
    if multiplicative:
        detrended = [d / t if t != 0 else 1.0 for d, t in zip(data, trend)]
    else:
        detrended = [d - t for d, t in zip(data, trend)]

    var_resid = _variance(residual)
    var_detrend = _variance(detrended)

    if var_detrend == 0:
        return 0.0

    strength = max(0.0, 1.0 - var_resid / var_detrend)
    return min(1.0, strength)


def _variance(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def _trend_direction(trend: list[float]) -> str:
    """Classify trend as increasing, decreasing, or flat."""
    if len(trend) < 2:
        return "flat"
    _, slope = _linear_trend(trend)
    avg = _mean(trend) if _mean(trend) != 0 else 1.0
    relative_slope = slope * len(trend) / abs(avg) if avg != 0 else 0.0

    if relative_slope > 0.05:
        return "increasing"
    elif relative_slope < -0.05:
        return "decreasing"
    return "flat"


def select_model_type(data: list[float]) -> str:
    """Choose additive vs multiplicative based on data characteristics."""
    if any(v <= 0 for v in data):
        return "additive"

    # Check if seasonal amplitude scales with level
    n = len(data)
    if n < 24:
        return "additive"

    half = n // 2
    first_half_std = math.sqrt(_variance(data[:half])) if _variance(data[:half]) > 0 else 0
    second_half_std = math.sqrt(_variance(data[half:])) if _variance(data[half:]) > 0 else 0
    first_half_mean = _mean(data[:half])
    second_half_mean = _mean(data[half:])

    if first_half_mean == 0 or second_half_mean == 0:
        return "additive"

    cv_first = first_half_std / first_half_mean
    cv_second = second_half_std / second_half_mean

    # If CV is roughly constant, multiplicative is appropriate
    if abs(cv_first - cv_second) < 0.2:
        return "multiplicative"
    return "additive"


def decompose(
    data: list[float],
    period: int = 12,
    model_type: str = "auto",
    iterations: int = 3,
) -> DecompositionResult:
    """Perform STL-like seasonal decomposition.

    Parameters
    ----------
    data : list[float]
        Time series of demand values.
    period : int
        Seasonal period (e.g. 12 for monthly data with yearly seasonality).
    model_type : str
        "additive", "multiplicative", or "auto".
    iterations : int
        Number of refinement iterations for robustness.
    """
    if len(data) < 2 * period:
        raise ValueError(f"Need at least {2 * period} observations for period={period}")

    if model_type == "auto":
        model_type = select_model_type(data)

    multiplicative = model_type == "multiplicative"
    n = len(data)

    # Step 1 – initial trend
    trend = extract_trend(data, period)

    # Iterative refinement
    seasonal_full: list[float] = [1.0 if multiplicative else 0.0] * n

    for _ in range(iterations):
        # Step 2 – seasonal indices
        indices = extract_seasonal_indices(data, trend, period, multiplicative)

        # Expand indices to full length
        seasonal_full = [indices[i % period] for i in range(n)]

        # Step 3 – seasonally adjust
        if multiplicative:
            adjusted = [
                data[i] / seasonal_full[i] if seasonal_full[i] != 0 else data[i]
                for i in range(n)
            ]
        else:
            adjusted = [data[i] - seasonal_full[i] for i in range(n)]

        # Step 4 – re-estimate trend from adjusted data
        trend = extract_trend(adjusted, period)

    # Step 5 – residual
    if multiplicative:
        residual = [
            data[i] / (trend[i] * seasonal_full[i])
            if trend[i] != 0 and seasonal_full[i] != 0
            else 1.0
            for i in range(n)
        ]
    else:
        residual = [data[i] - trend[i] - seasonal_full[i] for i in range(n)]

    strength = compute_seasonality_strength(data, trend, seasonal_full, residual, multiplicative)
    direction = _trend_direction(trend)

    return DecompositionResult(
        original=list(data),
        trend=trend,
        seasonal=seasonal_full,
        residual=residual,
        model_type=model_type,
        seasonal_period=period,
        trend_direction=direction,
        seasonality_strength=strength,
        seasonal_indices=extract_seasonal_indices(data, trend, period, multiplicative),
    )


def test_white_noise(residuals: list[float], max_lag: int = 10) -> dict:
    """Ljung-Box-like test for autocorrelation in residuals."""
    n = len(residuals)
    if n < max_lag + 1:
        return {"is_white_noise": True, "max_autocorrelation": 0.0}

    m = _mean(residuals)
    var = sum((r - m) ** 2 for r in residuals)
    if var == 0:
        return {"is_white_noise": True, "max_autocorrelation": 0.0}

    max_acf = 0.0
    for lag in range(1, max_lag + 1):
        acf = sum((residuals[i] - m) * (residuals[i - lag] - m) for i in range(lag, n)) / var
        max_acf = max(max_acf, abs(acf))

    # Bartlett bound for significance
    bound = 1.96 / math.sqrt(n)
    return {
        "is_white_noise": max_acf < bound,
        "max_autocorrelation": round(max_acf, 4),
        "significance_bound": round(bound, 4),
    }
