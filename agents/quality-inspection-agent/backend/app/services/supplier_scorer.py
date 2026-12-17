"""Supplier quality scoring and classification engine.

Calculates composite supplier scores from quality PPM, on-time delivery,
CAPA responsiveness, and audit scores. Supports trending and classification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class SupplierScore:
    """Complete supplier quality scorecard."""
    supplier_id: str
    supplier_name: str
    quality_ppm: float
    on_time_delivery: float  # percentage
    capa_responsiveness_days: float
    audit_score: float  # 0-100
    composite_score: float
    classification: str
    component_scores: dict[str, float]
    trends: dict[str, str]
    improvement_actions: list[str]


# Default weight configuration (sums to 1.0)
DEFAULT_WEIGHTS = {
    "quality": 0.40,
    "delivery": 0.25,
    "responsiveness": 0.20,
    "audit": 0.15,
}

# Classification thresholds
CLASSIFICATION_THRESHOLDS = {
    "preferred": 90.0,
    "approved": 70.0,
    "conditional": 50.0,
    "disqualified": 0.0,
}

# PPM benchmarks for scoring
PPM_BENCHMARKS = {
    "world_class": 50,      # < 50 PPM
    "excellent": 200,        # < 200 PPM
    "good": 500,            # < 500 PPM
    "acceptable": 1000,     # < 1000 PPM
    "poor": 5000,           # < 5000 PPM
    "critical": 10000,      # >= 10000 PPM
}


def calculate_quality_score(ppm: float) -> float:
    """Convert PPM to a 0-100 quality score.

    Scoring curve:
    - 0 PPM = 100 points
    - 50 PPM = 95 points
    - 200 PPM = 85 points
    - 500 PPM = 75 points
    - 1000 PPM = 60 points
    - 5000 PPM = 30 points
    - 10000+ PPM = 0-10 points
    """
    if ppm <= 0:
        return 100.0
    if ppm <= 50:
        return 100.0 - (ppm / 50.0) * 5.0
    if ppm <= 200:
        return 95.0 - ((ppm - 50) / 150.0) * 10.0
    if ppm <= 500:
        return 85.0 - ((ppm - 200) / 300.0) * 10.0
    if ppm <= 1000:
        return 75.0 - ((ppm - 500) / 500.0) * 15.0
    if ppm <= 5000:
        return 60.0 - ((ppm - 1000) / 4000.0) * 30.0
    if ppm <= 10000:
        return 30.0 - ((ppm - 5000) / 5000.0) * 20.0
    return max(0.0, 10.0 - ((ppm - 10000) / 10000.0) * 10.0)


def calculate_delivery_score(otd_pct: float) -> float:
    """Convert on-time delivery percentage to a 0-100 score.

    Scoring:
    - 100% OTD = 100 points
    - 98% OTD = 90 points
    - 95% OTD = 80 points
    - 90% OTD = 60 points
    - 85% OTD = 40 points
    - < 80% OTD = 0-20 points
    """
    if otd_pct >= 100:
        return 100.0
    if otd_pct >= 98:
        return 90.0 + (otd_pct - 98) / 2.0 * 10.0
    if otd_pct >= 95:
        return 80.0 + (otd_pct - 95) / 3.0 * 10.0
    if otd_pct >= 90:
        return 60.0 + (otd_pct - 90) / 5.0 * 20.0
    if otd_pct >= 85:
        return 40.0 + (otd_pct - 85) / 5.0 * 20.0
    if otd_pct >= 80:
        return 20.0 + (otd_pct - 80) / 5.0 * 20.0
    return max(0.0, otd_pct / 80.0 * 20.0)


def calculate_responsiveness_score(avg_days: float) -> float:
    """Convert average CAPA response days to a 0-100 score.

    Scoring:
    - 0-5 days = 100-90 points
    - 5-10 days = 90-75 points
    - 10-15 days = 75-60 points
    - 15-30 days = 60-40 points
    - 30-60 days = 40-20 points
    - 60+ days = 20-0 points
    """
    if avg_days <= 0:
        return 100.0
    if avg_days <= 5:
        return 100.0 - (avg_days / 5.0) * 10.0
    if avg_days <= 10:
        return 90.0 - ((avg_days - 5) / 5.0) * 15.0
    if avg_days <= 15:
        return 75.0 - ((avg_days - 10) / 5.0) * 15.0
    if avg_days <= 30:
        return 60.0 - ((avg_days - 15) / 15.0) * 20.0
    if avg_days <= 60:
        return 40.0 - ((avg_days - 30) / 30.0) * 20.0
    return max(0.0, 20.0 - ((avg_days - 60) / 60.0) * 20.0)


def calculate_composite_score(
    quality_ppm: float,
    on_time_delivery: float,
    capa_responsiveness_days: float,
    audit_score: float,
    weights: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Calculate weighted composite supplier score.

    Args:
        quality_ppm: Parts per million defective.
        on_time_delivery: OTD percentage (0-100).
        capa_responsiveness_days: Average days to close CAPAs.
        audit_score: Quality audit score (0-100).
        weights: Optional custom weights (quality, delivery, responsiveness, audit).

    Returns:
        Dict with composite score, component scores, and classification.
    """
    w = weights or DEFAULT_WEIGHTS

    # Validate weights sum to ~1.0
    total_weight = sum(w.values())
    if abs(total_weight - 1.0) > 0.01:
        # Normalize
        w = {k: v / total_weight for k, v in w.items()}

    # Calculate component scores
    quality_score = calculate_quality_score(quality_ppm)
    delivery_score = calculate_delivery_score(on_time_delivery)
    responsiveness_score = calculate_responsiveness_score(capa_responsiveness_days)
    audit_normalized = max(0.0, min(100.0, audit_score))

    # Weighted composite
    composite = (
        quality_score * w.get("quality", 0.4)
        + delivery_score * w.get("delivery", 0.25)
        + responsiveness_score * w.get("responsiveness", 0.2)
        + audit_normalized * w.get("audit", 0.15)
    )

    composite = round(max(0.0, min(100.0, composite)), 1)

    # Classification
    classification = classify_supplier(composite)

    return {
        "composite_score": composite,
        "classification": classification,
        "component_scores": {
            "quality": round(quality_score, 1),
            "delivery": round(delivery_score, 1),
            "responsiveness": round(responsiveness_score, 1),
            "audit": round(audit_normalized, 1),
        },
        "weights": w,
        "inputs": {
            "quality_ppm": quality_ppm,
            "on_time_delivery": on_time_delivery,
            "capa_responsiveness_days": capa_responsiveness_days,
            "audit_score": audit_score,
        },
    }


