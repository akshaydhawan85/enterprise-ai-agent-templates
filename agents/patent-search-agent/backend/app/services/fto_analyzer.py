"""Freedom-to-Operate (FTO) analysis service.

Maps product features to patent claim elements, assesses literal and
doctrine-of-equivalents infringement risk, and generates design-around strategies.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from .claim_analyzer import ParsedClaim, ClaimLimitation

logger = logging.getLogger(__name__)


class InfringementType(str, Enum):
    LITERAL = "literal"
    DOCTRINE_OF_EQUIVALENTS = "doctrine_of_equivalents"
    NO_INFRINGEMENT = "no_infringement"
    UNCERTAIN = "uncertain"


class RiskLevel(str, Enum):
    HIGH = "high"        # Literal infringement likely
    MEDIUM = "medium"    # Possible under DOE
    LOW = "low"          # Design-around possible
    CLEAR = "clear"      # No overlap


@dataclass
class ProductFeature:
    """A feature or component of the product being assessed."""
    id: str
    name: str
    description: str
    technical_details: str = ""
    category: str = ""


@dataclass
class ClaimElementMapping:
    """Maps a patent claim element to a product feature."""
    claim_element: ClaimLimitation
    product_feature: Optional[ProductFeature] = None
    literal_match: bool = False
    doe_match: bool = False  # Doctrine of Equivalents
    doe_function: str = ""
    doe_way: str = ""
    doe_result: str = ""
    match_confidence: float = 0.0
    notes: str = ""

    @property
    def infringement_type(self) -> InfringementType:
        if self.literal_match:
            return InfringementType.LITERAL
        if self.doe_match:
            return InfringementType.DOCTRINE_OF_EQUIVALENTS
        if self.match_confidence > 0.3:
            return InfringementType.UNCERTAIN
        return InfringementType.NO_INFRINGEMENT


@dataclass
class ClaimChart:
    """A claim chart mapping claim elements to product features."""
    patent_number: str
    claim_number: int
    claim_text: str
    element_mappings: List[ClaimElementMapping] = field(default_factory=list)

    @property
    def all_elements_met(self) -> bool:
        return all(m.literal_match or m.doe_match for m in self.element_mappings)

    @property
    def literal_infringement(self) -> bool:
        return all(m.literal_match for m in self.element_mappings)

    @property
    def doe_infringement(self) -> bool:
        return self.all_elements_met and not self.literal_infringement

    @property
    def met_count(self) -> int:
        return sum(1 for m in self.element_mappings if m.literal_match or m.doe_match)

    @property
    def total_elements(self) -> int:
        return len(self.element_mappings)

    @property
    def risk_level(self) -> RiskLevel:
        if self.literal_infringement:
            return RiskLevel.HIGH
        if self.doe_infringement:
            return RiskLevel.MEDIUM
        ratio = self.met_count / max(self.total_elements, 1)
        if ratio > 0.7:
            return RiskLevel.MEDIUM
        if ratio > 0.3:
            return RiskLevel.LOW
        return RiskLevel.CLEAR


@dataclass
class DesignAroundSuggestion:
    """A suggestion for designing around a blocking patent claim."""
    claim_element: str
    suggestion: str
    feasibility: str  # high, medium, low
    estimated_effort: str  # minor, moderate, significant
    risk_reduction: str  # description of how this reduces risk
    notes: str = ""


@dataclass
class FTOResult:
    """Complete FTO analysis result for one product against one or more patents."""
    product_name: str
    claim_charts: List[ClaimChart] = field(default_factory=list)
    overall_risk: RiskLevel = RiskLevel.CLEAR
    risk_summary: str = ""
    design_around_suggestions: List[DesignAroundSuggestion] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    confidence: float = 0.5


@dataclass
class RiskMatrixEntry:
    """An entry in the product-by-patent risk matrix."""
    product_name: str
    patent_number: str
    claim_number: int
    risk_level: RiskLevel
    met_elements: int
    total_elements: int
    infringement_type: str
    key_issues: List[str] = field(default_factory=list)


class FTOAnalyzer:
    """Performs freedom-to-operate analysis."""

    def __init__(self, bedrock_client: Optional[Any] = None):
        self.bedrock_client = bedrock_client

    # -------------------------------------------------------------------
    # Main FTO analysis
    # -------------------------------------------------------------------
    async def analyze(
        self,
        product_features: List[ProductFeature],
        claims: List[ParsedClaim],
        patent_number: str,
        product_name: str = "Product",
    ) -> FTOResult:
        """Perform FTO analysis: map product features to patent claims."""
        result = FTOResult(product_name=product_name)

        for claim in claims:
            if not claim.is_independent:
                continue  # Analyze independent claims first

            chart = await self._build_claim_chart(
                patent_number, claim, product_features
            )
            result.claim_charts.append(chart)

        # Also analyze key dependent claims for narrower scope
        for claim in claims:
            if claim.is_independent:
                continue
            # Only analyze dependent claims of high-risk independent claims
            parent_charts = [c for c in result.claim_charts if c.claim_number == claim.parent_claim_number]
            if parent_charts and parent_charts[0].risk_level in (RiskLevel.HIGH, RiskLevel.MEDIUM):
                chart = await self._build_claim_chart(
                    patent_number, claim, product_features
                )
                result.claim_charts.append(chart)

        # Determine overall risk
        result.overall_risk = self._determine_overall_risk(result.claim_charts)
        result.risk_summary = self._generate_risk_summary(result)

        # Generate design-around suggestions
        if result.overall_risk in (RiskLevel.HIGH, RiskLevel.MEDIUM):
            result.design_around_suggestions = self._generate_design_arounds(result.claim_charts)

        result.recommendations = self._generate_recommendations(result)
        result.confidence = self._calculate_confidence(result.claim_charts)

        return result

    async def _build_claim_chart(
        self,
        patent_number: str,
        claim: ParsedClaim,
        product_features: List[ProductFeature],
    ) -> ClaimChart:
        """Build a claim chart mapping claim elements to product features."""
        chart = ClaimChart(
            patent_number=patent_number,
            claim_number=claim.claim_number,
            claim_text=claim.full_text,
        )

        for limitation in claim.limitations:
            mapping = self._map_element_to_features(limitation, product_features)
            chart.element_mappings.append(mapping)

        return chart

    def _map_element_to_features(
        self,
        element: ClaimLimitation,
        features: List[ProductFeature],
    ) -> ClaimElementMapping:
        """Map a single claim element to the best matching product feature."""
        best_mapping = ClaimElementMapping(claim_element=element)
        best_score = 0.0

        element_text = element.text.lower()
        element_words = set(element_text.split())
        stop_words = {"the", "a", "an", "of", "in", "to", "for", "and", "or", "is", "are", "said", "wherein", "comprising"}
        element_significant = element_words - stop_words

        for feature in features:
            feature_text = f"{feature.name} {feature.description} {feature.technical_details}".lower()
            feature_words = set(feature_text.split()) - stop_words

            # Keyword overlap
            common = element_significant & feature_words
            overlap_score = len(common) / max(len(element_significant), 1)

            if overlap_score > best_score:
                best_score = overlap_score
                mapping = ClaimElementMapping(
                    claim_element=element,
                    product_feature=feature,
                    literal_match=overlap_score > 0.6,
                    doe_match=0.3 < overlap_score <= 0.6,
                    match_confidence=overlap_score,
                )

                if mapping.doe_match:
                    mapping.doe_function = f"Performs similar function to: {element.text[:100]}"
                    mapping.doe_way = f"Using: {feature.description[:100]}"
                    mapping.doe_result = f"Achieving: comparable result"

                best_mapping = mapping

        return best_mapping

    # -------------------------------------------------------------------
    # Doctrine of Equivalents analysis
    # -------------------------------------------------------------------
    async def analyze_doe(
        self,
        claim_element: ClaimLimitation,
        product_feature: ProductFeature,
    ) -> Dict[str, Any]:
        """Detailed function-way-result test for doctrine of equivalents."""
        result = {
            "element": claim_element.text,
            "feature": product_feature.description,
            "function": {"claim": "", "product": "", "equivalent": False},
            "way": {"claim": "", "product": "", "equivalent": False},
            "result": {"claim": "", "product": "", "equivalent": False},
            "overall_equivalent": False,
        }

        # Extract function/way/result from claim element
        result["function"]["claim"] = self._extract_function(claim_element.text)
        result["way"]["claim"] = self._extract_way(claim_element.text)
        result["result"]["claim"] = self._extract_result(claim_element.text)

        # Extract from product feature
        result["function"]["product"] = self._extract_function(product_feature.description)
        result["way"]["product"] = self._extract_way(product_feature.description)
        result["result"]["product"] = self._extract_result(product_feature.description)

        # Compare each prong
        result["function"]["equivalent"] = self._text_similarity(
            result["function"]["claim"], result["function"]["product"]
        ) > 0.5

        result["way"]["equivalent"] = self._text_similarity(
            result["way"]["claim"], result["way"]["product"]
        ) > 0.4

        result["result"]["equivalent"] = self._text_similarity(
            result["result"]["claim"], result["result"]["product"]
        ) > 0.5

        result["overall_equivalent"] = all([
            result["function"]["equivalent"],
            result["way"]["equivalent"],
            result["result"]["equivalent"],
        ])

        return result

    def _extract_function(self, text: str) -> str:
        """Extract the function performed from a technical description."""
        import re
        patterns = [r"for\s+(\w+ing\b.*?)(?:,|;|$)", r"to\s+(\w+\b.*?)(?:,|;|$)"]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()[:200]
        return text[:100]

    def _extract_way(self, text: str) -> str:
        """Extract the way/means from a technical description."""
        import re
        patterns = [r"by\s+(.*?)(?:,|;|$)", r"using\s+(.*?)(?:,|;|$)", r"via\s+(.*?)(?:,|;|$)"]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()[:200]
        return text[:100]

    def _extract_result(self, text: str) -> str:
        """Extract the result/effect from a technical description."""
        import re
        patterns = [r"so\s+that\s+(.*?)(?:\.|;|$)", r"thereby\s+(.*?)(?:\.|;|$)", r"resulting\s+in\s+(.*?)(?:\.|;|$)"]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()[:200]
        return text[:100]

    def _text_similarity(self, text_a: str, text_b: str) -> float:
        """Simple word overlap similarity."""
        if not text_a or not text_b:
            return 0.0
        words_a = set(text_a.lower().split())
        words_b = set(text_b.lower().split())
        if not words_a or not words_b:
            return 0.0
        return len(words_a & words_b) / max(len(words_a | words_b), 1)

    # -------------------------------------------------------------------
    # Risk matrix
    # -------------------------------------------------------------------
    def build_risk_matrix(
        self, fto_results: List[FTOResult]
    ) -> List[RiskMatrixEntry]:
        """Build a product-by-patent risk matrix from multiple FTO results."""
        matrix: List[RiskMatrixEntry] = []

        for result in fto_results:
            for chart in result.claim_charts:
                key_issues = []
                for mapping in chart.element_mappings:
                    if mapping.literal_match:
                        key_issues.append(f"Literal match: {mapping.claim_element.text[:80]}")
                    elif mapping.doe_match:
                        key_issues.append(f"DOE match: {mapping.claim_element.text[:80]}")

                entry = RiskMatrixEntry(
                    product_name=result.product_name,
                    patent_number=chart.patent_number,
                    claim_number=chart.claim_number,
                    risk_level=chart.risk_level,
                    met_elements=chart.met_count,
                    total_elements=chart.total_elements,
                    infringement_type=(
                        "literal" if chart.literal_infringement
                        else "doe" if chart.doe_infringement
                        else "none"
                    ),
                    key_issues=key_issues[:5],
                )
                matrix.append(entry)

        return matrix

    # -------------------------------------------------------------------
    # Design-around
    # -------------------------------------------------------------------
    def _generate_design_arounds(
        self, claim_charts: List[ClaimChart]
    ) -> List[DesignAroundSuggestion]:
        """Generate design-around suggestions for blocking claims."""
        suggestions: List[DesignAroundSuggestion] = []
        seen_elements: set = set()

        for chart in claim_charts:
            if chart.risk_level not in (RiskLevel.HIGH, RiskLevel.MEDIUM):
                continue

            for mapping in chart.element_mappings:
                if not (mapping.literal_match or mapping.doe_match):
                    continue

                elem_key = mapping.claim_element.text[:50]
                if elem_key in seen_elements:
                    continue
                seen_elements.add(elem_key)

                suggestion = self._suggest_design_around(mapping)
                if suggestion:
                    suggestions.append(suggestion)

        return suggestions

    def _suggest_design_around(self, mapping: ClaimElementMapping) -> Optional[DesignAroundSuggestion]:
        """Generate a design-around suggestion for a single element mapping."""
        element_text = mapping.claim_element.text.lower()

        # Strategy based on element characteristics
        if mapping.claim_element.is_means_plus_function:
            return DesignAroundSuggestion(
                claim_element=mapping.claim_element.text,
                suggestion=(
                    "Consider alternative structure/implementation that performs the same function "
                    "but is not equivalent to the disclosed structure in the specification."
                ),
                feasibility="medium",
                estimated_effort="moderate",
                risk_reduction="Means-plus-function claims are limited to disclosed structures and equivalents.",
            )

        if "comprising" in element_text:
            return DesignAroundSuggestion(
                claim_element=mapping.claim_element.text,
                suggestion="Modify or eliminate this element entirely from the product design.",
                feasibility="medium",
                estimated_effort="significant",
                risk_reduction="Removing one element from an open-ended 'comprising' claim avoids literal infringement.",
            )

        return DesignAroundSuggestion(
            claim_element=mapping.claim_element.text,
            suggestion=(
                "Explore alternative technical approaches that achieve similar functionality "
                "without meeting this specific claim limitation."
            ),
            feasibility="medium",
            estimated_effort="moderate",
            risk_reduction="Avoiding one claim element prevents literal infringement.",
        )

    # -------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------
    def _determine_overall_risk(self, charts: List[ClaimChart]) -> RiskLevel:
        """Determine overall risk from claim charts (worst case)."""
        if not charts:
            return RiskLevel.CLEAR

        risk_order = {RiskLevel.HIGH: 3, RiskLevel.MEDIUM: 2, RiskLevel.LOW: 1, RiskLevel.CLEAR: 0}
        worst = max(charts, key=lambda c: risk_order.get(c.risk_level, 0))
        return worst.risk_level

    def _generate_risk_summary(self, result: FTOResult) -> str:
        """Generate human-readable risk summary."""
        high = sum(1 for c in result.claim_charts if c.risk_level == RiskLevel.HIGH)
        medium = sum(1 for c in result.claim_charts if c.risk_level == RiskLevel.MEDIUM)
        low = sum(1 for c in result.claim_charts if c.risk_level == RiskLevel.LOW)
        clear = sum(1 for c in result.claim_charts if c.risk_level == RiskLevel.CLEAR)

        parts = []
        if high:
            parts.append(f"{high} HIGH risk (literal infringement likely)")
        if medium:
            parts.append(f"{medium} MEDIUM risk (possible under DOE)")
        if low:
            parts.append(f"{low} LOW risk (design-around possible)")
        if clear:
            parts.append(f"{clear} CLEAR (no overlap)")

        return f"FTO analysis of {len(result.claim_charts)} claim(s): " + "; ".join(parts)

    def _generate_recommendations(self, result: FTOResult) -> List[str]:
        """Generate actionable FTO recommendations."""
        recs: List[str] = []

        if result.overall_risk == RiskLevel.HIGH:
            recs.append("Immediate review by patent counsel recommended due to high infringement risk.")
            recs.append("Consider licensing negotiations or design-around modifications before product launch.")
        elif result.overall_risk == RiskLevel.MEDIUM:
            recs.append("Monitor patent status and consider proactive design modifications.")
            recs.append("Evaluate prosecution history estoppel to narrow doctrine of equivalents exposure.")
        elif result.overall_risk == RiskLevel.LOW:
            recs.append("Continue monitoring patent for continuation applications or reissue.")
        else:
            recs.append("No significant FTO concerns identified. Periodic monitoring recommended.")

        if result.design_around_suggestions:
            recs.append(f"{len(result.design_around_suggestions)} design-around option(s) identified for consideration.")

        return recs

    def _calculate_confidence(self, charts: List[ClaimChart]) -> float:
        """Calculate overall analysis confidence."""
        if not charts:
            return 0.0
        avg_confidence = sum(
            sum(m.match_confidence for m in c.element_mappings) / max(len(c.element_mappings), 1)
            for c in charts
        ) / len(charts)
        return min(0.95, avg_confidence)
