"""Supplier risk assessment service.

Risk dimensions:
  - Financial risk: Altman Z-score, revenue trend, profitability, liquidity
  - Geopolitical risk: country risk, trade restrictions, sanctions, natural disaster
  - Concentration risk: single vendor %, single-source, geographic concentration
  - Operational risk: capacity utilization, quality trends, technology obsolescence
  - ESG risk: environmental violations, labor disputes, governance concerns
  - Composite risk: weighted average with configurable risk appetite

Altman Z-score (manufacturing):
  Z = 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 1.0*X5
  where X1=WC/TA, X2=RE/TA, X3=EBIT/TA, X4=MVE/TL, X5=Sales/TA
  Z > 2.99: safe, 1.81-2.99: grey zone, < 1.81: distress
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


# ── Country risk scores (0-100, higher = riskier) ──────────────────────

COUNTRY_RISK_SCORES: dict[str, float] = {
    "US": 15.0, "Canada": 12.0, "UK": 14.0, "Germany": 10.0, "France": 16.0,
    "Japan": 11.0, "South_Korea": 18.0, "Australia": 13.0, "Switzerland": 8.0,
    "China": 45.0, "India": 40.0, "Mexico": 35.0, "Brazil": 38.0,
    "Vietnam": 42.0, "Thailand": 30.0, "Indonesia": 44.0, "Philippines": 43.0,
    "Turkey": 50.0, "Russia": 75.0, "South_Africa": 42.0, "Nigeria": 60.0,
    "Egypt": 52.0, "Taiwan": 35.0, "Poland": 20.0, "Czech_Republic": 18.0,
    "Malaysia": 28.0, "Singapore": 9.0,
}

# Natural disaster exposure by region
NATURAL_DISASTER_RISK: dict[str, float] = {
    "US": 30.0, "Japan": 60.0, "China": 35.0, "India": 45.0, "Mexico": 40.0,
    "Indonesia": 65.0, "Philippines": 70.0, "Thailand": 50.0, "Bangladesh": 55.0,
    "Germany": 10.0, "UK": 8.0, "Canada": 15.0, "Vietnam": 45.0,
    "Taiwan": 50.0, "South_Korea": 25.0, "Brazil": 20.0,
}


@dataclass
class FinancialData:
    """Supplier financial data for risk assessment."""
    working_capital: float = 0.0
    total_assets: float = 0.0
    retained_earnings: float = 0.0
    ebit: float = 0.0
    market_value_equity: float = 0.0
    total_liabilities: float = 0.0
    sales: float = 0.0
    current_assets: float = 0.0
    current_liabilities: float = 0.0
    net_income: float = 0.0
    revenue_prior_year: float = 0.0
    revenue_current_year: float = 0.0
    debt_to_equity: float = 0.0


@dataclass
class SupplierRiskProfile:
    """Full supplier information for risk assessment."""
    vendor_id: str
    vendor_name: str
    country: str = "US"
    secondary_countries: list[str] = field(default_factory=list)

    # Financial
    financial_data: Optional[FinancialData] = None
    altman_z_score: Optional[float] = None
    dnd_rating: str = ""

    # Operational
    capacity_utilization: float = 0.75  # 0-1.0
    quality_trend: str = "stable"  # improving, stable, declining
    technology_age_years: float = 5.0
    has_bcp: bool = False
    cyber_security_certified: bool = False

    # Concentration
    spend_share_pct: float = 0.0  # % of your total category spend with this vendor
    is_sole_source: bool = False
    alternative_vendor_count: int = 0

    # ESG
    environmental_violations: int = 0
    labor_disputes: int = 0
    governance_concerns: int = 0
    sanctions_exposure: bool = False


@dataclass
class RiskScore:
    """Risk assessment result for a single dimension."""
    score: float = 0.0  # 0-100 (higher = riskier)
    level: str = "medium"
    factors: list[dict[str, Any]] = field(default_factory=list)
    mitigation: list[str] = field(default_factory=list)


@dataclass
class CompositeRiskResult:
    """Full composite risk assessment."""
    vendor_id: str
    vendor_name: str
    financial_risk: RiskScore = field(default_factory=RiskScore)
    geopolitical_risk: RiskScore = field(default_factory=RiskScore)
    concentration_risk: RiskScore = field(default_factory=RiskScore)
    operational_risk: RiskScore = field(default_factory=RiskScore)
    esg_risk: RiskScore = field(default_factory=RiskScore)
    composite_score: float = 0.0
    risk_level: str = "medium"
    top_risks: list[str] = field(default_factory=list)
    mitigation_plan: list[str] = field(default_factory=list)


@dataclass
class RiskWeights:
    """Configurable weights for risk dimensions."""
    financial: float = 0.30
    geopolitical: float = 0.20
    concentration: float = 0.20
    operational: float = 0.15
    esg: float = 0.15


def _risk_level(score: float) -> str:
    """Map risk score to risk level."""
    if score >= 80:
        return "critical"
    elif score >= 60:
        return "high"
    elif score >= 40:
        return "medium"
    elif score >= 20:
        return "low"
    return "minimal"


def calculate_altman_z(data: FinancialData) -> float:
    """Calculate Altman Z-score for manufacturing firms.

    Z = 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 1.0*X5
    """
    if data.total_assets == 0:
        return 0.0

    x1 = data.working_capital / data.total_assets
    x2 = data.retained_earnings / data.total_assets
    x3 = data.ebit / data.total_assets
    x4 = (data.market_value_equity / data.total_liabilities) if data.total_liabilities else 0
    x5 = data.sales / data.total_assets

    z = 1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + 1.0 * x5
    return round(z, 4)


def assess_financial_risk(profile: SupplierRiskProfile) -> RiskScore:
    """Assess financial risk based on Z-score, liquidity, and revenue trends."""
    result = RiskScore()
    factors = []
    mitigations = []

    # Z-score assessment
    z = profile.altman_z_score
    if z is None and profile.financial_data:
        z = calculate_altman_z(profile.financial_data)

    if z is not None:
        if z > 2.99:
            z_risk = 15.0
            factors.append({"factor": "altman_z_score", "value": z, "assessment": "safe_zone"})
        elif z >= 1.81:
            z_risk = 50.0
            factors.append({"factor": "altman_z_score", "value": z, "assessment": "grey_zone"})
            mitigations.append("Monitor financial statements quarterly; Z-score in grey zone")
        else:
            z_risk = 85.0
            factors.append({"factor": "altman_z_score", "value": z, "assessment": "distress_zone"})
            mitigations.append("CRITICAL: Supplier in financial distress. Develop exit plan and qualify alternatives")
    else:
        z_risk = 50.0  # Unknown = moderate
        factors.append({"factor": "altman_z_score", "value": None, "assessment": "unknown"})
        mitigations.append("Request financial statements for Z-score calculation")

    # Liquidity (current ratio)
    liquidity_risk = 30.0
    if profile.financial_data:
        fd = profile.financial_data
        if fd.current_liabilities > 0:
            current_ratio = fd.current_assets / fd.current_liabilities
            if current_ratio < 1.0:
                liquidity_risk = 80.0
                factors.append({"factor": "current_ratio", "value": round(current_ratio, 2), "assessment": "poor"})
                mitigations.append("Low liquidity ratio. Monitor payment capability")
            elif current_ratio < 1.5:
                liquidity_risk = 45.0
                factors.append({"factor": "current_ratio", "value": round(current_ratio, 2), "assessment": "adequate"})
            else:
                liquidity_risk = 15.0
                factors.append({"factor": "current_ratio", "value": round(current_ratio, 2), "assessment": "healthy"})

    # Revenue trend
    trend_risk = 30.0
    if profile.financial_data and profile.financial_data.revenue_prior_year > 0:
        growth = (
            (profile.financial_data.revenue_current_year - profile.financial_data.revenue_prior_year)
            / profile.financial_data.revenue_prior_year
        )
        if growth < -0.10:
            trend_risk = 70.0
            factors.append({"factor": "revenue_trend", "value": round(growth * 100, 1), "assessment": "declining"})
            mitigations.append("Revenue declining >10%. Assess impact on supplier viability")
        elif growth < 0:
            trend_risk = 45.0
            factors.append({"factor": "revenue_trend", "value": round(growth * 100, 1), "assessment": "slight_decline"})
        else:
            trend_risk = max(5.0, 30.0 - growth * 100)
            factors.append({"factor": "revenue_trend", "value": round(growth * 100, 1), "assessment": "growing"})

    result.score = round(0.50 * z_risk + 0.25 * liquidity_risk + 0.25 * trend_risk, 2)
    result.level = _risk_level(result.score)
    result.factors = factors
    result.mitigation = mitigations
    return result


def assess_geopolitical_risk(profile: SupplierRiskProfile) -> RiskScore:
    """Assess geopolitical risk based on country, sanctions, and natural disaster exposure."""
    result = RiskScore()
    factors = []
    mitigations = []

    # Country risk
    country_score = COUNTRY_RISK_SCORES.get(profile.country, 40.0)
    factors.append({"factor": "country_risk", "country": profile.country, "score": country_score})

    if country_score > 50:
        mitigations.append(f"High country risk in {profile.country}. Develop dual-source strategy")

    # Natural disaster
    disaster_score = NATURAL_DISASTER_RISK.get(profile.country, 25.0)
    factors.append({"factor": "natural_disaster", "country": profile.country, "score": disaster_score})

    if disaster_score > 50:
        mitigations.append(f"High natural disaster risk. Ensure supplier has BCP and consider safety stock")

    # Sanctions exposure
    sanctions_risk = 0.0
    if profile.sanctions_exposure:
        sanctions_risk = 95.0
        factors.append({"factor": "sanctions", "exposed": True})
        mitigations.append("CRITICAL: Supplier has sanctions exposure. Legal review required")
    else:
        factors.append({"factor": "sanctions", "exposed": False})

    # Geographic diversification bonus
    if profile.secondary_countries:
        avg_secondary = sum(
            COUNTRY_RISK_SCORES.get(c, 40.0) for c in profile.secondary_countries
        ) / len(profile.secondary_countries)
        diversification_bonus = min(20.0, len(profile.secondary_countries) * 5.0)
        country_score = max(0.0, country_score - diversification_bonus)

    result.score = round(0.45 * country_score + 0.30 * disaster_score + 0.25 * sanctions_risk, 2)
    result.level = _risk_level(result.score)
    result.factors = factors
    result.mitigation = mitigations
    return result


def assess_concentration_risk(profile: SupplierRiskProfile) -> RiskScore:
    """Assess concentration risk: single vendor, sole source, geographic concentration."""
    result = RiskScore()
    factors = []
    mitigations = []

    # Spend share
    share_risk = min(profile.spend_share_pct * 1.5, 100.0)  # 67%+ spend share = max risk
    factors.append({"factor": "spend_share", "pct": profile.spend_share_pct, "risk": round(share_risk, 2)})
    if profile.spend_share_pct > 50:
        mitigations.append(
            f"Over {profile.spend_share_pct:.0f}% of category spend with single vendor. "
            "Qualify alternative suppliers urgently"
        )
    elif profile.spend_share_pct > 30:
        mitigations.append("High spend concentration. Plan to qualify at least one additional source")

    # Sole source
    sole_risk = 0.0
    if profile.is_sole_source:
        sole_risk = 90.0
        factors.append({"factor": "sole_source", "is_sole": True})
        mitigations.append("Sole-source dependency. Qualify alternative supplier within 6 months")
    else:
        factors.append({"factor": "sole_source", "is_sole": False, "alternatives": profile.alternative_vendor_count})
        if profile.alternative_vendor_count < 2:
            sole_risk = 50.0
            mitigations.append("Limited alternatives. Proactively qualify additional vendors")

    # Geographic concentration
    all_countries = [profile.country] + profile.secondary_countries
    unique_regions = len(set(all_countries))
    geo_risk = max(0.0, 80.0 - unique_regions * 20.0) if unique_regions > 0 else 80.0
    factors.append({"factor": "geographic_concentration", "regions": unique_regions, "risk": round(geo_risk, 2)})

    if unique_regions <= 1:
        mitigations.append("All supply from single geography. Develop secondary source in different region")

    result.score = round(0.40 * share_risk + 0.35 * sole_risk + 0.25 * geo_risk, 2)
    result.level = _risk_level(result.score)
    result.factors = factors
    result.mitigation = mitigations
    return result


def assess_operational_risk(profile: SupplierRiskProfile) -> RiskScore:
    """Assess operational risk: capacity, quality trends, technology, BCP."""
    result = RiskScore()
    factors = []
    mitigations = []

    # Capacity utilization
    cap = profile.capacity_utilization
    if cap > 0.90:
        cap_risk = 75.0
        factors.append({"factor": "capacity", "utilization": cap, "assessment": "near_capacity"})
        mitigations.append("Supplier near full capacity. Risk of allocation and delays")
    elif cap > 0.80:
        cap_risk = 40.0
        factors.append({"factor": "capacity", "utilization": cap, "assessment": "high"})
    elif cap < 0.50:
        cap_risk = 50.0  # Too low can indicate declining business
        factors.append({"factor": "capacity", "utilization": cap, "assessment": "low_utilization"})
        mitigations.append("Low capacity utilization may indicate business decline")
    else:
        cap_risk = 20.0
        factors.append({"factor": "capacity", "utilization": cap, "assessment": "healthy"})

    # Quality trend
    quality_risk_map = {"improving": 10.0, "stable": 25.0, "declining": 70.0}
    quality_risk = quality_risk_map.get(profile.quality_trend, 40.0)
    factors.append({"factor": "quality_trend", "trend": profile.quality_trend})
    if profile.quality_trend == "declining":
        mitigations.append("Quality declining. Implement corrective action plan and increase inspection")

    # Technology age
    if profile.technology_age_years > 10:
        tech_risk = 65.0
        factors.append({"factor": "technology_age", "years": profile.technology_age_years, "assessment": "obsolescent"})
        mitigations.append("Technology platform aging. Assess supplier's investment roadmap")
    elif profile.technology_age_years > 5:
        tech_risk = 35.0
        factors.append({"factor": "technology_age", "years": profile.technology_age_years, "assessment": "maturing"})
    else:
        tech_risk = 15.0
        factors.append({"factor": "technology_age", "years": profile.technology_age_years, "assessment": "current"})

    # BCP and cybersecurity
    bcp_risk = 30.0
    if not profile.has_bcp:
        bcp_risk = 70.0
        mitigations.append("No business continuity plan. Require BCP documentation in next review")
    if not profile.cyber_security_certified:
        bcp_risk += 15.0
        mitigations.append("No cybersecurity certification. Assess data security practices")

    bcp_risk = min(bcp_risk, 100.0)

    result.score = round(0.30 * cap_risk + 0.25 * quality_risk + 0.20 * tech_risk + 0.25 * bcp_risk, 2)
    result.level = _risk_level(result.score)
    result.factors = factors
    result.mitigation = mitigations
    return result


def assess_esg_risk(profile: SupplierRiskProfile) -> RiskScore:
    """Assess ESG risk: environmental, social, governance."""
    result = RiskScore()
    factors = []
    mitigations = []

    # Environmental violations
    env_risk = min(profile.environmental_violations * 25.0, 100.0)
    factors.append({"factor": "environmental_violations", "count": profile.environmental_violations})
    if profile.environmental_violations > 0:
        mitigations.append(
            f"{profile.environmental_violations} environmental violation(s). "
            "Require remediation plan and environmental audit"
        )

    # Labor disputes
    labor_risk = min(profile.labor_disputes * 30.0, 100.0)
    factors.append({"factor": "labor_disputes", "count": profile.labor_disputes})
    if profile.labor_disputes > 0:
        mitigations.append(
            f"{profile.labor_disputes} labor dispute(s). "
            "Conduct social compliance audit"
        )

    # Governance concerns
    gov_risk = min(profile.governance_concerns * 35.0, 100.0)
    factors.append({"factor": "governance_concerns", "count": profile.governance_concerns})
    if profile.governance_concerns > 0:
        mitigations.append("Governance concerns identified. Require enhanced reporting and board oversight details")

    result.score = round(0.40 * env_risk + 0.35 * labor_risk + 0.25 * gov_risk, 2)
    result.level = _risk_level(result.score)
    result.factors = factors
    result.mitigation = mitigations
    return result


def assess_supplier_risk(
    profile: SupplierRiskProfile,
    weights: Optional[RiskWeights] = None,
) -> CompositeRiskResult:
    """Run full composite risk assessment across all dimensions."""
    if weights is None:
        weights = RiskWeights()

    financial = assess_financial_risk(profile)
    geopolitical = assess_geopolitical_risk(profile)
    concentration = assess_concentration_risk(profile)
    operational = assess_operational_risk(profile)
    esg = assess_esg_risk(profile)

    composite = (
        weights.financial * financial.score
        + weights.geopolitical * geopolitical.score
        + weights.concentration * concentration.score
        + weights.operational * operational.score
        + weights.esg * esg.score
    )
    composite = round(composite, 2)

    # Identify top risks
    risk_dimensions = [
        ("Financial", financial.score),
        ("Geopolitical", geopolitical.score),
        ("Concentration", concentration.score),
        ("Operational", operational.score),
        ("ESG", esg.score),
    ]
    risk_dimensions.sort(key=lambda x: x[1], reverse=True)
    top_risks = [f"{name}: {score:.0f}/100" for name, score in risk_dimensions if score >= 40]

    # Aggregate mitigation plan
    all_mitigations = (
        financial.mitigation + geopolitical.mitigation + concentration.mitigation
        + operational.mitigation + esg.mitigation
    )

    return CompositeRiskResult(
        vendor_id=profile.vendor_id,
        vendor_name=profile.vendor_name,
        financial_risk=financial,
        geopolitical_risk=geopolitical,
        concentration_risk=concentration,
        operational_risk=operational,
        esg_risk=esg,
        composite_score=composite,
        risk_level=_risk_level(composite),
        top_risks=top_risks,
        mitigation_plan=all_mitigations,
    )
