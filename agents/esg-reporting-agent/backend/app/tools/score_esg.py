"""Tool: Calculate composite ESG score."""

from __future__ import annotations

from typing import Any, Optional

SCORE_ESG_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "environmental": {
            "type": "object",
            "description": "Environmental metrics: emissions_intensity, renewable_energy_pct, waste_diversion_pct, water_intensity.",
        },
        "social": {
            "type": "object",
            "description": "Social metrics: employee_turnover_pct, safety_incident_rate, diversity_pct, training_hours, living_wage_pct.",
        },
        "governance": {
            "type": "object",
            "description": "Governance metrics: board_independence_pct, board_diversity_pct, ethics_violations, esg_linked_compensation.",
        },
        "weights": {
            "type": "object",
            "description": "Optional custom weights for E, S, G (default 0.40, 0.30, 0.30).",
        },
        "industry": {
            "type": "string",
            "description": "Industry for peer percentile calculation.",
        },
    },
    "required": ["environmental", "social", "governance"],
}

# Scoring rubrics: maps metric ranges to 0-100 scores
# Higher is better for the score
ENVIRONMENTAL_RUBRICS: dict[str, dict[str, Any]] = {
    "emissions_intensity": {
        "best": 5.0, "worst": 200.0, "lower_is_better": True,
        "weight": 0.30, "label": "GHG Emissions Intensity (tCO2e/$M revenue)",
    },
    "renewable_energy_pct": {
        "best": 100.0, "worst": 0.0, "lower_is_better": False,
        "weight": 0.25, "label": "Renewable Energy %",
    },
    "waste_diversion_pct": {
        "best": 100.0, "worst": 0.0, "lower_is_better": False,
        "weight": 0.20, "label": "Waste Diversion Rate %",
    },
    "water_intensity": {
        "best": 20.0, "worst": 500.0, "lower_is_better": True,
        "weight": 0.15, "label": "Water Intensity (m3/$M revenue)",
    },
    "emissions_reduction_pct": {
        "best": 10.0, "worst": -5.0, "lower_is_better": False,
        "weight": 0.10, "label": "YoY Emissions Reduction %",
    },
}

SOCIAL_RUBRICS: dict[str, dict[str, Any]] = {
    "employee_turnover_pct": {
        "best": 5.0, "worst": 40.0, "lower_is_better": True,
        "weight": 0.20, "label": "Employee Turnover %",
    },
    "safety_incident_rate": {
        "best": 0.0, "worst": 5.0, "lower_is_better": True,
        "weight": 0.20, "label": "Total Recordable Incident Rate (TRIR)",
    },
    "diversity_pct": {
        "best": 50.0, "worst": 10.0, "lower_is_better": False,
        "weight": 0.20, "label": "Workforce Diversity %",
    },
    "training_hours": {
        "best": 60.0, "worst": 5.0, "lower_is_better": False,
        "weight": 0.15, "label": "Training Hours per Employee",
    },
    "living_wage_pct": {
        "best": 100.0, "worst": 50.0, "lower_is_better": False,
        "weight": 0.15, "label": "Living Wage Coverage %",
    },
    "gender_pay_ratio": {
        "best": 1.0, "worst": 0.70, "lower_is_better": False,
        "weight": 0.10, "label": "Gender Pay Ratio (women/men)",
    },
}

GOVERNANCE_RUBRICS: dict[str, dict[str, Any]] = {
    "board_independence_pct": {
        "best": 100.0, "worst": 40.0, "lower_is_better": False,
        "weight": 0.30, "label": "Board Independence %",
    },
    "board_diversity_pct": {
        "best": 50.0, "worst": 10.0, "lower_is_better": False,
        "weight": 0.25, "label": "Board Gender Diversity %",
    },
    "ethics_violations": {
        "best": 0.0, "worst": 10.0, "lower_is_better": True,
        "weight": 0.25, "label": "Ethics Violations",
    },
    "esg_linked_compensation": {
        "best": 100.0, "worst": 0.0, "lower_is_better": False,
        "weight": 0.20, "label": "ESG-Linked Executive Compensation %",
    },
}

