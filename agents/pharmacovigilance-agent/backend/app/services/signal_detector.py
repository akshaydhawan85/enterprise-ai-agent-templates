"""Disproportionality analysis for pharmacovigilance signal detection.

Implements four standard methods: PRR, ROR, BCPNN (IC), and MGPS (EBGM).
"""

from __future__ import annotations

import math
from typing import Any, Optional

from app.config import get_settings

settings = get_settings()


# ── 2x2 Contingency Table ────────────────────────────────────────────────
# For a given drug-event pair:
#   a = count(target drug AND target event)
#   b = count(target drug AND NOT target event)
#   c = count(NOT target drug AND target event)
#   d = count(NOT target drug AND NOT target event)


def build_contingency_table(
    target_drug_event_count: int,
    target_drug_total: int,
    target_event_total: int,
    total_reports: int,
) -> dict[str, int]:
    """Build a 2x2 contingency table from marginal totals.

    Args:
        target_drug_event_count: Cases with both the drug and event (a)
        target_drug_total: Total cases with the drug (a + b)
        target_event_total: Total cases with the event (a + c)
        total_reports: Total number of reports in the database (a + b + c + d)
    """
    a = target_drug_event_count
    b = target_drug_total - a
    c = target_event_total - a
    d = total_reports - a - b - c

    # Ensure non-negative values
    b = max(0, b)
    c = max(0, c)
    d = max(0, d)

    return {"a": a, "b": b, "c": c, "d": d}


# ── PRR (Proportional Reporting Ratio) ────────────────────────────────────


def calculate_prr(a: int, b: int, c: int, d: int) -> dict[str, Any]:
    """Calculate Proportional Reporting Ratio with chi-squared test.

    PRR = (a / (a+b)) / (c / (c+d))

    Signal criteria: PRR >= 2, chi-squared >= 4, N >= 3

    Returns:
        Dict with PRR value, confidence intervals, chi-squared, and signal flag
    """
    n = a + b + c + d
    if n == 0 or (a + b) == 0 or (c + d) == 0 or c == 0:
        return {
            "prr": None,
            "prr_ci_lower": None,
            "prr_ci_upper": None,
            "chi_squared": None,
            "is_signal": False,
            "error": "Insufficient data for PRR calculation",
        }

    # PRR calculation
    p_drug = a / (a + b)
    p_no_drug = c / (c + d)

    if p_no_drug == 0:
        return {
            "prr": float("inf"),
            "prr_ci_lower": None,
            "prr_ci_upper": None,
            "chi_squared": None,
            "is_signal": True if a >= settings.signal_min_case_count else False,
            "error": "Zero comparator rate",
        }

    prr = p_drug / p_no_drug

    # 95% CI using log-normal approximation
    # SE(ln PRR) = sqrt(1/a - 1/(a+b) + 1/c - 1/(c+d))
    try:
        se_ln = math.sqrt(
            (1 / max(a, 1)) - (1 / (a + b)) + (1 / max(c, 1)) - (1 / (c + d))
        )
        ln_prr = math.log(prr)
        ci_lower = math.exp(ln_prr - 1.96 * se_ln)
        ci_upper = math.exp(ln_prr + 1.96 * se_ln)
    except (ValueError, ZeroDivisionError):
        ci_lower = None
        ci_upper = None

    # Chi-squared test (Yates corrected)
    expected_a = (a + b) * (a + c) / n
    expected_b = (a + b) * (b + d) / n
    expected_c = (c + d) * (a + c) / n
    expected_d = (c + d) * (b + d) / n

    chi_squared = 0.0
    for observed, expected in [(a, expected_a), (b, expected_b), (c, expected_c), (d, expected_d)]:
        if expected > 0:
            chi_squared += (abs(observed - expected) - 0.5) ** 2 / expected

    is_signal = (
        prr >= settings.signal_prr_threshold
        and chi_squared >= settings.signal_chi_squared_threshold
        and a >= settings.signal_min_case_count
    )

    return {
        "prr": round(prr, 4),
        "prr_ci_lower": round(ci_lower, 4) if ci_lower is not None else None,
        "prr_ci_upper": round(ci_upper, 4) if ci_upper is not None else None,
        "chi_squared": round(chi_squared, 4),
        "is_signal": is_signal,
        "case_count": a,
    }


