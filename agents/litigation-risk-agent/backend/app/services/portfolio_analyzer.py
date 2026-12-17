"""Aggregate portfolio risk analysis, concentration, and trends.

Provides portfolio-level analytics across all litigation cases including
exposure aggregation, concentration analysis, aging, and trend identification.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Optional


@dataclass
class CaseSnapshot:
    """Lightweight case representation for portfolio analysis."""
    id: str
    case_number: str
    title: str
    case_type: str
    status: str
    jurisdiction_state: Optional[str]
    business_unit: Optional[str]
    outside_counsel: Optional[str]
    claimed_damages: float
    expected_exposure: float  # probability-weighted expected value
    reserve_amount: float
    risk_score: float
    risk_level: str
    filing_date: Optional[datetime]
    created_at: datetime
    closed_at: Optional[datetime]
    defense_spend: float = 0.0


def compute_portfolio_summary(cases: list[CaseSnapshot]) -> dict[str, Any]:
    """Compute aggregate portfolio metrics.

    Args:
        cases: List of CaseSnapshot objects.

    Returns:
        Dictionary with total cases, exposure, reserves, and breakdowns.
    """
    if not cases:
        return {
            "total_cases": 0,
            "active_cases": 0,
            "total_claimed_damages": 0.0,
            "total_expected_exposure": 0.0,
            "total_reserves": 0.0,
            "reserve_adequacy_ratio": 0.0,
            "by_type": {},
            "by_status": {},
            "by_risk_level": {},
            "by_jurisdiction": {},
            "top_exposures": [],
            "trends": {},
        }

    active_statuses = {"intake", "active", "discovery", "trial", "appeal"}
    active_cases = [c for c in cases if c.status in active_statuses]

    total_claimed = sum(c.claimed_damages for c in cases)
    total_exposure = sum(c.expected_exposure for c in active_cases)
    total_reserves = sum(c.reserve_amount for c in active_cases)

    # Reserve adequacy ratio
    reserve_ratio = (total_reserves / total_exposure) if total_exposure > 0 else 0.0

    # Breakdowns
    by_type = dict(Counter(c.case_type for c in cases))
    by_status = dict(Counter(c.status for c in cases))
    by_risk = dict(Counter(c.risk_level for c in active_cases))
    by_jurisdiction = dict(Counter(c.jurisdiction_state or "unknown" for c in cases))

    # Top exposures (top 10 by expected exposure)
    sorted_by_exposure = sorted(active_cases, key=lambda c: c.expected_exposure, reverse=True)
    top_exposures = [
        {
            "case_number": c.case_number,
            "title": c.title,
            "case_type": c.case_type,
            "expected_exposure": round(c.expected_exposure, 2),
            "reserve_amount": round(c.reserve_amount, 2),
            "risk_level": c.risk_level,
            "risk_score": round(c.risk_score, 1),
        }
        for c in sorted_by_exposure[:10]
    ]

    return {
        "total_cases": len(cases),
        "active_cases": len(active_cases),
        "total_claimed_damages": round(total_claimed, 2),
        "total_expected_exposure": round(total_exposure, 2),
        "total_reserves": round(total_reserves, 2),
        "reserve_adequacy_ratio": round(reserve_ratio, 3),
        "by_type": by_type,
        "by_status": by_status,
        "by_risk_level": by_risk,
        "by_jurisdiction": by_jurisdiction,
        "top_exposures": top_exposures,
    }


def compute_concentration_analysis(
    cases: list[CaseSnapshot],
    dimension: str = "case_type",
) -> dict[str, Any]:
    """Analyze concentration risk along a dimension.

    High concentration in a single category indicates portfolio risk.
    Uses Herfindahl-Hirschman Index (HHI) to measure concentration.

    Args:
        cases: List of case snapshots.
        dimension: Grouping dimension (case_type, jurisdiction_state, business_unit, outside_counsel).

    Returns:
        Concentration analysis with HHI and category breakdown.
    """
    if not cases:
        return {
            "dimension": dimension,
            "categories": [],
            "herfindahl_index": 0.0,
            "top_concentration_pct": 0.0,
        }

    # Group by dimension
    groups: dict[str, list[CaseSnapshot]] = defaultdict(list)
    for c in cases:
        key = getattr(c, dimension, None) or "unknown"
        groups[key].append(c)

    total_exposure = sum(c.expected_exposure for c in cases)
    if total_exposure <= 0:
        total_exposure = 1.0  # Avoid division by zero

    categories = []
    for cat_name, cat_cases in groups.items():
        cat_exposure = sum(c.expected_exposure for c in cat_cases)
        pct = (cat_exposure / total_exposure) * 100.0
        categories.append({
            "name": cat_name,
            "count": len(cat_cases),
            "total_exposure": round(cat_exposure, 2),
            "percentage": round(pct, 2),
            "average_risk_score": round(
                sum(c.risk_score for c in cat_cases) / len(cat_cases), 1
            ),
        })

    categories.sort(key=lambda x: x["total_exposure"], reverse=True)

    # Herfindahl-Hirschman Index: sum of squared market shares
    shares = [cat["percentage"] / 100.0 for cat in categories]
    hhi = sum(s ** 2 for s in shares)

    # Top concentration percentage
    top_pct = categories[0]["percentage"] if categories else 0.0

    return {
        "dimension": dimension,
        "categories": categories,
        "herfindahl_index": round(hhi, 4),
        "top_concentration_pct": round(top_pct, 2),
    }


def compute_aging_analysis(
    cases: list[CaseSnapshot],
    reference_date: Optional[datetime] = None,
) -> dict[str, Any]:
    """Analyze case aging: duration distribution and overdue matters.

    Args:
        cases: List of case snapshots.
        reference_date: Date to measure age from (defaults to now).

    Returns:
        Aging buckets with case counts and exposure.
    """
    if reference_date is None:
        reference_date = datetime.utcnow()

    active_statuses = {"intake", "active", "discovery", "trial", "appeal"}
    active_cases = [c for c in cases if c.status in active_statuses]

    buckets = {
        "0-6_months": {"count": 0, "exposure": 0.0, "cases": []},
        "6-12_months": {"count": 0, "exposure": 0.0, "cases": []},
        "12-24_months": {"count": 0, "exposure": 0.0, "cases": []},
        "24-36_months": {"count": 0, "exposure": 0.0, "cases": []},
        "36+_months": {"count": 0, "exposure": 0.0, "cases": []},
    }

    for c in active_cases:
        start = c.filing_date or c.created_at
        age_days = (reference_date - start).days
        age_months = age_days / 30.44  # Average days per month

        if age_months < 6:
            bucket = "0-6_months"
        elif age_months < 12:
            bucket = "6-12_months"
        elif age_months < 24:
            bucket = "12-24_months"
        elif age_months < 36:
            bucket = "24-36_months"
        else:
            bucket = "36+_months"

        buckets[bucket]["count"] += 1
        buckets[bucket]["exposure"] += c.expected_exposure
        buckets[bucket]["cases"].append(c.case_number)

    for bucket in buckets.values():
        bucket["exposure"] = round(bucket["exposure"], 2)

    avg_age = 0.0
    if active_cases:
        total_days = sum(
            (reference_date - (c.filing_date or c.created_at)).days for c in active_cases
        )
        avg_age = total_days / len(active_cases) / 30.44

    return {
        "buckets": buckets,
        "total_active": len(active_cases),
        "average_age_months": round(avg_age, 1),
    }


def compute_trend_analysis(
    cases: list[CaseSnapshot],
    periods: int = 4,
    period_months: int = 3,
    reference_date: Optional[datetime] = None,
) -> dict[str, Any]:
    """Analyze trends in new filings, closures, and exposure over time.

    Args:
        cases: List of all case snapshots (including closed).
        periods: Number of periods to analyze.
        period_months: Length of each period in months.
        reference_date: End date (defaults to now).

    Returns:
        Trend data by period.
    """
    if reference_date is None:
        reference_date = datetime.utcnow()

    trend_data = []
    for i in range(periods):
        period_end = reference_date - timedelta(days=i * period_months * 30)
        period_start = period_end - timedelta(days=period_months * 30)

        # New filings in period
        new_filings = [
            c for c in cases
            if c.created_at and period_start <= c.created_at < period_end
        ]

        # Closures in period
        closures = [
            c for c in cases
            if c.closed_at and period_start <= c.closed_at < period_end
        ]

        # Active at period end
        active_at_end = [
            c for c in cases
            if c.created_at and c.created_at < period_end
            and (c.closed_at is None or c.closed_at >= period_end)
        ]

        period_exposure = sum(c.expected_exposure for c in active_at_end)
        period_reserves = sum(c.reserve_amount for c in active_at_end)

        trend_data.append({
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "new_filings": len(new_filings),
            "closures": len(closures),
            "active_cases": len(active_at_end),
            "total_exposure": round(period_exposure, 2),
            "total_reserves": round(period_reserves, 2),
            "net_change": len(new_filings) - len(closures),
        })

    trend_data.reverse()  # Chronological order

    # Compute trend direction
    if len(trend_data) >= 2:
        first_exposure = trend_data[0]["total_exposure"]
        last_exposure = trend_data[-1]["total_exposure"]
        if last_exposure > first_exposure * 1.1:
            direction = "increasing"
        elif last_exposure < first_exposure * 0.9:
            direction = "decreasing"
        else:
            direction = "stable"
    else:
        direction = "insufficient_data"

    return {
        "periods": trend_data,
        "direction": direction,
        "summary": f"Portfolio exposure is {direction} over the last {periods * period_months} months.",
    }


def compute_cost_analysis(cases: list[CaseSnapshot]) -> dict[str, Any]:
    """Analyze legal spend across the portfolio.

    Returns:
        Spend analysis by case type, outside counsel, and business unit.
    """
    active_statuses = {"intake", "active", "discovery", "trial", "appeal"}
    active = [c for c in cases if c.status in active_statuses]

    total_spend = sum(c.defense_spend for c in cases)
    active_spend = sum(c.defense_spend for c in active)

    # By case type
    by_type: dict[str, float] = defaultdict(float)
    for c in cases:
        by_type[c.case_type] += c.defense_spend

    # By outside counsel
    by_counsel: dict[str, float] = defaultdict(float)
    for c in cases:
        key = c.outside_counsel or "in_house"
        by_counsel[key] += c.defense_spend

    # By business unit
    by_bu: dict[str, float] = defaultdict(float)
    for c in cases:
        key = c.business_unit or "corporate"
        by_bu[key] += c.defense_spend

    # Cost efficiency: spend per case
    avg_spend = total_spend / len(cases) if cases else 0.0

    # Spend-to-exposure ratio
    total_exposure = sum(c.expected_exposure for c in active)
    spend_to_exposure = (active_spend / total_exposure) if total_exposure > 0 else 0.0

    return {
        "total_spend": round(total_spend, 2),
        "active_spend": round(active_spend, 2),
        "average_spend_per_case": round(avg_spend, 2),
        "spend_to_exposure_ratio": round(spend_to_exposure, 4),
        "by_type": {k: round(v, 2) for k, v in sorted(by_type.items(), key=lambda x: -x[1])},
        "by_counsel": {k: round(v, 2) for k, v in sorted(by_counsel.items(), key=lambda x: -x[1])},
        "by_business_unit": {k: round(v, 2) for k, v in sorted(by_bu.items(), key=lambda x: -x[1])},
    }


def compute_risk_distribution(cases: list[CaseSnapshot]) -> dict[str, Any]:
    """Compute risk score distribution across the portfolio.

    Returns histogram data for risk scores and exposure-weighted risk.
    """
    active_statuses = {"intake", "active", "discovery", "trial", "appeal"}
    active = [c for c in cases if c.status in active_statuses]

    if not active:
        return {
            "histogram": [],
            "average_risk_score": 0.0,
            "weighted_average_risk": 0.0,
            "risk_distribution": {},
        }

    # Histogram bins (0-10, 10-20, ..., 90-100)
    bins = [(i * 10, (i + 1) * 10) for i in range(10)]
    histogram = []
    for low, high in bins:
        in_bin = [c for c in active if low <= c.risk_score < high or (high == 100 and c.risk_score == 100)]
        histogram.append({
            "range": f"{low}-{high}",
            "count": len(in_bin),
            "total_exposure": round(sum(c.expected_exposure for c in in_bin), 2),
        })

    avg_risk = sum(c.risk_score for c in active) / len(active)

    total_exposure = sum(c.expected_exposure for c in active)
    if total_exposure > 0:
        weighted_avg = sum(c.risk_score * c.expected_exposure for c in active) / total_exposure
    else:
        weighted_avg = avg_risk

    risk_dist = dict(Counter(c.risk_level for c in active))

    return {
        "histogram": histogram,
        "average_risk_score": round(avg_risk, 1),
        "weighted_average_risk": round(weighted_avg, 1),
        "risk_distribution": risk_dist,
    }


def compute_full_portfolio_analysis(cases: list[CaseSnapshot]) -> dict[str, Any]:
    """Main entry point: complete portfolio analysis.

    Returns all portfolio analytics in a single call.
    """
    summary = compute_portfolio_summary(cases)
    concentration_type = compute_concentration_analysis(cases, "case_type")
    concentration_jurisdiction = compute_concentration_analysis(cases, "jurisdiction_state")
    concentration_bu = compute_concentration_analysis(cases, "business_unit")
    aging = compute_aging_analysis(cases)
    trends = compute_trend_analysis(cases)
    costs = compute_cost_analysis(cases)
    risk_dist = compute_risk_distribution(cases)

    summary["trends"] = trends
    summary["concentration"] = {
        "by_type": concentration_type,
        "by_jurisdiction": concentration_jurisdiction,
        "by_business_unit": concentration_bu,
    }
    summary["aging"] = aging
    summary["cost_analysis"] = costs
    summary["risk_distribution"] = risk_dist

    return summary
