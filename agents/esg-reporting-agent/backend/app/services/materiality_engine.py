"""Double materiality assessment engine.

Implements EU CSRD-compliant double materiality assessment, evaluating
both impact materiality (company's impact on people/environment) and
financial materiality (ESG topics affecting company financial performance).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Common ESG topics with default stakeholder weights
# ---------------------------------------------------------------------------

DEFAULT_TOPICS: list[dict[str, Any]] = [
    {"name": "Climate change", "category": "environmental", "subtopics": ["GHG emissions", "Energy transition", "Physical risks"]},
    {"name": "Water and marine resources", "category": "environmental", "subtopics": ["Water consumption", "Water pollution", "Marine ecosystems"]},
    {"name": "Biodiversity and ecosystems", "category": "environmental", "subtopics": ["Land use", "Deforestation", "Species impact"]},
    {"name": "Pollution", "category": "environmental", "subtopics": ["Air pollution", "Soil contamination", "Microplastics"]},
    {"name": "Resource use and circular economy", "category": "environmental", "subtopics": ["Raw materials", "Waste management", "Product lifecycle"]},
    {"name": "Own workforce", "category": "social", "subtopics": ["Working conditions", "Equal treatment", "Health and safety"]},
    {"name": "Workers in the value chain", "category": "social", "subtopics": ["Forced labor", "Child labor", "Fair wages"]},
    {"name": "Affected communities", "category": "social", "subtopics": ["Land rights", "Cultural heritage", "Indigenous peoples"]},
    {"name": "Consumers and end-users", "category": "social", "subtopics": ["Product safety", "Data privacy", "Responsible marketing"]},
    {"name": "Business conduct", "category": "governance", "subtopics": ["Anti-corruption", "Lobbying", "Tax practices"]},
    {"name": "Board diversity and structure", "category": "governance", "subtopics": ["Independence", "Gender diversity", "ESG oversight"]},
    {"name": "Supply chain management", "category": "social", "subtopics": ["Supplier screening", "Due diligence", "Remediation"]},
    {"name": "Data security and privacy", "category": "governance", "subtopics": ["Data breaches", "Cybersecurity", "Privacy rights"]},
    {"name": "Diversity, equity, and inclusion", "category": "social", "subtopics": ["Gender pay gap", "Representation", "Inclusive culture"]},
    {"name": "Human rights", "category": "social", "subtopics": ["Due diligence", "Remedy", "Salient risks"]},
]

STAKEHOLDER_GROUPS = [
    "employees",
    "investors",
    "customers",
    "suppliers",
    "communities",
    "regulators",
    "ngos",
]

DEFAULT_STAKEHOLDER_WEIGHTS: dict[str, float] = {
    "employees": 0.18,
    "investors": 0.22,
    "customers": 0.16,
    "suppliers": 0.10,
    "communities": 0.12,
    "regulators": 0.14,
    "ngos": 0.08,
}


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------

@dataclass
class ImpactAssessment:
    """Assessment of a topic's impact on people/environment."""
    scale: float  # 1-10: how widespread the impact
    scope: float  # 1-10: severity of the impact
    irremediability: float  # 1-10: how hard to reverse
    likelihood: float  # 1-10: probability (for potential impacts)
    score: float = 0.0

    def __post_init__(self):
        # Severity = weighted average of scale, scope, irremediability
        severity = (self.scale * 0.35) + (self.scope * 0.40) + (self.irremediability * 0.25)
        self.score = round(severity * (self.likelihood / 10), 2)


@dataclass
class FinancialAssessment:
    """Assessment of a topic's financial impact on the company."""
    risk_probability: float  # 1-10
    risk_magnitude: float  # 1-10: potential financial impact
    opportunity_probability: float  # 1-10
    opportunity_magnitude: float  # 1-10: potential upside
    time_horizon: str = "medium_term"  # short_term, medium_term, long_term
    score: float = 0.0

    def __post_init__(self):
        time_weights = {"short_term": 1.0, "medium_term": 0.85, "long_term": 0.70}
        tw = time_weights.get(self.time_horizon, 0.85)
        risk_score = (self.risk_probability * self.risk_magnitude) / 10
        opp_score = (self.opportunity_probability * self.opportunity_magnitude) / 10
        self.score = round(max(risk_score, opp_score) * tw, 2)


