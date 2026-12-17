"""Narrative quality assessment for grant proposals.

Evaluates logic model completeness, SMART objectives, evaluation plan quality,
sustainability planning, innovation assessment, and organizational narrative.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class SmartScore:
    """Score for a single SMART criterion on an objective."""
    criterion: str  # specific, measurable, achievable, relevant, time_bound
    met: bool
    feedback: str


@dataclass
class ObjectiveAssessment:
    """Assessment of a single objective for SMART criteria."""
    objective_text: str
    smart_scores: List[SmartScore] = field(default_factory=list)
    overall_score: float = 0.0
    feedback: str = ""


@dataclass
class NarrativeReport:
    """Complete narrative assessment report."""
    application_id: str
    logic_model_score: float
    logic_model_feedback: str
    smart_objectives_score: float
    smart_objectives_feedback: str
    objective_details: List[ObjectiveAssessment] = field(default_factory=list)
    evaluation_plan_score: float = 0.0
    evaluation_plan_feedback: str = ""
    sustainability_score: float = 0.0
    sustainability_feedback: str = ""
    innovation_score: float = 0.0
    innovation_feedback: str = ""
    overall_narrative_score: float = 0.0
    overall_feedback: str = ""


LOGIC_MODEL_COMPONENTS = [
    "inputs",
    "activities",
    "outputs",
    "short_term_outcomes",
    "long_term_outcomes",
]

SMART_CRITERIA = ["specific", "measurable", "achievable", "relevant", "time_bound"]

EVALUATION_PLAN_ELEMENTS = [
    "process_evaluation",
    "outcome_evaluation",
    "data_sources",
    "data_collection_methods",
    "analysis_methods",
    "timeline",
]

SUSTAINABILITY_ELEMENTS = [
    "funding_strategy",
    "institutional_support",
    "community_engagement",
    "capacity_building",
    "partnerships",
]


class NarrativeAssessor:
    """Assesses grant proposal narrative quality."""

    # -------------------------------------------------------------------
    # Logic Model
    # -------------------------------------------------------------------

    def assess_logic_model(
        self, logic_model: Optional[Dict[str, Any]]
    ) -> tuple[float, str]:
        """Evaluate logic model for completeness and causal chain.

        Returns (score 0-5, feedback string).
        """
        if not logic_model:
            return 0.0, "No logic model provided. A logic model showing inputs, activities, outputs, and outcomes is required."

        present = []
        missing = []
        for component in LOGIC_MODEL_COMPONENTS:
            value = logic_model.get(component)
            if value and (isinstance(value, str) and len(value.strip()) > 0 or isinstance(value, list) and len(value) > 0):
                present.append(component)
            else:
                missing.append(component)

        completeness = len(present) / len(LOGIC_MODEL_COMPONENTS) if LOGIC_MODEL_COMPONENTS else 0

        # Check causal chain
        has_causal_chain = False
        if "activities" in present and ("outputs" in present or "short_term_outcomes" in present):
            has_causal_chain = True

        # Check measurability
        outcomes = logic_model.get("short_term_outcomes", []) or []
        if isinstance(outcomes, str):
            outcomes = [outcomes]
        measurable_outcomes = sum(1 for o in outcomes if _has_quantitative_indicator(o))
        measurability = measurable_outcomes / len(outcomes) if outcomes else 0

        # Calculate score (0-5)
        score = completeness * 2.5
        if has_causal_chain:
            score += 1.25
        score += measurability * 1.25
        score = min(round(score, 1), 5.0)

        feedback_parts = []
        if missing:
            feedback_parts.append(f"Missing logic model components: {', '.join(missing)}.")
        if not has_causal_chain:
            feedback_parts.append("Causal chain from activities to outcomes is unclear.")
        if measurability < 0.5:
            feedback_parts.append("Most outcomes lack quantitative indicators for measurement.")
        if score >= 4:
            feedback_parts.insert(0, "Strong logic model with clear theory of change.")
        elif score >= 3:
            feedback_parts.insert(0, "Adequate logic model with some areas for improvement.")
        else:
            feedback_parts.insert(0, "Logic model needs significant improvement.")

        return score, " ".join(feedback_parts)

    # -------------------------------------------------------------------
    # SMART Objectives
    # -------------------------------------------------------------------

    def assess_objective_smart(self, objective: str) -> ObjectiveAssessment:
        """Score a single objective on all 5 SMART criteria."""
        smart_scores = []
        obj_lower = objective.lower()

        # Specific
        is_specific = len(objective) > 20 and not _is_vague(obj_lower)
        smart_scores.append(SmartScore(
            criterion="specific",
            met=is_specific,
            feedback="Objective is specific and clearly defined." if is_specific else "Objective is vague. Specify exact expected change.",
        ))

        # Measurable
        is_measurable = _has_quantitative_indicator(objective)
        smart_scores.append(SmartScore(
            criterion="measurable",
            met=is_measurable,
            feedback="Includes measurable indicator." if is_measurable else "No measurable indicator. Add specific metrics or benchmarks.",
        ))

        # Achievable
        is_achievable = not _has_unrealistic_language(obj_lower)
        smart_scores.append(SmartScore(
            criterion="achievable",
            met=is_achievable,
            feedback="Objective appears achievable." if is_achievable else "Language suggests unrealistic scope. Consider more targeted objective.",
        ))

        # Relevant
        is_relevant = not _is_off_topic(obj_lower)
        smart_scores.append(SmartScore(
            criterion="relevant",
            met=is_relevant,
            feedback="Objective appears relevant to program goals." if is_relevant else "Relevance to program goals unclear.",
        ))

        # Time-bound
        is_time_bound = _has_time_reference(obj_lower)
        smart_scores.append(SmartScore(
            criterion="time_bound",
            met=is_time_bound,
            feedback="Includes time frame." if is_time_bound else "No time frame specified. Add deadline or milestone date.",
        ))

        met_count = sum(1 for s in smart_scores if s.met)
        overall_score = met_count  # 0-5 scale
        feedback = f"{met_count}/5 SMART criteria met."

        return ObjectiveAssessment(
            objective_text=objective,
            smart_scores=smart_scores,
            overall_score=float(overall_score),
            feedback=feedback,
        )

    def assess_all_objectives(
        self, objectives: List[str]
    ) -> tuple[float, str, List[ObjectiveAssessment]]:
        """Assess all objectives and return aggregate score."""
        if not objectives:
            return 0.0, "No objectives provided. Include SMART objectives.", []

        assessments = [self.assess_objective_smart(obj) for obj in objectives]
        avg_score = sum(a.overall_score for a in assessments) / len(assessments)
        avg_score = round(avg_score, 1)

        weak = [a for a in assessments if a.overall_score < 3]
        strong = [a for a in assessments if a.overall_score >= 4]

        parts = [f"Assessed {len(objectives)} objective(s). Average SMART score: {avg_score}/5."]
        if weak:
            parts.append(f"{len(weak)} objective(s) need improvement (< 3/5 SMART criteria).")
        if strong:
            parts.append(f"{len(strong)} objective(s) are strong (>= 4/5 SMART criteria).")

        return avg_score, " ".join(parts), assessments

    # -------------------------------------------------------------------
    # Evaluation Plan
    # -------------------------------------------------------------------

    def assess_evaluation_plan(
        self, evaluation_plan: Optional[Dict[str, Any]]
    ) -> tuple[float, str]:
        """Evaluate the proposed evaluation/assessment plan."""
        if not evaluation_plan:
            return 0.0, "No evaluation plan provided. A plan with process and outcome evaluation is required."

        present = []
        missing = []
        for element in EVALUATION_PLAN_ELEMENTS:
            value = evaluation_plan.get(element)
            if value and (isinstance(value, str) and len(value.strip()) > 0 or isinstance(value, list) and len(value) > 0):
                present.append(element)
            else:
                missing.append(element)

        completeness = len(present) / len(EVALUATION_PLAN_ELEMENTS) if EVALUATION_PLAN_ELEMENTS else 0
        score = round(completeness * 5.0, 1)

        parts = []
        if score >= 4:
            parts.append("Comprehensive evaluation plan.")
        elif score >= 3:
            parts.append("Adequate evaluation plan with gaps.")
        else:
            parts.append("Evaluation plan needs significant improvement.")

        if missing:
            parts.append(f"Missing elements: {', '.join(missing)}.")
        if "process_evaluation" in present and "outcome_evaluation" in present:
            parts.append("Includes both process and outcome evaluation.")

        return score, " ".join(parts)

    # -------------------------------------------------------------------
    # Sustainability
    # -------------------------------------------------------------------

    def assess_sustainability(
        self, sustainability_plan: Optional[str]
    ) -> tuple[float, str]:
        """Assess sustainability plan for post-grant continuation."""
        if not sustainability_plan:
            return 0.0, "No sustainability plan provided. Describe how the program will continue after the grant period."

        plan_lower = sustainability_plan.lower()
        elements_found = []

        keyword_map = {
            "funding_strategy": ["funding", "revenue", "fees", "fundrais", "donations", "endowment"],
            "institutional_support": ["institution", "organization", "leadership", "board", "administrative"],
            "community_engagement": ["community", "stakeholder", "participant", "beneficiar", "local"],
            "capacity_building": ["capacity", "training", "skill", "workforce", "staff development"],
            "partnerships": ["partner", "collaborat", "coalition", "consortium", "alliance"],
        }

        for element, keywords in keyword_map.items():
            if any(kw in plan_lower for kw in keywords):
                elements_found.append(element)

        score = round((len(elements_found) / len(SUSTAINABILITY_ELEMENTS)) * 5.0, 1)

        # Bonus for specificity (longer, more detailed plans)
        word_count = len(sustainability_plan.split())
        if word_count > 200:
            score = min(score + 0.5, 5.0)

        missing_elements = [e for e in SUSTAINABILITY_ELEMENTS if e not in elements_found]
        parts = []
        if score >= 4:
            parts.append("Strong sustainability plan with multiple continuation strategies.")
        elif score >= 3:
            parts.append("Adequate sustainability plan.")
        else:
            parts.append("Sustainability plan needs strengthening.")

        if missing_elements:
            parts.append(f"Consider addressing: {', '.join(missing_elements)}.")

        return score, " ".join(parts)

    # -------------------------------------------------------------------
    # Innovation
    # -------------------------------------------------------------------

    def assess_innovation(
        self, narrative: str, approach_description: Optional[str] = None
    ) -> tuple[float, str]:
        """Assess innovation level of the proposed approach."""
        text = (narrative + " " + (approach_description or "")).lower()

        innovation_indicators = [
            "novel", "innovative", "new approach", "first time", "unique",
            "cutting-edge", "breakthrough", "original", "pioneering",
            "evidence-based", "best practice", "proven model", "replicat",
            "adapt", "scale", "disseminat", "translat",
        ]
        evidence_indicators = [
            "research shows", "studies indicate", "evidence suggests",
            "literature review", "meta-analysis", "randomized",
            "pilot study", "preliminary results", "data shows",
        ]

        innovation_count = sum(1 for ind in innovation_indicators if ind in text)
        evidence_count = sum(1 for ind in evidence_indicators if ind in text)

        # Score based on innovation language and evidence base
        innovation_score = min(innovation_count / 3, 2.5)
        evidence_score = min(evidence_count / 2, 2.5)
        score = round(innovation_score + evidence_score, 1)
        score = min(score, 5.0)

        parts = []
        if score >= 4:
            parts.append("Highly innovative approach with strong evidence base.")
        elif score >= 3:
            parts.append("Approach shows innovation or strong evidence basis.")
        elif score >= 2:
            parts.append("Approach is adequate but could be more innovative or evidence-based.")
        else:
            parts.append("Limited innovation or evidence base. Strengthen rationale for approach.")

        return score, " ".join(parts)

    # -------------------------------------------------------------------
    # Full assessment
    # -------------------------------------------------------------------

    def assess_narrative(
        self,
        application_id: str,
        logic_model: Optional[Dict[str, Any]] = None,
        objectives: Optional[List[str]] = None,
        evaluation_plan: Optional[Dict[str, Any]] = None,
        sustainability_plan: Optional[str] = None,
        project_narrative: str = "",
        approach_description: Optional[str] = None,
    ) -> NarrativeReport:
        """Perform complete narrative assessment."""
        lm_score, lm_feedback = self.assess_logic_model(logic_model)
        smart_score, smart_feedback, obj_details = self.assess_all_objectives(objectives or [])
        eval_score, eval_feedback = self.assess_evaluation_plan(evaluation_plan)
        sust_score, sust_feedback = self.assess_sustainability(sustainability_plan)
        innov_score, innov_feedback = self.assess_innovation(project_narrative, approach_description)

        # Weighted overall score
        weights = {"logic_model": 0.25, "smart": 0.20, "evaluation": 0.20, "sustainability": 0.15, "innovation": 0.20}
        overall = round(
            lm_score * weights["logic_model"]
            + smart_score * weights["smart"]
            + eval_score * weights["evaluation"]
            + sust_score * weights["sustainability"]
            + innov_score * weights["innovation"],
            2,
        )

        if overall >= 4:
            overall_feedback = "Excellent narrative quality across all assessment areas."
        elif overall >= 3:
            overall_feedback = "Good narrative quality with some areas for improvement."
        elif overall >= 2:
            overall_feedback = "Narrative quality is fair. Multiple areas need strengthening."
        else:
            overall_feedback = "Narrative quality is poor. Significant revisions needed across most areas."

        return NarrativeReport(
            application_id=application_id,
            logic_model_score=lm_score,
            logic_model_feedback=lm_feedback,
            smart_objectives_score=smart_score,
            smart_objectives_feedback=smart_feedback,
            objective_details=obj_details,
            evaluation_plan_score=eval_score,
            evaluation_plan_feedback=eval_feedback,
            sustainability_score=sust_score,
            sustainability_feedback=sust_feedback,
            innovation_score=innov_score,
            innovation_feedback=innov_feedback,
            overall_narrative_score=overall,
            overall_feedback=overall_feedback,
        )


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _has_quantitative_indicator(text: str) -> bool:
    """Check if text contains quantitative/measurable indicators."""
    patterns = [
        r"\d+\s*%",          # percentages
        r"\d+\s*(people|participants|students|clients|patients|families)",
        r"increase|decrease|reduce|improve.*by",
        r"\d+\s*(hours|days|weeks|months|years)",
        r"baseline|benchmark|target|metric|indicator",
        r"\$\s*\d+",
    ]
    text_lower = text.lower()
    return any(re.search(p, text_lower) for p in patterns)


def _is_vague(text: str) -> bool:
    """Check if text uses vague language."""
    vague_terms = [
        "various", "some", "many", "several", "a lot", "improve things",
        "make better", "help people", "do stuff", "general",
    ]
    return any(term in text for term in vague_terms)


def _has_unrealistic_language(text: str) -> bool:
    """Check for language suggesting unrealistic goals."""
    unrealistic = [
        "eliminate all", "100% success", "zero failure", "everyone will",
        "all participants will", "guarantee", "completely solve",
        "eradicate", "no one will ever",
    ]
    return any(phrase in text for phrase in unrealistic)


def _is_off_topic(text: str) -> bool:
    """Check if objective appears off-topic (heuristic)."""
    return len(text.strip()) < 10


def _has_time_reference(text: str) -> bool:
    """Check if text includes a time reference."""
    time_patterns = [
        r"by\s+(january|february|march|april|may|june|july|august|september|october|november|december)",
        r"by\s+\d{4}",
        r"within\s+\d+\s+(month|year|week|day)",
        r"by\s+(year|month)\s*\d",
        r"q[1-4]\s*\d{4}",
        r"\d{1,2}/\d{1,2}/\d{2,4}",
        r"(first|second|third|fourth)\s+(year|quarter)",
        r"(year\s*[1-5]|month\s*\d+)",
        r"annually|quarterly|monthly|by\s+the\s+end",
        r"\d+\s*(month|year|week|day)s?\b",
    ]
    return any(re.search(p, text) for p in time_patterns)
