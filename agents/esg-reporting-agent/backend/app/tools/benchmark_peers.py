"""Tool: Benchmark ESG performance against peers."""

from __future__ import annotations

from typing import Any

BENCHMARK_PEERS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "organization_metrics": {
            "type": "object",
            "description": "Organization's ESG metrics for benchmarking.",
        },
        "industry": {
            "type": "string",
            "description": "Industry for peer comparison.",
        },
        "peer_data": {
            "type": "array",
            "items": {"type": "object"},
            "description": "Optional peer data. If not provided, uses industry averages.",
        },
    },
    "required": ["organization_metrics", "industry"],
}

# Industry benchmark data (simplified representative values)
INDUSTRY_BENCHMARKS: dict[str, dict[str, Any]] = {
    "technology": {
        "emissions_intensity_per_revenue_m": {"median": 12.5, "top_quartile": 5.2, "bottom_quartile": 28.0},
        "renewable_energy_pct": {"median": 55.0, "top_quartile": 85.0, "bottom_quartile": 25.0},
        "scope_1_2_per_employee": {"median": 2.8, "top_quartile": 1.2, "bottom_quartile": 5.5},
        "employee_turnover_pct": {"median": 15.0, "top_quartile": 8.0, "bottom_quartile": 25.0},
        "diversity_pct": {"median": 35.0, "top_quartile": 45.0, "bottom_quartile": 22.0},
        "board_independence_pct": {"median": 78.0, "top_quartile": 90.0, "bottom_quartile": 60.0},
        "data_breach_incidents": {"median": 2.0, "top_quartile": 0.0, "bottom_quartile": 5.0},
        "training_hours_per_employee": {"median": 30.0, "top_quartile": 50.0, "bottom_quartile": 15.0},
        "waste_diversion_pct": {"median": 72.0, "top_quartile": 90.0, "bottom_quartile": 45.0},
        "water_intensity_per_revenue_m": {"median": 85.0, "top_quartile": 40.0, "bottom_quartile": 150.0},
    },
    "manufacturing": {
        "emissions_intensity_per_revenue_m": {"median": 85.0, "top_quartile": 40.0, "bottom_quartile": 150.0},
        "renewable_energy_pct": {"median": 30.0, "top_quartile": 60.0, "bottom_quartile": 10.0},
        "scope_1_2_per_employee": {"median": 18.5, "top_quartile": 8.0, "bottom_quartile": 35.0},
        "safety_incident_rate": {"median": 2.5, "top_quartile": 0.8, "bottom_quartile": 5.0},
        "employee_turnover_pct": {"median": 12.0, "top_quartile": 6.0, "bottom_quartile": 20.0},
        "waste_diversion_pct": {"median": 65.0, "top_quartile": 85.0, "bottom_quartile": 35.0},
        "board_independence_pct": {"median": 72.0, "top_quartile": 85.0, "bottom_quartile": 55.0},
        "diversity_pct": {"median": 28.0, "top_quartile": 40.0, "bottom_quartile": 18.0},
        "water_intensity_per_revenue_m": {"median": 350.0, "top_quartile": 150.0, "bottom_quartile": 600.0},
        "training_hours_per_employee": {"median": 25.0, "top_quartile": 45.0, "bottom_quartile": 12.0},
    },
    "financial_services": {
        "emissions_intensity_per_revenue_m": {"median": 5.5, "top_quartile": 2.0, "bottom_quartile": 12.0},
        "renewable_energy_pct": {"median": 45.0, "top_quartile": 80.0, "bottom_quartile": 15.0},
        "scope_1_2_per_employee": {"median": 1.8, "top_quartile": 0.8, "bottom_quartile": 4.0},
        "employee_turnover_pct": {"median": 18.0, "top_quartile": 10.0, "bottom_quartile": 28.0},
        "diversity_pct": {"median": 40.0, "top_quartile": 50.0, "bottom_quartile": 30.0},
        "board_independence_pct": {"median": 82.0, "top_quartile": 92.0, "bottom_quartile": 70.0},
        "data_breach_incidents": {"median": 1.0, "top_quartile": 0.0, "bottom_quartile": 4.0},
        "ethics_violations": {"median": 3.0, "top_quartile": 0.0, "bottom_quartile": 8.0},
        "training_hours_per_employee": {"median": 35.0, "top_quartile": 55.0, "bottom_quartile": 20.0},
        "gender_pay_ratio": {"median": 0.92, "top_quartile": 0.98, "bottom_quartile": 0.82},
    },
    "energy": {
        "emissions_intensity_per_revenue_m": {"median": 250.0, "top_quartile": 100.0, "bottom_quartile": 500.0},
        "renewable_energy_pct": {"median": 20.0, "top_quartile": 50.0, "bottom_quartile": 5.0},
        "scope_1_2_per_employee": {"median": 45.0, "top_quartile": 15.0, "bottom_quartile": 90.0},
        "safety_incident_rate": {"median": 1.8, "top_quartile": 0.5, "bottom_quartile": 4.0},
        "employee_turnover_pct": {"median": 10.0, "top_quartile": 5.0, "bottom_quartile": 18.0},
        "waste_diversion_pct": {"median": 55.0, "top_quartile": 75.0, "bottom_quartile": 30.0},
        "board_independence_pct": {"median": 80.0, "top_quartile": 90.0, "bottom_quartile": 65.0},
        "water_intensity_per_revenue_m": {"median": 800.0, "top_quartile": 300.0, "bottom_quartile": 1500.0},
        "methane_intensity": {"median": 0.15, "top_quartile": 0.05, "bottom_quartile": 0.30},
        "diversity_pct": {"median": 25.0, "top_quartile": 35.0, "bottom_quartile": 15.0},
    },
    "retail": {
        "emissions_intensity_per_revenue_m": {"median": 18.0, "top_quartile": 8.0, "bottom_quartile": 35.0},
        "renewable_energy_pct": {"median": 35.0, "top_quartile": 70.0, "bottom_quartile": 10.0},
        "scope_1_2_per_employee": {"median": 3.5, "top_quartile": 1.5, "bottom_quartile": 7.0},
        "employee_turnover_pct": {"median": 45.0, "top_quartile": 25.0, "bottom_quartile": 65.0},
        "diversity_pct": {"median": 42.0, "top_quartile": 55.0, "bottom_quartile": 30.0},
        "board_independence_pct": {"median": 75.0, "top_quartile": 88.0, "bottom_quartile": 60.0},
        "waste_diversion_pct": {"median": 70.0, "top_quartile": 88.0, "bottom_quartile": 45.0},
        "supply_chain_audit_pct": {"median": 60.0, "top_quartile": 90.0, "bottom_quartile": 30.0},
        "training_hours_per_employee": {"median": 20.0, "top_quartile": 35.0, "bottom_quartile": 10.0},
        "living_wage_pct": {"median": 85.0, "top_quartile": 100.0, "bottom_quartile": 65.0},
    },
}


