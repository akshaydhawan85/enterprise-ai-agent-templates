"""Statistical Process Control (SPC) engine.

Supports X-bar & R, X-bar & S, I-MR (variables) and p, np, c, u (attributes) charts.
Implements Western Electric / Nelson rules for out-of-control detection.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


# ---------- SPC constants (from statistical tables) ----------

# A2 factors for X-bar & R chart (subgroup size 2-25)
A2_FACTORS = {
    2: 1.880, 3: 1.023, 4: 0.729, 5: 0.577, 6: 0.483, 7: 0.419,
    8: 0.373, 9: 0.337, 10: 0.308, 11: 0.285, 12: 0.266, 13: 0.249,
    14: 0.235, 15: 0.223, 16: 0.212, 17: 0.203, 18: 0.194, 19: 0.187,
    20: 0.180, 21: 0.173, 22: 0.167, 23: 0.162, 24: 0.157, 25: 0.153,
}

# D3 factors (lower limit for R chart)
D3_FACTORS = {
    2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0.076,
    8: 0.136, 9: 0.184, 10: 0.223, 11: 0.256, 12: 0.284, 13: 0.308,
    14: 0.329, 15: 0.348, 16: 0.364, 17: 0.379, 18: 0.392, 19: 0.404,
    20: 0.414, 21: 0.425, 22: 0.434, 23: 0.443, 24: 0.452, 25: 0.459,
}

# D4 factors (upper limit for R chart)
D4_FACTORS = {
    2: 3.267, 3: 2.574, 4: 2.282, 5: 2.114, 6: 2.004, 7: 1.924,
    8: 1.864, 9: 1.816, 10: 1.777, 11: 1.744, 12: 1.716, 13: 1.692,
    14: 1.671, 15: 1.652, 16: 1.636, 17: 1.621, 18: 1.608, 19: 1.596,
    20: 1.586, 21: 1.575, 22: 1.566, 23: 1.557, 24: 1.548, 25: 1.541,
}

# d2 factors (for estimating sigma from R-bar)
D2_FACTORS = {
    2: 1.128, 3: 1.693, 4: 2.059, 5: 2.326, 6: 2.534, 7: 2.704,
    8: 2.847, 9: 2.970, 10: 3.078, 11: 3.173, 12: 3.258, 13: 3.336,
    14: 3.407, 15: 3.472, 16: 3.532, 17: 3.588, 18: 3.640, 19: 3.689,
    20: 3.735, 21: 3.778, 22: 3.819, 23: 3.858, 24: 3.895, 25: 3.931,
}

# A3 factors for X-bar & S chart
A3_FACTORS = {
    2: 2.659, 3: 1.954, 4: 1.628, 5: 1.427, 6: 1.287, 7: 1.182,
    8: 1.099, 9: 1.032, 10: 0.975, 11: 0.927, 12: 0.886, 13: 0.850,
    14: 0.817, 15: 0.789, 16: 0.763, 17: 0.739, 18: 0.718, 19: 0.698,
    20: 0.680, 21: 0.663, 22: 0.647, 23: 0.633, 24: 0.619, 25: 0.606,
}

# B3 factors (lower limit for S chart)
B3_FACTORS = {
    2: 0, 3: 0, 4: 0, 5: 0, 6: 0.030, 7: 0.118,
    8: 0.185, 9: 0.239, 10: 0.284, 11: 0.321, 12: 0.354, 13: 0.382,
    14: 0.406, 15: 0.428, 16: 0.448, 17: 0.466, 18: 0.482, 19: 0.497,
    20: 0.510, 21: 0.523, 22: 0.534, 23: 0.545, 24: 0.555, 25: 0.565,
}

# B4 factors (upper limit for S chart)
B4_FACTORS = {
    2: 3.267, 3: 2.568, 4: 2.266, 5: 2.089, 6: 1.970, 7: 1.882,
    8: 1.815, 9: 1.761, 10: 1.716, 11: 1.679, 12: 1.646, 13: 1.618,
    14: 1.594, 15: 1.572, 16: 1.552, 17: 1.534, 18: 1.518, 19: 1.503,
    20: 1.490, 21: 1.477, 22: 1.466, 23: 1.455, 24: 1.445, 25: 1.435,
}

# C4 factors (for unbiased sigma estimate from S-bar)
C4_FACTORS = {
    2: 0.7979, 3: 0.8862, 4: 0.9213, 5: 0.9400, 6: 0.9515, 7: 0.9594,
    8: 0.9650, 9: 0.9693, 10: 0.9727, 11: 0.9754, 12: 0.9776, 13: 0.9794,
    14: 0.9810, 15: 0.9823, 16: 0.9835, 17: 0.9845, 18: 0.9854, 19: 0.9862,
    20: 0.9869, 21: 0.9876, 22: 0.9882, 23: 0.9887, 24: 0.9892, 25: 0.9896,
}

# E2 factors for I-MR chart (individuals)
E2_FACTOR = 2.660  # 3 / d2 for n=2
D4_MR = 3.267  # D4 for n=2 (moving range)


@dataclass
class ControlLimits:
    center_line: float
    ucl: float
    lcl: float
    sigma: float = 0.0


@dataclass
class RuleViolation:
    rule_number: int
    rule_name: str
    description: str
    points: list[int]  # indices of violating points
    severity: str = "warning"


@dataclass
class SPCResult:
    chart_type: str
    primary_chart: dict[str, Any]  # {center_line, ucl, lcl, data_points}
    secondary_chart: Optional[dict[str, Any]] = None  # R or S chart or MR chart
    violations: list[RuleViolation] = field(default_factory=list)
    is_in_control: bool = True
    sigma_estimate: float = 0.0
    recommendations: list[str] = field(default_factory=list)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std(values: list[float], ddof: int = 1) -> float:
    if len(values) < 2:
        return 0.0
    m = _mean(values)
    return math.sqrt(sum((x - m) ** 2 for x in values) / (len(values) - ddof))


def _range(values: list[float]) -> float:
    return max(values) - min(values) if values else 0.0


# ---------- Chart calculations ----------

def calculate_xbar_r(subgroups: list[list[float]]) -> SPCResult:
    """Calculate X-bar & R chart control limits and data.

    Args:
        subgroups: List of subgroups, each containing measurement values.
    """
    if not subgroups or not subgroups[0]:
        raise ValueError("At least one non-empty subgroup is required")

    n = len(subgroups[0])  # subgroup size
    if n < 2 or n > 25:
        raise ValueError(f"Subgroup size must be 2-25, got {n}")

    # Calculate subgroup statistics
    means = [_mean(sg) for sg in subgroups]
    ranges = [_range(sg) for sg in subgroups]

    x_bar_bar = _mean(means)
    r_bar = _mean(ranges)

    # Control limits for X-bar chart
    a2 = A2_FACTORS[n]
    xbar_ucl = x_bar_bar + a2 * r_bar
    xbar_lcl = x_bar_bar - a2 * r_bar

    # Control limits for R chart
    d3 = D3_FACTORS[n]
    d4 = D4_FACTORS[n]
    r_ucl = d4 * r_bar
    r_lcl = d3 * r_bar

    # Sigma estimate
    d2 = D2_FACTORS[n]
    sigma = r_bar / d2 if d2 > 0 else 0.0

    # Build data points
    xbar_points = [{"subgroup": i + 1, "value": m, "in_control": xbar_lcl <= m <= xbar_ucl}
                   for i, m in enumerate(means)]
    r_points = [{"subgroup": i + 1, "value": r, "in_control": r_lcl <= r <= r_ucl}
                for i, r in enumerate(ranges)]

    result = SPCResult(
        chart_type="xbar_r",
        primary_chart={
            "name": "X-bar",
            "center_line": round(x_bar_bar, 6),
            "ucl": round(xbar_ucl, 6),
            "lcl": round(xbar_lcl, 6),
            "data_points": xbar_points,
        },
        secondary_chart={
            "name": "R",
            "center_line": round(r_bar, 6),
            "ucl": round(r_ucl, 6),
            "lcl": round(r_lcl, 6),
            "data_points": r_points,
        },
        sigma_estimate=round(sigma, 6),
    )

    # Check Western Electric rules on X-bar chart
    violations = check_western_electric_rules(means, x_bar_bar, sigma)
    result.violations = violations
    result.is_in_control = len(violations) == 0
    result.recommendations = _generate_recommendations(violations, "xbar_r")

    return result


def calculate_xbar_s(subgroups: list[list[float]]) -> SPCResult:
    """Calculate X-bar & S chart control limits and data."""
    if not subgroups or not subgroups[0]:
        raise ValueError("At least one non-empty subgroup is required")

    n = len(subgroups[0])
    if n < 2 or n > 25:
        raise ValueError(f"Subgroup size must be 2-25, got {n}")

    means = [_mean(sg) for sg in subgroups]
    stds = [_std(sg, ddof=1) for sg in subgroups]

    x_bar_bar = _mean(means)
    s_bar = _mean(stds)

    a3 = A3_FACTORS[n]
    xbar_ucl = x_bar_bar + a3 * s_bar
    xbar_lcl = x_bar_bar - a3 * s_bar

    b3 = B3_FACTORS[n]
    b4 = B4_FACTORS[n]
    s_ucl = b4 * s_bar
    s_lcl = b3 * s_bar

    c4 = C4_FACTORS[n]
    sigma = s_bar / c4 if c4 > 0 else 0.0

    xbar_points = [{"subgroup": i + 1, "value": m, "in_control": xbar_lcl <= m <= xbar_ucl}
                   for i, m in enumerate(means)]
    s_points = [{"subgroup": i + 1, "value": s, "in_control": s_lcl <= s <= s_ucl}
                for i, s in enumerate(stds)]

    result = SPCResult(
        chart_type="xbar_s",
        primary_chart={
            "name": "X-bar",
            "center_line": round(x_bar_bar, 6),
            "ucl": round(xbar_ucl, 6),
            "lcl": round(xbar_lcl, 6),
            "data_points": xbar_points,
        },
        secondary_chart={
            "name": "S",
            "center_line": round(s_bar, 6),
            "ucl": round(s_ucl, 6),
            "lcl": round(s_lcl, 6),
            "data_points": s_points,
        },
        sigma_estimate=round(sigma, 6),
    )

    violations = check_western_electric_rules(means, x_bar_bar, sigma)
    result.violations = violations
    result.is_in_control = len(violations) == 0
    result.recommendations = _generate_recommendations(violations, "xbar_s")

    return result


def calculate_imr(values: list[float]) -> SPCResult:
    """Calculate Individual & Moving Range (I-MR) chart."""
    if len(values) < 2:
        raise ValueError("At least 2 individual values are required")

    # Moving ranges
    moving_ranges = [abs(values[i] - values[i - 1]) for i in range(1, len(values))]

    x_bar = _mean(values)
    mr_bar = _mean(moving_ranges)

    # I chart limits: X̄ ± E2 * MR̄ where E2 = 3/d2 = 2.660
    i_ucl = x_bar + E2_FACTOR * mr_bar
    i_lcl = x_bar - E2_FACTOR * mr_bar

    # MR chart limits
    mr_ucl = D4_MR * mr_bar
    mr_lcl = 0.0

    d2 = D2_FACTORS[2]
    sigma = mr_bar / d2 if d2 > 0 else 0.0

    i_points = [{"subgroup": i + 1, "value": v, "in_control": i_lcl <= v <= i_ucl}
                for i, v in enumerate(values)]
    mr_points = [{"subgroup": i + 2, "value": mr, "in_control": mr_lcl <= mr <= mr_ucl}
                 for i, mr in enumerate(moving_ranges)]

    result = SPCResult(
        chart_type="i_mr",
        primary_chart={
            "name": "Individuals",
            "center_line": round(x_bar, 6),
            "ucl": round(i_ucl, 6),
            "lcl": round(i_lcl, 6),
            "data_points": i_points,
        },
        secondary_chart={
            "name": "Moving Range",
            "center_line": round(mr_bar, 6),
            "ucl": round(mr_ucl, 6),
            "lcl": round(mr_lcl, 6),
            "data_points": mr_points,
        },
        sigma_estimate=round(sigma, 6),
    )

    violations = check_western_electric_rules(values, x_bar, sigma)
    result.violations = violations
    result.is_in_control = len(violations) == 0
    result.recommendations = _generate_recommendations(violations, "i_mr")

    return result


def calculate_p_chart(
    defective_counts: list[int],
    sample_sizes: list[int],
) -> SPCResult:
    """Calculate p-chart (proportion defective) with variable sample sizes."""
    if len(defective_counts) != len(sample_sizes):
        raise ValueError("defective_counts and sample_sizes must have same length")
    if not defective_counts:
        raise ValueError("At least one data point is required")

    total_defective = sum(defective_counts)
    total_inspected = sum(sample_sizes)
    p_bar = total_defective / total_inspected if total_inspected > 0 else 0.0

    data_points = []
    for i, (d, n) in enumerate(zip(defective_counts, sample_sizes)):
        p = d / n if n > 0 else 0.0
        sigma_i = math.sqrt(p_bar * (1 - p_bar) / n) if n > 0 and 0 < p_bar < 1 else 0.0
        ucl_i = p_bar + 3 * sigma_i
        lcl_i = max(0.0, p_bar - 3 * sigma_i)
        data_points.append({
            "subgroup": i + 1,
            "value": round(p, 6),
            "ucl": round(ucl_i, 6),
            "lcl": round(lcl_i, 6),
            "sample_size": n,
            "defective": d,
            "in_control": lcl_i <= p <= ucl_i,
        })

    # Average limits for display
    avg_n = total_inspected / len(sample_sizes) if sample_sizes else 1
    avg_sigma = math.sqrt(p_bar * (1 - p_bar) / avg_n) if avg_n > 0 and 0 < p_bar < 1 else 0.0
    avg_ucl = p_bar + 3 * avg_sigma
    avg_lcl = max(0.0, p_bar - 3 * avg_sigma)

    proportions = [dp["value"] for dp in data_points]
    sigma_est = avg_sigma

    result = SPCResult(
        chart_type="p_chart",
        primary_chart={
            "name": "p-chart",
            "center_line": round(p_bar, 6),
            "ucl": round(avg_ucl, 6),
            "lcl": round(avg_lcl, 6),
            "data_points": data_points,
        },
        sigma_estimate=round(sigma_est, 6),
    )

    violations = check_western_electric_rules(proportions, p_bar, sigma_est)
    result.violations = violations
    result.is_in_control = len(violations) == 0
    result.recommendations = _generate_recommendations(violations, "p_chart")

    return result


def calculate_np_chart(
    defective_counts: list[int],
    sample_size: int,
) -> SPCResult:
    """Calculate np-chart (number defective, constant sample size)."""
    if not defective_counts:
        raise ValueError("At least one data point is required")
    if sample_size <= 0:
        raise ValueError("Sample size must be positive")

    np_bar = _mean([float(d) for d in defective_counts])
    p_bar = np_bar / sample_size

    sigma = math.sqrt(np_bar * (1 - p_bar)) if 0 < p_bar < 1 else 0.0
    ucl = np_bar + 3 * sigma
    lcl = max(0.0, np_bar - 3 * sigma)

    data_points = [{"subgroup": i + 1, "value": float(d), "in_control": lcl <= d <= ucl}
                   for i, d in enumerate(defective_counts)]

    result = SPCResult(
        chart_type="np_chart",
        primary_chart={
            "name": "np-chart",
            "center_line": round(np_bar, 6),
            "ucl": round(ucl, 6),
            "lcl": round(lcl, 6),
            "data_points": data_points,
        },
        sigma_estimate=round(sigma, 6),
    )

    values = [float(d) for d in defective_counts]
    violations = check_western_electric_rules(values, np_bar, sigma)
    result.violations = violations
    result.is_in_control = len(violations) == 0
    result.recommendations = _generate_recommendations(violations, "np_chart")

    return result


def calculate_c_chart(defect_counts: list[int]) -> SPCResult:
    """Calculate c-chart (defects per unit, constant opportunity)."""
    if not defect_counts:
        raise ValueError("At least one data point is required")

    c_bar = _mean([float(c) for c in defect_counts])
    sigma = math.sqrt(c_bar) if c_bar > 0 else 0.0
    ucl = c_bar + 3 * sigma
    lcl = max(0.0, c_bar - 3 * sigma)

    data_points = [{"subgroup": i + 1, "value": float(c), "in_control": lcl <= c <= ucl}
                   for i, c in enumerate(defect_counts)]

    result = SPCResult(
        chart_type="c_chart",
        primary_chart={
            "name": "c-chart",
            "center_line": round(c_bar, 6),
            "ucl": round(ucl, 6),
            "lcl": round(lcl, 6),
            "data_points": data_points,
        },
        sigma_estimate=round(sigma, 6),
    )

    values = [float(c) for c in defect_counts]
    violations = check_western_electric_rules(values, c_bar, sigma)
    result.violations = violations
    result.is_in_control = len(violations) == 0
    result.recommendations = _generate_recommendations(violations, "c_chart")

    return result


def calculate_u_chart(
    defect_counts: list[int],
    sample_sizes: list[int],
) -> SPCResult:
    """Calculate u-chart (defects per unit, variable sample size)."""
    if len(defect_counts) != len(sample_sizes):
        raise ValueError("defect_counts and sample_sizes must have same length")
    if not defect_counts:
        raise ValueError("At least one data point is required")

    total_defects = sum(defect_counts)
    total_units = sum(sample_sizes)
    u_bar = total_defects / total_units if total_units > 0 else 0.0

    data_points = []
    for i, (c, n) in enumerate(zip(defect_counts, sample_sizes)):
        u = c / n if n > 0 else 0.0
        sigma_i = math.sqrt(u_bar / n) if n > 0 and u_bar > 0 else 0.0
        ucl_i = u_bar + 3 * sigma_i
        lcl_i = max(0.0, u_bar - 3 * sigma_i)
        data_points.append({
            "subgroup": i + 1,
            "value": round(u, 6),
            "ucl": round(ucl_i, 6),
            "lcl": round(lcl_i, 6),
            "sample_size": n,
            "defects": c,
            "in_control": lcl_i <= u <= ucl_i,
        })

    avg_n = total_units / len(sample_sizes) if sample_sizes else 1
    avg_sigma = math.sqrt(u_bar / avg_n) if avg_n > 0 and u_bar > 0 else 0.0
    avg_ucl = u_bar + 3 * avg_sigma
    avg_lcl = max(0.0, u_bar - 3 * avg_sigma)

    u_values = [dp["value"] for dp in data_points]

    result = SPCResult(
        chart_type="u_chart",
        primary_chart={
            "name": "u-chart",
            "center_line": round(u_bar, 6),
            "ucl": round(avg_ucl, 6),
            "lcl": round(avg_lcl, 6),
            "data_points": data_points,
        },
        sigma_estimate=round(avg_sigma, 6),
    )

    violations = check_western_electric_rules(u_values, u_bar, avg_sigma)
    result.violations = violations
    result.is_in_control = len(violations) == 0
    result.recommendations = _generate_recommendations(violations, "u_chart")

    return result


# ---------- Western Electric / Nelson Rules ----------

def check_western_electric_rules(
    values: list[float],
    center_line: float,
    sigma: float,
) -> list[RuleViolation]:
    """Check all 8 Western Electric / Nelson rules.

    Args:
        values: Data point values (means, proportions, counts, etc.)
        center_line: Center line (grand mean, p-bar, etc.)
        sigma: Standard deviation estimate for the chart.

    Returns:
        List of rule violations detected.
    """
    violations: list[RuleViolation] = []
    n = len(values)

    if sigma <= 0 or n < 2:
        return violations

    one_sigma = sigma
    two_sigma = 2 * sigma
    three_sigma = 3 * sigma

    # Rule 1: One point beyond 3 sigma
    rule1_points = []
    for i, v in enumerate(values):
        if abs(v - center_line) > three_sigma:
            rule1_points.append(i)
    if rule1_points:
        violations.append(RuleViolation(
            rule_number=1,
            rule_name="Beyond 3-sigma",
            description="One or more points beyond 3 standard deviations from center line",
            points=rule1_points,
            severity="alarm",
        ))

    # Rule 2: Nine consecutive points on same side of center line
    if n >= 9:
        for i in range(n - 8):
            window = values[i:i + 9]
            above = all(v > center_line for v in window)
            below = all(v < center_line for v in window)
            if above or below:
                violations.append(RuleViolation(
                    rule_number=2,
                    rule_name="Run of 9",
                    description="Nine consecutive points on the same side of the center line",
                    points=list(range(i, i + 9)),
                    severity="warning",
                ))
                break  # Report first occurrence

    # Rule 3: Six consecutive points steadily increasing or decreasing
    if n >= 6:
        for i in range(n - 5):
            window = values[i:i + 6]
            increasing = all(window[j] < window[j + 1] for j in range(5))
            decreasing = all(window[j] > window[j + 1] for j in range(5))
            if increasing or decreasing:
                violations.append(RuleViolation(
                    rule_number=3,
                    rule_name="Trend of 6",
                    description="Six consecutive points steadily increasing or decreasing (trend)",
                    points=list(range(i, i + 6)),
                    severity="warning",
                ))
                break

    # Rule 4: Fourteen consecutive points alternating up and down
    if n >= 14:
        for i in range(n - 13):
            window = values[i:i + 14]
            alternating = True
            for j in range(1, 13):
                if j % 2 == 1:
                    if not ((window[j] > window[j - 1] and window[j] > window[j + 1]) or
                            (window[j] < window[j - 1] and window[j] < window[j + 1])):
                        alternating = False
                        break
                else:
                    continue
            # Simpler check: alternating differences
            diffs = [window[j + 1] - window[j] for j in range(13)]
            alt_check = all(diffs[j] * diffs[j + 1] < 0 for j in range(12))
            if alt_check:
                violations.append(RuleViolation(
                    rule_number=4,
                    rule_name="Alternation of 14",
                    description="Fourteen consecutive points alternating up and down",
                    points=list(range(i, i + 14)),
                    severity="warning",
                ))
                break

    # Rule 5: Two of three consecutive points beyond 2 sigma (same side)
    if n >= 3:
        for i in range(n - 2):
            window = values[i:i + 3]
            above_2s = sum(1 for v in window if v - center_line > two_sigma)
            below_2s = sum(1 for v in window if center_line - v > two_sigma)
            if above_2s >= 2 or below_2s >= 2:
                violations.append(RuleViolation(
                    rule_number=5,
                    rule_name="2 of 3 beyond 2-sigma",
                    description="Two of three consecutive points beyond 2 sigma on the same side",
                    points=list(range(i, i + 3)),
                    severity="warning",
                ))
                break

    # Rule 6: Four of five consecutive points beyond 1 sigma (same side)
    if n >= 5:
        for i in range(n - 4):
            window = values[i:i + 5]
            above_1s = sum(1 for v in window if v - center_line > one_sigma)
            below_1s = sum(1 for v in window if center_line - v > one_sigma)
            if above_1s >= 4 or below_1s >= 4:
                violations.append(RuleViolation(
                    rule_number=6,
                    rule_name="4 of 5 beyond 1-sigma",
                    description="Four of five consecutive points beyond 1 sigma on the same side",
                    points=list(range(i, i + 5)),
                    severity="warning",
                ))
                break

    # Rule 7: Fifteen consecutive points within 1 sigma (stratification)
    if n >= 15:
        for i in range(n - 14):
            window = values[i:i + 15]
            all_within = all(abs(v - center_line) <= one_sigma for v in window)
            if all_within:
                violations.append(RuleViolation(
                    rule_number=7,
                    rule_name="Stratification (15 within 1-sigma)",
                    description="Fifteen consecutive points within 1 sigma (stratification - may indicate mixed data streams)",
                    points=list(range(i, i + 15)),
                    severity="info",
                ))
                break

    # Rule 8: Eight consecutive points beyond 1 sigma on either side (mixture)
    if n >= 8:
        for i in range(n - 7):
            window = values[i:i + 8]
            all_beyond = all(abs(v - center_line) > one_sigma for v in window)
            if all_beyond:
                violations.append(RuleViolation(
                    rule_number=8,
                    rule_name="Mixture (8 beyond 1-sigma)",
                    description="Eight consecutive points beyond 1 sigma on either side (mixture pattern)",
                    points=list(range(i, i + 8)),
                    severity="warning",
                ))
                break

    return violations


def _generate_recommendations(violations: list[RuleViolation], chart_type: str) -> list[str]:
    """Generate actionable recommendations based on detected violations."""
    recommendations: list[str] = []

    if not violations:
        recommendations.append("Process appears stable and in statistical control.")
        recommendations.append("Continue monitoring at current frequency.")
        return recommendations

    rule_numbers = {v.rule_number for v in violations}

    if 1 in rule_numbers:
        recommendations.append(
            "IMMEDIATE: Investigate special cause for point(s) beyond 3-sigma limits. "
            "Check for measurement error, tooling failure, or material change."
        )
    if 2 in rule_numbers:
        recommendations.append(
            "Process shift detected (run of 9). Check for gradual changes in tooling, "
            "material batch, operator, or environmental conditions."
        )
    if 3 in rule_numbers:
        recommendations.append(
            "Trend detected (6 consecutive increasing/decreasing). Likely causes: "
            "tool wear, temperature drift, or material depletion. Implement predictive maintenance."
        )
    if 4 in rule_numbers:
        recommendations.append(
            "Oscillation pattern detected. Check for over-adjustment, alternating "
            "batches, or two-stream process mixing."
        )
    if 5 in rule_numbers:
        recommendations.append(
            "Increased variation near limits. Monitor closely; may indicate "
            "impending process shift."
        )
    if 6 in rule_numbers:
        recommendations.append(
            "Shift beginning to develop. Verify process inputs have not changed."
        )
    if 7 in rule_numbers:
        recommendations.append(
            "Stratification: data may be from multiple sources incorrectly combined. "
            "Review subgrouping strategy."
        )
    if 8 in rule_numbers:
        recommendations.append(
            "Mixture pattern: two or more distributions present. "
            "Check for multiple machines, operators, or material lots."
        )

    return recommendations


def detect_process_shift(
    values: list[float],
    baseline_mean: float,
    baseline_sigma: float,
    shift_threshold: float = 1.5,
) -> dict[str, Any]:
    """Detect if the process has shifted from a baseline.

    Args:
        values: Recent measurement values.
        baseline_mean: Historical process mean.
        baseline_sigma: Historical process sigma.
        shift_threshold: Sigma multiple to consider a shift (default 1.5).

    Returns:
        Dictionary with shift detection results.
    """
    if not values or baseline_sigma <= 0:
        return {"shifted": False, "shift_magnitude": 0.0, "direction": "none"}

    current_mean = _mean(values)
    shift = (current_mean - baseline_mean) / baseline_sigma

    return {
        "shifted": abs(shift) >= shift_threshold,
        "shift_magnitude": round(abs(shift), 4),
        "shift_sigma": round(shift, 4),
        "direction": "up" if shift > 0 else "down" if shift < 0 else "none",
        "baseline_mean": baseline_mean,
        "current_mean": round(current_mean, 6),
        "baseline_sigma": baseline_sigma,
        "sample_size": len(values),
    }
