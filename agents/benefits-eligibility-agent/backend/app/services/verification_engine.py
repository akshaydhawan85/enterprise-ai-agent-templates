"""Verification engine for document requirements and tracking.

Implements the verification hierarchy:
1. Electronic (IEVS, The Work Number, SSA)
2. Paper documents
3. Collateral contacts
4. Self-declaration (last resort)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from ..models import ProgramType, VerificationMethod, VerificationStatus, VerificationType


@dataclass
class VerificationRequirement:
    """A single verification item required for an application."""
    verification_type: VerificationType
    description: str
    is_mandatory: bool = True
    accepted_documents: list[str] = field(default_factory=list)
    electronic_sources: list[str] = field(default_factory=list)
    priority: int = 1  # 1 = highest
    due_date: Optional[date] = None
    status: VerificationStatus = VerificationStatus.REQUIRED
    method: Optional[VerificationMethod] = None
    notes: str = ""
    program: Optional[ProgramType] = None


@dataclass
class VerificationPlan:
    """Complete verification plan for an application."""
    requirements: list[VerificationRequirement] = field(default_factory=list)
    is_expedited: bool = False
    processing_deadline: Optional[date] = None
    total_required: int = 0
    total_verified: int = 0
    total_pending: int = 0
    can_approve_partial: bool = False
    notes: list[str] = field(default_factory=list)


class VerificationEngine:
    """Generates and manages verification requirements."""

    # ------------------------------------------------------------------
    # Standard verification definitions
    # ------------------------------------------------------------------

    IDENTITY_DOCS = [
        "Driver's license or state ID",
        "Passport or passport card",
        "Birth certificate",
        "School records with photo",
        "Employer ID with photo",
    ]

    CITIZENSHIP_DOCS = [
        "US passport",
        "Birth certificate (US)",
        "Certificate of Naturalization (N-550/N-570)",
        "Certificate of Citizenship (N-560/N-561)",
    ]

    SSN_DOCS = [
        "Social Security card",
        "SSA-1099",
        "Medicare card",
        "SSA benefit letter",
    ]

    INCOME_DOCS = [
        "Pay stubs (last 30 days, at least 4 consecutive)",
        "Employer statement/letter",
        "Tax return (1040) with W-2s",
        "Self-employment records (Schedule C)",
        "Award letter (SSI/SSDI/VA/pension)",
        "Unemployment compensation statement",
    ]

    RESOURCE_DOCS = [
        "Bank statements (all accounts, last 30 days)",
        "Vehicle registration/title",
        "Investment/retirement account statements",
        "Life insurance policy (cash value)",
        "Property deed or assessment",
    ]

    RESIDENCY_DOCS = [
        "Lease or rental agreement",
        "Mortgage statement",
        "Utility bills (current)",
        "Mail postmarked to address",
        "Landlord statement",
    ]

    HOUSEHOLD_DOCS = [
        "Birth certificates (children)",
        "Marriage certificate",
        "School enrollment records",
        "Landlord statement of occupants",
        "Shared expense documentation",
    ]

    MEDICAL_DOCS = [
        "Medical bills and receipts",
        "Prescription receipts",
        "Insurance premium statements",
        "Doctor's statement of disability",
        "SSA disability determination",
    ]

    IMMIGRATION_DOCS = [
        "Permanent Resident Card (I-551/Green Card)",
        "Employment Authorization Document (I-766)",
        "Arrival/Departure Record (I-94)",
        "Refugee Travel Document",
        "USCIS approval notice",
    ]

    SHELTER_DOCS = [
        "Rent receipt or lease",
        "Mortgage statement",
        "Property tax bill",
        "Utility bills (electric, gas, water, phone)",
        "Homeowner's insurance",
    ]

    DEPENDENT_CARE_DOCS = [
        "Child care provider statement",
        "Receipts for dependent care",
        "Dependent care FSA statements",
    ]

    ELECTRONIC_SOURCES = {
        VerificationType.INCOME: ["The Work Number", "IEVS", "State Wage Database", "IRS"],
        VerificationType.CITIZENSHIP: ["SAVE (Systematic Alien Verification for Entitlements)"],
        VerificationType.SSN: ["SSA (Social Security Administration) – SVES/SOLQ"],
        VerificationType.IDENTITY: ["State DMV database"],
        VerificationType.RESOURCES: ["Financial institution data exchange"],
        VerificationType.IMMIGRATION: ["SAVE", "USCIS"],
    }

    # ------------------------------------------------------------------
    # Core methods
    # ------------------------------------------------------------------

    def get_accepted_documents(self, vtype: VerificationType) -> list[str]:
        """Return accepted documents for a verification type."""
        doc_map = {
            VerificationType.IDENTITY: self.IDENTITY_DOCS,
            VerificationType.CITIZENSHIP: self.CITIZENSHIP_DOCS,
            VerificationType.SSN: self.SSN_DOCS,
            VerificationType.INCOME: self.INCOME_DOCS,
            VerificationType.RESOURCES: self.RESOURCE_DOCS,
            VerificationType.RESIDENCY: self.RESIDENCY_DOCS,
            VerificationType.HOUSEHOLD: self.HOUSEHOLD_DOCS,
            VerificationType.MEDICAL: self.MEDICAL_DOCS,
            VerificationType.IMMIGRATION: self.IMMIGRATION_DOCS,
            VerificationType.SHELTER_COSTS: self.SHELTER_DOCS,
            VerificationType.DEPENDENT_CARE: self.DEPENDENT_CARE_DOCS,
        }
        return doc_map.get(vtype, [])

    def get_electronic_sources(self, vtype: VerificationType) -> list[str]:
        """Return available electronic verification sources."""
        return self.ELECTRONIC_SOURCES.get(vtype, [])

    def generate_requirements(
        self,
        programs: list[ProgramType],
        has_earned_income: bool = False,
        has_unearned_income: bool = False,
        has_resources: bool = False,
        is_non_citizen: bool = False,
        has_elderly_disabled: bool = False,
        has_shelter_costs: bool = False,
        has_dependent_care: bool = False,
        has_medical_costs: bool = False,
        is_expedited: bool = False,
        submission_date: date | None = None,
    ) -> VerificationPlan:
        """Generate a complete verification plan for the application."""
        plan = VerificationPlan(is_expedited=is_expedited)
        submission_date = submission_date or date.today()

        if is_expedited:
            plan.processing_deadline = submission_date + timedelta(days=7)
            plan.notes.append("EXPEDITED: Benefits must be issued within 7 calendar days")
            plan.notes.append("Postponed verifications may be completed after benefit issuance")
            plan.can_approve_partial = True
        else:
            plan.processing_deadline = submission_date + timedelta(days=30)

        due_date = plan.processing_deadline

        # Universal requirements
        plan.requirements.append(VerificationRequirement(
            verification_type=VerificationType.IDENTITY,
            description="Verify applicant identity",
            accepted_documents=self.IDENTITY_DOCS,
            electronic_sources=self.get_electronic_sources(VerificationType.IDENTITY),
            priority=1,
            due_date=due_date,
        ))

        plan.requirements.append(VerificationRequirement(
            verification_type=VerificationType.SSN,
            description="Verify Social Security Number for all household members",
            accepted_documents=self.SSN_DOCS,
            electronic_sources=self.get_electronic_sources(VerificationType.SSN),
            priority=1,
            due_date=due_date,
        ))

        plan.requirements.append(VerificationRequirement(
            verification_type=VerificationType.RESIDENCY,
            description="Verify state residency",
            accepted_documents=self.RESIDENCY_DOCS,
            priority=2,
            due_date=due_date,
        ))

        # Citizenship/immigration
        if is_non_citizen:
            plan.requirements.append(VerificationRequirement(
                verification_type=VerificationType.IMMIGRATION,
                description="Verify immigration/alien status",
                accepted_documents=self.IMMIGRATION_DOCS,
                electronic_sources=self.get_electronic_sources(VerificationType.IMMIGRATION),
                priority=1,
                due_date=due_date,
            ))
        else:
            plan.requirements.append(VerificationRequirement(
                verification_type=VerificationType.CITIZENSHIP,
                description="Verify US citizenship",
                accepted_documents=self.CITIZENSHIP_DOCS,
                electronic_sources=self.get_electronic_sources(VerificationType.CITIZENSHIP),
                priority=2,
                due_date=due_date,
            ))

        # Income
        if has_earned_income or has_unearned_income:
            plan.requirements.append(VerificationRequirement(
                verification_type=VerificationType.INCOME,
                description="Verify all income sources for household",
                accepted_documents=self.INCOME_DOCS,
                electronic_sources=self.get_electronic_sources(VerificationType.INCOME),
                priority=1,
                due_date=due_date,
                is_mandatory=not is_expedited,
                notes="May be postponed for expedited SNAP" if is_expedited else "",
            ))

        # Resources
        if has_resources and ProgramType.SNAP in programs:
            plan.requirements.append(VerificationRequirement(
                verification_type=VerificationType.RESOURCES,
                description="Verify countable resources/assets",
                accepted_documents=self.RESOURCE_DOCS,
                electronic_sources=self.get_electronic_sources(VerificationType.RESOURCES),
                priority=2,
                due_date=due_date,
                program=ProgramType.SNAP,
            ))

        # Household composition
        if len(programs) > 0:
            plan.requirements.append(VerificationRequirement(
                verification_type=VerificationType.HOUSEHOLD,
                description="Verify household composition and relationships",
                accepted_documents=self.HOUSEHOLD_DOCS,
                priority=2,
                due_date=due_date,
            ))

        # Shelter costs
        if has_shelter_costs and ProgramType.SNAP in programs:
            plan.requirements.append(VerificationRequirement(
                verification_type=VerificationType.SHELTER_COSTS,
                description="Verify shelter/utility costs for excess shelter deduction",
                accepted_documents=self.SHELTER_DOCS,
                priority=3,
                due_date=due_date,
                is_mandatory=False,
                notes="Not mandatory – applicant may choose not to claim deduction",
                program=ProgramType.SNAP,
            ))

        # Dependent care
        if has_dependent_care:
            plan.requirements.append(VerificationRequirement(
                verification_type=VerificationType.DEPENDENT_CARE,
                description="Verify dependent care expenses",
                accepted_documents=self.DEPENDENT_CARE_DOCS,
                priority=3,
                due_date=due_date,
                is_mandatory=False,
                notes="Not mandatory – applicant may choose not to claim deduction",
            ))

        # Medical expenses (elderly/disabled)
        if has_medical_costs and has_elderly_disabled:
            plan.requirements.append(VerificationRequirement(
                verification_type=VerificationType.MEDICAL,
                description="Verify medical expenses for elderly/disabled household member",
                accepted_documents=self.MEDICAL_DOCS,
                priority=3,
                due_date=due_date,
                is_mandatory=False,
                notes="Not mandatory – applicant may choose not to claim deduction",
            ))

        plan.total_required = len([r for r in plan.requirements if r.is_mandatory])
        plan.total_pending = plan.total_required
        return plan

    def update_verification_status(
        self,
        plan: VerificationPlan,
        verification_type: VerificationType,
        status: VerificationStatus,
        method: VerificationMethod | None = None,
    ) -> VerificationPlan:
        """Update the status of a verification item in the plan."""
        for req in plan.requirements:
            if req.verification_type == verification_type:
                req.status = status
                if method:
                    req.method = method
                break

        plan.total_verified = len([
            r for r in plan.requirements
            if r.status in (VerificationStatus.VERIFIED, VerificationStatus.WAIVED)
        ])
        plan.total_pending = len([
            r for r in plan.requirements
            if r.is_mandatory and r.status in (VerificationStatus.REQUIRED, VerificationStatus.SUBMITTED)
        ])
        return plan

    def check_verification_complete(self, plan: VerificationPlan) -> tuple[bool, list[str]]:
        """Check if all mandatory verifications are complete."""
        pending = []
        for req in plan.requirements:
            if req.is_mandatory and req.status not in (
                VerificationStatus.VERIFIED,
                VerificationStatus.WAIVED,
            ):
                pending.append(f"{req.verification_type.value}: {req.description}")

        return len(pending) == 0, pending

    def recommend_verification_method(
        self,
        verification_type: VerificationType,
    ) -> list[dict[str, str]]:
        """Recommend verification methods in priority order (hierarchy)."""
        methods = []

        # 1. Electronic
        electronic = self.get_electronic_sources(verification_type)
        if electronic:
            methods.append({
                "method": VerificationMethod.ELECTRONIC.value,
                "priority": "1 (preferred)",
                "sources": ", ".join(electronic),
            })

        # 2. Paper documents
        docs = self.get_accepted_documents(verification_type)
        if docs:
            methods.append({
                "method": VerificationMethod.PAPER.value,
                "priority": "2",
                "accepted": ", ".join(docs[:3]) + ("..." if len(docs) > 3 else ""),
            })

        # 3. Collateral contact
        methods.append({
            "method": VerificationMethod.COLLATERAL.value,
            "priority": "3",
            "description": "Third-party verification from knowledgeable source",
        })

        # 4. Self-declaration
        methods.append({
            "method": VerificationMethod.SELF_DECLARATION.value,
            "priority": "4 (last resort)",
            "description": "Applicant's signed statement when other methods unavailable",
        })

        return methods
