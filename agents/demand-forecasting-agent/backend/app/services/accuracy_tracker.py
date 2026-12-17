"""Forecast accuracy measurement and tracking.

Implements MAPE, WMAPE, Bias, Tracking Signal, MAD, RMSE,
Forecast Value Added (FVA), accuracy by horizon and hierarchy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class AccuracyReport:
    """Comprehensive forecast accuracy report for a product."""

    product_id: str
    periods_evaluated: int
    mape: float
    wmape: float
    bias_pct: float
    tracking_signal: float
    mad: float
    rmse: float
    forecast_value_added: float | None
    is_biased: bool
    bias_direction: str  # "over" | "under" | "none"


@dataclass
class HorizonAccuracy:
    """Accuracy metrics for a specific forecast horizon."""

    horizon_months: int
    mape: float
    wmape: float
    bias_pct: float
    sample_size: int


# ── Core Metrics ─────────────────────────────────────────────────────────

def mape(actual: list[float], forecast: list[float]) -> float:
    """Mean Absolute Percentage Error.

    MAPE = (1/n) * sum(|A-F|/|A|) * 100
    Skips periods where actual is zero.
    """
    if len(actual) != len(forecast):
        raise ValueError("actual and forecast must have same length")
    errors = []
    for a, f in zip(actual, forecast):
        if a != 0:
            errors.append(abs(a - f) / abs(a))
    if not errors:
        return 0.0
    return (sum(errors) / len(errors)) * 100.0


def wmape(actual: list[float], forecast: list[float]) -> float:
    """Weighted Mean Absolute Percentage Error.

    WMAPE = sum(|A-F|) / sum(|A|) * 100
    More robust than MAPE for small actual values.
    """
    if len(actual) != len(forecast):
        raise ValueError("actual and forecast must have same length")
    total_error = sum(abs(a - f) for a, f in zip(actual, forecast))
    total_actual = sum(abs(a) for a in actual)
    if total_actual == 0:
        return 0.0
    return (total_error / total_actual) * 100.0


def bias(actual: list[float], forecast: list[float]) -> float:
    """Forecast bias as a percentage.

    Bias% = sum(F-A) / sum(A) * 100
    Positive = over-forecast, Negative = under-forecast.
    """
    if len(actual) != len(forecast):
        raise ValueError("actual and forecast must have same length")
    total_error = sum(f - a for a, f in zip(actual, forecast))
    total_actual = sum(actual)
    if total_actual == 0:
        return 0.0
    return (total_error / total_actual) * 100.0


def mad(actual: list[float], forecast: list[float]) -> float:
    """Mean Absolute Deviation."""
    if len(actual) != len(forecast):
        raise ValueError("actual and forecast must have same length")
    if not actual:
        return 0.0
    return sum(abs(a - f) for a, f in zip(actual, forecast)) / len(actual)


def rmse(actual: list[float], forecast: list[float]) -> float:
    """Root Mean Square Error."""
    if len(actual) != len(forecast):
        raise ValueError("actual and forecast must have same length")
    if not actual:
        return 0.0
    mse = sum((a - f) ** 2 for a, f in zip(actual, forecast)) / len(actual)
    return math.sqrt(mse)


def tracking_signal(actual: list[float], forecast: list[float]) -> float:
    """Tracking Signal = RSFE / MAD.

    Running Sum of Forecast Errors / Mean Absolute Deviation.
    If |TS| > 4, forecast may be systematically biased.
    """
    if len(actual) != len(forecast):
        raise ValueError("actual and forecast must have same length")
    if not actual:
        return 0.0

    rsfe = sum(f - a for a, f in zip(actual, forecast))
    mad_val = mad(actual, forecast)
    if mad_val == 0:
        return 0.0
    return rsfe / mad_val


# ── Forecast Value Added ─────────────────────────────────────────────────

def naive_forecast(actual: list[float]) -> list[float]:
    """Generate naive forecast (last-period value carried forward)."""
    if not actual:
        return []
    return [actual[0]] + actual[:-1]


def forecast_value_added(
    actual: list[float],
    forecast: list[float],
) -> float:
    """Forecast Value Added: improvement of forecast over naive.

    FVA = (WMAPE_naive - WMAPE_forecast) / WMAPE_naive * 100
    Positive = forecast adds value; negative = worse than naive.
    """
    if len(actual) != len(forecast):
        raise ValueError("actual and forecast must have same length")

    naive = naive_forecast(actual)
    wmape_naive = wmape(actual, naive)
    wmape_forecast = wmape(actual, forecast)

    if wmape_naive == 0:
        return 0.0
    return ((wmape_naive - wmape_forecast) / wmape_naive) * 100.0


# ── Outlier Detection ────────────────────────────────────────────────────

def detect_outliers(
    actual: list[float],
    forecast: list[float],
    threshold_sigma: float = 3.0,
) -> list[dict]:
    """Detect periods where forecast error exceeds threshold standard deviations."""
    if len(actual) != len(forecast):
        raise ValueError("actual and forecast must have same length")

    errors = [a - f for a, f in zip(actual, forecast)]
    if len(errors) < 3:
        return []

    mean_err = sum(errors) / len(errors)
    std_err = math.sqrt(sum((e - mean_err) ** 2 for e in errors) / (len(errors) - 1))

    if std_err == 0:
        return []

    outliers = []
    for i, err in enumerate(errors):
        z = abs(err - mean_err) / std_err
        if z > threshold_sigma:
            outliers.append({
                "period_index": i,
                "actual": actual[i],
                "forecast": forecast[i],
                "error": err,
                "z_score": round(z, 2),
            })

    return outliers


# ── Accuracy by Horizon ──────────────────────────────────────────────────

def accuracy_by_horizon(
    actual_by_horizon: dict[int, list[float]],
    forecast_by_horizon: dict[int, list[float]],
) -> list[HorizonAccuracy]:
    """Calculate accuracy metrics broken out by forecast horizon.

    Parameters
    ----------
    actual_by_horizon : dict mapping horizon_months -> actual values
    forecast_by_horizon : dict mapping horizon_months -> forecast values
    """
    results = []
    for h in sorted(actual_by_horizon.keys()):
        a = actual_by_horizon[h]
        f = forecast_by_horizon.get(h, [])
        if not a or not f or len(a) != len(f):
            continue
        results.append(HorizonAccuracy(
            horizon_months=h,
            mape=round(mape(a, f), 2),
            wmape=round(wmape(a, f), 2),
            bias_pct=round(bias(a, f), 2),
            sample_size=len(a),
        ))
    return results


# ── Accuracy by Hierarchy ────────────────────────────────────────────────

def accuracy_by_hierarchy(
    data: list[dict],
) -> dict[str, dict]:
    """Calculate accuracy at each hierarchy level.

    Parameters
    ----------
    data : list of dicts with keys: level, actual, forecast, product_id
    """
    from collections import defaultdict
    by_level: dict[str, tuple[list[float], list[float]]] = defaultdict(lambda: ([], []))

    for rec in data:
        lvl = rec["level"]
        by_level[lvl][0].append(rec["actual"])
        by_level[lvl][1].append(rec["forecast"])

    results = {}
    for level, (actuals, forecasts) in by_level.items():
        results[level] = {
            "mape": round(mape(actuals, forecasts), 2),
            "wmape": round(wmape(actuals, forecasts), 2),
            "bias_pct": round(bias(actuals, forecasts), 2),
            "sample_size": len(actuals),
        }
    return results


# ── Comprehensive Report ─────────────────────────────────────────────────

def generate_accuracy_report(
    product_id: str,
    actual: list[float],
    forecast: list[float],
    bias_threshold: float = 10.0,
    tracking_signal_limit: float = 4.0,
) -> AccuracyReport:
    """Generate a comprehensive accuracy report."""
    if len(actual) != len(forecast):
        raise ValueError("actual and forecast must have same length")

    mape_val = mape(actual, forecast)
    wmape_val = wmape(actual, forecast)
    bias_val = bias(actual, forecast)
    ts_val = tracking_signal(actual, forecast)
    mad_val = mad(actual, forecast)
    rmse_val = rmse(actual, forecast)

    try:
        fva_val = forecast_value_added(actual, forecast)
    except Exception:
        fva_val = None

    is_biased = abs(ts_val) > tracking_signal_limit or abs(bias_val) > bias_threshold
    if bias_val > bias_threshold:
        direction = "over"
    elif bias_val < -bias_threshold:
        direction = "under"
    else:
        direction = "none"

    return AccuracyReport(
        product_id=product_id,
        periods_evaluated=len(actual),
        mape=round(mape_val, 2),
        wmape=round(wmape_val, 2),
        bias_pct=round(bias_val, 2),
        tracking_signal=round(ts_val, 2),
        mad=round(mad_val, 2),
        rmse=round(rmse_val, 2),
        forecast_value_added=round(fva_val, 2) if fva_val is not None else None,
        is_biased=is_biased,
        bias_direction=direction,
    )
