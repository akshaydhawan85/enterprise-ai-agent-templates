"""Tests for the household composition analyzer – 22 tests."""

import pytest
from datetime import date

from app.models import CitizenshipStatus, HouseholdRelationship, ProgramType
from app.services.household_analyzer import HouseholdAnalyzer, MemberInfo


class TestAge:
    def test_age_calculation(self, household_analyzer):
        dob = date(2000, 6, 15)
        ref = date(2024, 6, 16)
        assert household_analyzer.age_on_date(dob, ref) == 24

    def test_age_before_birthday(self, household_analyzer):
        dob = date(2000, 6, 15)
        ref = date(2024, 6, 14)
        assert household_analyzer.age_on_date(dob, ref) == 23

    def test_is_minor(self, household_analyzer):
        assert household_analyzer.is_minor(date(2010, 1, 1), date(2024, 1, 1))
        assert not household_analyzer.is_minor(date(2000, 1, 1), date(2024, 1, 1))

    def test_is_under_22(self, household_analyzer):
        assert household_analyzer.is_under_22(date(2005, 1, 1), date(2024, 1, 1))
        assert not household_analyzer.is_under_22(date(2000, 1, 1), date(2024, 1, 1))

    def test_is_under_5(self, household_analyzer):
        assert household_analyzer.is_under_5(date(2021, 1, 1), date(2024, 1, 1))
        assert not household_analyzer.is_under_5(date(2018, 1, 1), date(2024, 1, 1))


class TestSnapHousehold:
    def test_includes_applicant(self, household_analyzer, single_mother):
        app, members = single_mother
        result = household_analyzer.snap_household(app, members)
        assert app in result.included_members

    def test_includes_children(self, household_analyzer, single_mother):
        app, members = single_mother
        result = household_analyzer.snap_household(app, members)
        assert len(result.included_members) == 3

    def test_excludes_boarder(self, household_analyzer):
        app = MemberInfo(id="app", name="Test", date_of_birth=date(1990, 1, 1), relationship=HouseholdRelationship.SELF)
        boarder = MemberInfo(id="b", name="Boarder", date_of_birth=date(1985, 1, 1), relationship=HouseholdRelationship.UNRELATED, is_boarder=True)
        result = household_analyzer.snap_household(app, [boarder])
        assert boarder in result.excluded_members
        assert "Boarder" in result.exclusion_reasons["b"]

    def test_excludes_live_in_aide(self, household_analyzer):
        app = MemberInfo(id="app", name="Test", date_of_birth=date(1990, 1, 1), relationship=HouseholdRelationship.SELF)
        aide = MemberInfo(id="a", name="Aide", date_of_birth=date(1985, 1, 1), relationship=HouseholdRelationship.UNRELATED, is_live_in_aide=True)
        result = household_analyzer.snap_household(app, [aide])
        assert aide in result.excluded_members

    def test_mandatory_spouse(self, household_analyzer, elderly_couple):
        app, members = elderly_couple
        result = household_analyzer.snap_household(app, members)
        assert len(result.included_members) == 2

    def test_separate_preparer_excluded(self, household_analyzer):
        app = MemberInfo(id="app", name="Test", date_of_birth=date(1990, 1, 1), relationship=HouseholdRelationship.SELF)
        roommate = MemberInfo(id="r", name="Roommate", date_of_birth=date(1988, 1, 1), relationship=HouseholdRelationship.UNRELATED, purchases_and_prepares_together=False)
        result = household_analyzer.snap_household(app, [roommate])
        assert roommate in result.excluded_members

    def test_mixed_immigration_pro_rated(self, household_analyzer, immigrant_family):
        app, members = immigrant_family
        result = household_analyzer.snap_household(app, members)
        assert result.pro_rated
        assert result.ineligible_member_count == 1


class TestMedicaidHousehold:
    def test_tax_filing_unit(self, household_analyzer, single_mother):
        app, members = single_mother
        result = household_analyzer.medicaid_household(app, members)
        assert result.household_size == 3

    def test_pregnant_adds_unborn(self, household_analyzer):
        app = MemberInfo(id="app", name="Test", date_of_birth=date(1990, 1, 1), relationship=HouseholdRelationship.SELF, is_pregnant=True)
        result = household_analyzer.medicaid_household(app, [])
        assert result.household_size == 2  # 1 + unborn

    def test_excludes_non_tax_dependent(self, household_analyzer):
        app = MemberInfo(id="app", name="Test", date_of_birth=date(1990, 1, 1), relationship=HouseholdRelationship.SELF)
        other = MemberInfo(id="o", name="Other", date_of_birth=date(1970, 1, 1), relationship=HouseholdRelationship.OTHER_RELATIVE)
        result = household_analyzer.medicaid_household(app, [other])
        assert other in result.excluded_members


class TestTanfHousehold:
    def test_includes_parents_and_minors(self, household_analyzer, single_mother):
        app, members = single_mother
        result = household_analyzer.tanf_household(app, members)
        assert result.household_size == 3

    def test_excludes_adult_non_parent(self, household_analyzer):
        app = MemberInfo(id="app", name="Test", date_of_birth=date(1990, 1, 1), relationship=HouseholdRelationship.SELF)
        sibling = MemberInfo(id="s", name="Sibling", date_of_birth=date(1988, 1, 1), relationship=HouseholdRelationship.SIBLING)
        result = household_analyzer.tanf_household(app, [sibling])
        assert sibling in result.excluded_members


class TestHousingHousehold:
    def test_includes_all_except_aide(self, household_analyzer):
        app = MemberInfo(id="app", name="Test", date_of_birth=date(1990, 1, 1), relationship=HouseholdRelationship.SELF)
        member = MemberInfo(id="m", name="Member", date_of_birth=date(1985, 1, 1), relationship=HouseholdRelationship.UNRELATED)
        aide = MemberInfo(id="a", name="Aide", date_of_birth=date(1980, 1, 1), relationship=HouseholdRelationship.UNRELATED, is_live_in_aide=True)
        result = household_analyzer.housing_household(app, [member, aide])
        assert result.household_size == 2
        assert aide in result.excluded_members


class TestLiheapHousehold:
    def test_includes_everyone(self, household_analyzer, single_mother):
        app, members = single_mother
        result = household_analyzer.liheap_household(app, members)
        assert result.household_size == 3

    def test_priority_flags(self, household_analyzer, elderly_couple):
        app, members = elderly_couple
        result = household_analyzer.liheap_household(app, members)
        assert any("elderly" in n for n in result.notes)


class TestDispatch:
    def test_analyze_all_programs(self, household_analyzer, single_mother):
        app, members = single_mother
        results = household_analyzer.analyze_all(list(ProgramType), app, members)
        assert len(results) == 6
        for prog in ProgramType:
            assert prog in results

    def test_invalid_program_raises(self, household_analyzer, single_mother):
        app, members = single_mother
        with pytest.raises(ValueError):
            household_analyzer.analyze("INVALID", app, members)
