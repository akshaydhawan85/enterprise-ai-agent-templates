"""Tool: Evaluate risk from discovery phase."""

from __future__ import annotations

from typing import Any, Optional


# Discovery cost estimates by volume
EDISCOVERY_COSTS = {
    "low": {"review_cost": 50_000, "hosting_cost": 10_000, "collection_cost": 15_000, "docs_estimate": "< 100K documents"},
    "medium": {"review_cost": 250_000, "hosting_cost": 50_000, "collection_cost": 75_000, "docs_estimate": "100K - 1M documents"},
    "high": {"review_cost": 1_000_000, "hosting_cost": 200_000, "collection_cost": 250_000, "docs_estimate": "> 1M documents"},
}

# Risk factors in discovery
DOCUMENT_RISK_FACTORS = {
    "smoking_gun_emails": "Internal communications directly showing intent or knowledge",
    "inconsistent_records": "Documents contradicting official position or testimony",
    "deleted_documents": "Evidence of document destruction or spoliation",
    "regulatory_correspondence": "Communications with regulators showing awareness of issues",
    "board_minutes": "Board/committee minutes acknowledging risk or liability",
    "internal_investigations": "Prior internal investigations identifying same issues",
    "whistleblower_reports": "Internal complaints or whistleblower documentation",
    "social_media": "Social media posts by key employees or executives",
}

WITNESS_RISK_FACTORS = {
    "hostile_witnesses": "Former employees or insiders hostile to company",
    "inconsistent_testimony": "Key witnesses likely to give inconsistent testimony",
    "unavailable_witnesses": "Critical witnesses unavailable (departed, deceased, foreign)",
    "expert_vulnerability": "Company's expert witnesses vulnerable to Daubert challenge",
    "executive_deposition": "Senior executives subject to deposition (PR/distraction risk)",
    "whistleblower_testimony": "Whistleblower with firsthand knowledge of misconduct",
}


