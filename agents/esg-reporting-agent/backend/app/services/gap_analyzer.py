"""Gap analysis engine for ESG reporting framework compliance.

Identifies missing disclosures, prioritizes gaps, and generates
remediation recommendations for each supported framework.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .framework_mapper import (
    CSRD_ESRS,
    GRI_DISCLOSURES,
    METRIC_DISCLOSURE_MAP,
    TCFD_PILLARS,
    CDP_QUESTIONNAIRE_SECTIONS,
    FrameworkMapper,
)


# ---------------------------------------------------------------------------
# Priority scoring weights
# ---------------------------------------------------------------------------

PRIORITY_WEIGHTS: dict[str, float] = {
    "regulatory_required": 3.0,
    "investor_expected": 2.0,
    "industry_standard": 1.5,
    "best_practice": 1.0,
}

REMEDIATION_DIFFICULTY: dict[str, dict[str, Any]] = {
    "low": {"effort_days": 5, "resources": "1 analyst", "description": "Data likely already collected; needs formatting"},
    "medium": {"effort_days": 15, "resources": "1-2 analysts", "description": "Requires new data collection processes"},
    "high": {"effort_days": 30, "resources": "Cross-functional team", "description": "Requires new systems or processes"},
    "very_high": {"effort_days": 60, "resources": "External consultants + internal team", "description": "Requires significant organizational change"},
}


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------

@dataclass
class GapItem:
    """A single disclosure gap."""
    disclosure_id: str
    disclosure_name: str
    framework: str
    category: str
    priority: str  # critical, high, medium, low
    priority_score: float
    required: bool
    pillar: str = ""
    remediation_difficulty: str = "medium"
    remediation_description: str = ""
    suggested_metrics: list[str] = field(default_factory=list)
    estimated_effort_days: int = 15
    data_sources: list[str] = field(default_factory=list)


@dataclass
class GapAnalysisResult:
    """Complete gap analysis for a framework."""
    framework: str
    total_disclosures: int
    covered_count: int
    partially_covered_count: int
    missing_count: int
    coverage_pct: float
    overall_readiness: str  # "ready", "mostly_ready", "partially_ready", "not_ready"
    critical_gaps: list[GapItem]
    high_gaps: list[GapItem]
    medium_gaps: list[GapItem]
    low_gaps: list[GapItem]
    all_gaps: list[GapItem]
    remediation_plan: list[dict[str, Any]]
    estimated_total_effort_days: int


# ---------------------------------------------------------------------------
# Analyzer
# ---------------------------------------------------------------------------

class GapAnalyzer:
    """Identifies gaps in ESG disclosure coverage and generates remediation plans."""

    def __init__(self):
        self.mapper = FrameworkMapper()

    def analyze_framework_gaps(
        self,
        framework: str,
        available_metrics: list[str],
        available_disclosures: Optional[list[str]] = None,
        industry: Optional[str] = None,
    ) -> GapAnalysisResult:
        """Run a complete gap analysis for a specific framework.

        Args:
            framework: Framework name (gri, sasb, tcfd, cdp, csrd).
            available_metrics: List of internal metric names the org has data for.
            available_disclosures: List of disclosure IDs already addressed.
            industry: Industry for SASB-specific analysis.
        """
        coverage = self.mapper.map_metrics_to_framework(
            available_metrics, framework, industry
        )

        # Also consider directly-provided disclosures
        addressed = set()
        if available_disclosures:
            addressed = {d.upper().replace(" ", "") for d in available_disclosures}

        gaps: list[GapItem] = []
        covered_count = 0
        partial_count = 0

        for mapping in coverage.mappings:
            norm_id = mapping.disclosure_id.upper().replace(" ", "")
            if mapping.status == "covered" or norm_id in addressed:
                covered_count += 1
                continue

            # Determine priority
            priority_score, priority_label = self._calculate_priority(
                framework, mapping.disclosure_id, mapping.data_available
            )

            difficulty = self._estimate_difficulty(framework, mapping.disclosure_id)
            suggested = self.mapper.suggest_metrics_for_disclosure(mapping.disclosure_id)
            data_sources = self._suggest_data_sources(mapping.disclosure_id)

            gap = GapItem(
                disclosure_id=mapping.disclosure_id,
                disclosure_name=mapping.disclosure_name,
                framework=framework,
                category=self._get_category(framework, mapping.disclosure_id),
                priority=priority_label,
                priority_score=priority_score,
                required=self._is_required(framework, mapping.disclosure_id),
                pillar=self._get_pillar(framework, mapping.disclosure_id),
                remediation_difficulty=difficulty,
                remediation_description=REMEDIATION_DIFFICULTY[difficulty]["description"],
                suggested_metrics=suggested,
                estimated_effort_days=REMEDIATION_DIFFICULTY[difficulty]["effort_days"],
                data_sources=data_sources,
            )
            gaps.append(gap)

        # Sort by priority score descending
        gaps.sort(key=lambda g: g.priority_score, reverse=True)

        critical = [g for g in gaps if g.priority == "critical"]
        high = [g for g in gaps if g.priority == "high"]
        medium = [g for g in gaps if g.priority == "medium"]
        low = [g for g in gaps if g.priority == "low"]

        total = coverage.total_disclosures
        missing = len(gaps)
        cov_pct = ((covered_count + partial_count) / total * 100) if total > 0 else 0.0

        readiness = self._determine_readiness(cov_pct, len(critical))
        remediation_plan = self._build_remediation_plan(gaps)
        total_effort = sum(g.estimated_effort_days for g in gaps)

        return GapAnalysisResult(
            framework=framework,
            total_disclosures=total,
            covered_count=covered_count,
            partially_covered_count=partial_count,
            missing_count=missing,
            coverage_pct=round(cov_pct, 1),
            overall_readiness=readiness,
            critical_gaps=critical,
            high_gaps=high,
            medium_gaps=medium,
            low_gaps=low,
            all_gaps=gaps,
            remediation_plan=remediation_plan,
            estimated_total_effort_days=total_effort,
        )

    def analyze_all_frameworks(
        self,
        available_metrics: list[str],
        available_disclosures: Optional[list[str]] = None,
        industry: Optional[str] = None,
    ) -> dict[str, GapAnalysisResult]:
        """Run gap analysis across all supported frameworks."""
        results = {}
        for fw in ["gri", "sasb", "tcfd", "cdp", "csrd"]:
            results[fw] = self.analyze_framework_gaps(
                fw, available_metrics, available_disclosures, industry
            )
        return results

    def get_priority_recommendations(
        self,
        gap_results: dict[str, GapAnalysisResult],
        max_items: int = 10,
    ) -> list[dict[str, Any]]:
        """Get top-priority gaps across all frameworks.

        Returns a consolidated list of the most important gaps to address.
        """
        all_gaps: list[tuple[str, GapItem]] = []
        for fw, result in gap_results.items():
            for gap in result.all_gaps:
                all_gaps.append((fw, gap))

        # Sort by priority score
        all_gaps.sort(key=lambda x: x[1].priority_score, reverse=True)

        recommendations = []
        seen_disclosures: set[str] = set()

        for fw, gap in all_gaps:
            if gap.disclosure_id in seen_disclosures:
                continue
            seen_disclosures.add(gap.disclosure_id)
            recommendations.append({
                "rank": len(recommendations) + 1,
                "framework": fw,
                "disclosure_id": gap.disclosure_id,
                "disclosure_name": gap.disclosure_name,
                "priority": gap.priority,
                "priority_score": gap.priority_score,
                "remediation_difficulty": gap.remediation_difficulty,
                "estimated_effort_days": gap.estimated_effort_days,
                "suggested_metrics": gap.suggested_metrics,
                "data_sources": gap.data_sources,
            })
            if len(recommendations) >= max_items:
                break

        return recommendations

    def calculate_readiness_score(
        self, gap_results: dict[str, GapAnalysisResult]
    ) -> dict[str, Any]:
        """Calculate an overall ESG reporting readiness score."""
        total_disclosures = 0
        total_covered = 0
        framework_scores = {}

        for fw, result in gap_results.items():
            total_disclosures += result.total_disclosures
            total_covered += result.covered_count
            framework_scores[fw] = {
                "coverage_pct": result.coverage_pct,
                "readiness": result.overall_readiness,
                "critical_gaps": len(result.critical_gaps),
            }

        overall_pct = (total_covered / total_disclosures * 100) if total_disclosures > 0 else 0.0
        overall_readiness = self._determine_readiness(
            overall_pct,
            sum(len(r.critical_gaps) for r in gap_results.values()),
        )

        return {
            "overall_readiness_pct": round(overall_pct, 1),
            "overall_readiness": overall_readiness,
            "framework_scores": framework_scores,
            "total_disclosures": total_disclosures,
            "total_covered": total_covered,
            "total_gaps": total_disclosures - total_covered,
        }

    # -------------------------------------------------------------------
    # Private helpers
    # -------------------------------------------------------------------

    def _calculate_priority(
        self, framework: str, disclosure_id: str, data_available: bool
    ) -> tuple[float, str]:
        """Calculate priority score and label for a gap."""
        score = 0.0

        # Required disclosures get highest weight
        if self._is_required(framework, disclosure_id):
            score += PRIORITY_WEIGHTS["regulatory_required"]

        # Framework-specific weights
        if framework in ("csrd", "tcfd"):
            score += PRIORITY_WEIGHTS["investor_expected"]
        elif framework in ("gri", "cdp"):
            score += PRIORITY_WEIGHTS["industry_standard"]
        else:
            score += PRIORITY_WEIGHTS["best_practice"]

        # Emissions-related disclosures always high priority
        emissions_keywords = ["emission", "ghg", "scope", "climate", "energy"]
        if any(kw in disclosure_id.lower() for kw in emissions_keywords):
            score += 1.0

        # Determine label
        if score >= 4.5:
            label = "critical"
        elif score >= 3.0:
            label = "high"
        elif score >= 2.0:
            label = "medium"
        else:
            label = "low"

        return round(score, 1), label

    def _estimate_difficulty(self, framework: str, disclosure_id: str) -> str:
        """Estimate remediation difficulty for a missing disclosure."""
        # Quantitative disclosures are generally easier
        quant_keywords = ["emissions", "energy", "water", "waste", "hours", "rate", "percentage"]
        qualitative_keywords = ["description", "discussion", "approach", "strategy", "scenario"]

        id_lower = disclosure_id.lower()

        if any(kw in id_lower for kw in qualitative_keywords):
            return "medium"
        elif any(kw in id_lower for kw in quant_keywords):
            return "low"
        elif "scenario" in id_lower or "resilience" in id_lower:
            return "very_high"
        elif framework == "csrd":
            return "high"
        else:
            return "medium"

    def _is_required(self, framework: str, disclosure_id: str) -> bool:
        """Check if a disclosure is required."""
        if framework == "gri":
            disc = GRI_DISCLOSURES.get(disclosure_id, {})
            return disc.get("required", False)
        elif framework == "tcfd":
            for pillar, recs in TCFD_PILLARS.items():
                for rec in recs:
                    if rec["id"] == disclosure_id:
                        return rec.get("required", False)
        elif framework == "csrd":
            for category, standards in CSRD_ESRS.items():
                for s in standards:
                    if s["id"] == disclosure_id:
                        return s.get("required", False)
        return False

    def _get_category(self, framework: str, disclosure_id: str) -> str:
        """Get the ESG category for a disclosure."""
        if framework == "gri":
            disc = GRI_DISCLOSURES.get(disclosure_id, {})
            return disc.get("category", "unknown")
        elif framework == "tcfd":
            return "environmental"
        elif framework == "csrd":
            for category, standards in CSRD_ESRS.items():
                for s in standards:
                    if s["id"] == disclosure_id:
                        return category.lower()
        return "unknown"

    def _get_pillar(self, framework: str, disclosure_id: str) -> str:
        """Get the pillar/section for a disclosure."""
        if framework == "tcfd":
            for pillar, recs in TCFD_PILLARS.items():
                for rec in recs:
                    if rec["id"] == disclosure_id:
                        return pillar
        elif framework == "gri":
            num = disclosure_id.replace("GRI ", "")
            if num.startswith("2"):
                return "Economic"
            elif num.startswith("3"):
                return "Environmental"
            elif num.startswith("4"):
                return "Social"
        return ""

    def _suggest_data_sources(self, disclosure_id: str) -> list[str]:
        """Suggest data sources for a missing disclosure."""
        sources_map: dict[str, list[str]] = {
            "emissions": ["Utility bills", "Fuel purchase records", "EPA eGRID", "Supplier data"],
            "energy": ["Utility bills", "Building management systems", "Equipment specifications"],
            "water": ["Water utility bills", "Flow meters", "Municipal water reports"],
            "waste": ["Waste hauler reports", "On-site waste logs", "Recycling certificates"],
            "safety": ["OSHA logs", "Incident reports", "Workers compensation records"],
            "diversity": ["HRIS system", "EEO-1 report", "Pay equity analysis"],
            "training": ["LMS records", "HR training database", "Attendance records"],
            "governance": ["Board minutes", "Corporate governance documents", "SEC filings"],
            "corruption": ["Compliance reports", "Whistleblower logs", "Training records"],
            "privacy": ["Data breach logs", "Privacy impact assessments", "DSAR records"],
        }

        id_lower = disclosure_id.lower()
        result: list[str] = []
        for keyword, sources in sources_map.items():
            if keyword in id_lower:
                result.extend(sources)
        return result if result else ["Internal data systems", "Department surveys", "Management interviews"]

    def _determine_readiness(self, coverage_pct: float, critical_count: int) -> str:
        """Determine overall readiness level."""
        if coverage_pct >= 90 and critical_count == 0:
            return "ready"
        elif coverage_pct >= 70 and critical_count <= 2:
            return "mostly_ready"
        elif coverage_pct >= 40:
            return "partially_ready"
        else:
            return "not_ready"

    def _build_remediation_plan(
        self, gaps: list[GapItem]
    ) -> list[dict[str, Any]]:
        """Build a phased remediation plan from gaps."""
        phases: list[dict[str, Any]] = []

        # Phase 1: Critical + low difficulty
        phase1 = [g for g in gaps if g.priority in ("critical", "high") and g.remediation_difficulty in ("low", "medium")]
        if phase1:
            phases.append({
                "phase": 1,
                "name": "Quick Wins - Critical Gaps",
                "description": "Address critical gaps with available data and moderate effort",
                "items": [{"disclosure_id": g.disclosure_id, "name": g.disclosure_name, "effort_days": g.estimated_effort_days} for g in phase1],
                "total_effort_days": sum(g.estimated_effort_days for g in phase1),
            })

        # Phase 2: Critical + high difficulty
        phase2 = [g for g in gaps if g.priority in ("critical", "high") and g.remediation_difficulty in ("high", "very_high")]
        if phase2:
            phases.append({
                "phase": 2,
                "name": "Infrastructure - Complex Critical Gaps",
                "description": "Build processes and systems for complex disclosures",
                "items": [{"disclosure_id": g.disclosure_id, "name": g.disclosure_name, "effort_days": g.estimated_effort_days} for g in phase2],
                "total_effort_days": sum(g.estimated_effort_days for g in phase2),
            })

        # Phase 3: Medium + low priority
        phase3 = [g for g in gaps if g.priority in ("medium", "low")]
        if phase3:
            phases.append({
                "phase": 3,
                "name": "Comprehensive Coverage",
                "description": "Address remaining gaps for complete framework coverage",
                "items": [{"disclosure_id": g.disclosure_id, "name": g.disclosure_name, "effort_days": g.estimated_effort_days} for g in phase3],
                "total_effort_days": sum(g.estimated_effort_days for g in phase3),
            })

        return phases
