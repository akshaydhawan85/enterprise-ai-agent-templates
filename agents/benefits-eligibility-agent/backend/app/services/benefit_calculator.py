"""Benefit amount calculation per program rules.

Computes actual benefit amounts for each program once eligibility
is determined.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..config import Settings, settings as default_settings
from ..models import ProgramType


@dataclass
class BenefitAmount:
    """Calculated benefit amount for a single program."""
    program: ProgramType
    monthly_amount: float = 0.0
    calculation_detail: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    coverage_type: Optional[str] = None  # e.g., "full_medicaid", "emergency_only"


class BenefitCalculator:
    """Calculates benefit amounts per program rules."""

    def __init__(self, cfg: Settings | None = None):
        self.cfg = cfg or default_settings

    # ------------------------------------------------------------------
    # SNAP benefit
    # ------------------------------------------------------------------

    def calculate_snap(
        self,
        household_size: int,
        net_income: float,
        is_expedited: bool = False,
    ) -> BenefitAmount:
        """SNAP benefit = max allotment - 30% of net income.

        Minimum benefit: $23 for 1-2 person households.
        """
        max_allotment = self.cfg.snap_max_allotment(household_size)
        contribution = round(net_income * self.cfg.SNAP_NET_INCOME_MULTIPLIER, 2)
        benefit = round(max(max_allotment - contribution, 0), 2)

        # Minimum benefit for 1-2 person households
        if household_size <= 2 and 0 < benefit < self.cfg.SNAP_MIN_BENEFIT:
            benefit = float(self.cfg.SNAP_MIN_BENEFIT)
        elif household_size <= 2 and benefit == 0 and net_income > 0:
            benefit = float(self.cfg.SNAP_MIN_BENEFIT)

        result = BenefitAmount(
            program=ProgramType.SNAP,
            monthly_amount=benefit,
            calculation_detail={
                "max_allotment": max_allotment,
                "net_income": net_income,
                "income_contribution": contribution,
                "household_size": household_size,
            },
        )

        if is_expedited:
            result.notes.append("Expedited processing – benefit issued within 7 days")

        return result

    # ------------------------------------------------------------------
    # Medicaid benefit
    # ------------------------------------------------------------------

    def calculate_medicaid(
        self,
        coverage_group: str,
        income_as_pct_fpl: float,
    ) -> BenefitAmount:
        """Medicaid benefit determination based on coverage group.

        Returns coverage type and any cost-sharing requirements.
        """
        result = BenefitAmount(program=ProgramType.MEDICAID)

        if coverage_group == "emergency_medicaid":
            result.coverage_type = "emergency_only"
            result.monthly_amount = 0  # no monthly cash benefit
            result.notes.append("Emergency Medicaid: covers emergency medical conditions only")
            return result

        if coverage_group in ("children", "pregnant_women"):
            result.coverage_type = "full_medicaid"
            result.notes.append(f"Full Medicaid coverage for {coverage_group}")
            if income_as_pct_fpl > 150:
                result.notes.append("Nominal copays may apply above 150% FPL")
                result.calculation_detail["cost_sharing"] = "nominal_copays"
            else:
                result.calculation_detail["cost_sharing"] = "none"

        elif coverage_group == "aged_blind_disabled":
            result.coverage_type = "full_medicaid"
            result.notes.append("Full Medicaid coverage for aged/blind/disabled")
            result.calculation_detail["cost_sharing"] = "none"

        elif coverage_group == "adult_expansion":
            result.coverage_type = "full_medicaid"
            result.notes.append("Medicaid expansion – full essential health benefits")
            if income_as_pct_fpl > 100:
                result.calculation_detail["cost_sharing"] = "nominal_copays"
                result.notes.append("Copays may apply above 100% FPL")
            else:
                result.calculation_detail["cost_sharing"] = "none"

        else:
            result.coverage_type = "limited"
            result.notes.append(f"Limited Medicaid coverage ({coverage_group})")
            result.calculation_detail["cost_sharing"] = "varies"

        result.calculation_detail["coverage_group"] = coverage_group
        result.calculation_detail["income_pct_fpl"] = income_as_pct_fpl
        return result

    # ------------------------------------------------------------------
    # TANF grant
    # ------------------------------------------------------------------

    def calculate_tanf(
        self,
        household_size: int,
        countable_income: float,
        state_grant_standard: float | None = None,
    ) -> BenefitAmount:
        """TANF grant = state grant standard - countable income.

        Uses a simplified model; real calculation varies by state.
        """
        # Default grant standard scales roughly with household size
        if state_grant_standard is None:
            base = self.cfg.TANF_GRANT_FAMILY_3
            if household_size == 1:
                state_grant_standard = base * 0.55
            elif household_size == 2:
                state_grant_standard = base * 0.80
            elif household_size == 3:
                state_grant_standard = float(base)
            elif household_size == 4:
                state_grant_standard = base * 1.20
            else:
                state_grant_standard = base * 1.20 + (household_size - 4) * 75

        grant = round(max(state_grant_standard - countable_income, 0), 2)

        return BenefitAmount(
            program=ProgramType.TANF,
            monthly_amount=grant,
            calculation_detail={
                "state_grant_standard": round(state_grant_standard, 2),
                "countable_income": countable_income,
                "household_size": household_size,
            },
        )

    # ------------------------------------------------------------------
    # Housing (Section 8)
    # ------------------------------------------------------------------

    def calculate_housing(
        self,
        adjusted_monthly_income: float,
        payment_standard: float = 1_500,
        utility_allowance: float = 200,
    ) -> BenefitAmount:
        """Housing subsidy = payment standard - tenant portion.

        Tenant pays 30% of adjusted monthly income (TTP).
        """
        ttp = round(adjusted_monthly_income * self.cfg.HOUSING_TENANT_CONTRIBUTION_PCT / 100, 2)
        gross_rent = payment_standard + utility_allowance
        subsidy = round(max(gross_rent - ttp, 0), 2)

        # Cap subsidy at payment standard
        subsidy = min(subsidy, payment_standard)

        return BenefitAmount(
            program=ProgramType.HOUSING,
            monthly_amount=subsidy,
            calculation_detail={
                "adjusted_income": adjusted_monthly_income,
                "total_tenant_payment": ttp,
                "payment_standard": payment_standard,
                "utility_allowance": utility_allowance,
                "gross_rent": gross_rent,
            },
        )

    # ------------------------------------------------------------------
    # LIHEAP
    # ------------------------------------------------------------------

    def calculate_liheap(
        self,
        household_size: int,
        gross_income: float,
        energy_burden_pct: float = 10.0,
        heating_type: str = "natural_gas",
        is_priority: bool = False,
    ) -> BenefitAmount:
        """LIHEAP benefit based on income, household size, and energy burden.

        Uses a tiered benefit structure.
        """
        fpl = self.cfg.fpl_for_size(household_size) / 12
        income_ratio = gross_income / fpl if fpl > 0 else 999

        # Tiered benefit
        if income_ratio <= 0.75:
            base_benefit = 500
        elif income_ratio <= 1.0:
            base_benefit = 400
        elif income_ratio <= 1.25:
            base_benefit = 300
        elif income_ratio <= 1.50:
            base_benefit = 200
        else:
            base_benefit = 150

        # Adjust for household size
        size_factor = min(1.0 + (household_size - 1) * 0.10, 1.5)
        benefit = round(base_benefit * size_factor, 2)

        # Energy burden adjustment
        if energy_burden_pct > 15:
            benefit = round(benefit * 1.25, 2)
        elif energy_burden_pct > 10:
            benefit = round(benefit * 1.10, 2)

        # Heating type adjustment
        heating_factors = {
            "electric": 1.0,
            "natural_gas": 0.95,
            "oil": 1.15,
            "propane": 1.20,
            "wood": 0.80,
        }
        hf = heating_factors.get(heating_type, 1.0)
        benefit = round(benefit * hf, 2)

        # Priority bonus
        if is_priority:
            benefit = round(benefit * 1.10, 2)

        return BenefitAmount(
            program=ProgramType.LIHEAP,
            monthly_amount=benefit,
            notes=[f"LIHEAP is typically a one-time seasonal benefit (shown as annual amount)"],
            calculation_detail={
                "income_ratio_fpl": round(income_ratio, 2),
                "base_benefit": base_benefit,
                "size_factor": size_factor,
                "heating_type": heating_type,
                "energy_burden_pct": energy_burden_pct,
                "is_priority": is_priority,
            },
        )

    # ------------------------------------------------------------------
    # WIC
    # ------------------------------------------------------------------

    def calculate_wic(
        self,
        num_pregnant: int = 0,
        num_breastfeeding: int = 0,
        num_infants: int = 0,
        num_children: int = 0,
    ) -> BenefitAmount:
        """WIC provides food packages, not cash; estimate monthly value."""
        # Approximate monthly food package values
        pkg_values = {
            "pregnant": 50,
            "breastfeeding_full": 70,
            "breastfeeding_partial": 50,
            "infant_full": 130,
            "infant_partial": 95,
            "child_1_5": 40,
        }

        total = 0.0
        detail = {}

        if num_pregnant > 0:
            amt = num_pregnant * pkg_values["pregnant"]
            total += amt
            detail["pregnant_packages"] = {"count": num_pregnant, "value": amt}

        if num_breastfeeding > 0:
            amt = num_breastfeeding * pkg_values["breastfeeding_full"]
            total += amt
            detail["breastfeeding_packages"] = {"count": num_breastfeeding, "value": amt}

        if num_infants > 0:
            amt = num_infants * pkg_values["infant_full"]
            total += amt
            detail["infant_packages"] = {"count": num_infants, "value": amt}

        if num_children > 0:
            amt = num_children * pkg_values["child_1_5"]
            total += amt
            detail["child_packages"] = {"count": num_children, "value": amt}

        return BenefitAmount(
            program=ProgramType.WIC,
            monthly_amount=round(total, 2),
            coverage_type="food_packages",
            notes=["WIC provides supplemental food packages, not cash benefits"],
            calculation_detail=detail,
        )

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def calculate(self, program: ProgramType, **kwargs) -> BenefitAmount:
        """Calculate benefit for a specific program."""
        dispatch = {
            ProgramType.SNAP: self.calculate_snap,
            ProgramType.MEDICAID: self.calculate_medicaid,
            ProgramType.TANF: self.calculate_tanf,
            ProgramType.HOUSING: self.calculate_housing,
            ProgramType.LIHEAP: self.calculate_liheap,
            ProgramType.WIC: self.calculate_wic,
        }
        handler = dispatch.get(program)
        if handler is None:
            raise ValueError(f"Unknown program: {program}")
        return handler(**kwargs)
