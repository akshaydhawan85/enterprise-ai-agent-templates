"""Tool handler: estimate_cost - AFE cost estimation."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.cost_estimator import CostEstimator


async def handle_estimate_cost(
    params: dict[str, Any],
    db: Optional[AsyncSession] = None,
    well_id: Optional[uuid.UUID] = None,
) -> dict[str, Any]:
    """Generate an AFE cost estimate for a drilling program.

    Calculates all cost categories, generates time-depth curve,
    and produces a detailed cost breakdown with benchmarking.
    """
    estimator = CostEstimator()

    total_depth = params["total_depth_ft"]
    drilling_days = params["drilling_days"]
    rig_day_rate = params["rig_day_rate_usd"]

    result = estimator.generate_afe(
        total_depth_ft=total_depth,
        drilling_days=drilling_days,
        rig_day_rate=rig_day_rate,
        directional_services=params.get("directional_services_usd", 0),
        mud_chemicals=params.get("mud_chemicals_usd", 0),
        bits=params.get("bits_usd", 0),
        logging=params.get("logging_usd", 0),
        cementing=params.get("cementing_usd", 0),
        casing_tubing=params.get("casing_tubing_usd", 0),
        completion=params.get("completion_usd", 0),
        stimulation=params.get("stimulation_usd", 0),
        facilities=params.get("facilities_usd", 0),
        overhead=params.get("overhead_usd", 0),
        contingency_percent=params.get("contingency_percent", 15.0),
    )

    # Add benchmarking analysis
    benchmarks = _generate_benchmarks(total_depth, result["cost_per_foot_usd"])

    return {
        "afe": result,
        "benchmarks": benchmarks,
        "key_metrics": {
            "total_estimate_usd": result["total_estimate_usd"],
            "cost_per_foot_usd": result["cost_per_foot_usd"],
            "rig_cost_percentage": round(
                result["rig_cost_usd"] / result["total_estimate_usd"] * 100, 1
            ) if result["total_estimate_usd"] > 0 else 0,
            "drilling_days": drilling_days,
            "estimated_rop_ft_hr": round(total_depth / (drilling_days * 24), 1) if drilling_days > 0 else 0,
        },
    }


def _generate_benchmarks(total_depth: float, cost_per_foot: float) -> dict[str, Any]:
    """Generate cost benchmarks for comparison."""
    # Industry average cost per foot by depth range
    depth_benchmarks: dict[str, dict[str, float]] = {
        "0-5000": {"avg_cost_per_foot": 120, "p10": 80, "p50": 120, "p90": 200},
        "5000-10000": {"avg_cost_per_foot": 200, "p10": 130, "p50": 200, "p90": 350},
        "10000-15000": {"avg_cost_per_foot": 350, "p10": 220, "p50": 350, "p90": 550},
        "15000-20000": {"avg_cost_per_foot": 550, "p10": 380, "p50": 550, "p90": 850},
        "20000+": {"avg_cost_per_foot": 800, "p10": 550, "p50": 800, "p90": 1400},
    }

    # Select appropriate benchmark
    if total_depth < 5000:
        key = "0-5000"
    elif total_depth < 10000:
        key = "5000-10000"
    elif total_depth < 15000:
        key = "10000-15000"
    elif total_depth < 20000:
        key = "15000-20000"
    else:
        key = "20000+"

    benchmark = depth_benchmarks[key]
    avg = benchmark["avg_cost_per_foot"]

    variance_from_avg = ((cost_per_foot - avg) / avg * 100) if avg > 0 else 0

    if cost_per_foot < benchmark["p10"]:
        assessment = "Below P10 - unusually low, verify completeness of estimate"
    elif cost_per_foot < benchmark["p50"]:
        assessment = "Below median - competitive cost estimate"
    elif cost_per_foot < benchmark["p90"]:
        assessment = "Above median but within P90 - reasonable given complexity"
    else:
        assessment = "Above P90 - review for cost reduction opportunities"

    return {
        "depth_range": key,
        "industry_avg_cost_per_foot": avg,
        "your_cost_per_foot": round(cost_per_foot, 2),
        "variance_from_avg_percent": round(variance_from_avg, 1),
        "p10_cost_per_foot": benchmark["p10"],
        "p50_cost_per_foot": benchmark["p50"],
        "p90_cost_per_foot": benchmark["p90"],
        "assessment": assessment,
    }