LETTER_GRADES = [
    (95, "A+"), (90, "A"), (85, "A-"),
    (80, "B+"), (75, "B"), (70, "B-"),
    (65, "C+"), (60, "C"), (55, "C-"),
    (50, "D+"), (45, "D"), (40, "D-"),
    (0, "F"),
]


def _score_metric(value: float, rubric: dict[str, Any]) -> float:
    """Score a single metric on a 0-100 scale."""
    best = rubric["best"]
    worst = rubric["worst"]
    lower_is_better = rubric["lower_is_better"]

    if lower_is_better:
        if value <= best:
            return 100.0
        elif value >= worst:
            return 0.0
        else:
            return ((worst - value) / (worst - best)) * 100
    else:
        if value >= best:
            return 100.0
        elif value <= worst:
            return 0.0
        else:
            return ((value - worst) / (best - worst)) * 100


def _calculate_pillar_score(
    metrics: dict[str, float], rubrics: dict[str, dict[str, Any]]
) -> tuple[float, dict[str, float]]:
    """Calculate weighted pillar score and individual metric scores."""
    component_scores: dict[str, float] = {}
    total_weight = 0.0
    weighted_sum = 0.0

    for metric_name, rubric in rubrics.items():
        value = metrics.get(metric_name)
        if value is None:
            continue
        score = _score_metric(value, rubric)
        component_scores[metric_name] = round(score, 2)
        weighted_sum += score * rubric["weight"]
        total_weight += rubric["weight"]

    pillar_score = weighted_sum / total_weight if total_weight > 0 else 0.0
    return round(pillar_score, 2), component_scores


def _get_letter_grade(score: float) -> str:
    """Convert numeric score to letter grade."""
    for threshold, grade in LETTER_GRADES:
        if score >= threshold:
            return grade
    return "F"


def _estimate_peer_percentile(
    score: float, industry: Optional[str] = None
) -> float:
    """Estimate peer percentile based on score distribution.

    Uses a simplified normal distribution centered at industry average.
    """
    industry_averages = {
        "technology": 62, "financial_services": 58, "manufacturing": 48,
        "energy": 42, "retail": 52, "healthcare": 55,
    }
    avg = industry_averages.get(industry or "", 50)

    # Simple percentile estimation
    z = (score - avg) / 15  # assume std dev of 15
    # Approximate CDF
    if z >= 0:
        percentile = 50 + min(50, z * 20)
    else:
        percentile = 50 + max(-50, z * 20)

    return round(min(99, max(1, percentile)), 1)


async def score_esg_handler(input_data: dict[str, Any]) -> dict[str, Any]:
    """Execute ESG scoring tool."""
    env_data = input_data.get("environmental", {})
    soc_data = input_data.get("social", {})
    gov_data = input_data.get("governance", {})

    weights = input_data.get("weights", {})
    e_weight = weights.get("environmental", 0.40)
    s_weight = weights.get("social", 0.30)
    g_weight = weights.get("governance", 0.30)

    industry = input_data.get("industry")

    # Calculate pillar scores
    e_score, e_components = _calculate_pillar_score(env_data, ENVIRONMENTAL_RUBRICS)
    s_score, s_components = _calculate_pillar_score(soc_data, SOCIAL_RUBRICS)
    g_score, g_components = _calculate_pillar_score(gov_data, GOVERNANCE_RUBRICS)

    # Weighted overall score
    overall = (e_score * e_weight) + (s_score * s_weight) + (g_score * g_weight)
    overall = round(overall, 2)

    # Letter grade
    grade = _get_letter_grade(overall)

    # Peer percentile
    peer_pct = _estimate_peer_percentile(overall, industry)

    # All component scores
    all_components = {}
    all_components.update({f"environmental.{k}": v for k, v in e_components.items()})
    all_components.update({f"social.{k}": v for k, v in s_components.items()})
    all_components.update({f"governance.{k}": v for k, v in g_components.items()})

    return {
        "overall_score": overall,
        "letter_grade": grade,
        "environmental_score": e_score,
        "social_score": s_score,
        "governance_score": g_score,
        "weights": {"environmental": e_weight, "social": s_weight, "governance": g_weight},
        "component_scores": all_components,
        "peer_percentile": peer_pct,
        "industry": industry,
    }
