"""Equipment degradation curve fitting and extrapolation.

Supports Weibull, exponential, and linear degradation models for predicting
time-to-failure from historical sensor data.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Optional


@dataclass
class DegradationModel:
    """Fitted degradation model with parameters and quality metrics."""

    model_type: str  # "weibull", "exponential", "linear"
    parameters: dict[str, float]
    r_squared: float
    residual_std: float
    time_to_threshold: Optional[float]  # hours until failure threshold reached
    current_value: float
    failure_threshold: float


@dataclass
class WeibullParams:
    beta: float  # shape parameter
    eta: float  # scale parameter (characteristic life)


@dataclass
class ExponentialParams:
    a: float  # amplitude
    b: float  # growth rate
    c: float  # offset


@dataclass
class LinearParams:
    slope: float
    intercept: float


# ---------------------------------------------------------------------------
# Weibull distribution
# ---------------------------------------------------------------------------


def weibull_cdf(t: float, beta: float, eta: float) -> float:
    """Weibull CDF: P(T <= t) = 1 - exp(-(t/eta)^beta)."""
    if t <= 0 or eta <= 0 or beta <= 0:
        return 0.0
    return 1.0 - math.exp(-((t / eta) ** beta))


def weibull_hazard_rate(t: float, beta: float, eta: float) -> float:
    """Weibull hazard rate: h(t) = (beta/eta) * (t/eta)^(beta-1)."""
    if t <= 0 or eta <= 0 or beta <= 0:
        return 0.0
    return (beta / eta) * ((t / eta) ** (beta - 1))


def weibull_reliability(t: float, beta: float, eta: float) -> float:
    """Weibull reliability: R(t) = exp(-(t/eta)^beta)."""
    return 1.0 - weibull_cdf(t, beta, eta)


def fit_weibull(failure_times: list[float]) -> WeibullParams:
    """Estimate Weibull parameters from failure time data using the method of
    moments (simplified).

    For production use one would use MLE or least-squares on Weibull paper;
    this is a reasonable closed-form approximation.
    """
    if len(failure_times) < 2:
        return WeibullParams(beta=1.0, eta=max(failure_times[0], 1.0) if failure_times else 100.0)

    positive_times = [t for t in failure_times if t > 0]
    if len(positive_times) < 2:
        return WeibullParams(beta=1.0, eta=100.0)

    mean_t = statistics.mean(positive_times)
    std_t = statistics.stdev(positive_times)

    # Coefficient of variation approach for beta estimation
    cv = std_t / mean_t if mean_t > 0 else 1.0
    # Approximate: beta ~ (cv)^(-1.086)  (rough empirical relationship)
    if cv > 0:
        beta = max(0.5, min(10.0, cv ** (-1.086)))
    else:
        beta = 1.0

    # eta from mean: E[T] = eta * Gamma(1 + 1/beta)
    gamma_approx = math.gamma(1 + 1 / beta)
    eta = mean_t / gamma_approx if gamma_approx > 0 else mean_t

    return WeibullParams(beta=round(beta, 4), eta=round(eta, 4))


def weibull_time_to_probability(target_prob: float, beta: float, eta: float) -> float:
    """Time at which cumulative failure probability reaches *target_prob*.

    Solve: target = 1 - exp(-(t/eta)^beta)  =>  t = eta * (-ln(1 - target))^(1/beta)
    """
    if target_prob <= 0:
        return 0.0
    if target_prob >= 1:
        return float("inf")
    return eta * ((-math.log(1 - target_prob)) ** (1 / beta))


# ---------------------------------------------------------------------------
# Exponential degradation: y(t) = a * exp(b*t) + c
# ---------------------------------------------------------------------------


def exponential_degradation(t: float, a: float, b: float, c: float) -> float:
    """Compute exponential degradation value at time *t*."""
    return a * math.exp(b * t) + c


def fit_exponential(
    times: list[float], values: list[float]
) -> ExponentialParams:
    """Fit y = a*exp(b*t) + c to observed sensor data using linearisation.

    Assumes the offset *c* is approximately the minimum observed value, then
    fits ln(y - c) = ln(a) + b*t via least squares.
    """
    if len(times) < 3 or len(values) < 3:
        return ExponentialParams(a=1.0, b=0.001, c=min(values) if values else 0.0)

    c_est = min(values) - 0.01 * (max(values) - min(values) + 1e-9)
    shifted = [v - c_est for v in values]

    # Filter non-positive shifted values
    valid = [(t, s) for t, s in zip(times, shifted) if s > 0]
    if len(valid) < 2:
        return ExponentialParams(a=1.0, b=0.001, c=c_est)

    ts = [v[0] for v in valid]
    log_s = [math.log(v[1]) for v in valid]

    # Least-squares: ln(y-c) = ln(a) + b*t
    n = len(ts)
    sum_t = sum(ts)
    sum_y = sum(log_s)
    sum_ty = sum(t * y for t, y in zip(ts, log_s))
    sum_t2 = sum(t * t for t in ts)

    denom = n * sum_t2 - sum_t * sum_t
    if abs(denom) < 1e-12:
        return ExponentialParams(a=1.0, b=0.001, c=c_est)

    b_est = (n * sum_ty - sum_t * sum_y) / denom
    ln_a_est = (sum_y - b_est * sum_t) / n
    a_est = math.exp(ln_a_est)

    return ExponentialParams(a=round(a_est, 6), b=round(b_est, 6), c=round(c_est, 6))


def exponential_time_to_threshold(
    a: float, b: float, c: float, threshold: float
) -> Optional[float]:
    """Solve a*exp(b*t) + c = threshold for t."""
    target = threshold - c
    if target <= 0 or a <= 0:
        return None
    if b == 0:
        return None
    try:
        t = math.log(target / a) / b
        return t if t > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


# ---------------------------------------------------------------------------
# Linear degradation: y(t) = slope * t + intercept
# ---------------------------------------------------------------------------


def linear_degradation(t: float, slope: float, intercept: float) -> float:
    """Compute linear degradation value at time *t*."""
    return slope * t + intercept


def fit_linear(times: list[float], values: list[float]) -> LinearParams:
    """Least-squares linear fit."""
    n = len(times)
    if n < 2:
        return LinearParams(slope=0.0, intercept=values[0] if values else 0.0)

    sum_t = sum(times)
    sum_v = sum(values)
    sum_tv = sum(t * v for t, v in zip(times, values))
    sum_t2 = sum(t * t for t in times)

    denom = n * sum_t2 - sum_t * sum_t
    if abs(denom) < 1e-12:
        return LinearParams(slope=0.0, intercept=statistics.mean(values))

    slope = (n * sum_tv - sum_t * sum_v) / denom
    intercept = (sum_v - slope * sum_t) / n
    return LinearParams(slope=round(slope, 6), intercept=round(intercept, 6))


def linear_time_to_threshold(slope: float, intercept: float, threshold: float) -> Optional[float]:
    """Solve slope*t + intercept = threshold."""
    if slope == 0:
        return None
    t = (threshold - intercept) / slope
    return t if t > 0 else None


# ---------------------------------------------------------------------------
# Model quality metrics
# ---------------------------------------------------------------------------


def r_squared(observed: list[float], predicted: list[float]) -> float:
    """Compute R-squared goodness of fit."""
    if len(observed) < 2:
        return 0.0
    mean_obs = statistics.mean(observed)
    ss_tot = sum((o - mean_obs) ** 2 for o in observed)
    ss_res = sum((o - p) ** 2 for o, p in zip(observed, predicted))
    if ss_tot == 0:
        return 1.0 if ss_res == 0 else 0.0
    return 1.0 - ss_res / ss_tot


def residual_std_dev(observed: list[float], predicted: list[float]) -> float:
    """Compute standard deviation of residuals."""
    if len(observed) < 2:
        return 0.0
    residuals = [o - p for o, p in zip(observed, predicted)]
    return statistics.stdev(residuals) if len(residuals) > 1 else 0.0


# ---------------------------------------------------------------------------
# Best-fit model selection
# ---------------------------------------------------------------------------


def fit_best_model(
    times: list[float],
    values: list[float],
    failure_threshold: float,
) -> DegradationModel:
    """Try all three degradation models and return the best fit (highest R^2)."""
    candidates: list[DegradationModel] = []

    # Linear
    lp = fit_linear(times, values)
    lin_pred = [linear_degradation(t, lp.slope, lp.intercept) for t in times]
    lin_r2 = r_squared(values, lin_pred)
    lin_std = residual_std_dev(values, lin_pred)
    lin_ttf = linear_time_to_threshold(lp.slope, lp.intercept, failure_threshold)
    candidates.append(
        DegradationModel(
            model_type="linear",
            parameters={"slope": lp.slope, "intercept": lp.intercept},
            r_squared=round(lin_r2, 4),
            residual_std=round(lin_std, 4),
            time_to_threshold=round(lin_ttf, 2) if lin_ttf else None,
            current_value=values[-1] if values else 0.0,
            failure_threshold=failure_threshold,
        )
    )

    # Exponential
    ep = fit_exponential(times, values)
    exp_pred = [exponential_degradation(t, ep.a, ep.b, ep.c) for t in times]
    exp_r2 = r_squared(values, exp_pred)
    exp_std = residual_std_dev(values, exp_pred)
    exp_ttf = exponential_time_to_threshold(ep.a, ep.b, ep.c, failure_threshold)
    candidates.append(
        DegradationModel(
            model_type="exponential",
            parameters={"a": ep.a, "b": ep.b, "c": ep.c},
            r_squared=round(exp_r2, 4),
            residual_std=round(exp_std, 4),
            time_to_threshold=round(exp_ttf, 2) if exp_ttf else None,
            current_value=values[-1] if values else 0.0,
            failure_threshold=failure_threshold,
        )
    )

    # Return best by R^2
    candidates.sort(key=lambda m: m.r_squared, reverse=True)
    return candidates[0]


def estimate_pf_interval(
    current_value: float,
    failure_threshold: float,
    degradation_rate: float,
) -> Optional[float]:
    """Estimate the P-F interval (time from detectable potential failure to
    functional failure) assuming linear degradation at the current rate.

    The P-F interval is the window during which maintenance can prevent
    catastrophic failure.
    """
    if degradation_rate == 0:
        return None
    remaining = failure_threshold - current_value
    if degradation_rate > 0 and remaining <= 0:
        return 0.0
    if degradation_rate < 0 and remaining >= 0:
        return 0.0
    interval = abs(remaining / degradation_rate)
    return round(interval, 2)
