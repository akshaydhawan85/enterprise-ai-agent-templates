"""Patentability analysis engine.

Implements analysis under:
- 35 USC 101 (Subject Matter Eligibility) - Alice/Mayo two-step test
- 35 USC 102 (Novelty) - Element-by-element anticipation analysis
- 35 USC 103 (Non-Obviousness) - Graham v. John Deere framework
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from .claim_analyzer import ParsedClaim, ClaimLimitation

logger = logging.getLogger(__name__)


class EligibilityResult(str, Enum):
    ELIGIBLE = "eligible"
    LIKELY_ELIGIBLE = "likely_eligible"
    UNCERTAIN = "uncertain"
    LIKELY_INELIGIBLE = "likely_ineligible"
    INELIGIBLE = "ineligible"


class NoveltyResult(str, Enum):
    NOVEL = "novel"
    LIKELY_NOVEL = "likely_novel"
    UNCERTAIN = "uncertain"
    ANTICIPATED = "anticipated"
    LIKELY_ANTICIPATED = "likely_anticipated"


class ObviousnessResult(str, Enum):
    NON_OBVIOUS = "non_obvious"
    LIKELY_NON_OBVIOUS = "likely_non_obvious"
    UNCERTAIN = "uncertain"
    LIKELY_OBVIOUS = "likely_obvious"
    OBVIOUS = "obvious"


class JudicialExceptionType(str, Enum):
    ABSTRACT_IDEA = "abstract_idea"
    LAW_OF_NATURE = "law_of_nature"
    NATURAL_PHENOMENON = "natural_phenomenon"
    NONE = "none"


class KSRRationale(str, Enum):
    """KSR International v. Teleflex obviousness rationales."""
    COMBINING_KNOWN_ELEMENTS = "combining_prior_art_elements"
    SIMPLE_SUBSTITUTION = "simple_substitution"
    KNOWN_TECHNIQUE_YIELD_PREDICTABLE = "known_technique_predictable_results"
    APPLYING_KNOWN_TECHNIQUE = "applying_known_technique_to_known_device"
    OBVIOUS_TO_TRY = "obvious_to_try"
    DESIGN_INCENTIVE = "design_incentive_or_market_force"
    TEACHING_SUGGESTION_MOTIVATION = "tsm_teaching_suggestion_motivation"


@dataclass
class AbstractIdeaCategory:
    """Categories of abstract ideas under Alice Step 1."""
    name: str
    description: str
    indicators: List[str]


ABSTRACT_IDEA_CATEGORIES = [
    AbstractIdeaCategory(
        name="Mathematical concepts",
        description="Mathematical relationships, formulas, calculations",
        indicators=["calculating", "computing", "algorithm", "formula", "mathematical", "equation"],
    ),
    AbstractIdeaCategory(
        name="Mental processes",
        description="Concepts performed in the human mind (observation, evaluation, judgment, opinion)",
        indicators=["evaluating", "judging", "comparing", "analyzing", "determining", "assessing", "observing"],
    ),
    AbstractIdeaCategory(
        name="Certain methods of organizing human activity",
        description="Fundamental economic practices, commercial interactions, managing relationships",
        indicators=["transaction", "billing", "payment", "advertising", "marketing", "managing", "scheduling"],
    ),
]


@dataclass
class PracticalApplicationIndicator:
    """Indicators that a claim integrates exception into practical application (Step 2A Prong 2)."""
    name: str
    description: str
    indicators: List[str]


PRACTICAL_APPLICATION_INDICATORS = [
    PracticalApplicationIndicator(
        name="Improvement to computer functionality",
        description="Claim improves the functioning of a computer or other technology",
        indicators=["processor", "memory", "hardware", "specific machine", "improve performance", "reduce latency"],
    ),
    PracticalApplicationIndicator(
        name="Particular machine",
        description="Claim applies the exception using a particular machine",
        indicators=["sensor", "actuator", "display", "transducer", "FPGA", "GPU", "specific hardware"],
    ),
    PracticalApplicationIndicator(
        name="Transformation of article",
        description="Claim effects a transformation of a particular article to a different state or thing",
        indicators=["transform", "convert", "modify", "manufacture", "chemical reaction", "physical change"],
    ),
    PracticalApplicationIndicator(
        name="Specific treatment or prophylaxis",
        description="Claim applies the exception to effect a particular treatment",
        indicators=["treating", "administering", "dosage", "therapeutic", "patient", "diagnosis"],
    ),
]


@dataclass
class ElementMapping:
    """Maps a claim limitation to corresponding disclosure in prior art."""
    limitation: ClaimLimitation
    prior_art_reference: str
    disclosure_text: str
    disclosure_type: str = "explicit"  # explicit, inherent, obvious
    confidence: float = 0.0
    notes: str = ""


@dataclass
class Section101Analysis:
    """Complete 101 eligibility analysis."""
    claim_number: int
    # Step 1: Directed to judicial exception?
    step1_judicial_exception: JudicialExceptionType = JudicialExceptionType.NONE
    step1_exception_category: str = ""
    step1_reasoning: str = ""
    # Step 2A Prong 2: Practical application?
    step2a_practical_application: bool = False
    step2a_indicators_found: List[str] = field(default_factory=list)
    step2a_reasoning: str = ""
    # Step 2B: Significantly more?
    step2b_significantly_more: bool = False
    step2b_elements: List[str] = field(default_factory=list)
    step2b_reasoning: str = ""
    # Overall
    result: EligibilityResult = EligibilityResult.UNCERTAIN
    confidence: float = 0.5


@dataclass
class Section102Analysis:
    """Complete 102 novelty analysis for one claim against one reference."""
    claim_number: int
    reference_patent: str
    element_mappings: List[ElementMapping] = field(default_factory=list)
    missing_elements: List[ClaimLimitation] = field(default_factory=list)
    all_elements_found: bool = False
    result: NoveltyResult = NoveltyResult.UNCERTAIN
    reasoning: str = ""
    confidence: float = 0.5


@dataclass
class SecondaryConsiderations:
    """Secondary considerations for obviousness analysis."""
    commercial_success: Optional[str] = None
    commercial_success_evidence: bool = False
    long_felt_need: Optional[str] = None
    long_felt_need_evidence: bool = False
    failure_of_others: Optional[str] = None
    failure_of_others_evidence: bool = False
    teaching_away: Optional[str] = None
    teaching_away_evidence: bool = False
    unexpected_results: Optional[str] = None
    unexpected_results_evidence: bool = False
    copying: Optional[str] = None
    copying_evidence: bool = False
    licensing: Optional[str] = None
    licensing_evidence: bool = False


@dataclass
class Section103Analysis:
    """Complete 103 obviousness analysis (Graham v. John Deere)."""
    claim_number: int
    prior_art_references: List[str] = field(default_factory=list)
    # Graham factors
    prior_art_scope: str = ""
    differences: List[Dict[str, str]] = field(default_factory=list)
    skill_level: str = ""
    secondary_considerations: Optional[SecondaryConsiderations] = None
    # Motivation to combine
    ksr_rationales: List[KSRRationale] = field(default_factory=list)
    motivation_to_combine: str = ""
    # Overall
    result: ObviousnessResult = ObviousnessResult.UNCERTAIN
    reasoning: str = ""
    confidence: float = 0.5


class PatentabilityEngine:
    """Performs patentability analysis under 35 USC 101, 102, and 103."""

    def __init__(self, bedrock_client: Optional[Any] = None):
        self.bedrock_client = bedrock_client

    # -------------------------------------------------------------------
    # 35 USC 101 - Subject Matter Eligibility
    # -------------------------------------------------------------------
    async def analyze_101(
        self, claim: ParsedClaim, invention_context: str = ""
    ) -> Section101Analysis:
        """Perform Alice/Mayo two-step eligibility analysis."""
        analysis = Section101Analysis(claim_number=claim.claim_number)

        # Step 1: Is the claim directed to a judicial exception?
        analysis = self._step1_judicial_exception(analysis, claim)

        if analysis.step1_judicial_exception == JudicialExceptionType.NONE:
            analysis.result = EligibilityResult.ELIGIBLE
            analysis.confidence = 0.85
            return analysis

        # Step 2A Prong 2: Practical application?
        analysis = self._step2a_practical_application(analysis, claim)

        if analysis.step2a_practical_application:
            analysis.result = EligibilityResult.LIKELY_ELIGIBLE
            analysis.confidence = 0.75
            return analysis

        # Step 2B: Significantly more?
        analysis = self._step2b_significantly_more(analysis, claim)

        if analysis.step2b_significantly_more:
            analysis.result = EligibilityResult.LIKELY_ELIGIBLE
            analysis.confidence = 0.65
        else:
            analysis.result = EligibilityResult.LIKELY_INELIGIBLE
            analysis.confidence = 0.7

        # Use AI for deeper analysis if available
        if self.bedrock_client:
            analysis = await self._ai_enhance_101(analysis, claim, invention_context)

        return analysis

    def _step1_judicial_exception(
        self, analysis: Section101Analysis, claim: ParsedClaim
    ) -> Section101Analysis:
        """Determine if claim is directed to a judicial exception."""
        full_text = claim.full_text.lower()

        for category in ABSTRACT_IDEA_CATEGORIES:
            matches = [ind for ind in category.indicators if ind.lower() in full_text]
            if len(matches) >= 2:
                analysis.step1_judicial_exception = JudicialExceptionType.ABSTRACT_IDEA
                analysis.step1_exception_category = category.name
                analysis.step1_reasoning = (
                    f"Claim appears directed to {category.name}: {category.description}. "
                    f"Indicators found: {', '.join(matches)}"
                )
                return analysis

        # Check for law of nature / natural phenomenon
        nature_indicators = ["gene", "dna", "protein", "naturally occurring", "correlation", "biomarker"]
        nature_matches = [ind for ind in nature_indicators if ind in full_text]
        if len(nature_matches) >= 2:
            analysis.step1_judicial_exception = JudicialExceptionType.LAW_OF_NATURE
            analysis.step1_reasoning = f"Claim may be directed to a law of nature/natural phenomenon. Indicators: {', '.join(nature_matches)}"
            return analysis

        analysis.step1_judicial_exception = JudicialExceptionType.NONE
        analysis.step1_reasoning = "No clear judicial exception identified in claim language."
        return analysis

    def _step2a_practical_application(
        self, analysis: Section101Analysis, claim: ParsedClaim
    ) -> Section101Analysis:
        """Determine if claim integrates exception into practical application."""
        full_text = claim.full_text.lower()
        found_indicators: List[str] = []

        for indicator in PRACTICAL_APPLICATION_INDICATORS:
            matches = [ind for ind in indicator.indicators if ind.lower() in full_text]
            if matches:
                found_indicators.append(f"{indicator.name}: {', '.join(matches)}")

        analysis.step2a_indicators_found = found_indicators
        analysis.step2a_practical_application = len(found_indicators) >= 1

        if found_indicators:
            analysis.step2a_reasoning = f"Practical application indicators found: {'; '.join(found_indicators)}"
        else:
            analysis.step2a_reasoning = "No practical application indicators identified. Claim appears to merely recite the exception."

        return analysis

    def _step2b_significantly_more(
        self, analysis: Section101Analysis, claim: ParsedClaim
    ) -> Section101Analysis:
        """Determine if claim adds significantly more than the judicial exception."""
        significantly_more_elements: List[str] = []

        for lim in claim.limitations:
            text_lower = lim.text.lower()
            # Check for non-conventional elements
            conventional_indicators = [
                "generic computer", "processor", "memory", "display",
                "network", "database", "storing", "retrieving", "transmitting",
            ]
            is_conventional = any(ci in text_lower for ci in conventional_indicators)

            if not is_conventional and len(lim.text.split()) > 5:
                significantly_more_elements.append(lim.text)

        analysis.step2b_elements = significantly_more_elements
        analysis.step2b_significantly_more = len(significantly_more_elements) >= 1

        if significantly_more_elements:
            analysis.step2b_reasoning = (
                f"Found {len(significantly_more_elements)} potentially non-conventional element(s) "
                f"that may add significantly more."
            )
        else:
            analysis.step2b_reasoning = (
                "Claim elements appear to be well-understood, routine, and conventional."
            )

        return analysis

    async def _ai_enhance_101(
        self, analysis: Section101Analysis, claim: ParsedClaim, context: str
    ) -> Section101Analysis:
        """Use AI to refine 101 analysis."""
        try:
            prompt = (
                "Analyze this patent claim for subject matter eligibility under 35 USC 101 "
                "(Alice/Mayo framework). Provide your assessment of each step.\n\n"
                f"Claim {claim.claim_number}: {claim.full_text}\n\n"
                f"Invention context: {context}\n\n"
                "Current preliminary analysis:\n"
                f"Step 1 (judicial exception): {analysis.step1_reasoning}\n"
                f"Step 2A (practical application): {analysis.step2a_reasoning}\n"
                f"Step 2B (significantly more): {analysis.step2b_reasoning}"
            )
            # Bedrock API call would go here
            logger.info("AI 101 analysis would be performed with prompt length %d", len(prompt))
        except Exception as exc:
            logger.error("AI 101 enhancement error: %s", exc)

        return analysis

    # -------------------------------------------------------------------
    # 35 USC 102 - Novelty
    # -------------------------------------------------------------------
    async def analyze_102(
        self,
        claim: ParsedClaim,
        prior_art_reference: str,
        prior_art_text: str,
        all_claims: Optional[Dict[int, ParsedClaim]] = None,
    ) -> Section102Analysis:
        """Element-by-element novelty analysis against a single prior art reference."""
        analysis = Section102Analysis(
            claim_number=claim.claim_number,
            reference_patent=prior_art_reference,
        )

        # Get all limitations (including inherited for dependent claims)
        claims_dict = all_claims or {claim.claim_number: claim}
        all_limitations = claim.get_all_limitations(claims_dict)

        prior_art_lower = prior_art_text.lower()

        for limitation in all_limitations:
            mapping = self._map_limitation_to_prior_art(limitation, prior_art_reference, prior_art_lower)
            if mapping.confidence > 0.5:
                analysis.element_mappings.append(mapping)
            else:
                analysis.missing_elements.append(limitation)

        analysis.all_elements_found = len(analysis.missing_elements) == 0

        if analysis.all_elements_found:
            analysis.result = NoveltyResult.ANTICIPATED
            analysis.confidence = min(0.95, sum(m.confidence for m in analysis.element_mappings) / max(len(analysis.element_mappings), 1))
            analysis.reasoning = (
                f"All {len(all_limitations)} claim limitations found in {prior_art_reference}. "
                f"Claim {claim.claim_number} appears anticipated."
            )
        elif len(analysis.missing_elements) <= 1:
            analysis.result = NoveltyResult.LIKELY_ANTICIPATED
            analysis.confidence = 0.55
            analysis.reasoning = (
                f"Only {len(analysis.missing_elements)} limitation(s) not found in {prior_art_reference}. "
                "Close anticipation - review needed."
            )
        elif len(analysis.missing_elements) <= len(all_limitations) // 2:
            analysis.result = NoveltyResult.UNCERTAIN
            analysis.confidence = 0.5
            analysis.reasoning = f"{len(analysis.missing_elements)} of {len(all_limitations)} limitations not found."
        else:
            analysis.result = NoveltyResult.NOVEL
            analysis.confidence = 0.7
            analysis.reasoning = (
                f"Significant limitations ({len(analysis.missing_elements)} of {len(all_limitations)}) "
                f"not found in {prior_art_reference}. Claim appears novel over this reference."
            )

        return analysis

    def _map_limitation_to_prior_art(
        self, limitation: ClaimLimitation, reference: str, prior_art_text: str
    ) -> ElementMapping:
        """Try to map a single limitation to prior art disclosure."""
        lim_words = set(limitation.text.lower().split())
        # Remove common words
        stop_words = {"the", "a", "an", "of", "in", "to", "for", "and", "or", "is", "are", "said", "wherein", "further"}
        significant_words = lim_words - stop_words

        # Count how many significant words appear in prior art
        found_words = [w for w in significant_words if w in prior_art_text]
        match_ratio = len(found_words) / max(len(significant_words), 1)

        if match_ratio > 0.7:
            return ElementMapping(
                limitation=limitation,
                prior_art_reference=reference,
                disclosure_text=f"Found matching terms: {', '.join(found_words[:10])}",
                disclosure_type="explicit",
                confidence=min(0.95, match_ratio),
            )
        elif match_ratio > 0.4:
            return ElementMapping(
                limitation=limitation,
                prior_art_reference=reference,
                disclosure_text=f"Partial match: {', '.join(found_words[:10])}",
                disclosure_type="inherent",
                confidence=match_ratio * 0.8,
            )
        else:
            return ElementMapping(
                limitation=limitation,
                prior_art_reference=reference,
                disclosure_text="Insufficient match in prior art",
                disclosure_type="explicit",
                confidence=match_ratio * 0.5,
            )

    # -------------------------------------------------------------------
    # 35 USC 103 - Non-Obviousness
    # -------------------------------------------------------------------
    async def analyze_103(
        self,
        claim: ParsedClaim,
        prior_art_refs: List[Dict[str, str]],  # [{patent_number, text}, ...]
        secondary_considerations: Optional[SecondaryConsiderations] = None,
        skill_level: str = "one of ordinary skill in the art",
    ) -> Section103Analysis:
        """Graham v. John Deere obviousness analysis."""
        analysis = Section103Analysis(
            claim_number=claim.claim_number,
            prior_art_references=[ref["patent_number"] for ref in prior_art_refs],
            skill_level=skill_level,
            secondary_considerations=secondary_considerations or SecondaryConsiderations(),
        )

        # Factor 1: Scope and content of prior art
        analysis.prior_art_scope = self._assess_prior_art_scope(prior_art_refs)

        # Factor 2: Differences between prior art and claims
        analysis.differences = self._identify_differences(claim, prior_art_refs)

        # Factor 3: Level of ordinary skill (provided as input)

        # Motivation to combine analysis
        analysis.ksr_rationales = self._identify_ksr_rationales(claim, prior_art_refs)
        analysis.motivation_to_combine = self._assess_motivation(analysis.ksr_rationales, prior_art_refs)

        # Factor 4: Secondary considerations (objective indicia)
        secondary_weight = self._weigh_secondary_considerations(analysis.secondary_considerations)

        # Overall assessment
        differences_count = len(analysis.differences)
        ksr_strength = len(analysis.ksr_rationales) / 7.0  # Normalize by max rationales

        if differences_count == 0:
            # No differences found — anticipation, not obviousness
            analysis.result = ObviousnessResult.OBVIOUS
            analysis.confidence = 0.85
            analysis.reasoning = "All claim elements found across prior art with clear motivation to combine."
        elif differences_count <= 2 and ksr_strength > 0.3:
            if secondary_weight > 0.5:
                analysis.result = ObviousnessResult.LIKELY_NON_OBVIOUS
                analysis.confidence = 0.6
                analysis.reasoning = (
                    f"Few differences ({differences_count}), but strong secondary considerations "
                    "support non-obviousness."
                )
            else:
                analysis.result = ObviousnessResult.LIKELY_OBVIOUS
                analysis.confidence = 0.65
                analysis.reasoning = (
                    f"Minor differences ({differences_count}) with applicable KSR rationale(s). "
                    "Combination appears motivated."
                )
        elif differences_count <= 4:
            analysis.result = ObviousnessResult.UNCERTAIN
            analysis.confidence = 0.5
            analysis.reasoning = f"Moderate differences ({differences_count}) require detailed analysis."
        else:
            analysis.result = ObviousnessResult.LIKELY_NON_OBVIOUS
            analysis.confidence = 0.7
            analysis.reasoning = (
                f"Significant differences ({differences_count}) from prior art. "
                "Combination of references may not be straightforward."
            )

        # AI enhancement
        if self.bedrock_client:
            analysis = await self._ai_enhance_103(analysis, claim, prior_art_refs)

        return analysis

    def _assess_prior_art_scope(self, prior_art_refs: List[Dict[str, str]]) -> str:
        """Summarize the scope of the prior art."""
        if not prior_art_refs:
            return "No prior art references provided."

        ref_count = len(prior_art_refs)
        total_length = sum(len(ref.get("text", "")) for ref in prior_art_refs)
        return (
            f"Analysis covers {ref_count} prior art reference(s) with approximately "
            f"{total_length} characters of technical disclosure."
        )

    def _identify_differences(
        self, claim: ParsedClaim, prior_art_refs: List[Dict[str, str]]
    ) -> List[Dict[str, str]]:
        """Identify differences between claim and prior art."""
        differences: List[Dict[str, str]] = []
        combined_prior_art = " ".join(ref.get("text", "").lower() for ref in prior_art_refs)

        for lim in claim.limitations:
            lim_words = set(lim.text.lower().split())
            stop_words = {"the", "a", "an", "of", "in", "to", "for", "and", "or", "is", "are", "said", "wherein"}
            significant = lim_words - stop_words
            found = sum(1 for w in significant if w in combined_prior_art)
            ratio = found / max(len(significant), 1)

            if ratio < 0.5:
                differences.append({
                    "limitation": lim.text,
                    "match_ratio": f"{ratio:.2f}",
                    "assessment": "Not adequately disclosed in cited prior art",
                })

        return differences

    def _identify_ksr_rationales(
        self, claim: ParsedClaim, prior_art_refs: List[Dict[str, str]]
    ) -> List[KSRRationale]:
        """Identify applicable KSR rationales for combining references."""
        rationales: List[KSRRationale] = []

        if len(prior_art_refs) >= 2:
            # If we have multiple references, combining known elements is potentially applicable
            rationales.append(KSRRationale.COMBINING_KNOWN_ELEMENTS)

        claim_text = claim.full_text.lower()
        if "substitut" in claim_text or "replac" in claim_text:
            rationales.append(KSRRationale.SIMPLE_SUBSTITUTION)

        if "known" in claim_text or "conventional" in claim_text:
            rationales.append(KSRRationale.KNOWN_TECHNIQUE_YIELD_PREDICTABLE)

        if "obvious to try" in claim_text or len(claim.limitations) <= 3:
            rationales.append(KSRRationale.OBVIOUS_TO_TRY)

        return rationales

    def _assess_motivation(
        self, rationales: List[KSRRationale], prior_art_refs: List[Dict[str, str]]
    ) -> str:
        """Assess motivation to combine prior art references."""
        if not rationales:
            return "No clear motivation to combine identified."

        rationale_descriptions = [r.value.replace("_", " ") for r in rationales]
        return (
            f"Potential motivation to combine based on: {', '.join(rationale_descriptions)}. "
            f"Analysis across {len(prior_art_refs)} reference(s)."
        )

    def _weigh_secondary_considerations(self, sc: SecondaryConsiderations) -> float:
        """Weigh secondary considerations (higher = stronger case for non-obviousness)."""
        weight = 0.0
        evidence_count = 0

        if sc.commercial_success_evidence:
            weight += 0.15
            evidence_count += 1
        if sc.long_felt_need_evidence:
            weight += 0.2
            evidence_count += 1
        if sc.failure_of_others_evidence:
            weight += 0.2
            evidence_count += 1
        if sc.teaching_away_evidence:
            weight += 0.25
            evidence_count += 1
        if sc.unexpected_results_evidence:
            weight += 0.2
            evidence_count += 1
        if sc.copying_evidence:
            weight += 0.1
            evidence_count += 1
        if sc.licensing_evidence:
            weight += 0.1
            evidence_count += 1

        return weight

    async def _ai_enhance_103(
        self, analysis: Section103Analysis, claim: ParsedClaim, prior_art_refs: List[Dict[str, str]]
    ) -> Section103Analysis:
        """Use AI to refine 103 analysis."""
        try:
            logger.info("AI 103 analysis would enhance %d references", len(prior_art_refs))
        except Exception as exc:
            logger.error("AI 103 enhancement error: %s", exc)
        return analysis

    # -------------------------------------------------------------------
    # Full patentability analysis
    # -------------------------------------------------------------------
    async def full_analysis(
        self,
        claims: List[ParsedClaim],
        prior_art_refs: List[Dict[str, str]],
        invention_context: str = "",
        secondary_considerations: Optional[SecondaryConsiderations] = None,
    ) -> Dict[str, Any]:
        """Run complete patentability analysis (101 + 102 + 103) on all claims."""
        results: Dict[str, Any] = {
            "claims_analyzed": len(claims),
            "section_101": [],
            "section_102": [],
            "section_103": [],
            "overall_assessment": "",
            "recommendations": [],
        }

        claims_dict = {c.claim_number: c for c in claims}

        for claim in claims:
            # 101 for all claims
            result_101 = await self.analyze_101(claim, invention_context)
            results["section_101"].append({
                "claim_number": claim.claim_number,
                "result": result_101.result.value,
                "confidence": result_101.confidence,
                "reasoning": result_101.step1_reasoning,
            })

            # 102 against each reference
            for ref in prior_art_refs:
                result_102 = await self.analyze_102(
                    claim, ref["patent_number"], ref.get("text", ""), claims_dict
                )
                results["section_102"].append({
                    "claim_number": claim.claim_number,
                    "reference": ref["patent_number"],
                    "result": result_102.result.value,
                    "confidence": result_102.confidence,
                    "missing_elements": len(result_102.missing_elements),
                })

            # 103 against combined references
            result_103 = await self.analyze_103(claim, prior_art_refs, secondary_considerations)
            results["section_103"].append({
                "claim_number": claim.claim_number,
                "result": result_103.result.value,
                "confidence": result_103.confidence,
                "differences": len(result_103.differences),
                "ksr_rationales": [r.value for r in result_103.ksr_rationales],
            })

        # Overall assessment
        results["overall_assessment"] = self._generate_overall_assessment(results)
        results["recommendations"] = self._generate_recommendations(results)

        return results

    def _generate_overall_assessment(self, results: Dict[str, Any]) -> str:
        """Generate overall patentability assessment from individual analyses."""
        issues = []

        # Check 101
        ineligible = [r for r in results["section_101"] if "ineligible" in r["result"]]
        if ineligible:
            issues.append(f"{len(ineligible)} claim(s) may face 101 eligibility challenges")

        # Check 102
        anticipated = [r for r in results["section_102"] if "anticipated" in r["result"]]
        if anticipated:
            issues.append(f"{len(anticipated)} claim-reference combination(s) show potential anticipation")

        # Check 103
        obvious = [r for r in results["section_103"] if "obvious" in r["result"]]
        if obvious:
            issues.append(f"{len(obvious)} claim(s) may face obviousness challenges")

        if not issues:
            return "Claims appear to have a strong patentability position across all assessed grounds."
        return "Potential issues identified: " + "; ".join(issues)

    def _generate_recommendations(self, results: Dict[str, Any]) -> List[Dict[str, str]]:
        """Generate actionable recommendations."""
        recs: List[Dict[str, str]] = []

        ineligible_101 = [r for r in results["section_101"] if "ineligible" in r["result"]]
        if ineligible_101:
            recs.append({
                "type": "101_eligibility",
                "priority": "high",
                "recommendation": "Consider adding technical elements to claims to establish practical application under Alice Step 2A.",
            })

        anticipated_102 = [r for r in results["section_102"] if "anticipated" in r["result"]]
        if anticipated_102:
            recs.append({
                "type": "102_novelty",
                "priority": "high",
                "recommendation": "Add distinguishing limitations or narrow claim scope to overcome anticipation.",
            })

        obvious_103 = [r for r in results["section_103"] if "obvious" in r["result"]]
        if obvious_103:
            recs.append({
                "type": "103_obviousness",
                "priority": "medium",
                "recommendation": "Document secondary considerations (commercial success, long-felt need) and consider unexpected results arguments.",
            })

        return recs