def classify_supplier(composite_score: float) -> str:
    """Classify supplier based on composite score."""
    if composite_score >= CLASSIFICATION_THRESHOLDS["preferred"]:
        return "preferred"
    elif composite_score >= CLASSIFICATION_THRESHOLDS["approved"]:
        return "approved"
    elif composite_score >= CLASSIFICATION_THRESHOLDS["conditional"]:
        return "conditional"
    else:
        return "disqualified"


def calculate_ppm(defects: int, total_delivered: int) -> float:
    """Calculate PPM (Parts Per Million defective).

    Args:
        defects: Total defects found.
        total_delivered: Total parts delivered.

    Returns:
        PPM value.
    """
    if total_delivered <= 0:
        return 0.0
    return round((defects / total_delivered) * 1_000_000, 1)


def calculate_otd(on_time_orders: int, total_orders: int) -> float:
    """Calculate On-Time Delivery percentage.

    Args:
        on_time_orders: Number of orders delivered within window.
        total_orders: Total number of orders.

    Returns:
        OTD percentage.
    """
    if total_orders <= 0:
        return 100.0
    return round((on_time_orders / total_orders) * 100, 1)


def trend_analysis(
    historical_scores: list[dict[str, Any]],
    metric: str = "composite_score",
) -> dict[str, Any]:
    """Analyze trending for a supplier metric over time.

    Args:
        historical_scores: List of period score dicts, ordered oldest to newest.
                          Each dict should have 'period' and the metric field.
        metric: The metric to trend (composite_score, quality_ppm, etc.)

    Returns:
        Trend analysis results.
    """
    if len(historical_scores) < 2:
        return {
            "trend": "insufficient_data",
            "direction": "unknown",
            "change": 0.0,
            "change_pct": 0.0,
            "periods": len(historical_scores),
        }

    values = [h.get(metric, 0) for h in historical_scores]
    first = values[0]
    last = values[-1]
    change = last - first
    change_pct = (change / first * 100) if first != 0 else 0.0

    # Linear regression for trend direction
    n = len(values)
    x = list(range(n))
    x_mean = sum(x) / n
    y_mean = sum(values) / n

    numerator = sum((x[i] - x_mean) * (values[i] - y_mean) for i in range(n))
    denominator = sum((x[i] - x_mean) ** 2 for i in range(n))
    slope = numerator / denominator if denominator != 0 else 0

    if abs(slope) < 0.001:
        direction = "stable"
    elif slope > 0:
        direction = "improving" if metric != "quality_ppm" else "degrading"
    else:
        direction = "degrading" if metric != "quality_ppm" else "improving"

    # Detect volatility
    diffs = [abs(values[i] - values[i - 1]) for i in range(1, n)]
    avg_diff = sum(diffs) / len(diffs) if diffs else 0
    volatility = "high" if avg_diff > abs(y_mean) * 0.1 else "low"

    return {
        "trend": direction,
        "direction": direction,
        "change": round(change, 2),
        "change_pct": round(change_pct, 1),
        "slope": round(slope, 4),
        "volatility": volatility,
        "periods": n,
        "first_value": first,
        "last_value": last,
        "min_value": min(values),
        "max_value": max(values),
        "average": round(sum(values) / n, 2),
    }