@dataclass
class MaterialityResult:
    """Result of materiality assessment for a single topic."""
    topic_name: str
    category: str
    impact_score: float
    financial_score: float
    combined_score: float
    is_material: bool
    quadrant: str  # "high_impact_high_financial", etc.
    stakeholder_ratings: dict[str, float] = field(default_factory=dict)
    impact_assessment: Optional[ImpactAssessment] = None
    financial_assessment: Optional[FinancialAssessment] = None
    priority_rank: int = 0


@dataclass
class MaterialityAssessmentResult:
    """Full materiality assessment output."""
    total_topics: int
    material_topics: list[MaterialityResult]
    non_material_topics: list[MaterialityResult]
    threshold: float
    methodology: str = "EU CSRD Double Materiality (EFRAG IG 1)"


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class MaterialityEngine:
    """Double materiality assessment engine."""

    def __init__(
        self,
        threshold: float = 5.0,
        stakeholder_weights: Optional[dict[str, float]] = None,
    ):
        self.threshold = threshold
        self.stakeholder_weights = stakeholder_weights or DEFAULT_STAKEHOLDER_WEIGHTS

    def assess_impact(
        self,
        scale: float,
        scope: float,
        irremediability: float,
        likelihood: float = 10.0,
    ) -> ImpactAssessment:
        """Assess impact materiality of a topic.

        Args:
            scale: How widespread the impact is (1-10).
            scope: Severity of the impact (1-10).
            irremediability: How difficult to reverse (1-10).
            likelihood: Probability of occurrence (1-10).
        """
        return ImpactAssessment(
            scale=max(0, min(10, scale)),
            scope=max(0, min(10, scope)),
            irremediability=max(0, min(10, irremediability)),
            likelihood=max(0, min(10, likelihood)),
        )

    def assess_financial(
        self,
        risk_probability: float,
        risk_magnitude: float,
        opportunity_probability: float = 0.0,
        opportunity_magnitude: float = 0.0,
        time_horizon: str = "medium_term",
    ) -> FinancialAssessment:
        """Assess financial materiality of a topic.

        Args:
            risk_probability: Likelihood of risk materializing (1-10).
            risk_magnitude: Potential financial loss severity (1-10).
            opportunity_probability: Likelihood of opportunity (1-10).
            opportunity_magnitude: Potential financial gain (1-10).
            time_horizon: short_term | medium_term | long_term.
        """
        return FinancialAssessment(
            risk_probability=max(0, min(10, risk_probability)),
            risk_magnitude=max(0, min(10, risk_magnitude)),
            opportunity_probability=max(0, min(10, opportunity_probability)),
            opportunity_magnitude=max(0, min(10, opportunity_magnitude)),
            time_horizon=time_horizon,
        )

    def calculate_stakeholder_impact(
        self, ratings: dict[str, float]
    ) -> float:
        """Calculate weighted stakeholder impact score.

        Args:
            ratings: Dict mapping stakeholder group to rating (1-10).
        """
        if not ratings:
            return 0.0

        total_weight = 0.0
        weighted_sum = 0.0
        for group, rating in ratings.items():
            weight = self.stakeholder_weights.get(group, 0.10)
            weighted_sum += rating * weight
            total_weight += weight

        if total_weight == 0:
            return 0.0
        return round(weighted_sum / total_weight, 2)

    def determine_quadrant(
        self, impact_score: float, financial_score: float
    ) -> str:
        """Determine which quadrant of the materiality matrix a topic falls in."""
        mid = self.threshold
        if impact_score >= mid and financial_score >= mid:
            return "high_impact_high_financial"
        elif impact_score >= mid and financial_score < mid:
            return "high_impact_low_financial"
        elif impact_score < mid and financial_score >= mid:
            return "low_impact_high_financial"
        else:
            return "low_impact_low_financial"

    def is_material(self, impact_score: float, financial_score: float) -> bool:
        """Determine if a topic is material (meets threshold on EITHER dimension)."""
        return impact_score >= self.threshold or financial_score >= self.threshold

    def assess_topic(
        self,
        topic_name: str,
        category: str,
        impact_assessment: Optional[ImpactAssessment] = None,
        financial_assessment: Optional[FinancialAssessment] = None,
        stakeholder_ratings: Optional[dict[str, float]] = None,
        impact_score: Optional[float] = None,
        financial_score: Optional[float] = None,
    ) -> MaterialityResult:
        """Assess a single topic for double materiality.

        Can use either detailed assessments or direct scores.
        """
        # Determine impact score
        if impact_score is not None:
            i_score = impact_score
        elif impact_assessment:
            i_score = impact_assessment.score
        elif stakeholder_ratings:
            i_score = self.calculate_stakeholder_impact(stakeholder_ratings)
        else:
            i_score = 0.0

        # Determine financial score
        if financial_score is not None:
            f_score = financial_score
        elif financial_assessment:
            f_score = financial_assessment.score
        else:
            f_score = 0.0

        # Combined score uses the max (double materiality: material if either)
        combined = round(max(i_score, f_score), 2)

        return MaterialityResult(
            topic_name=topic_name,
            category=category,
            impact_score=round(i_score, 2),
            financial_score=round(f_score, 2),
            combined_score=combined,
            is_material=self.is_material(i_score, f_score),
            quadrant=self.determine_quadrant(i_score, f_score),
            stakeholder_ratings=stakeholder_ratings or {},
            impact_assessment=impact_assessment,
            financial_assessment=financial_assessment,
        )

    def run_assessment(
        self,
        topics: list[dict[str, Any]],
        threshold: Optional[float] = None,
    ) -> MaterialityAssessmentResult:
        """Run a full materiality assessment across multiple topics.

        Args:
            topics: List of dicts with keys:
                - topic_name: str
                - category: environmental | social | governance
                - impact_score: float (or impact_assessment dict)
                - financial_score: float (or financial_assessment dict)
                - stakeholder_ratings: dict (optional)
            threshold: Override instance threshold.
        """
        if threshold is not None:
            self.threshold = threshold

        results: list[MaterialityResult] = []
        for t in topics:
            impact_assess = None
            financial_assess = None

            if "impact_assessment" in t:
                ia = t["impact_assessment"]
                impact_assess = self.assess_impact(
                    ia.get("scale", 5), ia.get("scope", 5),
                    ia.get("irremediability", 5), ia.get("likelihood", 10),
                )

            if "financial_assessment" in t:
                fa = t["financial_assessment"]
                financial_assess = self.assess_financial(
                    fa.get("risk_probability", 5), fa.get("risk_magnitude", 5),
                    fa.get("opportunity_probability", 0), fa.get("opportunity_magnitude", 0),
                    fa.get("time_horizon", "medium_term"),
                )

            result = self.assess_topic(
                topic_name=t["topic_name"],
                category=t["category"],
                impact_assessment=impact_assess,
                financial_assessment=financial_assess,
                stakeholder_ratings=t.get("stakeholder_ratings"),
                impact_score=t.get("impact_score"),
                financial_score=t.get("financial_score"),
            )
            results.append(result)

        # Sort by combined score descending and assign priority ranks
        results.sort(key=lambda r: r.combined_score, reverse=True)
        for i, r in enumerate(results, 1):
            r.priority_rank = i

        material = [r for r in results if r.is_material]
        non_material = [r for r in results if not r.is_material]

        return MaterialityAssessmentResult(
            total_topics=len(results),
            material_topics=material,
            non_material_topics=non_material,
            threshold=self.threshold,
        )

    def generate_matrix_data(
        self, results: list[MaterialityResult]
    ) -> list[dict[str, Any]]:
        """Generate data points for materiality matrix visualization.

        Returns list of dicts suitable for a scatter plot.
        """
        return [
            {
                "topic": r.topic_name,
                "category": r.category,
                "x": r.financial_score,
                "y": r.impact_score,
                "size": r.combined_score,
                "is_material": r.is_material,
                "quadrant": r.quadrant,
                "rank": r.priority_rank,
            }
            for r in results
        ]

    def compare_years(
        self,
        current: list[MaterialityResult],
        previous: list[MaterialityResult],
    ) -> list[dict[str, Any]]:
        """Compare materiality results across two reporting years."""
        prev_map = {r.topic_name: r for r in previous}
        changes = []
        for curr in current:
            prev = prev_map.get(curr.topic_name)
            if prev:
                changes.append({
                    "topic": curr.topic_name,
                    "impact_change": round(curr.impact_score - prev.impact_score, 2),
                    "financial_change": round(curr.financial_score - prev.financial_score, 2),
                    "materiality_changed": curr.is_material != prev.is_material,
                    "became_material": curr.is_material and not prev.is_material,
                    "became_non_material": not curr.is_material and prev.is_material,
                })
            else:
                changes.append({
                    "topic": curr.topic_name,
                    "impact_change": curr.impact_score,
                    "financial_change": curr.financial_score,
                    "materiality_changed": True,
                    "became_material": curr.is_material,
                    "became_non_material": False,
                    "new_topic": True,
                })
        return changes

    def get_industry_defaults(self, industry: str) -> list[dict[str, Any]]:
        """Get default materiality topics weighted for an industry.

        Returns topics with suggested impact/financial scores based on industry.
        """
        industry_weights: dict[str, dict[str, dict[str, float]]] = {
            "technology": {
                "Climate change": {"impact": 6, "financial": 7},
                "Data security and privacy": {"impact": 9, "financial": 9},
                "Diversity, equity, and inclusion": {"impact": 7, "financial": 6},
                "Own workforce": {"impact": 7, "financial": 7},
                "Business conduct": {"impact": 6, "financial": 7},
                "Resource use and circular economy": {"impact": 5, "financial": 5},
                "Supply chain management": {"impact": 6, "financial": 6},
                "Human rights": {"impact": 5, "financial": 5},
            },
            "manufacturing": {
                "Climate change": {"impact": 9, "financial": 8},
                "Pollution": {"impact": 8, "financial": 7},
                "Own workforce": {"impact": 8, "financial": 7},
                "Water and marine resources": {"impact": 7, "financial": 6},
                "Resource use and circular economy": {"impact": 8, "financial": 7},
                "Supply chain management": {"impact": 7, "financial": 7},
                "Workers in the value chain": {"impact": 7, "financial": 6},
                "Business conduct": {"impact": 5, "financial": 6},
            },
            "financial_services": {
                "Climate change": {"impact": 7, "financial": 9},
                "Business conduct": {"impact": 8, "financial": 9},
                "Data security and privacy": {"impact": 8, "financial": 8},
                "Diversity, equity, and inclusion": {"impact": 7, "financial": 7},
                "Human rights": {"impact": 6, "financial": 7},
                "Own workforce": {"impact": 6, "financial": 6},
                "Board diversity and structure": {"impact": 6, "financial": 7},
                "Consumers and end-users": {"impact": 6, "financial": 7},
            },
            "energy": {
                "Climate change": {"impact": 10, "financial": 10},
                "Pollution": {"impact": 9, "financial": 8},
                "Biodiversity and ecosystems": {"impact": 8, "financial": 7},
                "Water and marine resources": {"impact": 8, "financial": 7},
                "Own workforce": {"impact": 8, "financial": 7},
                "Affected communities": {"impact": 8, "financial": 7},
                "Resource use and circular economy": {"impact": 7, "financial": 8},
                "Business conduct": {"impact": 6, "financial": 7},
            },
            "retail": {
                "Climate change": {"impact": 7, "financial": 7},
                "Supply chain management": {"impact": 9, "financial": 8},
                "Workers in the value chain": {"impact": 8, "financial": 7},
                "Consumers and end-users": {"impact": 7, "financial": 8},
                "Resource use and circular economy": {"impact": 8, "financial": 7},
                "Diversity, equity, and inclusion": {"impact": 7, "financial": 6},
                "Data security and privacy": {"impact": 6, "financial": 7},
                "Pollution": {"impact": 6, "financial": 5},
            },
        }

        weights = industry_weights.get(industry.lower(), {})
        result = []
        for topic in DEFAULT_TOPICS:
            w = weights.get(topic["name"], {"impact": 5, "financial": 5})
            result.append({
                "topic_name": topic["name"],
                "category": topic["category"],
                "impact_score": w["impact"],
                "financial_score": w["financial"],
                "subtopics": topic["subtopics"],
            })
        return result
