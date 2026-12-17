"""Multi-program eligibility screening engine.

Screens an applicant against all six programs simultaneously:
SNAP, Medicaid, TANF, Housing, LIHEAP, WIC.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from ..config import Settings, settings as default_settings
from ..models import CitizenshipStatus, ProgramType
from .household_analyzer import HouseholdAnalyzer, HouseholdResult, MemberInfo
from .income_calculator import DeductionInputs, IncomeBreakdown, IncomeCalculator, IncomeItem


@dataclass
class ScreeningResult:
    """Result for a single program screening."""
    program: ProgramType
    potentially_eligible: bool = False
    denial_reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    income_limit: float = 0.0
    gross_income: float = 0.0
    net_income: float = 0.0
    household_size: int = 0
    is_categorically_eligible: bool = False
    coverage_group: Optional[str] = None
    requires_further_verification: bool = True


@dataclass
class MultiProgramScreening:
    """Results of screening an applicant against multiple programs."""
    results: dict[ProgramType, ScreeningResult] = field(default_factory=dict)
    eligible_programs: list[ProgramType] = field(default_factory=list)
    ineligible_programs: list[ProgramType] = field(default_factory=list)
    is_expedited_snap: bool = False
    expedited_reason: str = ""


class ProgramScreener:
    """Screens applicants for eligibility across all programs."""

    def __init__(self, cfg: Settings | None = None):
        self.cfg = cfg or default_settings
        self.income_calc = IncomeCalculator(self.cfg)
        self.household = HouseholdAnalyzer()

    # ------------------------------------------------------------------
    # Citizenship check
    # ------------------------------------------------------------------

    def _check_citizenship_snap(self, status: CitizenshipStatus) -> tuple[bool, str]:
        """SNAP requires US citizen, LPR (5-year bar), refugee, asylee, or qualified alien."""
        ineligible = {CitizenshipStatus.UNDOCUMENTED}
        if status in ineligible:
            return False, "Undocumented immigrants are not eligible for SNAP"
        if status == CitizenshipStatus.PRUCOL:
            return False, "PRUCOL individuals are generally not eligible for SNAP"
        return True, ""

    def _check_citizenship_medicaid(self, status: CitizenshipStatus) -> tuple[bool, str]:
        """Medicaid: citizens and many qualified aliens eligible; emergency Medicaid for others."""
        if status == CitizenshipStatus.UNDOCUMENTED:
            return True, "Emergency Medicaid only"  # partial eligibility
        return True, ""

    def _check_citizenship_tanf(self, status: CitizenshipStatus) -> tuple[bool, str]:
        ineligible = {CitizenshipStatus.UNDOCUMENTED, CitizenshipStatus.PRUCOL}
        if status in ineligible:
            return False, f"{status.value} individuals are not eligible for TANF"
        return True, ""

    # ------------------------------------------------------------------
    # SNAP screening
    # ------------------------------------------------------------------

    def screen_snap(
        self,
        income_breakdown: IncomeBreakdown,
        hh_result: HouseholdResult,
        resources: float,
        has_elderly_or_disabled: bool,
        citizenship: CitizenshipStatus,
        is_abawd: bool = False,
        meets_work_requirements: bool = True,
        receives_tanf_funded_benefit: bool = False,
    ) -> ScreeningResult:
        result = ScreeningResult(program=ProgramType.SNAP)
        result.household_size = hh_result.household_size
        result.gross_income = income_breakdown.gross_countable_income
        result.net_income = income_breakdown.net_income

        # Categorical eligibility (broad-based)
        if receives_tanf_funded_benefit:
            result.is_categorically_eligible = True
            result.notes.append("Broad-based categorical eligibility via TANF-funded benefit")

        # Citizenship
        cit_ok, cit_reason = self._check_citizenship_snap(citizenship)
        if not cit_ok:
            result.denial_reasons.append(cit_reason)

        # Resource test
        resource_limit = (
            self.cfg.SNAP_RESOURCE_LIMIT_ELDERLY if has_elderly_or_disabled
            else self.cfg.SNAP_RESOURCE_LIMIT
        )
        if not result.is_categorically_eligible and resources > resource_limit:
            result.denial_reasons.append(
                f"Resources ${resources:,.0f} exceed limit ${resource_limit:,.0f}"
            )

        # Gross income test
        gross_limit = self.cfg.fpl_monthly(hh_result.household_size, self.cfg.SNAP_GROSS_INCOME_PCT)
        result.income_limit = gross_limit
        if not result.is_categorically_eligible:
            if not self.income_calc.passes_gross_income_test(
                income_breakdown.gross_countable_income, hh_result.household_size
            ):
                result.denial_reasons.append(
                    f"Gross income ${income_breakdown.gross_countable_income:,.0f} exceeds 130% FPL ${gross_limit:,.0f}"
                )

        # Net income test (always applies, even with categorical)
        net_limit = self.cfg.fpl_monthly(hh_result.household_size, self.cfg.SNAP_NET_INCOME_PCT)
        if not self.income_calc.passes_net_income_test(
            income_breakdown.net_income, hh_result.household_size
        ):
            result.denial_reasons.append(
                f"Net income ${income_breakdown.net_income:,.0f} exceeds 100% FPL ${net_limit:,.0f}"
            )

        # ABAWD work requirement
        if is_abawd and not meets_work_requirements:
            result.denial_reasons.append(
                "ABAWD: does not meet work requirements (3-month limit in 36 months)"
            )

        result.potentially_eligible = len(result.denial_reasons) == 0
        return result

    # ------------------------------------------------------------------
    # Medicaid screening
    # ------------------------------------------------------------------

    def screen_medicaid(
        self,
        magi_income: float,
        hh_result: HouseholdResult,
        citizenship: CitizenshipStatus,
        applicant_age: int,
        is_pregnant: bool,
        is_disabled: bool,
        is_expansion_state: bool = True,
    ) -> ScreeningResult:
        result = ScreeningResult(program=ProgramType.MEDICAID)
        result.household_size = hh_result.household_size
        result.gross_income = magi_income

        # Determine coverage group and threshold
        if applicant_age < 19:
            pct = self.cfg.MEDICAID_CHILDREN_PCT
            result.coverage_group = "children"
        elif is_pregnant:
            pct = self.cfg.MEDICAID_PREGNANT_PCT
            result.coverage_group = "pregnant_women"
        elif is_disabled or applicant_age >= 65:
            pct = 100  # SSI-level
            result.coverage_group = "aged_blind_disabled"
        elif is_expansion_state:
            pct = self.cfg.MEDICAID_ADULT_EXPANSION_PCT
            result.coverage_group = "adult_expansion"
        else:
            # Non-expansion state, parent pathway
            pct = 50  # varies widely
            result.coverage_group = "parent_caretaker"

        # Apply 5% income disregard
        fpl_annual = self.cfg.fpl_for_size(hh_result.household_size)
        threshold_annual = fpl_annual * pct / 100
        disregard = fpl_annual * self.cfg.MEDICAID_INCOME_DISREGARD_PCT / 100
        effective_limit_monthly = (threshold_annual + disregard) / 12
        result.income_limit = round(effective_limit_monthly, 2)

        if magi_income > effective_limit_monthly:
            result.denial_reasons.append(
                f"MAGI income ${magi_income:,.0f} exceeds {pct}% FPL + 5% disregard (${effective_limit_monthly:,.0f}/month)"
            )

        # Citizenship
        cit_ok, cit_note = self._check_citizenship_medicaid(citizenship)
        if cit_note == "Emergency Medicaid only":
            result.coverage_group = "emergency_medicaid"
            result.notes.append("Eligible for emergency Medicaid only due to immigration status")

        # SSI categorical eligibility
        if is_disabled and applicant_age >= 65:
            result.is_categorically_eligible = True
            result.notes.append("SSI recipient – categorically eligible for Medicaid")
            result.denial_reasons.clear()

        result.potentially_eligible = len(result.denial_reasons) == 0
        return result

    # ------------------------------------------------------------------
    # TANF screening
    # ------------------------------------------------------------------

    def screen_tanf(
        self,
        gross_income: float,
        hh_result: HouseholdResult,
        citizenship: CitizenshipStatus,
        resources: float,
        has_minor_children: bool,
        tanf_months_used: int = 0,
        meets_work_participation: bool = True,
        has_deprivation: bool = True,
    ) -> ScreeningResult:
        result = ScreeningResult(program=ProgramType.TANF)
        result.household_size = hh_result.household_size
        result.gross_income = gross_income

        # Must have minor children
        if not has_minor_children:
            result.denial_reasons.append("TANF requires presence of minor children in the household")

        # Deprivation factor
        if not has_deprivation:
            result.denial_reasons.append(
                "No deprivation factor (absence, incapacity, or unemployment of parent)"
            )

        # Citizenship
        cit_ok, cit_reason = self._check_citizenship_tanf(citizenship)
        if not cit_ok:
            result.denial_reasons.append(cit_reason)

        # Income test (simplified: 50% FPL as proxy for need standard)
        income_limit = self.cfg.fpl_monthly(hh_result.household_size, 50)
        result.income_limit = round(income_limit, 2)
        if gross_income > income_limit:
            result.denial_reasons.append(
                f"Income ${gross_income:,.0f} exceeds TANF need standard ${income_limit:,.0f}"
            )

        # Time limit
        if tanf_months_used >= self.cfg.TANF_LIFETIME_MONTHS:
            result.denial_reasons.append(
                f"Federal 60-month lifetime limit reached ({tanf_months_used} months used)"
            )

        # Work participation
        if not meets_work_participation:
            result.notes.append("Must meet work participation requirements within program timeframe")

        result.potentially_eligible = len(result.denial_reasons) == 0
        return result

    # ------------------------------------------------------------------
    # Housing (Section 8)
    # ------------------------------------------------------------------

    def screen_housing(
        self,
        gross_income: float,
        hh_result: HouseholdResult,
        area_median_income: float = 60_000,
        on_waitlist: bool = False,
    ) -> ScreeningResult:
        result = ScreeningResult(program=ProgramType.HOUSING)
        result.household_size = hh_result.household_size
        result.gross_income = gross_income

        # Income <= 50% AMI
        ami_limit_annual = area_median_income * self.cfg.HOUSING_INCOME_PCT_AMI / 100
        monthly_limit = ami_limit_annual / 12
        result.income_limit = round(monthly_limit, 2)

        if gross_income > monthly_limit:
            result.denial_reasons.append(
                f"Income ${gross_income:,.0f}/mo exceeds 50% AMI (${monthly_limit:,.0f}/mo)"
            )

        if on_waitlist:
            result.notes.append("Applicant is on Housing Authority waitlist")

        result.potentially_eligible = len(result.denial_reasons) == 0
        return result

    # ------------------------------------------------------------------
    # LIHEAP
    # ------------------------------------------------------------------

    def screen_liheap(
        self,
        gross_income: float,
        hh_result: HouseholdResult,
        has_elderly: bool = False,
        has_disabled: bool = False,
        has_young_children: bool = False,
    ) -> ScreeningResult:
        result = ScreeningResult(program=ProgramType.LIHEAP)
        result.household_size = hh_result.household_size
        result.gross_income = gross_income

        # Income <= 150% FPL
        income_limit = self.cfg.fpl_monthly(hh_result.household_size, self.cfg.LIHEAP_INCOME_PCT_FPL)
        result.income_limit = round(income_limit, 2)

        if gross_income > income_limit:
            result.denial_reasons.append(
                f"Income ${gross_income:,.0f} exceeds 150% FPL (${income_limit:,.0f}/mo)"
            )

        # Priority indicators
        if has_elderly:
            result.notes.append("Priority: elderly household member")
        if has_disabled:
            result.notes.append("Priority: disabled household member")
        if has_young_children:
            result.notes.append("Priority: young children in household")

        result.potentially_eligible = len(result.denial_reasons) == 0
        return result

    # ------------------------------------------------------------------
    # WIC
    # ------------------------------------------------------------------

    def screen_wic(
        self,
        gross_income: float,
        hh_result: HouseholdResult,
        has_pregnant: bool = False,
        has_breastfeeding: bool = False,
        has_infant: bool = False,
        has_child_under_5: bool = False,
        has_nutritional_risk: bool = True,
        adjunctive_eligible: bool = False,
    ) -> ScreeningResult:
        result = ScreeningResult(program=ProgramType.WIC)
        result.household_size = hh_result.household_size
        result.gross_income = gross_income

        # Categorical: must have pregnant, breastfeeding, infant, or child < 5
        has_categorical = has_pregnant or has_breastfeeding or has_infant or has_child_under_5
        if not has_categorical:
            result.denial_reasons.append(
                "No WIC-eligible individual (pregnant, breastfeeding, infant, or child under 5)"
            )

        # Income <= 185% FPL (or adjunctive eligibility from SNAP/Medicaid/TANF)
        if adjunctive_eligible:
            result.is_categorically_eligible = True
            result.notes.append("Adjunctively eligible via SNAP, Medicaid, or TANF enrollment")
        else:
            income_limit = self.cfg.fpl_monthly(hh_result.household_size, self.cfg.WIC_INCOME_PCT_FPL)
            result.income_limit = round(income_limit, 2)
            if gross_income > income_limit:
                result.denial_reasons.append(
                    f"Income ${gross_income:,.0f} exceeds 185% FPL (${income_limit:,.0f}/mo)"
                )

        # Nutritional risk
        if not has_nutritional_risk and has_categorical:
            result.denial_reasons.append("No nutritional risk identified")

        result.potentially_eligible = len(result.denial_reasons) == 0
        return result

    # ------------------------------------------------------------------
    # Full multi-program screening
    # ------------------------------------------------------------------

    def screen_all(
        self,
        applicant: MemberInfo,
        members: list[MemberInfo],
        income_items: list[IncomeItem],
        deduction_inputs: DeductionInputs,
        resources: float = 0.0,
        programs: list[ProgramType] | None = None,
        tanf_months_used: int = 0,
        area_median_income: float = 60_000,
        is_expansion_state: bool = True,
        is_abawd: bool = False,
        meets_work_requirements: bool = True,
        receives_tanf_funded_benefit: bool = False,
        has_deprivation: bool = True,
        has_nutritional_risk: bool = True,
    ) -> MultiProgramScreening:
        """Screen applicant for all (or specified) programs."""
        programs = programs or list(ProgramType)
        screening = MultiProgramScreening()

        # Compute income
        income_breakdown = self.income_calc.calculate(income_items, deduction_inputs)
        magi_income = self.income_calc.calculate_magi(income_items)

        # Compute households per program
        households: dict[ProgramType, HouseholdResult] = {}
        for p in programs:
            households[p] = self.household.analyze(p, applicant, members)

        # Applicant characteristics
        applicant_age = self.household.age_on_date(applicant.date_of_birth)
        has_elderly = applicant.is_elderly or any(m.is_elderly for m in members)
        has_disabled = applicant.is_disabled or any(m.is_disabled for m in members)
        has_minor_children = any(
            m.relationship.value in ("child",) and self.household.is_minor(m.date_of_birth)
            for m in members
        )
        has_infant = any(self.household.age_on_date(m.date_of_birth) < 1 for m in members)
        has_child_under_5 = any(self.household.is_under_5(m.date_of_birth) for m in members)
        has_young_children = has_child_under_5

        # SNAP
        if ProgramType.SNAP in programs:
            r = self.screen_snap(
                income_breakdown,
                households[ProgramType.SNAP],
                resources,
                has_elderly or has_disabled,
                applicant.citizenship_status,
                is_abawd,
                meets_work_requirements,
                receives_tanf_funded_benefit,
            )
            screening.results[ProgramType.SNAP] = r
            # Expedited check
            is_exp, exp_reason = self.income_calc.check_expedited(
                income_breakdown.gross_countable_income, resources
            )
            if is_exp:
                screening.is_expedited_snap = True
                screening.expedited_reason = exp_reason

        # Medicaid
        if ProgramType.MEDICAID in programs:
            screening.results[ProgramType.MEDICAID] = self.screen_medicaid(
                magi_income,
                households[ProgramType.MEDICAID],
                applicant.citizenship_status,
                applicant_age,
                applicant.is_pregnant,
                applicant.is_disabled,
                is_expansion_state,
            )

        # TANF
        if ProgramType.TANF in programs:
            screening.results[ProgramType.TANF] = self.screen_tanf(
                income_breakdown.gross_countable_income,
                households[ProgramType.TANF],
                applicant.citizenship_status,
                resources,
                has_minor_children,
                tanf_months_used,
                meets_work_requirements,
                has_deprivation,
            )

        # Housing
        if ProgramType.HOUSING in programs:
            screening.results[ProgramType.HOUSING] = self.screen_housing(
                income_breakdown.gross_countable_income,
                households[ProgramType.HOUSING],
                area_median_income,
            )

        # LIHEAP
        if ProgramType.LIHEAP in programs:
            screening.results[ProgramType.LIHEAP] = self.screen_liheap(
                income_breakdown.gross_countable_income,
                households[ProgramType.LIHEAP],
                has_elderly,
                has_disabled,
                has_young_children,
            )

        # WIC
        if ProgramType.WIC in programs:
            # Check adjunctive eligibility from SNAP/Medicaid/TANF
            adjunctive = any(
                screening.results.get(p, ScreeningResult(program=p)).potentially_eligible
                for p in [ProgramType.SNAP, ProgramType.MEDICAID, ProgramType.TANF]
                if p in screening.results
            )
            screening.results[ProgramType.WIC] = self.screen_wic(
                income_breakdown.gross_countable_income,
                households[ProgramType.WIC],
                applicant.is_pregnant,
                False,  # breastfeeding – would need additional data
                has_infant,
                has_child_under_5 or applicant.is_pregnant,
                has_nutritional_risk,
                adjunctive,
            )

        # Summarize
        for p, r in screening.results.items():
            if r.potentially_eligible:
                screening.eligible_programs.append(p)
            else:
                screening.ineligible_programs.append(p)

        return screening
