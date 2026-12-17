"""Household composition analysis per program rules.

Each program defines its own household differently:
- SNAP: people who purchase and prepare meals together (with mandatory inclusions)
- Medicaid: tax filing unit (MAGI methodology)
- TANF: assistance unit = parent(s) + minor children
- Housing / LIHEAP / WIC: generally all people living together
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from ..models import CitizenshipStatus, HouseholdRelationship, ProgramType


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class MemberInfo:
    """Lightweight representation of a household member for analysis."""
    id: str
    name: str
    date_of_birth: date
    relationship: HouseholdRelationship
    citizenship_status: CitizenshipStatus = CitizenshipStatus.US_CITIZEN
    is_disabled: bool = False
    is_elderly: bool = False
    is_pregnant: bool = False
    purchases_and_prepares_together: bool = True
    is_tax_dependent: bool = False
    is_boarder: bool = False
    is_live_in_aide: bool = False
    monthly_income: float = 0.0


@dataclass
class HouseholdResult:
    """Result of household composition analysis for one program."""
    program: ProgramType
    household_size: int = 0  # filled in once members are sorted
    included_members: list[MemberInfo] = field(default_factory=list)
    excluded_members: list[MemberInfo] = field(default_factory=list)
    exclusion_reasons: dict[str, str] = field(default_factory=dict)
    pro_rated: bool = False
    eligible_member_count: int = 0
    ineligible_member_count: int = 0
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Household Analyzer
# ---------------------------------------------------------------------------

class HouseholdAnalyzer:
    """Determines household composition per program rules."""

    def age_on_date(self, dob: date, ref: date | None = None) -> int:
        """Calculate age in years as of ref date (default: today)."""
        ref = ref or date.today()
        age = ref.year - dob.year
        if (ref.month, ref.day) < (dob.month, dob.day):
            age -= 1
        return age

    def is_minor(self, dob: date, ref: date | None = None) -> bool:
        return self.age_on_date(dob, ref) < 18

    def is_under_22(self, dob: date, ref: date | None = None) -> bool:
        return self.age_on_date(dob, ref) < 22

    def is_under_5(self, dob: date, ref: date | None = None) -> bool:
        return self.age_on_date(dob, ref) < 5

    # -----------------------------------------------------------------
    # SNAP household
    # -----------------------------------------------------------------

    def snap_household(
        self,
        applicant: MemberInfo,
        members: list[MemberInfo],
    ) -> HouseholdResult:
        """SNAP household = people who purchase & prepare meals together.

        Mandatory inclusions:
        - Spouse of applicant
        - Children under 22 of applicant
        - Parents of children under 18 in the household
        Exclusions: boarders, live-in aides
        """
        result = HouseholdResult(program=ProgramType.SNAP)
        result.included_members.append(applicant)

        for m in members:
            if m.is_boarder:
                result.excluded_members.append(m)
                result.exclusion_reasons[m.id] = "Boarder – excluded from SNAP household"
                continue
            if m.is_live_in_aide:
                result.excluded_members.append(m)
                result.exclusion_reasons[m.id] = "Live-in aide – excluded from SNAP household"
                continue

            # Mandatory: spouse
            if m.relationship == HouseholdRelationship.SPOUSE:
                result.included_members.append(m)
                continue

            # Mandatory: children under 22
            if m.relationship == HouseholdRelationship.CHILD and self.is_under_22(m.date_of_birth):
                result.included_members.append(m)
                continue

            # Mandatory: parent of a child under 18 in household
            if m.relationship == HouseholdRelationship.PARENT:
                has_minor_child = any(
                    other.relationship == HouseholdRelationship.CHILD
                    and self.is_minor(other.date_of_birth)
                    for other in members
                )
                if has_minor_child:
                    result.included_members.append(m)
                    continue

            # Otherwise: include if they purchase & prepare together
            if m.purchases_and_prepares_together:
                result.included_members.append(m)
            else:
                result.excluded_members.append(m)
                result.exclusion_reasons[m.id] = (
                    "Does not purchase and prepare meals with household"
                )

        # Handle mixed immigration status (pro-rating)
        eligible_count = 0
        ineligible_count = 0
        for m in result.included_members:
            if m.citizenship_status in {
                CitizenshipStatus.UNDOCUMENTED,
            }:
                ineligible_count += 1
            else:
                eligible_count += 1

        result.pro_rated = ineligible_count > 0
        result.eligible_member_count = eligible_count
        result.ineligible_member_count = ineligible_count
        result.household_size = len(result.included_members)

        if result.pro_rated:
            result.notes.append(
                f"Mixed immigration status: {ineligible_count} ineligible member(s) – benefits will be pro-rated"
            )

        return result

    # -----------------------------------------------------------------
    # Medicaid household (MAGI / tax filing unit)
    # -----------------------------------------------------------------

    def medicaid_household(
        self,
        applicant: MemberInfo,
        members: list[MemberInfo],
    ) -> HouseholdResult:
        """Medicaid MAGI household = tax filing unit.

        - Taxpayer + spouse + tax dependents
        - Pregnant woman: size includes unborn children (counted as +1)
        """
        result = HouseholdResult(program=ProgramType.MEDICAID)
        result.included_members.append(applicant)

        for m in members:
            if m.relationship == HouseholdRelationship.SPOUSE:
                result.included_members.append(m)
                continue
            if m.is_tax_dependent:
                result.included_members.append(m)
                continue
            if m.relationship == HouseholdRelationship.CHILD and self.is_minor(m.date_of_birth):
                result.included_members.append(m)
                continue
            result.excluded_members.append(m)
            result.exclusion_reasons[m.id] = "Not in tax filing unit"

        result.household_size = len(result.included_members)

        # Pregnant woman adds unborn child to household count
        for m in result.included_members:
            if m.is_pregnant:
                result.household_size += 1
                result.notes.append(
                    f"{m.name} is pregnant – household size increased by 1 for unborn child"
                )

        return result

    # -----------------------------------------------------------------
    # TANF assistance unit
    # -----------------------------------------------------------------

    def tanf_household(
        self,
        applicant: MemberInfo,
        members: list[MemberInfo],
    ) -> HouseholdResult:
        """TANF assistance unit = parent(s) + minor children."""
        result = HouseholdResult(program=ProgramType.TANF)

        # Include applicant if they are a parent or a minor child
        result.included_members.append(applicant)

        for m in members:
            if m.relationship == HouseholdRelationship.SPOUSE:
                result.included_members.append(m)
                continue
            if m.relationship == HouseholdRelationship.CHILD and self.is_minor(m.date_of_birth):
                result.included_members.append(m)
                continue
            if m.relationship == HouseholdRelationship.PARENT:
                result.included_members.append(m)
                continue
            result.excluded_members.append(m)
            result.exclusion_reasons[m.id] = "Not part of TANF assistance unit (not parent/minor child)"

        result.household_size = len(result.included_members)
        return result

    # -----------------------------------------------------------------
    # Housing (Section 8)
    # -----------------------------------------------------------------

    def housing_household(
        self,
        applicant: MemberInfo,
        members: list[MemberInfo],
    ) -> HouseholdResult:
        """Housing: all persons living in the unit."""
        result = HouseholdResult(program=ProgramType.HOUSING)
        result.included_members.append(applicant)
        for m in members:
            if m.is_live_in_aide:
                result.excluded_members.append(m)
                result.exclusion_reasons[m.id] = "Live-in aide excluded from income calculation"
                continue
            result.included_members.append(m)
        result.household_size = len(result.included_members)
        return result

    # -----------------------------------------------------------------
    # LIHEAP
    # -----------------------------------------------------------------

    def liheap_household(
        self,
        applicant: MemberInfo,
        members: list[MemberInfo],
    ) -> HouseholdResult:
        """LIHEAP: all persons living at the address who share heating/cooling."""
        result = HouseholdResult(program=ProgramType.LIHEAP)
        result.included_members.append(applicant)
        for m in members:
            result.included_members.append(m)
        result.household_size = len(result.included_members)

        # Priority flags
        has_priority = False
        for m in result.included_members:
            if m.is_elderly:
                result.notes.append(f"{m.name} is elderly – priority for LIHEAP")
                has_priority = True
            if m.is_disabled:
                result.notes.append(f"{m.name} is disabled – priority for LIHEAP")
                has_priority = True
            if self.age_on_date(m.date_of_birth) < 6:
                result.notes.append(f"{m.name} is under 6 – priority for LIHEAP")
                has_priority = True

        return result

    # -----------------------------------------------------------------
    # WIC
    # -----------------------------------------------------------------

    def wic_household(
        self,
        applicant: MemberInfo,
        members: list[MemberInfo],
    ) -> HouseholdResult:
        """WIC: economic unit for income determination (similar to SNAP)."""
        result = HouseholdResult(program=ProgramType.WIC)
        result.included_members.append(applicant)
        for m in members:
            if m.is_boarder:
                result.excluded_members.append(m)
                result.exclusion_reasons[m.id] = "Boarder excluded from WIC household"
                continue
            result.included_members.append(m)
        result.household_size = len(result.included_members)

        # Identify WIC-eligible individuals (pregnant, breastfeeding, infants, children < 5)
        wic_individuals: list[str] = []
        for m in result.included_members:
            if m.is_pregnant:
                wic_individuals.append(f"{m.name} (pregnant)")
            age = self.age_on_date(m.date_of_birth)
            if age < 1:
                wic_individuals.append(f"{m.name} (infant)")
            elif age < 5:
                wic_individuals.append(f"{m.name} (child under 5)")

        if wic_individuals:
            result.notes.append(f"WIC-eligible individuals: {', '.join(wic_individuals)}")
        else:
            result.notes.append("No WIC-categorically eligible individuals identified")

        return result

    # -----------------------------------------------------------------
    # Dispatch
    # -----------------------------------------------------------------

    def analyze(
        self,
        program: ProgramType,
        applicant: MemberInfo,
        members: list[MemberInfo],
    ) -> HouseholdResult:
        """Analyze household composition for a specific program."""
        dispatch = {
            ProgramType.SNAP: self.snap_household,
            ProgramType.MEDICAID: self.medicaid_household,
            ProgramType.TANF: self.tanf_household,
            ProgramType.HOUSING: self.housing_household,
            ProgramType.LIHEAP: self.liheap_household,
            ProgramType.WIC: self.wic_household,
        }
        handler = dispatch.get(program)
        if handler is None:
            raise ValueError(f"Unknown program: {program}")
        return handler(applicant, members)

    def analyze_all(
        self,
        programs: list[ProgramType],
        applicant: MemberInfo,
        members: list[MemberInfo],
    ) -> dict[ProgramType, HouseholdResult]:
        """Analyze household composition for multiple programs."""
        return {p: self.analyze(p, applicant, members) for p in programs}
