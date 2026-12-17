"""Multi-factor litigation risk scoring model.

Implements a weighted scoring system across 4 factor categories (16 individual factors)
producing a composite risk score from 0-100 with calibrated risk levels.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class RiskFactor:
    """Individual risk factor with score and metadata."""
    name: str
    category: str
    score: float  # 1-10 scale
    weight: float  # relative weight within category
    description: str = ""
    evidence: list[str] = field(default_factory=list)


@dataclass
class RiskCategory:
    """Category grouping multiple risk factors."""
    name: str
    weight: float  # overall weight (should sum to 1.0 across all categories)
    factors: list[RiskFactor] = field(default_factory=list)

    @property
    def weighted_score(self) -> float:
        """Calculate weighted average score for this category (1-10)."""
        if not self.factors:
            return 5.0
        total_weight = sum(f.weight for f in self.factors)
        if total_weight == 0:
            return 5.0
        return sum(f.score * f.weight for f in self.factors) / total_weight

    @property
    def max_factor(self) -> Optional[RiskFactor]:
        """Return the highest-scoring factor in this category."""
        if not self.factors:
            return None
        return max(self.factors, key=lambda f: f.score)


# Default factor weights within each category
FACTOR_WEIGHTS = {
    "liability": {
        "legal_theory_strength": 0.30,
        "factual_support": 0.30,
        "adverse_evidence": 0.25,
        "comparative_fault": 0.15,
    },
    "damages": {
        "damages_quantum": 0.35,
        "damages_certainty": 0.25,
        "punitive_risk": 0.25,
        "fee_shifting": 0.15,
    },
    "procedural": {
        "jurisdiction_favorability": 0.30,
        "judge_history": 0.25,
        "litigation_stage": 0.25,
        "class_certification_risk": 0.20,
    },
    "strategic": {
        "publicity_risk": 0.25,
        "regulatory_exposure": 0.30,
        "precedent_risk": 0.25,
        "business_impact": 0.20,
    },
}

CATEGORY_WEIGHTS = {
    "liability": 0.40,
    "damages": 0.25,
    "procedural": 0.20,
    "strategic": 0.15,
}

RISK_LEVEL_THRESHOLDS = {
    "low": (0, 25),
    "moderate": (26, 50),
    "high": (51, 75),
    "critical": (76, 100),
}


def validate_score(score: float, name: str = "score") -> float:
    """Validate a factor score is within 1-10 range."""
    if not isinstance(score, (int, float)):
        raise ValueError(f"{name} must be numeric, got {type(score).__name__}")
    if score < 1.0 or score > 10.0:
        raise ValueError(f"{name} must be between 1.0 and 10.0, got {score}")
    return float(score)


def build_risk_categories(factors: dict[str, float]) -> list[RiskCategory]:
    """Build structured risk categories from a flat factor dictionary.

    Args:
        factors: Dictionary mapping factor names to scores (1-10).

    Returns:
        List of RiskCategory objects with populated factors.
    """
    category_map = {
        "liability": ["legal_theory_strength", "factual_support", "adverse_evidence", "comparative_fault"],
        "damages": ["damages_quantum", "damages_certainty", "punitive_risk", "fee_shifting"],
        "procedural": ["jurisdiction_favorability", "judge_history", "litigation_stage", "class_certification_risk"],
        "strategic": ["publicity_risk", "regulatory_exposure", "precedent_risk", "business_impact"],
    }

    categories = []
    for cat_name, factor_names in category_map.items():
        cat_weight = CATEGORY_WEIGHTS[cat_name]
        risk_factors = []
        for fname in factor_names:
            score = factors.get(fname, 5.0)
            score = validate_score(score, fname)
            fweight = FACTOR_WEIGHTS[cat_name][fname]
            risk_factors.append(RiskFactor(
                name=fname,
                category=cat_name,
                score=score,
                weight=fweight,
            ))
        categories.append(RiskCategory(name=cat_name, weight=cat_weight, factors=risk_factors))

    return categories


def calculate_composite_score(categories: list[RiskCategory]) -> float:
    """Calculate composite risk score (0-100) from categories.

    The score is a weighted average of category scores, normalized from 1-10 to 0-100.

    Args:
        categories: List of RiskCategory objects.

    Returns:
        Composite score from 0 to 100.
    """
    if not categories:
        return 50.0

    total_weight = sum(c.weight for c in categories)
    if total_weight == 0:
        return 50.0

    # Weighted average on 1-10 scale
    raw_score = sum(c.weighted_score * c.weight for c in categories) / total_weight

    # Normalize to 0-100 scale: (score - 1) / (10 - 1) * 100
    normalized = (raw_score - 1.0) / 9.0 * 100.0
    return max(0.0, min(100.0, round(normalized, 1)))


def determine_risk_level(score: float) -> str:
    """Map a composite score to a risk level string."""
    if score <= 25:
        return "low"
    elif score <= 50:
        return "moderate"
    elif score <= 75:
        return "high"
    else:
        return "critical"


def calculate_confidence(factors: dict[str, float]) -> float:
    """Calculate confidence in the risk assessment based on factor variance.

    Lower variance in factor scores -> higher confidence.
    More extreme scores (near 1 or 10) -> slightly higher confidence (more definitive).
    """
    scores = list(factors.values())
    if not scores:
        return 0.5

    n = len(scores)
    mean = sum(scores) / n
    variance = sum((s - mean) ** 2 for s in scores) / n
    std_dev = math.sqrt(variance)

    # Base confidence from consistency (low std = high confidence)
    # std_dev ranges roughly 0-4.5, map to confidence 0.9-0.3
    consistency_factor = max(0.3, 0.9 - (std_dev / 5.0))

    # Extremity bonus: if mean is far from center (5.5), we're more confident
    extremity = abs(mean - 5.5) / 4.5  # 0-1 range
    extremity_bonus = extremity * 0.1

    confidence = min(0.95, consistency_factor + extremity_bonus)
    return round(confidence, 2)


def generate_recommendations(
    score: float,
    risk_level: str,
    categories: list[RiskCategory],
) -> list[str]:
    """Generate actionable recommendations based on risk assessment.

    Args:
        score: Composite risk score (0-100).
        risk_level: Risk level string.
        categories: List of evaluated RiskCategory objects.

    Returns:
        List of recommendation strings.
    """
    recommendations = []

    # Overall risk-based recommendations
    if risk_level == "critical":
        recommendations.append("URGENT: Immediate settlement negotiations recommended given critical risk level.")
        recommendations.append("Engage senior leadership and board risk committee on potential exposure.")
        recommendations.append("Establish maximum settlement authority with clear approval chain.")
    elif risk_level == "high":
        recommendations.append("Initiate early settlement discussions to limit exposure.")
        recommendations.append("Consider mediation or alternative dispute resolution.")
        recommendations.append("Prepare detailed litigation budget for management review.")
    elif risk_level == "moderate":
        recommendations.append("Continue monitoring case developments and reassess quarterly.")
        recommendations.append("Develop contingency plans for both favorable and adverse outcomes.")
    else:
        recommendations.append("Maintain current defense strategy with periodic reassessment.")
        recommendations.append("Case presents favorable resolution prospects.")

    # Category-specific recommendations
    for cat in categories:
        if cat.weighted_score >= 7.0:
            if cat.name == "liability":
                max_f = cat.max_factor
                if max_f and max_f.name == "adverse_evidence":
                    recommendations.append("High adverse evidence risk: conduct internal document review and privilege audit.")
                elif max_f and max_f.name == "legal_theory_strength":
                    recommendations.append("Strong legal theories against us: evaluate weaknesses in legal defense.")
                else:
                    recommendations.append(f"Elevated liability risk driven by {max_f.name if max_f else 'multiple factors'}.")
            elif cat.name == "damages":
                max_f = cat.max_factor
                if max_f and max_f.name == "punitive_risk":
                    recommendations.append("Punitive damages risk is elevated: assess conduct egregiousness and mitigating factors.")
                else:
                    recommendations.append("High damages exposure: retain damages expert to rebut quantum claims.")
            elif cat.name == "procedural":
                max_f = cat.max_factor
                if max_f and max_f.name == "class_certification_risk":
                    recommendations.append("Class certification risk: prepare Daubert/commonality challenges.")
                elif max_f and max_f.name == "jurisdiction_favorability":
                    recommendations.append("Unfavorable jurisdiction: evaluate venue transfer or removal options.")
                else:
                    recommendations.append(f"Procedural risk driven by {max_f.name if max_f else 'multiple factors'}: review litigation strategy.")
            elif cat.name == "strategic":
                max_f = cat.max_factor
                if max_f and max_f.name == "regulatory_exposure":
                    recommendations.append("Parallel regulatory investigation: coordinate defense with regulatory counsel.")
                elif max_f and max_f.name == "publicity_risk":
                    recommendations.append("Reputation risk: develop communications strategy with PR team.")
                else:
                    recommendations.append("Strategic risk factors warrant business unit engagement.")

    return recommendations


def score_case_risk(factors: dict[str, float]) -> dict[str, Any]:
    """Main entry point: score a case and return full risk assessment.

    Args:
        factors: Dictionary mapping all 16 factor names to scores (1-10).

    Returns:
        Dictionary with overall_score, risk_level, confidence, categories, recommendations.
    """
    categories = build_risk_categories(factors)
    composite_score = calculate_composite_score(categories)
    risk_level = determine_risk_level(composite_score)
    confidence = calculate_confidence(factors)
    recommendations = generate_recommendations(composite_score, risk_level, categories)

    return {
        "overall_score": composite_score,
        "risk_level": risk_level,
        "confidence": confidence,
        "categories": {
            cat.name: {
                "weighted_score": round(cat.weighted_score, 2),
                "weight": cat.weight,
                "factors": {
                    f.name: {"score": f.score, "weight": f.weight}
                    for f in cat.factors
                },
            }
            for cat in categories
        },
        "recommendations": recommendations,
    }


def calibrate_score_for_case_type(
    score: float,
    case_type: str,
    factors: dict[str, float],
) -> float:
    """Apply case-type-specific calibration adjustments.

    Certain case types have known biases in outcomes that warrant adjustment:
    - Antitrust: treble damages amplify risk
    - Patent: willfulness multiplier
    - Securities class actions: higher survival rate than average
    - Employment: varies significantly by jurisdiction

    Args:
        score: Raw composite score.
        case_type: Type of litigation.
        factors: Individual factor scores.

    Returns:
        Calibrated composite score (0-100).
    """
    adjustment = 0.0

    if case_type == "antitrust":
        # Treble damages and DOJ involvement increase risk
        regulatory = factors.get("regulatory_exposure", 5.0)
        if regulatory >= 7.0:
            adjustment += 5.0
        adjustment += 3.0  # Baseline antitrust premium
    elif case_type == "patent":
        # Willful infringement multiplier
        punitive = factors.get("punitive_risk", 5.0)
        if punitive >= 7.0:
            adjustment += 4.0
    elif case_type == "securities":
        # Securities class actions have higher survival rates
        class_cert = factors.get("class_certification_risk", 5.0)
        if class_cert >= 6.0:
            adjustment += 3.0
    elif case_type == "product_liability":
        # MDL/mass tort amplification
        publicity = factors.get("publicity_risk", 5.0)
        if publicity >= 7.0:
            adjustment += 4.0
    elif case_type == "employment":
        # Title VII class actions have specific dynamics
        class_cert = factors.get("class_certification_risk", 5.0)
        jurisdiction = factors.get("jurisdiction_favorability", 5.0)
        if class_cert >= 7.0 and jurisdiction >= 7.0:
            adjustment += 5.0

    calibrated = score + adjustment
    return max(0.0, min(100.0, round(calibrated, 1)))


def compute_factor_sensitivity(
    factors: dict[str, float],
    delta: float = 1.0,
) -> list[dict[str, Any]]:
    """Compute sensitivity analysis: how much does changing each factor by +-delta affect the score?

    Returns a sorted list of factors by impact (largest first), suitable for tornado charts.
    """
    baseline = calculate_composite_score(build_risk_categories(factors))
    sensitivities = []

    for fname, current_score in factors.items():
        # Score if this factor is increased by delta (capped at 10)
        factors_up = dict(factors)
        factors_up[fname] = min(10.0, current_score + delta)
        score_up = calculate_composite_score(build_risk_categories(factors_up))

        # Score if this factor is decreased by delta (floored at 1)
        factors_down = dict(factors)
        factors_down[fname] = max(1.0, current_score - delta)
        score_down = calculate_composite_score(build_risk_categories(factors_down))

        swing = score_up - score_down
        sensitivities.append({
            "factor": fname,
            "current_score": current_score,
            "score_if_up": round(score_up, 1),
            "score_if_down": round(score_down, 1),
            "swing": round(abs(swing), 2),
            "direction": "risk_increasing" if swing > 0 else "risk_decreasing",
        })

    sensitivities.sort(key=lambda x: x["swing"], reverse=True)
    return sensitivities
