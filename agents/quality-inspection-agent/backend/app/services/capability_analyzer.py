"""Process Capability Analysis engine.

Calculates Cp, Cpk, Pp, Ppk, sigma level, DPMO.
Supports normality testing and non-normal data handling.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class CapabilityResult:
    """Results of a process capability study."""
    cp: float
    cpk: float
    pp: float
    ppk: float
    sigma_level: float
    dpmo: float
    mean: float
    std_dev_within: float
    std_dev_overall: float
    sample_size: int
    usl: float
    lsl: float
    target: Optional[float]
    is_normal: bool
    normality_p_value: float
    benchmark: str
    cpu: float  # upper capability
    cpl: float  # lower capability
    ppu: float
    ppl: float
    percent_out_of_spec: float
    histogram_data: list[dict[str, Any]]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std_overall(values: list[float]) -> float:
    """Overall (total) standard deviation using n-1."""
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return math.sqrt(sum((x - m) ** 2 for x in values) / (len(values) - 1))


def _std_within(values: list[float], subgroup_size: int = 5) -> float:
    """Within-subgroup standard deviation estimated from R-bar/d2.

    For individual measurements (subgroup_size=1), uses moving range method.
    """
    from .spc_engine import D2_FACTORS

    if len(values) < 2:
        return 0.0

    if subgroup_size <= 1:
        # Moving range method
        mrs = [abs(values[i] - values[i - 1]) for i in range(1, len(values))]
        mr_bar = sum(mrs) / len(mrs)
        d2 = D2_FACTORS.get(2, 1.128)
        return mr_bar / d2

    # Subgroup R-bar method
    d2 = D2_FACTORS.get(min(subgroup_size, 25), 2.326)
    n_subgroups = len(values) // subgroup_size
    if n_subgroups < 1:
        # Fall back to moving range
        mrs = [abs(values[i] - values[i - 1]) for i in range(1, len(values))]
        mr_bar = sum(mrs) / len(mrs)
        d2_mr = D2_FACTORS.get(2, 1.128)
        return mr_bar / d2_mr

    ranges = []
    for i in range(n_subgroups):
        sg = values[i * subgroup_size:(i + 1) * subgroup_size]
        ranges.append(max(sg) - min(sg))

    r_bar = sum(ranges) / len(ranges)
    return r_bar / d2


def shapiro_wilk_test(values: list[float]) -> tuple[float, float]:
    """Simplified Shapiro-Wilk normality test.

    Returns (W statistic, approximate p-value).
    For production use, scipy.stats.shapiro is recommended.
    This implementation uses the D'Agostino-Pearson approach for approximation.
    """
    n = len(values)
    if n < 3:
        return 1.0, 1.0

    sorted_vals = sorted(values)
    mean = _mean(sorted_vals)

    # Calculate W statistic approximation
    ss = sum((x - mean) ** 2 for x in sorted_vals)
    if ss == 0:
        return 1.0, 1.0

    # Compute skewness and kurtosis for normality assessment
    std = math.sqrt(ss / (n - 1))
    if std == 0:
        return 1.0, 1.0

    skewness = sum(((x - mean) / std) ** 3 for x in sorted_vals) / n
    kurtosis = sum(((x - mean) / std) ** 4 for x in sorted_vals) / n - 3.0

    # Combined test statistic (approximation)
    k2 = (skewness ** 2) + (kurtosis ** 2) / 4
    # Approximate p-value using chi-square with 2 df
    p_value = math.exp(-k2 / 2)
    p_value = max(0.0, min(1.0, p_value))

    # W statistic approximation
    w = max(0.0, min(1.0, 1.0 - k2 / (2 * n)))

    return round(w, 4), round(p_value, 4)


def calculate_capability(
    measurements: list[float],
    usl: float,
    lsl: float,
    target: Optional[float] = None,
    subgroup_size: int = 5,
) -> CapabilityResult:
    """Calculate complete process capability indices.

    Args:
        measurements: List of measurement values.
        usl: Upper Specification Limit.
        lsl: Lower Specification Limit.
        target: Target/nominal value (defaults to midpoint of spec).
        subgroup_size: Size of rational subgroups for within-group sigma.

    Returns:
        CapabilityResult with all indices and supporting data.
    """
    if len(measurements) < 2:
        raise ValueError("At least 2 measurements required")
    if usl <= lsl:
        raise ValueError("USL must be greater than LSL")

    n = len(measurements)
    mean = _mean(measurements)
    s_overall = _std_overall(measurements)
    s_within = _std_within(measurements, subgroup_size)

    if target is None:
        target = (usl + lsl) / 2.0

    # Guard against zero sigma
    if s_within <= 0:
        s_within = s_overall if s_overall > 0 else 1e-10
    if s_overall <= 0:
        s_overall = s_within

    tol = usl - lsl

    # Cp: potential capability (within)
    cp = tol / (6 * s_within)

    # Cpk: actual capability (within, accounts for centering)
    cpu = (usl - mean) / (3 * s_within)
    cpl = (mean - lsl) / (3 * s_within)
    cpk = min(cpu, cpl)

    # Pp: process performance (overall)
    pp = tol / (6 * s_overall)

    # Ppk: process performance index (overall, accounts for centering)
    ppu = (usl - mean) / (3 * s_overall)
    ppl = (mean - lsl) / (3 * s_overall)
    ppk = min(ppu, ppl)

    # Sigma level: Z = 3 * Cpk
    sigma_level = 3 * cpk

    # DPMO calculation
    dpmo = _calculate_dpmo(mean, s_overall, usl, lsl)

    # Normality test
    w_stat, p_value = shapiro_wilk_test(measurements)
    is_normal = p_value > 0.05

    # Percent out of spec
    out_of_spec = sum(1 for m in measurements if m < lsl or m > usl)
    pct_oos = (out_of_spec / n) * 100

    # Benchmark classification
    benchmark = _classify_capability(cpk)

    # Histogram data
    histogram = _build_histogram(measurements, usl, lsl, target)

    return CapabilityResult(
        cp=round(cp, 4),
        cpk=round(cpk, 4),
        pp=round(pp, 4),
        ppk=round(ppk, 4),
        sigma_level=round(sigma_level, 2),
        dpmo=round(dpmo, 1),
        mean=round(mean, 6),
        std_dev_within=round(s_within, 6),
        std_dev_overall=round(s_overall, 6),
        sample_size=n,
        usl=usl,
        lsl=lsl,
        target=target,
        is_normal=is_normal,
        normality_p_value=p_value,
        benchmark=benchmark,
        cpu=round(cpu, 4),
        cpl=round(cpl, 4),
        ppu=round(ppu, 4),
        ppl=round(ppl, 4),
        percent_out_of_spec=round(pct_oos, 2),
        histogram_data=histogram,
    )


def _calculate_dpmo(mean: float, sigma: float, usl: float, lsl: float) -> float:
    """Calculate Defects Per Million Opportunities using normal approximation."""
    if sigma <= 0:
        # Perfect process or no variation
        if lsl <= mean <= usl:
            return 0.0
        return 1_000_000.0

    # Z-scores
    z_upper = (usl - mean) / sigma
    z_lower = (mean - lsl) / sigma

    # Approximate tail probability using error function
    def _norm_cdf(z: float) -> float:
        return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))

    p_above_usl = 1.0 - _norm_cdf(z_upper)
    p_below_lsl = _norm_cdf(-z_lower)

    total_defect_rate = p_above_usl + p_below_lsl
    return total_defect_rate * 1_000_000


def _classify_capability(cpk: float) -> str:
    """Classify process capability by Cpk value."""
    if cpk < 0:
        return "incapable (process mean outside specification limits)"
    elif cpk < 1.0:
        return "incapable (Cpk < 1.00) - significant defects expected"
    elif cpk < 1.33:
        return "marginal (1.00 <= Cpk < 1.33) - process barely capable"
    elif cpk < 1.67:
        return "capable (1.33 <= Cpk < 1.67) - meets typical requirements"
    elif cpk < 2.0:
        return "excellent (1.67 <= Cpk < 2.00) - Six Sigma capable"
    else:
        return "world-class (Cpk >= 2.00) - exceeds Six Sigma"


def _build_histogram(
    measurements: list[float],
    usl: float,
    lsl: float,
    target: float,
    n_bins: int = 20,
) -> list[dict[str, Any]]:
    """Build histogram data for capability visualization."""
    if not measurements:
        return []

    min_val = min(min(measurements), lsl)
    max_val = max(max(measurements), usl)
    span = max_val - min_val

    if span == 0:
        return [{"bin_start": min_val, "bin_end": min_val, "count": len(measurements), "frequency": 1.0}]

    # Add margin
    margin = span * 0.1
    bin_start = min_val - margin
    bin_width = (span + 2 * margin) / n_bins

    bins = []
    for i in range(n_bins):
        lo = bin_start + i * bin_width
        hi = lo + bin_width
        count = sum(1 for m in measurements if lo <= m < hi)
        bins.append({
            "bin_start": round(lo, 6),
            "bin_end": round(hi, 6),
            "count": count,
            "frequency": round(count / len(measurements), 4) if measurements else 0,
        })

    return bins


def sigma_level_to_dpmo(sigma: float) -> float:
    """Convert sigma level to DPMO (with 1.5 sigma shift convention)."""
    # Standard 6-sigma table with 1.5 shift
    shifted_z = sigma - 1.5

    def _norm_cdf(z: float) -> float:
        return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))

    if shifted_z < -6:
        return 1_000_000.0
    if shifted_z > 6:
        return 0.0

    tail_prob = 1.0 - _norm_cdf(shifted_z)
    return round(tail_prob * 1_000_000, 1)


def dpmo_to_sigma_level(dpmo: float) -> float:
    """Convert DPMO to sigma level (with 1.5 sigma shift)."""
    if dpmo <= 0:
        return 6.0
    if dpmo >= 1_000_000:
        return 0.0

    defect_rate = dpmo / 1_000_000

    def _norm_cdf_inv_approx(p: float) -> float:
        """Rational approximation for inverse normal CDF."""
        if p <= 0:
            return -6.0
        if p >= 1:
            return 6.0
        if p == 0.5:
            return 0.0

        if p < 0.5:
            t = math.sqrt(-2 * math.log(p))
        else:
            t = math.sqrt(-2 * math.log(1 - p))

        # Abramowitz and Stegun approximation
        c0 = 2.515517
        c1 = 0.802853
        c2 = 0.010328
        d1 = 1.432788
        d2 = 0.189269
        d3 = 0.001308

        z = t - (c0 + c1 * t + c2 * t ** 2) / (1 + d1 * t + d2 * t ** 2 + d3 * t ** 3)

        if p < 0.5:
            return -z
        return z

    z = _norm_cdf_inv_approx(1.0 - defect_rate)
    sigma = z + 1.5  # Add back the 1.5 shift
    return round(max(0.0, sigma), 2)


def compare_capability(
    before: CapabilityResult,
    after: CapabilityResult,
) -> dict[str, Any]:
    """Compare two capability studies (e.g., before/after improvement)."""
    return {
        "cpk_change": round(after.cpk - before.cpk, 4),
        "cpk_improvement_pct": round((after.cpk - before.cpk) / max(abs(before.cpk), 0.001) * 100, 1),
        "ppk_change": round(after.ppk - before.ppk, 4),
        "sigma_change": round(after.sigma_level - before.sigma_level, 2),
        "dpmo_change": round(after.dpmo - before.dpmo, 1),
        "dpmo_reduction_pct": round((before.dpmo - after.dpmo) / max(before.dpmo, 0.001) * 100, 1),
        "mean_shift": round(after.mean - before.mean, 6),
        "std_dev_change": round(after.std_dev_overall - before.std_dev_overall, 6),
        "before_benchmark": before.benchmark,
        "after_benchmark": after.benchmark,
        "improved": after.cpk > before.cpk,
    }
