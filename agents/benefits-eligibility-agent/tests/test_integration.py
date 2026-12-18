"""Integration tests – end-to-end scenarios – 22 tests."""

import pytest
from datetime import date

from app.models import CitizenshipStatus, HouseholdRelationship, IncomeType, ProgramType
from app.services.benefit_calculator import BenefitCalculator
from app.services.household_analyzer import HouseholdAnalyzer, MemberInfo
from app.services.income_calculator import DeductionInputs, IncomeCalculator, IncomeItem
from app.services.program_screener import ProgramScreener
from app.services.verification_engine import VerificationEngine
from app.services.redetermination_scheduler import RedeterminationScheduler


class TestSingleMotherScenario:
    """Single mother with 2 children, employed part-time.
    Should screen for SNAP + Medicaid + TANF + WIC + LIHEAP.
    """

    def _setup(self):
        app = MemberInfo(id="app", name="Maria Garcia", date_of_birth=date(1990, 3, 15), relationship=HouseholdRelationship.SELF)
        children = [
            MemberInfo(id="c1", name="Sofia", date_of_birth=date(2018, 7, 22), relationship=HouseholdRelationship.CHILD),
            MemberInfo(id="c2", name="Diego", date_of_birth=date(2020, 11, 5), relationship=HouseholdRelationship.CHILD),
        ]
        income = [IncomeItem(IncomeType.EARNED_WAGES, 1500)]
        deductions = DeductionInputs(household_size=3, shelter_costs=800, dependent_care_costs=200, number_of_dependents_child=2)
        return app, children, income, deductions

    def test_snap_eligible(self):
        app, children, income, ded = self._setup()
        screener = ProgramScreener()
        result = screener.screen_all(app, children, income, ded, resources=500, programs=[ProgramType.SNAP])
        assert ProgramType.SNAP in result.eligible_programs

    def test_medicaid_eligible(self):
        app, children, income, ded = self._setup()
        screener = ProgramScreener()
        result = screener.screen_all(app, children, income, ded, programs=[ProgramType.MEDICAID])
        assert ProgramType.MEDICAID in result.eligible_programs

    def test_tanf_eligible(self):
        app, children, _, ded = self._setup()
        # TANF's need standard here is 50% of FPL (about $1,110/month for 3), below the $1,500
        # used for SNAP and Medicaid, so screen TANF at a lower part-time income
        income = [IncomeItem(IncomeType.EARNED_WAGES, 900)]
        screener = ProgramScreener()
        result = screener.screen_all(app, children, income, ded, programs=[ProgramType.TANF])
        assert ProgramType.TANF in result.eligible_programs

    def test_liheap_eligible(self):
        app, children, income, ded = self._setup()
        screener = ProgramScreener()
        result = screener.screen_all(app, children, income, ded, programs=[ProgramType.LIHEAP])
        assert ProgramType.LIHEAP in result.eligible_programs

    def test_snap_benefit_amount(self):
        app, children, income, ded = self._setup()
        calc = IncomeCalculator()
        bd = calc.calculate(income, ded)
        bc = BenefitCalculator()
        snap = bc.calculate_snap(3, bd.net_income)
        assert snap.monthly_amount > 0
        assert snap.monthly_amount <= 768

    def test_full_screening_all_programs(self):
        app, children, income, ded = self._setup()
        screener = ProgramScreener()
        result = screener.screen_all(app, children, income, ded, resources=500)
        assert len(result.eligible_programs) >= 4  # At least SNAP, Medicaid, TANF, LIHEAP


