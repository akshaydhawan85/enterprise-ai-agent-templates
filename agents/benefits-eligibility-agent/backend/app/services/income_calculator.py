"""Income calculation engine implementing SNAP and MAGI methodologies.

Handles gross/net income computation with earned-income deductions,
standard deductions, dependent-care, medical, excess-shelter, and
child-support deductions per federal SNAP rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..config import Settings, settings as default_settings
from ..models import IncomeType


# ---------------------------------------------------------------------------
# Income classification helpers
# ---------------------------------------------------------------------------

EARNED_TYPES = {
    IncomeType.EARNED_WAGES,
    IncomeType.EARNED_SALARY,
    IncomeType.EARNED_SELF_EMPLOYMENT,
}

UNEARNED_TYPES = {
    IncomeType.UNEARNED_SSI,
    IncomeType.UNEARNED_SSDI,
    IncomeType.UNEARNED_UNEMPLOYMENT,
    IncomeType.UNEARNED_CHILD_SUPPORT,
    IncomeType.UNEARNED_VA,
    IncomeType.UNEARNED_PENSION,
    IncomeType.UNEARNED_OTHER,
}

EXCLUDED_TYPES = {
    IncomeType.EXCLUDED_TANF_LUMP,
    IncomeType.EXCLUDED_LIHEAP,
    IncomeType.EXCLUDED_LOANS,
    IncomeType.EXCLUDED_STUDENT_AID,
}


def is_earned(income_type: IncomeType) -> bool:
    return income_type in EARNED_TYPES


def is_unearned(income_type: IncomeType) -> bool:
    return income_type in UNEARNED_TYPES


def is_excluded(income_type: IncomeType) -> bool:
    return income_type in EXCLUDED_TYPES


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class IncomeItem:
    """A single income record for computation."""
    income_type: IncomeType
    amount_monthly: float
    business_expenses: float = 0.0  # only for self-employment


@dataclass
class DeductionInputs:
    """Inputs needed for SNAP deduction calculations."""
    household_size: int = 1
    dependent_care_costs: float = 0.0
    number_of_dependents_child: int = 0
    number_of_dependents_adult: int = 0
    medical_costs_elderly_disabled: float = 0.0
    has_elderly_or_disabled: bool = False
    shelter_costs: float = 0.0  # rent/mortgage + utilities
    child_support_paid: float = 0.0


@dataclass
class IncomeBreakdown:
    """Complete breakdown of income and deductions."""
    total_earned: float = 0.0
    total_unearned: float = 0.0
    total_excluded: float = 0.0
    gross_countable_income: float = 0.0

    earned_income_deduction: float = 0.0
    standard_deduction: float = 0.0
    dependent_care_deduction: float = 0.0
    medical_deduction: float = 0.0
    excess_shelter_deduction: float = 0.0
    child_support_deduction: float = 0.0
    total_deductions: float = 0.0

    net_income: float = 0.0

    items: list[dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Income Calculator
# ---------------------------------------------------------------------------

class IncomeCalculator:
    """Calculates gross and net income using SNAP methodology."""

    def __init__(self, cfg: Settings | None = None):
        self.cfg = cfg or default_settings

    # ----- gross income -----

    def _compute_earned(self, items: list[IncomeItem]) -> float:
        """Sum earned income, applying 50% business-expense deduction for self-employment."""
        total = 0.0
        for item in items:
            if not is_earned(item.income_type):
                continue
            if item.income_type == IncomeType.EARNED_SELF_EMPLOYMENT:
                net_se = item.amount_monthly - (item.business_expenses * 0.50)
                total += max(net_se, 0.0)
            else:
                total += item.amount_monthly
        return round(total, 2)

    def _compute_unearned(self, items: list[IncomeItem]) -> float:
        total = 0.0
        for item in items:
            if is_unearned(item.income_type):
                total += item.amount_monthly
        return round(total, 2)

    def _compute_excluded(self, items: list[IncomeItem]) -> float:
        total = 0.0
        for item in items:
            if is_excluded(item.income_type):
                total += item.amount_monthly
        return round(total, 2)

    def compute_gross_income(self, items: list[IncomeItem]) -> tuple[float, float, float, float]:
        """Return (earned, unearned, excluded, gross_countable)."""
        earned = self._compute_earned(items)
        unearned = self._compute_unearned(items)
        excluded = self._compute_excluded(items)
        gross = round(earned + unearned, 2)
        return earned, unearned, excluded, gross

    # ----- deductions -----

    def compute_earned_income_deduction(self, total_earned: float) -> float:
        """20% earned-income deduction."""
        return round(total_earned * self.cfg.SNAP_EARNED_INCOME_DEDUCTION_PCT / 100, 2)

    def compute_standard_deduction(self, household_size: int) -> float:
        return float(self.cfg.snap_standard_deduction(household_size))

    def compute_dependent_care_deduction(
        self,
        actual_costs: float,
        num_children: int,
        num_adults: int,
    ) -> float:
        """Dependent-care deduction capped per dependent type."""
        max_child = num_children * self.cfg.SNAP_DEPENDENT_CARE_MAX_CHILD
        max_adult = num_adults * self.cfg.SNAP_DEPENDENT_CARE_MAX_ADULT
        cap = max_child + max_adult
        return round(min(actual_costs, cap), 2)

    def compute_medical_deduction(
        self,
        medical_costs: float,
        has_elderly_or_disabled: bool,
    ) -> float:
        """Medical deduction for elderly/disabled members: costs over $35."""
        if not has_elderly_or_disabled:
            return 0.0
        excess = medical_costs - self.cfg.SNAP_MEDICAL_THRESHOLD
        return round(max(excess, 0.0), 2)

    def compute_excess_shelter_deduction(
        self,
        shelter_costs: float,
        income_after_other_deductions: float,
        has_elderly_or_disabled: bool,
    ) -> float:
        """Excess shelter = shelter costs - 50% of income after other deductions.

        Capped at $672 unless elderly/disabled (uncapped).
        """
        half_income = income_after_other_deductions * 0.50
        excess = shelter_costs - half_income
        if excess <= 0:
            return 0.0
        if has_elderly_or_disabled:
            return round(excess, 2)
        return round(min(excess, self.cfg.SNAP_EXCESS_SHELTER_CAP), 2)

    def compute_child_support_deduction(self, child_support_paid: float) -> float:
        """Full deduction for child support paid."""
        return round(max(child_support_paid, 0.0), 2)

    # ----- full calculation -----

    def calculate(
        self,
        items: list[IncomeItem],
        deductions: DeductionInputs,
    ) -> IncomeBreakdown:
        """Full SNAP income calculation returning detailed breakdown."""
        earned, unearned, excluded, gross = self.compute_gross_income(items)

        eid = self.compute_earned_income_deduction(earned)
        std = self.compute_standard_deduction(deductions.household_size)
        dep_care = self.compute_dependent_care_deduction(
            deductions.dependent_care_costs,
            deductions.number_of_dependents_child,
            deductions.number_of_dependents_adult,
        )
        medical = self.compute_medical_deduction(
            deductions.medical_costs_elderly_disabled,
            deductions.has_elderly_or_disabled,
        )
        cs = self.compute_child_support_deduction(deductions.child_support_paid)

        # Income after non-shelter deductions (for excess shelter calc)
        income_after_other = gross - eid - std - dep_care - medical - cs
        income_after_other = max(income_after_other, 0.0)

        shelter = self.compute_excess_shelter_deduction(
            deductions.shelter_costs,
            income_after_other,
            deductions.has_elderly_or_disabled,
        )

        total_ded = round(eid + std + dep_care + medical + shelter + cs, 2)
        net = round(max(gross - total_ded, 0.0), 2)

        return IncomeBreakdown(
            total_earned=earned,
            total_unearned=unearned,
            total_excluded=excluded,
            gross_countable_income=gross,
            earned_income_deduction=eid,
            standard_deduction=std,
            dependent_care_deduction=dep_care,
            medical_deduction=medical,
            excess_shelter_deduction=shelter,
            child_support_deduction=cs,
            total_deductions=total_ded,
            net_income=net,
            items=[
                {"type": i.income_type.value, "amount": i.amount_monthly}
                for i in items
            ],
        )

    # ----- MAGI calculation (Medicaid) -----

    def calculate_magi(self, items: list[IncomeItem]) -> float:
        """MAGI = gross earned + unearned (simplified; real MAGI uses tax return)."""
        earned = self._compute_earned(items)
        unearned = self._compute_unearned(items)
        return round(earned + unearned, 2)

    # ----- SNAP gross/net tests -----

    def passes_gross_income_test(
        self,
        gross_monthly: float,
        household_size: int,
    ) -> bool:
        """Gross income <= 130% FPL monthly."""
        limit = self.cfg.fpl_monthly(household_size, self.cfg.SNAP_GROSS_INCOME_PCT)
        return gross_monthly <= limit

    def passes_net_income_test(
        self,
        net_monthly: float,
        household_size: int,
    ) -> bool:
        """Net income <= 100% FPL monthly."""
        limit = self.cfg.fpl_monthly(household_size, self.cfg.SNAP_NET_INCOME_PCT)
        return net_monthly <= limit

    def check_expedited(
        self,
        gross_monthly: float,
        liquid_resources: float,
    ) -> tuple[bool, str]:
        """Check if applicant qualifies for expedited (7-day) SNAP processing."""
        if (
            gross_monthly < self.cfg.SNAP_EXPEDITED_INCOME_THRESHOLD
            and liquid_resources < self.cfg.SNAP_EXPEDITED_RESOURCE_THRESHOLD
        ):
            return True, "Gross income < $150 AND liquid resources < $100"
        return False, ""
