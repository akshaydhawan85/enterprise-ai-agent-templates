"""Proposal scoring service against weighted evaluation criteria.

Supports standard federal grant evaluation categories: merit/significance,
approach/methodology, organizational capacity, budget justification, and
evaluation plan. Provides rubric-based scoring (1-5), weighted composite
calculation, reviewer calibration, and score normalization.
"""

from __future__ import annotations

import logging
import math
import statistics
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Standard rubric levels
RUBRIC = {
    5: "Excellent",
    4: "Very Good",
    3: "Good",
    2: "Fair",
    1: "Poor",
}

DEFAULT_CRITERIA_WEIGHTS = {
    "merit_significance": 0.25,
    "approach_methodology": 0.30,
    "organizational_capacity": 0.20,
    "budget_justification": 0.15,
    "evaluation_plan": 0.10,
}

CRITERIA_DESCRIPTORS = {
    "merit_significance": {
        5: "Problem is critically important; approach is highly innovative; potential impact is transformative.",
        4: "Problem is significant; approach shows notable innovation; strong potential impact.",
        3: "Problem is relevant; approach is sound; moderate potential impact.",
        2: "Problem importance is unclear; limited innovation; marginal impact expected.",
        1: "Problem is not well defined; no innovation evident; minimal impact expected.",
    },
    "approach_methodology": {
        5: "Logic model is complete and compelling; work plan is detailed with realistic timeline; comprehensive risk mitigation.",
        4: "Logic model is well constructed; work plan is clear; adequate risk mitigation.",
        3: "Logic model is adequate; work plan is reasonable; some risk mitigation noted.",
        2: "Logic model has gaps; work plan lacks detail; limited risk discussion.",
        1: "No logic model; work plan is vague or missing; no risk mitigation.",
    },
    "organizational_capacity": {
        5: "Outstanding track record; highly qualified key personnel; excellent infrastructure; strong partnerships.",
        4: "Strong track record; qualified key personnel; good infrastructure; relevant partnerships.",
        3: "Adequate track record; key personnel meet minimum qualifications; sufficient infrastructure.",
        2: "Limited track record; key personnel qualifications questionable; infrastructure concerns.",
        1: "No relevant track record; key personnel unqualified; significant infrastructure gaps.",
    },
    "budget_justification": {
        5: "All costs are reasonable, well-justified, and cost-effective; optimal resource allocation.",
        4: "Costs are reasonable and justified; good resource allocation.",
        3: "Most costs are reasonable; adequate justification; acceptable allocation.",
        2: "Some costs lack justification; questionable resource allocation.",
        1: "Costs are unreasonable or poorly justified; wasteful resource allocation.",
    },
    "evaluation_plan": {
        5: "Comprehensive plan with measurable outcomes, robust data collection, and rigorous analysis methods.",
        4: "Good plan with measurable outcomes and appropriate data collection.",
        3: "Adequate plan with some measurable outcomes; basic data collection.",
        2: "Weak plan; outcomes difficult to measure; limited data collection.",
        1: "No evaluation plan or completely inadequate.",
    },
}


@dataclass
class CriterionScore:
    """Score for a single evaluation criterion."""
    criterion: str
    weight: float
    raw_score: int  # 1-5
    weighted_score: float
    rubric_label: str
    comments: str = ""
    descriptor: str = ""


@dataclass
class ProposalScore:
    """Complete scoring result for a proposal."""
    application_id: str
    reviewer_id: str
    criterion_scores: List[CriterionScore] = field(default_factory=list)
    composite_score: float = 0.0
    recommendation: str = ""
    strengths: str = ""
    weaknesses: str = ""


@dataclass
class CalibrationResult:
    """Result of reviewer calibration analysis."""
    reviewer_id: str
    mean_score: float
    std_dev: float
    score_count: int
    severity_label: str  # lenient, calibrated, strict
    adjustment_factor: float


