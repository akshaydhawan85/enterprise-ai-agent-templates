"""Review timeline estimation based on project complexity, workload, and SLA targets."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from ..models import BuildingSubtype, PermitType, ReviewDiscipline


# ── Base Review Days by Permit Type ───────────────────────────────────

BASE_REVIEW_DAYS: dict[PermitType, int] = {
    PermitType.BUILDING: 15,
    PermitType.ELECTRICAL: 5,
    PermitType.PLUMBING: 5,
    PermitType.MECHANICAL: 5,
    PermitType.GRADING: 20,
    PermitType.SIGN: 3,
    PermitType.FENCE: 3,
    PermitType.POOL: 10,
}

# ── Complexity Multipliers ────────────────────────────────────────────

SUBTYPE_MULTIPLIERS: dict[BuildingSubtype, float] = {
    BuildingSubtype.NEW_CONSTRUCTION: 1.5,
    BuildingSubtype.ADDITION: 1.2,
    BuildingSubtype.REMODEL: 1.0,
    BuildingSubtype.DEMOLITION: 0.8,
    BuildingSubtype.TENANT_IMPROVEMENT: 1.1,
    BuildingSubtype.ACCESSORY_DWELLING_UNIT: 0.9,
}

# ── SLA Targets (business days) ──────────────────────────────────────

SLA_TARGETS: dict[PermitType, int] = {
    PermitType.BUILDING: 30,
    PermitType.ELECTRICAL: 10,
    PermitType.PLUMBING: 10,
    PermitType.MECHANICAL: 10,
    PermitType.GRADING: 30,
    PermitType.SIGN: 10,
    PermitType.FENCE: 10,
    PermitType.POOL: 20,
}

# ── Discipline review duration (business days) ───────────────────────

DISCIPLINE_DURATIONS: dict[ReviewDiscipline, int] = {
    ReviewDiscipline.STRUCTURAL: 10,
    ReviewDiscipline.FIRE: 7,
    ReviewDiscipline.ELECTRICAL: 5,
    ReviewDiscipline.PLUMBING: 5,
    ReviewDiscipline.MECHANICAL: 5,
    ReviewDiscipline.ZONING: 5,
    ReviewDiscipline.ENVIRONMENTAL: 15,
    ReviewDiscipline.ACCESSIBILITY: 5,
    ReviewDiscipline.ENERGY: 3,
}


@dataclass
class ComplexityFactors:
    """Factors that affect review timeline."""
    valuation_factor: float = 1.0
    area_factor: float = 1.0
    stories_factor: float = 1.0
    subtype_factor: float = 1.0
    discipline_count_factor: float = 1.0
    workload_factor: float = 1.0

    @property
    def total_multiplier(self) -> float:
        return (
            self.valuation_factor
            * self.area_factor
            * self.stories_factor
            * self.subtype_factor
            * self.discipline_count_factor
            * self.workload_factor
        )


@dataclass
class TimelineEstimate:
    """Estimated timeline for permit processing."""
    total_business_days: int
    intake_days: int
    plan_review_days: int
    correction_days: int
    approval_days: int
    complexity_score: float
    factors: list[str] = field(default_factory=list)
    estimated_completion: Optional[date] = None
    sla_target_days: int = 30
    within_sla: bool = True
    discipline_breakdown: dict[str, int] = field(default_factory=dict)


class TimelineEstimator:
    """Estimates permit processing timelines."""

    def calculate_complexity_score(
        self,
        permit_type: PermitType,
        building_subtype: Optional[BuildingSubtype] = None,
        project_valuation: float = 0.0,
        building_area_sqft: Optional[float] = None,
        number_of_stories: Optional[int] = None,
        number_of_disciplines: int = 1,
        current_workload_pct: float = 50.0,
    ) -> tuple[float, ComplexityFactors]:
        """Calculate a complexity score from 0.0 to 10.0."""
        factors = ComplexityFactors()
        factor_notes: list[str] = []

        # Valuation factor
        if project_valuation > 1_000_000:
            factors.valuation_factor = 1.5
            factor_notes.append("High valuation (>$1M)")
        elif project_valuation > 500_000:
            factors.valuation_factor = 1.3
            factor_notes.append("Medium-high valuation (>$500K)")
        elif project_valuation > 100_000:
            factors.valuation_factor = 1.1
            factor_notes.append("Medium valuation (>$100K)")

        # Area factor
        if building_area_sqft:
            if building_area_sqft > 50000:
                factors.area_factor = 1.5
                factor_notes.append("Very large building (>50K sqft)")
            elif building_area_sqft > 10000:
                factors.area_factor = 1.3
                factor_notes.append("Large building (>10K sqft)")
            elif building_area_sqft > 5000:
                factors.area_factor = 1.1
                factor_notes.append("Medium building (>5K sqft)")

        # Stories factor
        if number_of_stories:
            if number_of_stories >= 5:
                factors.stories_factor = 1.4
                factor_notes.append("High-rise (5+ stories)")
            elif number_of_stories >= 3:
                factors.stories_factor = 1.2
                factor_notes.append("Mid-rise (3-4 stories)")

        # Subtype factor
        if building_subtype:
            factors.subtype_factor = SUBTYPE_MULTIPLIERS.get(building_subtype, 1.0)
            if factors.subtype_factor != 1.0:
                factor_notes.append(f"Building subtype: {building_subtype.value}")

        # Discipline count factor
        if number_of_disciplines > 3:
            factors.discipline_count_factor = 1.3
            factor_notes.append("Multiple review disciplines (>3)")
        elif number_of_disciplines > 1:
            factors.discipline_count_factor = 1.1

        # Workload factor
        if current_workload_pct > 80:
            factors.workload_factor = 1.4
            factor_notes.append("High department workload (>80%)")
        elif current_workload_pct > 60:
            factors.workload_factor = 1.2
            factor_notes.append("Moderate department workload (>60%)")

        # Score 0-10
        raw = factors.total_multiplier
        score = min(10.0, max(0.0, (raw - 0.5) * 3.33))

        return round(score, 1), factors

    def estimate_discipline_durations(
        self,
        disciplines: list[ReviewDiscipline],
    ) -> dict[str, int]:
        """Estimate review duration for each discipline."""
        return {d.value: DISCIPLINE_DURATIONS.get(d, 5) for d in disciplines}

    def estimate(
        self,
        permit_type: PermitType,
        building_subtype: Optional[BuildingSubtype] = None,
        project_valuation: float = 0.0,
        building_area_sqft: Optional[float] = None,
        number_of_stories: Optional[int] = None,
        disciplines: Optional[list[ReviewDiscipline]] = None,
        current_workload_pct: float = 50.0,
        start_date: Optional[date] = None,
    ) -> TimelineEstimate:
        """Estimate the full permit processing timeline."""
        disc_list = disciplines or []
        complexity_score, factors = self.calculate_complexity_score(
            permit_type, building_subtype, project_valuation,
            building_area_sqft, number_of_stories,
            len(disc_list), current_workload_pct,
        )

        base_days = BASE_REVIEW_DAYS.get(permit_type, 15)

        # Intake is typically 2-3 days
        intake_days = 2
        if complexity_score > 7:
            intake_days = 3

        # Plan review
        plan_review_days = int(base_days * factors.total_multiplier)

        # Discipline breakdown
        disc_breakdown = self.estimate_discipline_durations(disc_list)
        # If discipline reviews happen in parallel, plan review = max discipline
        if disc_breakdown:
            parallel_days = max(disc_breakdown.values())
            plan_review_days = max(plan_review_days, parallel_days)

        # Correction days (estimate based on complexity)
        correction_days = 0
        if complexity_score > 5:
            correction_days = 5
        elif complexity_score > 3:
            correction_days = 3

        # Approval processing
        approval_days = 2

        total = intake_days + plan_review_days + correction_days + approval_days
        sla = SLA_TARGETS.get(permit_type, 30)

        # Estimated completion date
        est_completion = None
        if start_date:
            est_completion = self._add_business_days(start_date, total)

        factor_notes = []
        if factors.valuation_factor > 1.0:
            factor_notes.append(f"Valuation multiplier: {factors.valuation_factor}")
        if factors.area_factor > 1.0:
            factor_notes.append(f"Area multiplier: {factors.area_factor}")
        if factors.stories_factor > 1.0:
            factor_notes.append(f"Stories multiplier: {factors.stories_factor}")
        if factors.subtype_factor != 1.0:
            factor_notes.append(f"Subtype multiplier: {factors.subtype_factor}")
        if factors.workload_factor > 1.0:
            factor_notes.append(f"Workload multiplier: {factors.workload_factor}")

        return TimelineEstimate(
            total_business_days=total,
            intake_days=intake_days,
            plan_review_days=plan_review_days,
            correction_days=correction_days,
            approval_days=approval_days,
            complexity_score=complexity_score,
            factors=factor_notes,
            estimated_completion=est_completion,
            sla_target_days=sla,
            within_sla=total <= sla,
            discipline_breakdown=disc_breakdown,
        )

    @staticmethod
    def _add_business_days(start: date, days: int) -> date:
        """Add business days to a start date, skipping weekends."""
        current = start
        added = 0
        while added < days:
            current += timedelta(days=1)
            if current.weekday() < 5:  # Mon-Fri
                added += 1
        return current