# ── ROR (Reporting Odds Ratio) ───────────────────────────────────────────


def calculate_ror(a: int, b: int, c: int, d: int) -> dict[str, Any]:
    """Calculate Reporting Odds Ratio with 95% confidence interval.

    ROR = (a * d) / (b * c)

    Signal criteria: Lower bound of 95% CI > 1

    Returns:
        Dict with ROR value, confidence intervals, and signal flag
    """
    if b == 0 or c == 0:
        return {
            "ror": None,
            "ror_ci_lower": None,
            "ror_ci_upper": None,
            "is_signal": False,
            "error": "Zero in denominator (b or c is 0)",
        }

    ror = (a * d) / (b * c)

    # 95% CI using log-normal approximation
    # SE(ln ROR) = sqrt(1/a + 1/b + 1/c + 1/d)
    try:
        se_ln = math.sqrt(
            1 / max(a, 1) + 1 / max(b, 1) + 1 / max(c, 1) + 1 / max(d, 1)
        )
        ln_ror = math.log(ror) if ror > 0 else 0
        ci_lower = math.exp(ln_ror - 1.96 * se_ln)
        ci_upper = math.exp(ln_ror + 1.96 * se_ln)
    except (ValueError, ZeroDivisionError):
        ci_lower = None
        ci_upper = None

    is_signal = (
        ci_lower is not None
        and ci_lower > settings.signal_ror_ci_lower_threshold
        and a >= settings.signal_min_case_count
    )

    return {
        "ror": round(ror, 4),
        "ror_ci_lower": round(ci_lower, 4) if ci_lower is not None else None,
        "ror_ci_upper": round(ci_upper, 4) if ci_upper is not None else None,
        "is_signal": is_signal,
        "case_count": a,
    }


# ── BCPNN (Bayesian Confidence Propagation Neural Network) ───────────────


def calculate_bcpnn(a: int, b: int, c: int, d: int) -> dict[str, Any]:
    """Calculate Information Component (IC) using BCPNN method.

    IC = log2(observed / expected) where expected = (a+b)(a+c) / N

    Uses Bayesian shrinkage with Dirichlet prior (alpha = 0.5 for each cell).

    Signal criteria: IC025 > 0 (lower bound of 95% credibility interval)

    Returns:
        Dict with IC value, credibility interval, and signal flag
    """
    n = a + b + c + d
    if n == 0:
        return {
            "ic": None,
            "ic025": None,
            "ic975": None,
            "is_signal": False,
            "error": "No data for BCPNN calculation",
        }

    # Add shrinkage prior (Dirichlet with alpha = 0.5)
    alpha = 0.5
    a_s = a + alpha
    b_s = b + alpha
    c_s = c + alpha
    d_s = d + alpha
    n_s = a_s + b_s + c_s + d_s

    # Expected frequency under independence
    expected = (a_s + b_s) * (a_s + c_s) / n_s

    if expected == 0:
        return {
            "ic": None,
            "ic025": None,
            "ic975": None,
            "is_signal": False,
            "error": "Zero expected frequency",
        }

    # IC = log2(observed / expected)
    ic = math.log2(a_s / expected)

    # Variance approximation for IC
    # Var(IC) ~ 1 / (ln(2)^2) * (1/a_s - 1/(a_s+b_s) - 1/(a_s+c_s) + 1/n_s)
    try:
        var_ic = (1 / (math.log(2) ** 2)) * (
            1 / a_s - 1 / (a_s + b_s) - 1 / (a_s + c_s) + 1 / n_s
        )
        sd_ic = math.sqrt(max(0, var_ic))
        ic025 = ic - 1.96 * sd_ic
        ic975 = ic + 1.96 * sd_ic
    except (ValueError, ZeroDivisionError):
        ic025 = None
        ic975 = None

    is_signal = (
        ic025 is not None
        and ic025 > settings.signal_ic025_threshold
        and a >= settings.signal_min_case_count
    )

    return {
        "ic": round(ic, 4),
        "ic025": round(ic025, 4) if ic025 is not None else None,
        "ic975": round(ic975, 4) if ic975 is not None else None,
        "is_signal": is_signal,
        "case_count": a,
    }


