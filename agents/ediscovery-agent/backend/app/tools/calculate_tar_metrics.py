"""Tool: Calculate recall, precision, richness for TAR validation."""

from __future__ import annotations

import math
from typing import Any

SPEC = {
    "name": "calculate_tar_metrics",
    "description": "Calculate TAR validation metrics including recall, precision, F1, richness, and confidence intervals from review data.",
    "input_schema": {
        "type": "object",
        "properties": {
            "total_documents": {"type": "integer", "description": "Total documents in collection"},
            "total_reviewed": {"type": "integer", "description": "Total documents reviewed"},
            "total_relevant_found": {"type": "integer", "description": "Relevant documents found"},
            "control_set_size": {"type": "integer", "description": "Control set size"},
            "control_set_relevant": {"type": "integer", "description": "Relevant docs in control set"},
            "elusion_sample_size": {"type": "integer", "description": "Elusion test sample size"},
            "elusion_relevant_found": {"type": "integer", "description": "Relevant found in elusion sample"},
            "overturned_count": {"type": "integer", "description": "Number of overturned decisions"},
            "confidence_level": {"type": "number", "description": "Confidence level (default 0.95)"},
        },
        "required": ["total_documents", "total_reviewed", "total_relevant_found"],
    },
}


async def calculate_tar_metrics(
    total_documents: int,
    total_reviewed: int,
    total_relevant_found: int,
    control_set_size: int = 0,
    control_set_relevant: int = 0,
    elusion_sample_size: int = 0,
    elusion_relevant_found: int = 0,
    overturned_count: int = 0,
    confidence_level: float = 0.95,
) -> dict[str, Any]:
    """Calculate TAR metrics."""
    # Richness (prevalence)
    richness = total_relevant_found / total_reviewed if total_reviewed > 0 else 0.0

    # Precision (from reviewed set)
    precision = richness  # In TAR, precision equals richness of reviewed set

    # Recall estimation
    recall = 0.0
    estimated_total_relevant = 0

    if control_set_size > 0 and control_set_relevant > 0:
        # Estimate prevalence from control set
        control_prevalence = control_set_relevant / control_set_size
        estimated_total_relevant = int(control_prevalence * total_documents)
        if estimated_total_relevant > 0:
            recall = min(total_relevant_found / estimated_total_relevant, 1.0)

    # Elusion-adjusted recall
    elusion_rate = 0.0
    adjusted_recall = recall
    if elusion_sample_size > 0:
        elusion_rate = elusion_relevant_found / elusion_sample_size
        non_relevant_pool = total_documents - total_reviewed
        estimated_missed = int(elusion_rate * non_relevant_pool)
        adjusted_total = total_relevant_found + estimated_missed
        if adjusted_total > 0:
            adjusted_recall = total_relevant_found / adjusted_total

    # F1 score
    f1 = 0.0
    if precision + recall > 0:
        f1 = 2 * (precision * recall) / (precision + recall)

    # Overturned rate
    overturn_rate = overturned_count / total_reviewed if total_reviewed > 0 else 0.0

    # Confidence intervals
    z = _z_score(confidence_level)

    recall_ci = None
    if control_set_size > 0:
        recall_ci = _wilson_ci(control_set_relevant, control_set_size, z)

    elusion_ci = None
    if elusion_sample_size > 0:
        elusion_ci = _wilson_ci(elusion_relevant_found, elusion_sample_size, z)

    # Review effort
    review_effort = total_reviewed / total_documents if total_documents > 0 else 0.0

    return {
        "richness": round(richness, 4),
        "precision": round(precision, 4),
        "recall_estimate": round(recall, 4),
        "adjusted_recall": round(adjusted_recall, 4),
        "f1_score": round(f1, 4),
        "elusion_rate": round(elusion_rate, 4),
        "overturn_rate": round(overturn_rate, 4),
        "estimated_total_relevant": estimated_total_relevant,
        "review_effort": round(review_effort, 4),
        "recall_confidence_interval": recall_ci,
        "elusion_confidence_interval": elusion_ci,
        "confidence_level": confidence_level,
        "is_defensible": recall >= 0.70 and overturn_rate < 0.10,
        "recommendation": _generate_recommendation(
            recall, adjusted_recall, elusion_rate, overturn_rate, review_effort
        ),
    }


def _z_score(confidence: float) -> float:
    """Get z-score for confidence level."""
    z_map = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}
    return z_map.get(confidence, 1.96)


def _wilson_ci(successes: int, trials: int, z: float) -> tuple[float, float]:
    """Wilson score confidence interval."""
    if trials == 0:
        return (0.0, 0.0)
    p = successes / trials
    denom = 1 + z**2 / trials
    centre = (p + z**2 / (2 * trials)) / denom
    spread = z * math.sqrt((p * (1 - p) + z**2 / (4 * trials)) / trials) / denom
    return (round(max(0, centre - spread), 4), round(min(1, centre + spread), 4))


def _generate_recommendation(
    recall: float,
    adjusted_recall: float,
    elusion_rate: float,
    overturn_rate: float,
    review_effort: float,
) -> str:
    """Generate a defensibility recommendation."""
    issues = []
    if recall < 0.70:
        issues.append(f"Recall ({recall:.1%}) below 70% threshold; continue review")
    if adjusted_recall < recall - 0.05:
        issues.append(f"Elusion test suggests lower recall ({adjusted_recall:.1%})")
    if elusion_rate > 0.05:
        issues.append(f"High elusion rate ({elusion_rate:.1%}); review more predicted non-relevant docs")
    if overturn_rate > 0.10:
        issues.append(f"High overturn rate ({overturn_rate:.1%}); consider reviewer training or recalibration")
    if review_effort > 0.80:
        issues.append("High review effort; TAR may not be providing significant efficiency gains")

    if not issues:
        return "TAR validation metrics are within acceptable ranges. Review is defensible."
    return "Issues identified: " + "; ".join(issues)