def generate_supplier_scorecard(
    supplier_id: str,
    supplier_name: str,
    quality_ppm: float,
    on_time_delivery: float,
    capa_responsiveness_days: float,
    audit_score: float,
    historical_data: Optional[list[dict[str, Any]]] = None,
    weights: Optional[dict[str, float]] = None,
) -> SupplierScore:
    """Generate a complete supplier quality scorecard.

    Args:
        supplier_id: Supplier identifier.
        supplier_name: Supplier name.
        quality_ppm: Current PPM.
        on_time_delivery: Current OTD %.
        capa_responsiveness_days: Current avg CAPA response days.
        audit_score: Current audit score (0-100).
        historical_data: Optional historical scores for trending.
        weights: Optional custom weighting.

    Returns:
        Complete SupplierScore.
    """
    # Calculate composite
    score_data = calculate_composite_score(
        quality_ppm, on_time_delivery, capa_responsiveness_days, audit_score, weights
    )

    # Trending
    trends = {}
    if historical_data and len(historical_data) >= 2:
        for metric in ["composite_score", "quality_ppm", "on_time_delivery"]:
            trend_result = trend_analysis(historical_data, metric)
            trends[metric] = trend_result["direction"]
    else:
        trends = {"composite_score": "unknown", "quality_ppm": "unknown", "on_time_delivery": "unknown"}

    # Generate improvement actions
    actions = _generate_improvement_actions(
        score_data["component_scores"],
        quality_ppm,
        on_time_delivery,
        capa_responsiveness_days,
        audit_score,
    )

    return SupplierScore(
        supplier_id=supplier_id,
        supplier_name=supplier_name,
        quality_ppm=quality_ppm,
        on_time_delivery=on_time_delivery,
        capa_responsiveness_days=capa_responsiveness_days,
        audit_score=audit_score,
        composite_score=score_data["composite_score"],
        classification=score_data["classification"],
        component_scores=score_data["component_scores"],
        trends=trends,
        improvement_actions=actions,
    )


def _generate_improvement_actions(
    component_scores: dict[str, float],
    ppm: float,
    otd: float,
    capa_days: float,
    audit: float,
) -> list[str]:
    """Generate targeted improvement actions based on scores."""
    actions = []

    if component_scores.get("quality", 100) < 70:
        actions.append(
            f"QUALITY (PPM={ppm:.0f}): Implement incoming inspection tightening, "
            "request supplier process capability study (Cpk target >= 1.33)"
        )
    if component_scores.get("delivery", 100) < 70:
        actions.append(
            f"DELIVERY (OTD={otd:.1f}%): Review supplier capacity planning, "
            "establish safety stock, evaluate backup sources"
        )
    if component_scores.get("responsiveness", 100) < 70:
        actions.append(
            f"RESPONSIVENESS (avg {capa_days:.0f} days): Set CAPA response SLAs, "
            "escalate overdue CAPAs to supplier management"
        )
    if component_scores.get("audit", 100) < 70:
        actions.append(
            f"AUDIT (score={audit:.0f}): Schedule follow-up audit, "
            "require corrective action plan for audit findings"
        )

    if not actions:
        actions.append("Supplier performance meets all thresholds. Continue monitoring.")

    return actions


def compare_suppliers(
    scorecards: list[SupplierScore],
) -> dict[str, Any]:
    """Compare multiple supplier scorecards for sourcing decisions.

    Args:
        scorecards: List of SupplierScore objects.

    Returns:
        Comparison with rankings by each metric and overall.
    """
    if not scorecards:
        return {"rankings": [], "best_overall": None}

    # Sort by composite score descending
    ranked = sorted(scorecards, key=lambda s: s.composite_score, reverse=True)

    rankings = []
    for i, sc in enumerate(ranked):
        rankings.append({
            "rank": i + 1,
            "supplier_id": sc.supplier_id,
            "supplier_name": sc.supplier_name,
            "composite_score": sc.composite_score,
            "classification": sc.classification,
            "quality_score": sc.component_scores.get("quality", 0),
            "delivery_score": sc.component_scores.get("delivery", 0),
            "responsiveness_score": sc.component_scores.get("responsiveness", 0),
            "audit_score": sc.component_scores.get("audit", 0),
        })

    # Best by each metric
    best_quality = min(scorecards, key=lambda s: s.quality_ppm)
    best_delivery = max(scorecards, key=lambda s: s.on_time_delivery)
    best_responsiveness = min(scorecards, key=lambda s: s.capa_responsiveness_days)

    return {
        "rankings": rankings,
        "best_overall": rankings[0]["supplier_name"] if rankings else None,
        "best_quality": best_quality.supplier_name,
        "best_delivery": best_delivery.supplier_name,
        "best_responsiveness": best_responsiveness.supplier_name,
        "total_suppliers": len(scorecards),
    }
