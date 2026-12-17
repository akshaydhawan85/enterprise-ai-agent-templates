"""Tool: Evaluate liability exposure based on facts and law."""

from __future__ import annotations

from typing import Any, Optional

from app.services.risk_scorer import (
    score_case_risk,
    calibrate_score_for_case_type,
    compute_factor_sensitivity,
)

# Default factor estimates by case type (heuristic baseline)
CASE_TYPE_DEFAULTS = {
    "employment": {
        "legal_theory_strength": 6.0, "factual_support": 5.5, "adverse_evidence": 5.0,
        "comparative_fault": 4.0, "damages_quantum": 5.0, "damages_certainty": 5.5,
        "punitive_risk": 4.0, "fee_shifting": 7.0, "jurisdiction_favorability": 5.5,
        "judge_history": 5.0, "litigation_stage": 4.0, "class_certification_risk": 4.0,
        "publicity_risk": 5.0, "regulatory_exposure": 5.5, "precedent_risk": 4.0,
        "business_impact": 5.0,
    },
    "patent": {
        "legal_theory_strength": 5.5, "factual_support": 5.0, "adverse_evidence": 4.0,
        "comparative_fault": 3.0, "damages_quantum": 7.0, "damages_certainty": 4.5,
        "punitive_risk": 5.0, "fee_shifting": 5.0, "jurisdiction_favorability": 5.0,
        "judge_history": 5.5, "litigation_stage": 5.0, "class_certification_risk": 2.0,
        "publicity_risk": 3.0, "regulatory_exposure": 2.0, "precedent_risk": 6.0,
        "business_impact": 7.0,
    },
    "securities": {
        "legal_theory_strength": 6.0, "factual_support": 5.0, "adverse_evidence": 6.0,
        "comparative_fault": 3.0, "damages_quantum": 8.0, "damages_certainty": 5.0,
        "punitive_risk": 3.0, "fee_shifting": 5.0, "jurisdiction_favorability": 5.5,
        "judge_history": 5.0, "litigation_stage": 5.0, "class_certification_risk": 7.0,
        "publicity_risk": 7.0, "regulatory_exposure": 7.0, "precedent_risk": 5.0,
        "business_impact": 7.0,
    },
    "product_liability": {
        "legal_theory_strength": 5.5, "factual_support": 5.0, "adverse_evidence": 5.5,
        "comparative_fault": 4.0, "damages_quantum": 7.0, "damages_certainty": 5.0,
        "punitive_risk": 6.0, "fee_shifting": 3.0, "jurisdiction_favorability": 5.5,
        "judge_history": 5.0, "litigation_stage": 5.0, "class_certification_risk": 5.0,
        "publicity_risk": 7.0, "regulatory_exposure": 5.0, "precedent_risk": 5.0,
        "business_impact": 6.0,
    },
    "contract": {
        "legal_theory_strength": 5.0, "factual_support": 5.5, "adverse_evidence": 4.0,
        "comparative_fault": 5.0, "damages_quantum": 5.0, "damages_certainty": 6.0,
        "punitive_risk": 2.0, "fee_shifting": 3.0, "jurisdiction_favorability": 5.0,
        "judge_history": 5.0, "litigation_stage": 4.0, "class_certification_risk": 2.0,
        "publicity_risk": 3.0, "regulatory_exposure": 2.0, "precedent_risk": 3.0,
        "business_impact": 5.0,
    },
    "antitrust": {
        "legal_theory_strength": 6.0, "factual_support": 5.0, "adverse_evidence": 6.0,
        "comparative_fault": 3.0, "damages_quantum": 9.0, "damages_certainty": 4.0,
        "punitive_risk": 8.0, "fee_shifting": 6.0, "jurisdiction_favorability": 5.0,
        "judge_history": 5.0, "litigation_stage": 5.0, "class_certification_risk": 6.0,
        "publicity_risk": 8.0, "regulatory_exposure": 9.0, "precedent_risk": 7.0,
        "business_impact": 8.0,
    },
}


async def assess_liability(
    case_facts: str,
    claim_types: list[str],
    case_type: str,
    jurisdiction: Optional[str] = None,
    factors: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Assess liability risk for a litigation case.

    Uses the multi-factor risk scoring model to evaluate 16 factors across
    4 categories and produce a composite risk score.

    Args:
        case_facts: Description of the case facts.
        claim_types: Legal claims being asserted.
        case_type: Type of case.
        jurisdiction: Applicable jurisdiction.
        factors: Optional manual factor scores.

    Returns:
        Complete risk assessment with score, level, factors, and recommendations.
    """
    # Start with case-type defaults if no factors provided
    if factors is None:
        factors = dict(CASE_TYPE_DEFAULTS.get(case_type, CASE_TYPE_DEFAULTS["contract"]))
    else:
        # Merge with defaults for any missing factors
        defaults = CASE_TYPE_DEFAULTS.get(case_type, CASE_TYPE_DEFAULTS["contract"])
        merged = dict(defaults)
        merged.update({k: v for k, v in factors.items() if v is not None})
        factors = merged

    # Score the case
    risk_result = score_case_risk(factors)

    # Apply case-type calibration
    calibrated_score = calibrate_score_for_case_type(
        risk_result["overall_score"],
        case_type,
        factors,
    )

    # Compute sensitivity analysis
    sensitivity = compute_factor_sensitivity(factors)

    # Build response
    return {
        "overall_score": calibrated_score,
        "raw_score": risk_result["overall_score"],
        "risk_level": risk_result["risk_level"],
        "confidence": risk_result["confidence"],
        "categories": risk_result["categories"],
        "recommendations": risk_result["recommendations"],
        "sensitivity": sensitivity[:5],  # Top 5 most impactful factors
        "factors_used": factors,
        "case_type": case_type,
        "jurisdiction": jurisdiction,
    }