def assess_document_risk(
    risk_level: float,
    case_type: str,
    known_risk_factors: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Assess risk from documentary evidence in discovery.

    Args:
        risk_level: Overall document risk (1-10).
        case_type: Type of case.
        known_risk_factors: List of known document risk factor keys.

    Returns:
        Document risk assessment.
    """
    applicable_factors = []
    if known_risk_factors:
        for factor in known_risk_factors:
            if factor in DOCUMENT_RISK_FACTORS:
                applicable_factors.append({
                    "factor": factor,
                    "description": DOCUMENT_RISK_FACTORS[factor],
                    "impact": "high" if risk_level >= 7 else "moderate" if risk_level >= 4 else "low",
                })

    # Case-type-specific document concerns
    type_concerns = []
    if case_type == "employment":
        type_concerns = ["HR investigation files", "performance reviews", "internal complaints", "policy manuals"]
    elif case_type == "securities":
        type_concerns = ["financial projections", "board presentations", "analyst communications", "SEC filings drafts"]
    elif case_type == "patent":
        type_concerns = ["prior art searches", "design documents", "licensing negotiations", "competitor analysis"]
    elif case_type == "antitrust":
        type_concerns = ["pricing communications", "competitor contacts", "market analysis", "trade association records"]
    elif case_type == "product_liability":
        type_concerns = ["testing records", "safety reports", "FDA submissions", "complaint databases"]
    elif case_type == "contract":
        type_concerns = ["negotiation emails", "internal feasibility assessments", "change orders", "project status reports"]

    mitigation_strategies = []
    if risk_level >= 7:
        mitigation_strategies = [
            "Conduct thorough privilege review before production",
            "Prepare witness for document-related deposition questions",
            "Develop narrative explaining adverse documents in context",
            "Consider motion in limine to exclude or limit certain documents",
            "Engage forensic specialist for metadata and authenticity issues",
        ]
    elif risk_level >= 4:
        mitigation_strategies = [
            "Review key custodian files for potentially adverse documents",
            "Ensure litigation hold is comprehensive and documented",
            "Prepare explanatory context for ambiguous documents",
        ]
    else:
        mitigation_strategies = [
            "Standard privilege review and production workflow",
            "Maintain litigation hold compliance",
        ]

    return {
        "document_risk_level": risk_level,
        "document_risk_rating": "high" if risk_level >= 7 else "moderate" if risk_level >= 4 else "low",
        "applicable_factors": applicable_factors,
        "case_type_concerns": type_concerns,
        "mitigation_strategies": mitigation_strategies,
    }


def assess_witness_risk(
    risk_level: float,
    case_type: str,
    known_risk_factors: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Assess risk from witness testimony in discovery.

    Args:
        risk_level: Overall witness risk (1-10).
        case_type: Type of case.
        known_risk_factors: List of known witness risk factor keys.

    Returns:
        Witness risk assessment.
    """
    applicable_factors = []
    if known_risk_factors:
        for factor in known_risk_factors:
            if factor in WITNESS_RISK_FACTORS:
                applicable_factors.append({
                    "factor": factor,
                    "description": WITNESS_RISK_FACTORS[factor],
                    "impact": "high" if risk_level >= 7 else "moderate" if risk_level >= 4 else "low",
                })

    preparation_recommendations = []
    if risk_level >= 7:
        preparation_recommendations = [
            "Engage experienced deposition preparation counsel",
            "Conduct mock depositions for key witnesses",
            "Prepare detailed deposition outlines anticipating adverse questioning",
            "Consider protective order for sensitive testimony",
            "Evaluate 30(b)(6) designee selection carefully",
        ]
    elif risk_level >= 4:
        preparation_recommendations = [
            "Standard deposition preparation for key witnesses",
            "Review documents with witnesses before deposition",
            "Prepare witnesses for common impeachment tactics",
        ]
    else:
        preparation_recommendations = [
            "Standard witness preparation",
            "Document review with witnesses",
        ]

    return {
        "witness_risk_level": risk_level,
        "witness_risk_rating": "high" if risk_level >= 7 else "moderate" if risk_level >= 4 else "low",
        "applicable_factors": applicable_factors,
        "preparation_recommendations": preparation_recommendations,
    }


def estimate_discovery_costs(
    volume: str,
    privilege_issues: bool = False,
    num_custodians: int = 10,
) -> dict[str, Any]:
    """Estimate discovery costs based on volume and complexity.

    Args:
        volume: e-Discovery volume (low/medium/high).
        privilege_issues: Whether privilege issues exist.
        num_custodians: Number of document custodians.

    Returns:
        Cost estimates for discovery.
    """
    base_costs = EDISCOVERY_COSTS.get(volume, EDISCOVERY_COSTS["medium"])

    # Custodian multiplier (logarithmic scaling)
    import math
    custodian_factor = 1.0 + math.log10(max(1, num_custodians)) * 0.3

    review_cost = base_costs["review_cost"] * custodian_factor
    hosting_cost = base_costs["hosting_cost"] * custodian_factor
    collection_cost = base_costs["collection_cost"] * custodian_factor

    # Privilege review premium
    if privilege_issues:
        review_cost *= 1.4  # 40% premium for privilege review complexity
        privilege_cost = review_cost * 0.15  # Additional privilege log cost
    else:
        privilege_cost = 0

    # Deposition costs (estimated)
    deposition_cost_per = 5_000  # Average cost per deposition
    estimated_depositions = min(num_custodians * 2, 30 if volume == "high" else 15 if volume == "medium" else 8)
    deposition_cost = deposition_cost_per * estimated_depositions

    total = review_cost + hosting_cost + collection_cost + privilege_cost + deposition_cost

    return {
        "volume": volume,
        "docs_estimate": base_costs["docs_estimate"],
        "num_custodians": num_custodians,
        "review_cost": round(review_cost, 2),
        "hosting_cost": round(hosting_cost, 2),
        "collection_cost": round(collection_cost, 2),
        "privilege_review_cost": round(privilege_cost, 2),
        "deposition_cost": round(deposition_cost, 2),
        "estimated_depositions": estimated_depositions,
        "total_estimated_cost": round(total, 2),
    }


async def assess_discovery_risk_tool(
    document_risk_level: float,
    witness_risk_level: float,
    case_type: str,
    privilege_issues: bool = False,
    electronic_discovery_volume: str = "medium",
    known_document_risks: Optional[list[str]] = None,
    known_witness_risks: Optional[list[str]] = None,
    num_custodians: int = 10,
) -> dict[str, Any]:
    """Comprehensive discovery risk assessment.

    Evaluates documentary evidence risk, witness testimony risk,
    privilege issues, and provides cost estimates.
    """
    doc_assessment = assess_document_risk(
        risk_level=document_risk_level,
        case_type=case_type,
        known_risk_factors=known_document_risks,
    )

    witness_assessment = assess_witness_risk(
        risk_level=witness_risk_level,
        case_type=case_type,
        known_risk_factors=known_witness_risks,
    )

    cost_estimate = estimate_discovery_costs(
        volume=electronic_discovery_volume,
        privilege_issues=privilege_issues,
        num_custodians=num_custodians,
    )

    # Overall discovery risk score
    overall_risk = (document_risk_level * 0.5 + witness_risk_level * 0.35 + (8.0 if privilege_issues else 3.0) * 0.15)
    overall_rating = "high" if overall_risk >= 7 else "moderate" if overall_risk >= 4 else "low"

    # Discovery strategy recommendation
    if overall_risk >= 7:
        strategy = (
            "HIGH RISK: Discovery phase presents significant exposure. "
            "Recommend aggressive privilege protection, early document review for smoking guns, "
            "and consideration of early settlement before damaging discovery is exchanged."
        )
    elif overall_risk >= 4:
        strategy = (
            "MODERATE RISK: Standard discovery approach with enhanced preparation for key witnesses. "
            "Monitor for adverse documents and consider protective orders for sensitive materials."
        )
    else:
        strategy = (
            "LOW RISK: Discovery phase unlikely to significantly change case dynamics. "
            "Standard discovery approach appropriate."
        )

    return {
        "overall_discovery_risk": round(overall_risk, 1),
        "overall_risk_rating": overall_rating,
        "document_assessment": doc_assessment,
        "witness_assessment": witness_assessment,
        "privilege_issues": privilege_issues,
        "cost_estimate": cost_estimate,
        "strategy_recommendation": strategy,
    }