def _calculate_percentile(value: float, median: float, top_q: float, bottom_q: float, lower_is_better: bool = False) -> float:
    """Estimate percentile based on quartile data."""
    if lower_is_better:
        if value <= top_q:
            return 90.0 + (top_q - value) / max(top_q, 0.001) * 10
        elif value <= median:
            return 50.0 + (median - value) / max(median - top_q, 0.001) * 40
        elif value <= bottom_q:
            return 10.0 + (bottom_q - value) / max(bottom_q - median, 0.001) * 40
        else:
            return max(0, 10.0 - (value - bottom_q) / max(bottom_q, 0.001) * 10)
    else:
        if value >= top_q:
            return 90.0 + (value - top_q) / max(top_q, 0.001) * 10
        elif value >= median:
            return 50.0 + (value - median) / max(top_q - median, 0.001) * 40
        elif value >= bottom_q:
            return 10.0 + (value - bottom_q) / max(median - bottom_q, 0.001) * 40
        else:
            return max(0, 10.0 - (bottom_q - value) / max(bottom_q, 0.001) * 10)


LOWER_IS_BETTER_METRICS = {
    "emissions_intensity_per_revenue_m",
    "scope_1_2_per_employee",
    "employee_turnover_pct",
    "safety_incident_rate",
    "data_breach_incidents",
    "ethics_violations",
    "water_intensity_per_revenue_m",
    "methane_intensity",
}


async def benchmark_peers_handler(input_data: dict[str, Any]) -> dict[str, Any]:
    """Execute peer benchmarking tool."""
    org_metrics = input_data["organization_metrics"]
    industry = input_data["industry"].lower().replace(" ", "_")

    benchmarks = INDUSTRY_BENCHMARKS.get(industry, INDUSTRY_BENCHMARKS["technology"])

    comparisons = []
    total_percentile = 0.0
    count = 0

    for metric_name, value in org_metrics.items():
        if metric_name not in benchmarks:
            continue

        bench = benchmarks[metric_name]
        lower_better = metric_name in LOWER_IS_BETTER_METRICS
        percentile = _calculate_percentile(
            value, bench["median"], bench["top_quartile"], bench["bottom_quartile"], lower_better
        )
        percentile = min(99.0, max(1.0, percentile))

        if percentile >= 75:
            rating = "leader"
        elif percentile >= 50:
            rating = "above_average"
        elif percentile >= 25:
            rating = "below_average"
        else:
            rating = "laggard"

        comparisons.append({
            "metric": metric_name,
            "organization_value": value,
            "industry_median": bench["median"],
            "top_quartile": bench["top_quartile"],
            "bottom_quartile": bench["bottom_quartile"],
            "percentile": round(percentile, 1),
            "rating": rating,
            "vs_median_pct": round(((value - bench["median"]) / bench["median"]) * 100, 1) if bench["median"] != 0 else 0,
        })

        total_percentile += percentile
        count += 1

    overall_percentile = round(total_percentile / count, 1) if count > 0 else 50.0

    return {
        "industry": industry,
        "overall_percentile": overall_percentile,
        "metrics_compared": count,
        "comparisons": comparisons,
        "strengths": [c["metric"] for c in comparisons if c["rating"] == "leader"],
        "improvement_areas": [c["metric"] for c in comparisons if c["rating"] in ("below_average", "laggard")],
    }