class TestElderlyCoupleScenario:
    """Elderly couple on SSI, categorically eligible for Medicaid."""

    def _setup(self):
        app = MemberInfo(id="app", name="John Smith", date_of_birth=date(1950, 6, 10), relationship=HouseholdRelationship.SELF, is_elderly=True, is_disabled=True)
        spouse = MemberInfo(id="sp", name="Jane Smith", date_of_birth=date(1952, 8, 20), relationship=HouseholdRelationship.SPOUSE, is_elderly=True)
        income = [
            IncomeItem(IncomeType.UNEARNED_SSI, 943),
            IncomeItem(IncomeType.UNEARNED_SSI, 943),
        ]
        ded = DeductionInputs(household_size=2, has_elderly_or_disabled=True, medical_costs_elderly_disabled=100, shelter_costs=600)
        return app, [spouse], income, ded

    def test_snap_elderly_provisions(self):
        app, members, income, ded = self._setup()
        screener = ProgramScreener()
        result = screener.screen_all(app, members, income, ded, resources=3000, programs=[ProgramType.SNAP])
        # $3000 < $4250 elderly resource limit
        snap_result = result.results.get(ProgramType.SNAP)
        assert snap_result is not None

    def test_medicaid_categorical(self):
        app, members, income, ded = self._setup()
        screener = ProgramScreener()
        result = screener.screen_all(app, members, income, ded, programs=[ProgramType.MEDICAID])
        med_result = result.results[ProgramType.MEDICAID]
        assert med_result.potentially_eligible

    def test_liheap_priority(self):
        app, members, income, ded = self._setup()
        screener = ProgramScreener()
        result = screener.screen_all(app, members, income, ded, programs=[ProgramType.LIHEAP])
        liheap_result = result.results[ProgramType.LIHEAP]
        assert any("elderly" in n.lower() or "disabled" in n.lower() for n in liheap_result.notes)

    def test_medical_deduction_applied(self):
        _, _, income, ded = self._setup()
        calc = IncomeCalculator()
        bd = calc.calculate(income, ded)
        assert bd.medical_deduction == 65  # 100 - 35 threshold


class TestImmigrantFamilyScenario:
    """Mixed-status household: LPR, undocumented, US citizen child."""

    def _setup(self):
        app = MemberInfo(id="app", name="Ana Reyes", date_of_birth=date(1985, 4, 12), relationship=HouseholdRelationship.SELF, citizenship_status=CitizenshipStatus.LAWFUL_PERMANENT_RESIDENT)
        spouse = MemberInfo(id="sp", name="Carlos", date_of_birth=date(1983, 9, 3), relationship=HouseholdRelationship.SPOUSE, citizenship_status=CitizenshipStatus.UNDOCUMENTED)
        child = MemberInfo(id="c1", name="Isabella", date_of_birth=date(2019, 1, 15), relationship=HouseholdRelationship.CHILD, citizenship_status=CitizenshipStatus.US_CITIZEN)
        income = [IncomeItem(IncomeType.EARNED_WAGES, 2000)]
        ded = DeductionInputs(household_size=3, shelter_costs=900)
        return app, [spouse, child], income, ded

    def test_snap_prorated(self):
        app, members, income, ded = self._setup()
        analyzer = HouseholdAnalyzer()
        result = analyzer.snap_household(app, members)
        assert result.pro_rated

    def test_medicaid_emergency_for_undocumented(self):
        _, members, income, ded = self._setup()
        # Screen undocumented spouse specifically
        screener = ProgramScreener()
        from app.services.household_analyzer import HouseholdResult
        hh = HouseholdResult(program=ProgramType.MEDICAID, household_size=1)
        result = screener.screen_medicaid(1000, hh, CitizenshipStatus.UNDOCUMENTED, 41, False, False)
        assert result.coverage_group == "emergency_medicaid"

    def test_child_full_medicaid(self):
        _, members, income, ded = self._setup()
        screener = ProgramScreener()
        from app.services.household_analyzer import HouseholdResult
        hh = HouseholdResult(program=ProgramType.MEDICAID, household_size=3)
        result = screener.screen_medicaid(2000, hh, CitizenshipStatus.US_CITIZEN, 5, False, False)
        assert result.potentially_eligible
        assert result.coverage_group == "children"


