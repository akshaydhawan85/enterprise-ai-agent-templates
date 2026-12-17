"""Map internal ESG metrics to reporting framework disclosures.

Supports GRI, SASB, TCFD, CDP, and EU CSRD/ESRS frameworks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Framework disclosure databases
# ---------------------------------------------------------------------------

GRI_DISCLOSURES: dict[str, dict[str, Any]] = {
    # GRI 200 - Economic
    "GRI 201-1": {"name": "Direct economic value generated and distributed", "category": "governance", "required": False},
    "GRI 201-2": {"name": "Financial implications of climate change", "category": "environmental", "required": False},
    "GRI 205-1": {"name": "Operations assessed for corruption risks", "category": "governance", "required": False},
    "GRI 205-2": {"name": "Communication and training about anti-corruption", "category": "governance", "required": False},
    "GRI 205-3": {"name": "Confirmed incidents of corruption", "category": "governance", "required": False},
    "GRI 207-1": {"name": "Approach to tax", "category": "governance", "required": False},
    # GRI 300 - Environmental
    "GRI 301-1": {"name": "Materials used by weight or volume", "category": "environmental", "required": False},
    "GRI 301-2": {"name": "Recycled input materials used", "category": "environmental", "required": False},
    "GRI 302-1": {"name": "Energy consumption within the organization", "category": "environmental", "required": False},
    "GRI 302-2": {"name": "Energy consumption outside the organization", "category": "environmental", "required": False},
    "GRI 302-3": {"name": "Energy intensity", "category": "environmental", "required": False},
    "GRI 302-4": {"name": "Reduction of energy consumption", "category": "environmental", "required": False},
    "GRI 303-1": {"name": "Interactions with water as a shared resource", "category": "environmental", "required": False},
    "GRI 303-3": {"name": "Water withdrawal", "category": "environmental", "required": False},
    "GRI 303-5": {"name": "Water consumption", "category": "environmental", "required": False},
    "GRI 304-1": {"name": "Sites near protected areas and high biodiversity areas", "category": "environmental", "required": False},
    "GRI 305-1": {"name": "Direct (Scope 1) GHG emissions", "category": "environmental", "required": True},
    "GRI 305-2": {"name": "Energy indirect (Scope 2) GHG emissions", "category": "environmental", "required": True},
    "GRI 305-3": {"name": "Other indirect (Scope 3) GHG emissions", "category": "environmental", "required": False},
    "GRI 305-4": {"name": "GHG emissions intensity", "category": "environmental", "required": False},
    "GRI 305-5": {"name": "Reduction of GHG emissions", "category": "environmental", "required": False},
    "GRI 305-7": {"name": "NOx, SOx, and other significant air emissions", "category": "environmental", "required": False},
    "GRI 306-1": {"name": "Waste generation and significant waste-related impacts", "category": "environmental", "required": False},
    "GRI 306-3": {"name": "Waste generated", "category": "environmental", "required": False},
    "GRI 306-4": {"name": "Waste diverted from disposal", "category": "environmental", "required": False},
    "GRI 306-5": {"name": "Waste directed to disposal", "category": "environmental", "required": False},
    # GRI 400 - Social
    "GRI 401-1": {"name": "New employee hires and employee turnover", "category": "social", "required": False},
    "GRI 401-2": {"name": "Benefits provided to full-time employees", "category": "social", "required": False},
    "GRI 403-1": {"name": "Occupational health and safety management system", "category": "social", "required": False},
    "GRI 403-9": {"name": "Work-related injuries", "category": "social", "required": False},
    "GRI 404-1": {"name": "Average hours of training per year per employee", "category": "social", "required": False},
    "GRI 404-2": {"name": "Programs for upgrading employee skills", "category": "social", "required": False},
    "GRI 405-1": {"name": "Diversity of governance bodies and employees", "category": "social", "required": False},
    "GRI 405-2": {"name": "Ratio of basic salary and remuneration", "category": "social", "required": False},
    "GRI 406-1": {"name": "Incidents of discrimination and corrective actions", "category": "social", "required": False},
    "GRI 408-1": {"name": "Operations and suppliers at risk for child labor", "category": "social", "required": False},
    "GRI 409-1": {"name": "Operations and suppliers at risk for forced labor", "category": "social", "required": False},
    "GRI 413-1": {"name": "Operations with local community engagement", "category": "social", "required": False},
    "GRI 418-1": {"name": "Substantiated complaints regarding customer privacy", "category": "social", "required": False},
}

SASB_DIMENSIONS: dict[str, list[str]] = {
    "Environment": ["GHG Emissions", "Air Quality", "Energy Management", "Water & Wastewater", "Waste & Hazardous Materials", "Ecological Impacts"],
    "Social Capital": ["Human Rights", "Customer Privacy", "Data Security", "Access & Affordability", "Product Quality & Safety", "Customer Welfare", "Selling Practices"],
    "Human Capital": ["Labor Practices", "Employee Health & Safety", "Employee Engagement", "Diversity & Inclusion"],
    "Business Model & Innovation": ["Product Design", "Business Model Resilience", "Supply Chain Management", "Materials Sourcing", "Physical Impacts of Climate Change"],
    "Leadership & Governance": ["Business Ethics", "Competitive Behavior", "Management of Legal & Regulatory Environment", "Critical Incident Risk Management", "Systemic Risk Management"],
}

SASB_INDUSTRY_METRICS: dict[str, list[dict[str, str]]] = {
    "technology": [
        {"id": "TC-SI-130a.1", "name": "Total energy consumed, % grid electricity, % renewable", "dimension": "Environment"},
        {"id": "TC-SI-130a.2", "name": "Total water withdrawn, % recycled", "dimension": "Environment"},
        {"id": "TC-SI-130a.3", "name": "Discussion of integration of environmental considerations into strategic planning", "dimension": "Environment"},
        {"id": "TC-SI-220a.1", "name": "Description of policies and practices relating to behavioral advertising and user privacy", "dimension": "Social Capital"},
        {"id": "TC-SI-220a.2", "name": "Number of users whose information is used for secondary purposes", "dimension": "Social Capital"},
        {"id": "TC-SI-220a.5", "name": "List of countries where core products are subject to government-required monitoring", "dimension": "Social Capital"},
        {"id": "TC-SI-230a.1", "name": "Number of data breaches, % involving PII, number of users affected", "dimension": "Social Capital"},
        {"id": "TC-SI-230a.2", "name": "Description of approach to identifying and addressing data security risks", "dimension": "Social Capital"},
        {"id": "TC-SI-330a.1", "name": "Percentage of gender and racial/ethnic group representation", "dimension": "Human Capital"},
        {"id": "TC-SI-330a.2", "name": "Employee engagement as a percentage", "dimension": "Human Capital"},
        {"id": "TC-SI-330a.3", "name": "Percentage of employees that are H-1B visa holders", "dimension": "Human Capital"},
        {"id": "TC-SI-520a.1", "name": "Total amount of monetary losses from legal proceedings associated with anti-competitive behavior", "dimension": "Leadership & Governance"},
    ],
    "financial_services": [
        {"id": "FN-CB-240a.1", "name": "Number and amount of loans in regions with high baseline water stress", "dimension": "Environment"},
        {"id": "FN-CB-240a.4", "name": "Description of approach to incorporation of ESG factors in credit analysis", "dimension": "Environment"},
        {"id": "FN-CB-410a.1", "name": "Commercial and industrial credit exposure by industry", "dimension": "Business Model & Innovation"},
        {"id": "FN-CB-410a.2", "name": "Description of approach to incorporation of ESG factors in credit analysis", "dimension": "Business Model & Innovation"},
        {"id": "FN-CB-510a.1", "name": "Total amount of monetary losses from legal proceedings", "dimension": "Leadership & Governance"},
        {"id": "FN-CB-510a.2", "name": "Description of whistleblower policies and procedures", "dimension": "Leadership & Governance"},
        {"id": "FN-CB-550a.1", "name": "Global Systemically Important Bank (G-SIB) score", "dimension": "Leadership & Governance"},
    ],
    "manufacturing": [
        {"id": "RT-IG-130a.1", "name": "Total energy consumed, % grid electricity, % renewable", "dimension": "Environment"},
        {"id": "RT-IG-320a.1", "name": "Total recordable incident rate (TRIR), fatality rate, near miss frequency rate", "dimension": "Human Capital"},
        {"id": "RT-IG-410a.1", "name": "Sales-weighted fleet fuel efficiency for medium- and heavy-duty vehicles", "dimension": "Business Model & Innovation"},
        {"id": "RT-IG-410a.4", "name": "Revenue from remanufactured products and remanufacturing services", "dimension": "Business Model & Innovation"},
        {"id": "RT-IG-440a.1", "name": "Number of recalls issued, total units recalled", "dimension": "Social Capital"},
    ],
    "energy": [
        {"id": "EM-EP-110a.1", "name": "Gross global Scope 1 emissions, % methane, % covered under regulation", "dimension": "Environment"},
        {"id": "EM-EP-110a.2", "name": "Amount of gross global Scope 1 emissions from flared, other combustion, process, fugitive, vented", "dimension": "Environment"},
        {"id": "EM-EP-110a.3", "name": "Discussion of long-term and short-term strategy to manage Scope 1 emissions", "dimension": "Environment"},
        {"id": "EM-EP-120a.1", "name": "Air emissions of NOx, SOx, VOCs, and PM10", "dimension": "Environment"},
        {"id": "EM-EP-140a.1", "name": "Volume of produced water and flowback generated, % discharged, injected, recycled", "dimension": "Environment"},
        {"id": "EM-EP-160a.1", "name": "Description of environmental management policies for active sites", "dimension": "Environment"},
        {"id": "EM-EP-320a.1", "name": "Total recordable incident rate (TRIR), fatality rate, near miss frequency rate", "dimension": "Human Capital"},
        {"id": "EM-EP-510a.1", "name": "Percentage of (1) proved and (2) probable reserves in countries with 20 lowest rankings in Transparency International", "dimension": "Leadership & Governance"},
        {"id": "EM-EP-510a.2", "name": "Description of management system for prevention of corruption and bribery", "dimension": "Leadership & Governance"},
    ],
    "retail": [
        {"id": "CG-MR-130a.1", "name": "Total energy consumed, % grid electricity, % renewable", "dimension": "Environment"},
        {"id": "CG-MR-230a.1", "name": "Description of products and services that involve data collection, use, and retention of customer information", "dimension": "Social Capital"},
        {"id": "CG-MR-230a.2", "name": "Number of data breaches, % involving PII, users affected", "dimension": "Social Capital"},
        {"id": "CG-MR-330a.1", "name": "Percentage of gender and racial/ethnic group representation by management level and across all employees", "dimension": "Human Capital"},
        {"id": "CG-MR-330a.2", "name": "Total amount of monetary losses as a result of legal proceedings associated with employment discrimination", "dimension": "Human Capital"},
        {"id": "CG-MR-410a.1", "name": "Revenue from products third-party certified to environmental and/or social sustainability standards", "dimension": "Business Model & Innovation"},
    ],
}

TCFD_PILLARS: dict[str, list[dict[str, str]]] = {
    "Governance": [
        {"id": "TCFD-G-a", "name": "Board oversight of climate-related risks and opportunities", "required": True},
        {"id": "TCFD-G-b", "name": "Management's role in assessing and managing climate-related risks", "required": True},
    ],
    "Strategy": [
        {"id": "TCFD-S-a", "name": "Climate-related risks and opportunities identified over short, medium, and long term", "required": True},
        {"id": "TCFD-S-b", "name": "Impact of climate-related risks and opportunities on business, strategy, and financial planning", "required": True},
        {"id": "TCFD-S-c", "name": "Resilience of strategy considering different climate scenarios (1.5C, 2C, 4C)", "required": True},
    ],
    "Risk Management": [
        {"id": "TCFD-RM-a", "name": "Processes for identifying and assessing climate-related risks", "required": True},
        {"id": "TCFD-RM-b", "name": "Processes for managing climate-related risks", "required": True},
        {"id": "TCFD-RM-c", "name": "Integration of climate risk into overall risk management", "required": True},
    ],
    "Metrics and Targets": [
        {"id": "TCFD-MT-a", "name": "Metrics used to assess climate-related risks and opportunities", "required": True},
        {"id": "TCFD-MT-b", "name": "Scope 1, Scope 2, and Scope 3 GHG emissions", "required": True},
        {"id": "TCFD-MT-c", "name": "Targets used to manage climate-related risks and opportunities", "required": True},
    ],
}

CDP_QUESTIONNAIRE_SECTIONS: list[dict[str, str]] = [
    {"id": "CDP-C0", "name": "Introduction", "theme": "climate"},
    {"id": "CDP-C1", "name": "Governance", "theme": "climate"},
    {"id": "CDP-C2", "name": "Risks and opportunities", "theme": "climate"},
    {"id": "CDP-C3", "name": "Business strategy", "theme": "climate"},
    {"id": "CDP-C4", "name": "Targets and performance", "theme": "climate"},
    {"id": "CDP-C5", "name": "Emissions methodology", "theme": "climate"},
    {"id": "CDP-C6", "name": "Emissions data", "theme": "climate"},
    {"id": "CDP-C7", "name": "Emissions breakdowns", "theme": "climate"},
    {"id": "CDP-C8", "name": "Energy", "theme": "climate"},
    {"id": "CDP-C9", "name": "Additional metrics", "theme": "climate"},
    {"id": "CDP-C10", "name": "Verification", "theme": "climate"},
    {"id": "CDP-C11", "name": "Carbon pricing", "theme": "climate"},
    {"id": "CDP-C12", "name": "Engagement", "theme": "climate"},
    {"id": "CDP-C13", "name": "Other land management impacts", "theme": "climate"},
    {"id": "CDP-C14", "name": "Signoff", "theme": "climate"},
]

CDP_SCORING_LEVELS = ["D-", "D", "C-", "C", "B-", "B", "A-", "A"]

CSRD_ESRS: dict[str, list[dict[str, str]]] = {
    "Cross-cutting": [
        {"id": "ESRS 1", "name": "General requirements", "required": True},
        {"id": "ESRS 2", "name": "General disclosures", "required": True},
    ],
    "Environmental": [
        {"id": "ESRS E1", "name": "Climate change", "required": False},
        {"id": "ESRS E2", "name": "Pollution", "required": False},
        {"id": "ESRS E3", "name": "Water and marine resources", "required": False},
        {"id": "ESRS E4", "name": "Biodiversity and ecosystems", "required": False},
        {"id": "ESRS E5", "name": "Resource use and circular economy", "required": False},
    ],
    "Social": [
        {"id": "ESRS S1", "name": "Own workforce", "required": False},
        {"id": "ESRS S2", "name": "Workers in the value chain", "required": False},
        {"id": "ESRS S3", "name": "Affected communities", "required": False},
        {"id": "ESRS S4", "name": "Consumers and end-users", "required": False},
    ],
    "Governance": [
        {"id": "ESRS G1", "name": "Business conduct", "required": False},
    ],
}


# ---------------------------------------------------------------------------
# Metric-to-disclosure mapping rules
# ---------------------------------------------------------------------------

METRIC_DISCLOSURE_MAP: dict[str, list[dict[str, str]]] = {
    # Environmental metrics
    "scope_1_emissions": [
        {"framework": "gri", "disclosure": "GRI 305-1"},
        {"framework": "tcfd", "disclosure": "TCFD-MT-b"},
        {"framework": "cdp", "disclosure": "CDP-C6"},
        {"framework": "csrd", "disclosure": "ESRS E1"},
    ],
    "scope_2_emissions": [
        {"framework": "gri", "disclosure": "GRI 305-2"},
        {"framework": "tcfd", "disclosure": "TCFD-MT-b"},
        {"framework": "cdp", "disclosure": "CDP-C6"},
        {"framework": "csrd", "disclosure": "ESRS E1"},
    ],
    "scope_3_emissions": [
        {"framework": "gri", "disclosure": "GRI 305-3"},
        {"framework": "tcfd", "disclosure": "TCFD-MT-b"},
        {"framework": "cdp", "disclosure": "CDP-C6"},
        {"framework": "csrd", "disclosure": "ESRS E1"},
    ],
    "ghg_intensity": [
        {"framework": "gri", "disclosure": "GRI 305-4"},
        {"framework": "tcfd", "disclosure": "TCFD-MT-a"},
        {"framework": "csrd", "disclosure": "ESRS E1"},
    ],
    "energy_consumption": [
        {"framework": "gri", "disclosure": "GRI 302-1"},
        {"framework": "cdp", "disclosure": "CDP-C8"},
        {"framework": "csrd", "disclosure": "ESRS E1"},
    ],
    "renewable_energy_pct": [
        {"framework": "gri", "disclosure": "GRI 302-1"},
        {"framework": "cdp", "disclosure": "CDP-C8"},
        {"framework": "csrd", "disclosure": "ESRS E1"},
    ],
    "water_withdrawal": [
        {"framework": "gri", "disclosure": "GRI 303-3"},
        {"framework": "csrd", "disclosure": "ESRS E3"},
    ],
    "water_consumption": [
        {"framework": "gri", "disclosure": "GRI 303-5"},
        {"framework": "csrd", "disclosure": "ESRS E3"},
    ],
    "waste_generated": [
        {"framework": "gri", "disclosure": "GRI 306-3"},
        {"framework": "csrd", "disclosure": "ESRS E5"},
    ],
    "waste_diverted": [
        {"framework": "gri", "disclosure": "GRI 306-4"},
        {"framework": "csrd", "disclosure": "ESRS E5"},
    ],
    # Social metrics
    "employee_turnover": [
        {"framework": "gri", "disclosure": "GRI 401-1"},
        {"framework": "csrd", "disclosure": "ESRS S1"},
    ],
    "safety_incident_rate": [
        {"framework": "gri", "disclosure": "GRI 403-9"},
        {"framework": "csrd", "disclosure": "ESRS S1"},
    ],
    "training_hours": [
        {"framework": "gri", "disclosure": "GRI 404-1"},
        {"framework": "csrd", "disclosure": "ESRS S1"},
    ],
    "diversity_pct": [
        {"framework": "gri", "disclosure": "GRI 405-1"},
        {"framework": "csrd", "disclosure": "ESRS S1"},
    ],
    "gender_pay_ratio": [
        {"framework": "gri", "disclosure": "GRI 405-2"},
        {"framework": "csrd", "disclosure": "ESRS S1"},
    ],
    "data_privacy_incidents": [
        {"framework": "gri", "disclosure": "GRI 418-1"},
        {"framework": "csrd", "disclosure": "ESRS S4"},
    ],
    # Governance metrics
    "board_independence_pct": [
        {"framework": "gri", "disclosure": "GRI 405-1"},
        {"framework": "csrd", "disclosure": "ESRS G1"},
    ],
    "anti_corruption_training": [
        {"framework": "gri", "disclosure": "GRI 205-2"},
        {"framework": "csrd", "disclosure": "ESRS G1"},
    ],
    "ethics_violations": [
        {"framework": "gri", "disclosure": "GRI 205-3"},
        {"framework": "csrd", "disclosure": "ESRS G1"},
    ],
    "climate_risk_governance": [
        {"framework": "tcfd", "disclosure": "TCFD-G-a"},
        {"framework": "tcfd", "disclosure": "TCFD-G-b"},
        {"framework": "csrd", "disclosure": "ESRS 2"},
    ],
    "climate_scenario_analysis": [
        {"framework": "tcfd", "disclosure": "TCFD-S-c"},
        {"framework": "csrd", "disclosure": "ESRS E1"},
    ],
    "climate_targets": [
        {"framework": "tcfd", "disclosure": "TCFD-MT-c"},
        {"framework": "cdp", "disclosure": "CDP-C4"},
        {"framework": "csrd", "disclosure": "ESRS E1"},
    ],
}


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------

@dataclass
class DisclosureMapping:
    """Mapping of an internal metric to a framework disclosure."""
    metric_name: str
    framework: str
    disclosure_id: str
    disclosure_name: str
    status: str  # "covered", "partial", "missing"
    data_available: bool
    notes: str = ""


@dataclass
class FrameworkCoverage:
    """Coverage summary for a single framework."""
    framework: str
    total_disclosures: int
    covered: int
    partial: int
    missing: int
    coverage_pct: float
    mappings: list[DisclosureMapping]


# ---------------------------------------------------------------------------
# Mapper
# ---------------------------------------------------------------------------

class FrameworkMapper:
    """Maps internal ESG metrics to reporting framework disclosures."""

    def get_gri_disclosures(self) -> dict[str, dict[str, Any]]:
        """Return all GRI disclosures."""
        return GRI_DISCLOSURES

    def get_sasb_metrics(self, industry: str) -> list[dict[str, str]]:
        """Return SASB metrics for a specific industry."""
        industry_key = industry.lower().replace(" ", "_")
        return SASB_INDUSTRY_METRICS.get(industry_key, [])

    def get_tcfd_recommendations(self) -> dict[str, list[dict[str, str]]]:
        """Return all TCFD recommendations organized by pillar."""
        return TCFD_PILLARS

    def get_cdp_sections(self) -> list[dict[str, str]]:
        """Return CDP questionnaire sections."""
        return CDP_QUESTIONNAIRE_SECTIONS

    def get_csrd_standards(self) -> dict[str, list[dict[str, str]]]:
        """Return all CSRD/ESRS standards."""
        return CSRD_ESRS

    def map_metric_to_frameworks(
        self, metric_name: str
    ) -> list[dict[str, str]]:
        """Map a single internal metric to all applicable framework disclosures."""
        metric_key = metric_name.lower().replace(" ", "_")
        return METRIC_DISCLOSURE_MAP.get(metric_key, [])

    def map_metrics_to_framework(
        self,
        metrics: list[str],
        framework: str,
        industry: Optional[str] = None,
    ) -> FrameworkCoverage:
        """Map a list of internal metrics to a specific framework.

        Args:
            metrics: List of internal metric names.
            framework: Framework name (gri, sasb, tcfd, cdp, csrd).
            industry: Industry for SASB-specific mappings.
        """
        framework_lower = framework.lower()
        metric_keys = {m.lower().replace(" ", "_") for m in metrics}

        # Get all disclosures for the framework
        all_disclosures = self._get_framework_disclosures(framework_lower, industry)

        # Find which disclosures are covered by provided metrics
        covered_disclosures: set[str] = set()
        for mk in metric_keys:
            mappings = METRIC_DISCLOSURE_MAP.get(mk, [])
            for m in mappings:
                if m["framework"] == framework_lower:
                    covered_disclosures.add(m["disclosure"])

        mappings: list[DisclosureMapping] = []
        covered_count = 0
        partial_count = 0
        missing_count = 0

        for disc_id, disc_info in all_disclosures.items():
            if disc_id in covered_disclosures:
                status = "covered"
                covered_count += 1
            else:
                status = "missing"
                missing_count += 1

            mappings.append(DisclosureMapping(
                metric_name=disc_id,
                framework=framework_lower,
                disclosure_id=disc_id,
                disclosure_name=disc_info.get("name", ""),
                status=status,
                data_available=disc_id in covered_disclosures,
            ))

        total = len(all_disclosures)
        coverage_pct = (covered_count / total * 100) if total > 0 else 0.0

        return FrameworkCoverage(
            framework=framework_lower,
            total_disclosures=total,
            covered=covered_count,
            partial=partial_count,
            missing=missing_count,
            coverage_pct=round(coverage_pct, 1),
            mappings=mappings,
        )

    def map_all_frameworks(
        self,
        metrics: list[str],
        industry: Optional[str] = None,
    ) -> dict[str, FrameworkCoverage]:
        """Map metrics against all supported frameworks."""
        results = {}
        for fw in ["gri", "sasb", "tcfd", "cdp", "csrd"]:
            results[fw] = self.map_metrics_to_framework(metrics, fw, industry)
        return results

    def get_framework_requirements(
        self, framework: str, industry: Optional[str] = None
    ) -> list[dict[str, Any]]:
        """Get all requirements for a framework.

        Returns list of disclosure dicts with required/optional classification.
        """
        framework_lower = framework.lower()
        disclosures = self._get_framework_disclosures(framework_lower, industry)
        result = []
        for disc_id, info in disclosures.items():
            result.append({
                "disclosure_id": disc_id,
                "name": info.get("name", ""),
                "category": info.get("category", ""),
                "required": info.get("required", False),
                "pillar": info.get("pillar", ""),
                "industry_specific": info.get("industry_specific", False),
            })
        return result

    def suggest_metrics_for_disclosure(
        self, disclosure_id: str
    ) -> list[str]:
        """Suggest which internal metrics would satisfy a disclosure."""
        suggestions = []
        for metric, mappings in METRIC_DISCLOSURE_MAP.items():
            for m in mappings:
                if m["disclosure"] == disclosure_id:
                    suggestions.append(metric)
        return suggestions

    def _get_framework_disclosures(
        self, framework: str, industry: Optional[str] = None
    ) -> dict[str, dict[str, Any]]:
        """Get all disclosures for a framework as a flat dict."""
        if framework == "gri":
            return GRI_DISCLOSURES
        elif framework == "sasb":
            metrics = self.get_sasb_metrics(industry or "technology")
            return {m["id"]: {"name": m["name"], "category": "varies", "dimension": m["dimension"]} for m in metrics}
        elif framework == "tcfd":
            result = {}
            for pillar, recs in TCFD_PILLARS.items():
                for rec in recs:
                    result[rec["id"]] = {"name": rec["name"], "category": "environmental", "pillar": pillar, "required": rec["required"]}
            return result
        elif framework == "cdp":
            return {s["id"]: {"name": s["name"], "category": "environmental", "theme": s["theme"]} for s in CDP_QUESTIONNAIRE_SECTIONS}
        elif framework == "csrd":
            result = {}
            for category, standards in CSRD_ESRS.items():
                for s in standards:
                    result[s["id"]] = {"name": s["name"], "category": category.lower(), "required": s["required"]}
            return result
        else:
            raise ValueError(f"Unknown framework: {framework}")

    def estimate_cdp_score(
        self, coverage_pct: float, has_targets: bool = False,
        has_verification: bool = False, has_engagement: bool = False,
    ) -> str:
        """Estimate a CDP score based on disclosure coverage and quality.

        Args:
            coverage_pct: Percentage of CDP questions answered.
            has_targets: Whether emission reduction targets are set.
            has_verification: Whether emissions are externally verified.
            has_engagement: Whether there is supply chain engagement.
        """
        base_score = coverage_pct / 100 * 4  # 0-4 scale

        if has_targets:
            base_score += 1.5
        if has_verification:
            base_score += 1.0
        if has_engagement:
            base_score += 1.0

        # Map to CDP letter grades
        score_to_grade = [
            (7.0, "A"), (6.0, "A-"), (5.0, "B"), (4.0, "B-"),
            (3.0, "C"), (2.0, "C-"), (1.0, "D"), (0.0, "D-"),
        ]
        for threshold, grade in score_to_grade:
            if base_score >= threshold:
                return grade
        return "D-"