# ── MGPS (Multi-item Gamma Poisson Shrinker) ────────────────────────────


def calculate_mgps(a: int, b: int, c: int, d: int) -> dict[str, Any]:
    """Calculate EBGM using Multi-item Gamma Poisson Shrinker.

    Simplified MGPS using a single-component Gamma prior.
    EBGM = E[lambda | data] where lambda ~ Gamma(alpha, beta) prior.

    Signal criteria: EB05 >= 2 (lower 5th percentile of posterior)

    In production, uses a 2-component mixture of Gamma priors (DuMouchel 1999).
    """
    n = a + b + c + d
    if n == 0:
        return {
            "ebgm": None,
            "eb05": None,
            "eb95": None,
            "is_signal": False,
            "error": "No data for MGPS calculation",
        }

    # Expected count under independence
    expected = (a + b) * (a + c) / n if n > 0 else 0

    if expected == 0:
        return {
            "ebgm": None,
            "eb05": None,
            "eb95": None,
            "is_signal": False,
            "error": "Zero expected count",
        }

    # Simplified single-component Gamma-Poisson model
    # Prior: Gamma(alpha0=0.2, beta0=0.1)
    alpha0 = 0.2
    beta0 = 0.1

    # Posterior: Gamma(alpha0 + a, beta0 + expected)
    alpha_post = alpha0 + a
    beta_post = beta0 + expected

    # EBGM = posterior mean of RR = alpha_post / beta_post
    ebgm = alpha_post / beta_post

    # Credibility intervals using Gamma quantiles approximation
    # For Gamma(alpha, beta), approximate quantiles using normal approximation
    # when alpha is large enough
    from math import gamma as gamma_fn

    try:
        mean_post = alpha_post / beta_post
        var_post = alpha_post / (beta_post ** 2)
        sd_post = math.sqrt(var_post)

        # Log-normal approximation for percentiles
        if mean_post > 0:
            sigma_sq = math.log(1 + var_post / (mean_post ** 2))
            mu = math.log(mean_post) - sigma_sq / 2
            sigma = math.sqrt(sigma_sq)

            eb05 = math.exp(mu - 1.645 * sigma)
            eb95 = math.exp(mu + 1.645 * sigma)
        else:
            eb05 = 0.0
            eb95 = 0.0
    except (ValueError, ZeroDivisionError):
        eb05 = None
        eb95 = None

    is_signal = (
        eb05 is not None
        and eb05 >= settings.signal_eb05_threshold
        and a >= settings.signal_min_case_count
    )

    return {
        "ebgm": round(ebgm, 4),
        "eb05": round(eb05, 4) if eb05 is not None else None,
        "eb95": round(eb95, 4) if eb95 is not None else None,
        "is_signal": is_signal,
        "case_count": a,
    }


# ── Composite Signal Detection ───────────────────────────────────────────