class ProposalScorer:
    """Scores grant proposals against evaluation criteria using rubrics."""

    def __init__(
        self,
        criteria_weights: Optional[Dict[str, float]] = None,
    ) -> None:
        self.criteria_weights = criteria_weights or DEFAULT_CRITERIA_WEIGHTS.copy()
        self._validate_weights()

    def _validate_weights(self) -> None:
        """Ensure weights sum to 1.0."""
        total = sum(self.criteria_weights.values())
        if not math.isclose(total, 1.0, rel_tol=1e-3):
            raise ValueError(f"Criteria weights must sum to 1.0, got {total}")

    def score_criterion(
        self,
        criterion: str,
        raw_score: int,
        comments: str = "",
    ) -> CriterionScore:
        """Score a single criterion on the 1-5 rubric scale."""
        if raw_score < 1 or raw_score > 5:
            raise ValueError(f"Raw score must be 1-5, got {raw_score}")
        if criterion not in self.criteria_weights:
            raise ValueError(f"Unknown criterion: {criterion}")

        weight = self.criteria_weights[criterion]
        weighted_score = raw_score * weight * 20  # Normalize to 0-100 scale contribution
        rubric_label = RUBRIC[raw_score]
        descriptor = CRITERIA_DESCRIPTORS.get(criterion, {}).get(raw_score, "")

        return CriterionScore(
            criterion=criterion,
            weight=weight,
            raw_score=raw_score,
            weighted_score=round(weighted_score, 2),
            rubric_label=rubric_label,
            comments=comments,
            descriptor=descriptor,
        )

    def calculate_composite(
        self, criterion_scores: List[CriterionScore]
    ) -> float:
        """Calculate weighted composite score (0-100)."""
        return round(sum(cs.weighted_score for cs in criterion_scores), 2)

    def determine_recommendation(self, composite_score: float) -> str:
        """Determine funding recommendation based on composite score."""
        if composite_score >= 80:
            return "fund"
        elif composite_score >= 60:
            return "conditional"
        else:
            return "do_not_fund"

    def score_proposal(
        self,
        application_id: str,
        reviewer_id: str,
        raw_scores: Dict[str, int],
        comments: Optional[Dict[str, str]] = None,
        strengths: str = "",
        weaknesses: str = "",
    ) -> ProposalScore:
        """Score a complete proposal across all criteria."""
        comments = comments or {}
        criterion_scores = []

        for criterion in self.criteria_weights:
            if criterion not in raw_scores:
                raise ValueError(f"Missing score for criterion: {criterion}")
            score = self.score_criterion(
                criterion,
                raw_scores[criterion],
                comments.get(criterion, ""),
            )
            criterion_scores.append(score)

        composite = self.calculate_composite(criterion_scores)
        recommendation = self.determine_recommendation(composite)

        return ProposalScore(
            application_id=application_id,
            reviewer_id=reviewer_id,
            criterion_scores=criterion_scores,
            composite_score=composite,
            recommendation=recommendation,
            strengths=strengths,
            weaknesses=weaknesses,
        )

    def calibrate_reviewer(
        self,
        reviewer_id: str,
        all_scores: List[float],
        panel_mean: float,
        panel_std: float,
    ) -> CalibrationResult:
        """Analyze reviewer scoring tendency relative to panel norms."""
        if not all_scores:
            return CalibrationResult(
                reviewer_id=reviewer_id,
                mean_score=0,
                std_dev=0,
                score_count=0,
                severity_label="insufficient_data",
                adjustment_factor=0,
            )
        reviewer_mean = statistics.mean(all_scores)
        reviewer_std = statistics.stdev(all_scores) if len(all_scores) > 1 else 0

        deviation = reviewer_mean - panel_mean
        if panel_std > 0:
            z_score = deviation / panel_std
        else:
            z_score = 0

        if z_score > 0.5:
            severity = "lenient"
        elif z_score < -0.5:
            severity = "strict"
        else:
            severity = "calibrated"

        adjustment = -deviation if abs(z_score) > 0.5 else 0

        return CalibrationResult(
            reviewer_id=reviewer_id,
            mean_score=round(reviewer_mean, 2),
            std_dev=round(reviewer_std, 2),
            score_count=len(all_scores),
            severity_label=severity,
            adjustment_factor=round(adjustment, 2),
        )

    def normalize_scores(
        self, scores: List[float]
    ) -> List[float]:
        """Z-score normalize a list of composite scores."""
        if len(scores) < 2:
            return scores
        mean = statistics.mean(scores)
        std = statistics.stdev(scores)
        if std == 0:
            return [50.0] * len(scores)
        return [round(50 + 10 * ((s - mean) / std), 2) for s in scores]

    def get_panel_statistics(
        self, all_reviewer_scores: Dict[str, List[float]]
    ) -> Dict[str, Any]:
        """Compute panel-wide statistics across all reviewers."""
        all_scores = []
        for scores in all_reviewer_scores.values():
            all_scores.extend(scores)

        if not all_scores:
            return {"panel_mean": 0, "panel_std": 0, "reviewer_count": 0}

        panel_mean = statistics.mean(all_scores)
        panel_std = statistics.stdev(all_scores) if len(all_scores) > 1 else 0

        reviewer_stats = {}
        for reviewer_id, scores in all_reviewer_scores.items():
            cal = self.calibrate_reviewer(reviewer_id, scores, panel_mean, panel_std)
            reviewer_stats[reviewer_id] = {
                "mean": cal.mean_score,
                "std_dev": cal.std_dev,
                "count": cal.score_count,
                "tendency": cal.severity_label,
                "adjustment": cal.adjustment_factor,
            }

        return {
            "panel_mean": round(panel_mean, 2),
            "panel_std": round(panel_std, 2),
            "reviewer_count": len(all_reviewer_scores),
            "total_scores": len(all_scores),
            "reviewer_stats": reviewer_stats,
        }

    def consensus_score(
        self, reviewer_scores: List[ProposalScore]
    ) -> Dict[str, Any]:
        """Calculate consensus score across multiple reviewers for one application."""
        if not reviewer_scores:
            return {"composite": 0, "consensus": "no_scores"}

        composites = [rs.composite_score for rs in reviewer_scores]
        mean_composite = statistics.mean(composites)
        spread = max(composites) - min(composites) if len(composites) > 1 else 0

        # Determine consensus level
        if spread <= 10:
            consensus_level = "strong"
        elif spread <= 20:
            consensus_level = "moderate"
        else:
            consensus_level = "weak"

        # Per-criterion consensus
        criterion_consensus = {}
        all_criteria = set()
        for rs in reviewer_scores:
            for cs in rs.criterion_scores:
                all_criteria.add(cs.criterion)

        for criterion in all_criteria:
            c_scores = []
            for rs in reviewer_scores:
                for cs in rs.criterion_scores:
                    if cs.criterion == criterion:
                        c_scores.append(cs.raw_score)
            if c_scores:
                criterion_consensus[criterion] = {
                    "mean": round(statistics.mean(c_scores), 2),
                    "min": min(c_scores),
                    "max": max(c_scores),
                    "spread": max(c_scores) - min(c_scores),
                }

        return {
            "composite": round(mean_composite, 2),
            "min_composite": round(min(composites), 2),
            "max_composite": round(max(composites), 2),
            "spread": round(spread, 2),
            "consensus_level": consensus_level,
            "reviewer_count": len(reviewer_scores),
            "criterion_consensus": criterion_consensus,
            "recommendations": [rs.recommendation for rs in reviewer_scores],
        }