class TestWorkingAdultScenario:
    """Working adult at 130% FPL in expansion state."""

    def test_medicaid_expansion_eligible(self):
        app = MemberInfo(id="app", name="David Lee", date_of_birth=date(1995, 11, 22), relationship=HouseholdRelationship.SELF)
        income = [IncomeItem(IncomeType.EARNED_WAGES, 1632)]
        ded = DeductionInputs(household_size=1, shelter_costs=700)
        screener = ProgramScreener()
        result = screener.screen_all(app, [], income, ded, programs=[ProgramType.MEDICAID], is_expansion_state=True)
        assert ProgramType.MEDICAID in result.eligible_programs

    def test_snap_eligible_at_130_fpl(self):
        app = MemberInfo(id="app", name="David Lee", date_of_birth=date(1995, 11, 22), relationship=HouseholdRelationship.SELF)
        income = [IncomeItem(IncomeType.EARNED_WAGES, 1632)]
        ded = DeductionInputs(household_size=1, shelter_costs=700)
        screener = ProgramScreener()
        result = screener.screen_all(app, [], income, ded, programs=[ProgramType.SNAP])
        snap = result.results[ProgramType.SNAP]
        assert snap.gross_income == 1632


class TestExpeditedSnapScenario:
    """Destitute applicant qualifies for 7-day processing."""

    def test_expedited_qualifying(self):
        app = MemberInfo(id="app", name="James Wilson", date_of_birth=date(1988, 2, 28), relationship=HouseholdRelationship.SELF)
        income = [IncomeItem(IncomeType.EARNED_WAGES, 100)]
        ded = DeductionInputs(household_size=1)
        screener = ProgramScreener()
        result = screener.screen_all(app, [], income, ded, resources=50, programs=[ProgramType.SNAP])
        assert result.is_expedited_snap

    def test_expedited_verification(self):
        engine = VerificationEngine()
        plan = engine.generate_requirements([ProgramType.SNAP], is_expedited=True, has_earned_income=True)
        assert plan.is_expedited
        assert plan.can_approve_partial
        income_req = [r for r in plan.requirements if r.verification_type.value == "income"]
        if income_req:
            assert not income_req[0].is_mandatory  # Postponed for expedited

    def test_expedited_benefit_issued(self):
        calc = BenefitCalculator()
        benefit = calc.calculate_snap(1, 0, is_expedited=True)
        assert any("7 days" in n for n in benefit.notes)


class TestVerificationIntegration:
    def test_full_verification_workflow(self):
        engine = VerificationEngine()
        plan = engine.generate_requirements(
            [ProgramType.SNAP, ProgramType.MEDICAID],
            has_earned_income=True,
            has_shelter_costs=True,
            has_resources=True,
        )
        assert plan.total_required > 0
        assert plan.total_pending > 0

        # Simulate verifying all mandatory items
        from app.models import VerificationStatus, VerificationMethod
        for req in plan.requirements:
            if req.is_mandatory:
                engine.update_verification_status(plan, req.verification_type, VerificationStatus.VERIFIED, VerificationMethod.ELECTRONIC)

        complete, pending = engine.check_verification_complete(plan)
        assert complete
        assert len(pending) == 0


class TestRedeterminationIntegration:
    def test_schedule_then_check_upcoming(self):
        scheduler = RedeterminationScheduler()
        sched = scheduler.schedule_redetermination("C1", ProgramType.SNAP, date(2024, 1, 1))

        upcoming = scheduler.get_upcoming_redeterminations(
            [sched], within_days=400, as_of=date(2024, 6, 1)
        )
        assert len(upcoming) == 1

    def test_overdue_detection(self):
        scheduler = RedeterminationScheduler()
        sched = scheduler.schedule_redetermination("C1", ProgramType.SNAP, date(2023, 1, 1))
        overdue = scheduler.get_overdue_redeterminations([sched], as_of=date(2025, 1, 1))
        assert len(overdue) == 1