def detect_signal(
    target_drug_event_count: int,
    target_drug_total: int,
    target_event_total: int,
    total_reports: int,
    drug_name: str = "",
    event_pt: str = "",
) -> dict[str, Any]:
    """Run all four disproportionality methods and determine if a signal exists.

    Signal is flagged if at least 2 of the 4 methods indicate a signal.

    Returns comprehensive signal detection results.
    """
    table = build_contingency_table(
        target_drug_event_count,
        target_drug_total,
        target_event_total,
        total_reports,
    )
    a, b, c, d = table["a"], table["b"], table["c"], table["d"]

    prr_result = calculate_prr(a, b, c, d)
    ror_result = calculate_ror(a, b, c, d)
    bcpnn_result = calculate_bcpnn(a, b, c, d)
    mgps_result = calculate_mgps(a, b, c, d)

    # Count how many methods flag a signal
    signal_count = sum([
        prr_result.get("is_signal", False),
        ror_result.get("is_signal", False),
        bcpnn_result.get("is_signal", False),
        mgps_result.get("is_signal", False),
    ])

    # Signal if >= 2 methods agree
    is_signal = signal_count >= 2

    # Priority scoring
    priority_score = _calculate_priority_score(
        prr_result, ror_result, bcpnn_result, mgps_result, a,
    )

    return {
        "drug_name": drug_name,
        "event_pt": event_pt,
        "contingency_table": table,
        "prr": prr_result,
        "ror": ror_result,
        "bcpnn": bcpnn_result,
        "mgps": mgps_result,
        "is_signal": is_signal,
        "signal_methods_positive": signal_count,
        "priority_score": round(priority_score, 3),
        "recommendation": _signal_recommendation(is_signal, signal_count, priority_score),
    }


def _calculate_priority_score(
    prr: dict, ror: dict, bcpnn: dict, mgps: dict, case_count: int,
) -> float:
    """Calculate a composite priority score (0-100) for signal prioritization.

    Factors:
        - Strength of disproportionality (40%)
        - Number of cases (20%)
        - Consistency across methods (20%)
        - Statistical significance (20%)
    """
    score = 0.0

    # Strength: normalized PRR (capped at 10)
    prr_val = prr.get("prr")
    if prr_val is not None:
        score += min(prr_val / 10.0, 1.0) * 40

    # Case count contribution (log scale, capped at 100 cases)
    if case_count > 0:
        score += min(math.log10(case_count + 1) / 2.0, 1.0) * 20

    # Consistency: how many methods agree
    methods_positive = sum([
        prr.get("is_signal", False),
        ror.get("is_signal", False),
        bcpnn.get("is_signal", False),
        mgps.get("is_signal", False),
    ])
    score += (methods_positive / 4.0) * 20

    # Statistical significance (chi-squared for PRR)
    chi_sq = prr.get("chi_squared")
    if chi_sq is not None:
        score += min(chi_sq / 20.0, 1.0) * 20

    return score


def _signal_recommendation(is_signal: bool, method_count: int, priority: float) -> str:
    """Generate a recommendation based on signal detection results."""
    if not is_signal:
        return (
            "No signal detected by standard disproportionality criteria. "
            "Continue routine monitoring."
        )

    if priority >= 70:
        return (
            f"Strong signal detected ({method_count}/4 methods positive, "
            f"priority {priority:.0f}). Urgent clinical evaluation recommended. "
            "Consider expedited regulatory notification."
        )
    elif priority >= 40:
        return (
            f"Moderate signal detected ({method_count}/4 methods positive, "
            f"priority {priority:.0f}). Clinical review and literature assessment recommended."
        )
    else:
        return (
            f"Weak signal detected ({method_count}/4 methods positive, "
            f"priority {priority:.0f}). Continue monitoring and gather additional data."
        )


def batch_signal_detection(
    drug_event_pairs: list[dict[str, Any]],
    total_reports: int,
) -> list[dict[str, Any]]:
    """Run signal detection on multiple drug-event pairs.

    Args:
        drug_event_pairs: List of dicts with keys:
            drug_name, event_pt, drug_event_count, drug_total, event_total
        total_reports: Total number of reports in the database

    Returns:
        List of signal detection results, sorted by priority score
    """
    results = []

    for pair in drug_event_pairs:
        result = detect_signal(
            target_drug_event_count=pair["drug_event_count"],
            target_drug_total=pair["drug_total"],
            target_event_total=pair["event_total"],
            total_reports=total_reports,
            drug_name=pair.get("drug_name", ""),
            event_pt=pair.get("event_pt", ""),
        )
        results.append(result)

    results.sort(key=lambda x: x["priority_score"], reverse=True)
    return results
