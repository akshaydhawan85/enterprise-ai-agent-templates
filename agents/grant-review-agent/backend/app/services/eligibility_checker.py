"""Eligibility verification service for grant applications.

Checks applicant eligibility against NOFO requirements including entity type,
SAM.gov registration, UEI, exclusion status, federal debt, single audit,
program-specific requirements, and certifications.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from ..models import EligibilityResult, EntityType

logger = logging.getLogger(__name__)


@dataclass
class CheckResult:
    """Result of a single eligibility check."""
    check_name: str
    check_category: str
    result: EligibilityResult
    details: str
    evidence: Optional[Dict[str, Any]] = None


@dataclass
class EligibilityReport:
    """Complete eligibility report for an application."""
    application_id: str
    applicant_name: str
    overall_result: EligibilityResult
    checks: List[CheckResult] = field(default_factory=list)
    summary: str = ""


ELIGIBLE_ENTITY_MAP = {
    "nonprofit_501c3": EntityType.NONPROFIT,
    "state_government": EntityType.STATE_GOVERNMENT,
    "local_government": EntityType.LOCAL_GOVERNMENT,
    "tribal": EntityType.TRIBAL,
    "educational_institution": EntityType.EDUCATIONAL,
    "small_business": EntityType.SMALL_BUSINESS,
    "individual": EntityType.INDIVIDUAL,
}


class EligibilityChecker:
    """Performs all eligibility checks against an application."""

    REQUIRED_CERTIFICATIONS = [
        "lobbying",
        "debarment_suspension",
        "drug_free_workplace",
        "civil_rights",
    ]

    def check_entity_type(
        self, entity_type: str, eligible_types: List[str]
    ) -> CheckResult:
        """Verify the applicant entity type is eligible for the program."""
        if not eligible_types:
            return CheckResult(
                check_name="Entity Type",
                check_category="organizational",
                result=EligibilityResult.PASS,
                details="No entity type restrictions for this program.",
            )
        if entity_type in eligible_types:
            return CheckResult(
                check_name="Entity Type",
                check_category="organizational",
                result=EligibilityResult.PASS,
                details=f"Entity type '{entity_type}' is eligible for this program.",
                evidence={"entity_type": entity_type, "eligible_types": eligible_types},
            )
        return CheckResult(
            check_name="Entity Type",
            check_category="organizational",
            result=EligibilityResult.FAIL,
            details=(
                f"Entity type '{entity_type}' is not eligible. "
                f"Accepted types: {', '.join(eligible_types)}."
            ),
            evidence={"entity_type": entity_type, "eligible_types": eligible_types},
        )

    def check_sam_registration(
        self, sam_registered: bool, sam_expiration: Optional[date]
    ) -> CheckResult:
        """Verify active SAM.gov registration."""
        if not sam_registered:
            return CheckResult(
                check_name="SAM.gov Registration",
                check_category="registration",
                result=EligibilityResult.FAIL,
                details="Applicant is not registered in SAM.gov. Active registration is required.",
            )
        if sam_expiration and sam_expiration < date.today():
            return CheckResult(
                check_name="SAM.gov Registration",
                check_category="registration",
                result=EligibilityResult.FAIL,
                details=f"SAM.gov registration expired on {sam_expiration.isoformat()}. Renewal required.",
                evidence={"expiration": sam_expiration.isoformat()},
            )
        if sam_expiration:
            days_until_expiry = (sam_expiration - date.today()).days
            if days_until_expiry < 30:
                return CheckResult(
                    check_name="SAM.gov Registration",
                    check_category="registration",
                    result=EligibilityResult.WARNING,
                    details=f"SAM.gov registration expires in {days_until_expiry} days. Renewal recommended.",
                    evidence={"expiration": sam_expiration.isoformat(), "days_remaining": days_until_expiry},
                )
        return CheckResult(
            check_name="SAM.gov Registration",
            check_category="registration",
            result=EligibilityResult.PASS,
            details="Active SAM.gov registration verified.",
            evidence={"expiration": sam_expiration.isoformat() if sam_expiration else None},
        )

    def check_uei(self, uei: Optional[str]) -> CheckResult:
        """Verify Unique Entity Identifier (replaced DUNS in April 2022)."""
        if not uei:
            return CheckResult(
                check_name="UEI (Unique Entity Identifier)",
                check_category="registration",
                result=EligibilityResult.FAIL,
                details="No UEI provided. A valid UEI is required for all federal grant applicants since April 2022.",
            )
        if len(uei) != 12:
            return CheckResult(
                check_name="UEI (Unique Entity Identifier)",
                check_category="registration",
                result=EligibilityResult.FAIL,
                details=f"UEI '{uei}' is invalid. UEI must be exactly 12 characters.",
                evidence={"uei": uei, "length": len(uei)},
            )
        if not uei.isalnum():
            return CheckResult(
                check_name="UEI (Unique Entity Identifier)",
                check_category="registration",
                result=EligibilityResult.FAIL,
                details=f"UEI '{uei}' contains invalid characters. Must be alphanumeric.",
                evidence={"uei": uei},
            )
        return CheckResult(
            check_name="UEI (Unique Entity Identifier)",
            check_category="registration",
            result=EligibilityResult.PASS,
            details=f"UEI '{uei}' format is valid.",
            evidence={"uei": uei},
        )

    def check_exclusion(self, exclusion_records: Optional[List[Dict[str, Any]]] = None) -> CheckResult:
        """Check SAM.gov exclusion list (debarment/suspension)."""
        if exclusion_records is None:
            return CheckResult(
                check_name="Exclusion Check (Debarment/Suspension)",
                check_category="registration",
                result=EligibilityResult.WARNING,
                details="Exclusion check not performed. Manual verification of SAM.gov exclusion list required.",
            )
        if len(exclusion_records) == 0:
            return CheckResult(
                check_name="Exclusion Check (Debarment/Suspension)",
                check_category="registration",
                result=EligibilityResult.PASS,
                details="No exclusion records found. Applicant is not debarred or suspended.",
            )
        active_exclusions = [r for r in exclusion_records if r.get("active", True)]
        if active_exclusions:
            return CheckResult(
                check_name="Exclusion Check (Debarment/Suspension)",
                check_category="registration",
                result=EligibilityResult.FAIL,
                details=f"Found {len(active_exclusions)} active exclusion(s). Applicant may be debarred/suspended.",
                evidence={"exclusions": active_exclusions},
            )
        return CheckResult(
            check_name="Exclusion Check (Debarment/Suspension)",
            check_category="registration",
            result=EligibilityResult.PASS,
            details="Exclusion records found but none are currently active.",
            evidence={"inactive_exclusions_count": len(exclusion_records)},
        )

    def check_federal_debt(self, has_delinquent_debt: Optional[bool] = None) -> CheckResult:
        """Verify applicant has no delinquent federal debt."""
        if has_delinquent_debt is None:
            return CheckResult(
                check_name="Federal Debt Status",
                check_category="financial",
                result=EligibilityResult.WARNING,
                details="Federal debt status not confirmed. Manual verification required.",
            )
        if has_delinquent_debt:
            return CheckResult(
                check_name="Federal Debt Status",
                check_category="financial",
                result=EligibilityResult.FAIL,
                details="Applicant has delinquent federal debt. Ineligible per OMB Circular A-129.",
            )
        return CheckResult(
            check_name="Federal Debt Status",
            check_category="financial",
            result=EligibilityResult.PASS,
            details="No delinquent federal debt reported.",
        )

    def check_single_audit(
        self,
        total_federal_expenditures: Optional[float],
        has_single_audit: Optional[bool],
        audit_findings: Optional[List[Dict[str, Any]]] = None,
    ) -> CheckResult:
        """Check single audit requirement per 2 CFR 200.501."""
        THRESHOLD = 750_000.0
        if total_federal_expenditures is None:
            return CheckResult(
                check_name="Single Audit (2 CFR 200.501)",
                check_category="audit",
                result=EligibilityResult.WARNING,
                details="Total federal expenditures not provided. Cannot determine single audit requirement.",
            )
        if total_federal_expenditures < THRESHOLD:
            return CheckResult(
                check_name="Single Audit (2 CFR 200.501)",
                check_category="audit",
                result=EligibilityResult.NOT_APPLICABLE,
                details=(
                    f"Total federal expenditures (${total_federal_expenditures:,.2f}) are below "
                    f"the ${THRESHOLD:,.2f} threshold. Single audit not required."
                ),
                evidence={"expenditures": total_federal_expenditures, "threshold": THRESHOLD},
            )
        if not has_single_audit:
            return CheckResult(
                check_name="Single Audit (2 CFR 200.501)",
                check_category="audit",
                result=EligibilityResult.FAIL,
                details=(
                    f"Total federal expenditures (${total_federal_expenditures:,.2f}) exceed "
                    f"${THRESHOLD:,.2f} threshold but no single audit has been conducted."
                ),
                evidence={"expenditures": total_federal_expenditures},
            )
        if audit_findings:
            material_findings = [f for f in audit_findings if f.get("material", False)]
            if material_findings:
                return CheckResult(
                    check_name="Single Audit (2 CFR 200.501)",
                    check_category="audit",
                    result=EligibilityResult.WARNING,
                    details=(
                        f"Single audit completed but {len(material_findings)} material "
                        f"finding(s) reported. Review corrective action plans."
                    ),
                    evidence={"findings": material_findings},
                )
        return CheckResult(
            check_name="Single Audit (2 CFR 200.501)",
            check_category="audit",
            result=EligibilityResult.PASS,
            details="Single audit requirement met. No material findings.",
            evidence={"expenditures": total_federal_expenditures},
        )

    def check_matching_funds(
        self,
        cost_sharing_required: bool,
        required_ratio: Optional[float],
        requested_amount: float,
        cost_share_amount: Optional[float],
    ) -> CheckResult:
        """Verify matching funds meet program requirements."""
        if not cost_sharing_required:
            return CheckResult(
                check_name="Cost Sharing / Matching Funds",
                check_category="financial",
                result=EligibilityResult.NOT_APPLICABLE,
                details="Cost sharing is not required for this program.",
            )
        if cost_share_amount is None or cost_share_amount <= 0:
            return CheckResult(
                check_name="Cost Sharing / Matching Funds",
                check_category="financial",
                result=EligibilityResult.FAIL,
                details="Cost sharing is required but no matching funds were identified.",
            )
        if required_ratio and required_ratio > 0:
            total_project = requested_amount + cost_share_amount
            actual_ratio = cost_share_amount / total_project if total_project > 0 else 0
            if actual_ratio < required_ratio:
                return CheckResult(
                    check_name="Cost Sharing / Matching Funds",
                    check_category="financial",
                    result=EligibilityResult.FAIL,
                    details=(
                        f"Match ratio {actual_ratio:.1%} is below the required {required_ratio:.1%}. "
                        f"Additional ${(required_ratio * total_project) - cost_share_amount:,.2f} in match needed."
                    ),
                    evidence={
                        "required_ratio": required_ratio,
                        "actual_ratio": round(actual_ratio, 4),
                        "shortfall": round((required_ratio * total_project) - cost_share_amount, 2),
                    },
                )
        return CheckResult(
            check_name="Cost Sharing / Matching Funds",
            check_category="financial",
            result=EligibilityResult.PASS,
            details=f"Matching funds of ${cost_share_amount:,.2f} meet program requirements.",
            evidence={"cost_share_amount": cost_share_amount},
        )

    def check_geographic_eligibility(
        self,
        applicant_state: Optional[str],
        eligible_states: Optional[List[str]],
    ) -> CheckResult:
        """Check geographic eligibility requirements."""
        if not eligible_states:
            return CheckResult(
                check_name="Geographic Eligibility",
                check_category="program_specific",
                result=EligibilityResult.NOT_APPLICABLE,
                details="No geographic restrictions for this program.",
            )
        if not applicant_state:
            return CheckResult(
                check_name="Geographic Eligibility",
                check_category="program_specific",
                result=EligibilityResult.WARNING,
                details="Applicant state not provided. Cannot verify geographic eligibility.",
            )
        if applicant_state.upper() in [s.upper() for s in eligible_states]:
            return CheckResult(
                check_name="Geographic Eligibility",
                check_category="program_specific",
                result=EligibilityResult.PASS,
                details=f"Applicant located in {applicant_state}, which is an eligible geography.",
            )
        return CheckResult(
            check_name="Geographic Eligibility",
            check_category="program_specific",
            result=EligibilityResult.FAIL,
            details=f"Applicant located in {applicant_state}, which is not in the eligible geographies: {', '.join(eligible_states)}.",
        )

    def check_certifications(
        self, provided_certifications: Dict[str, Any]
    ) -> CheckResult:
        """Verify required certifications and assurances are provided."""
        missing = []
        for cert in self.REQUIRED_CERTIFICATIONS:
            if not provided_certifications.get(cert):
                missing.append(cert)
        if missing:
            return CheckResult(
                check_name="Certifications and Assurances",
                check_category="compliance",
                result=EligibilityResult.FAIL,
                details=f"Missing required certifications: {', '.join(missing)}.",
                evidence={"missing": missing, "provided": list(provided_certifications.keys())},
            )
        return CheckResult(
            check_name="Certifications and Assurances",
            check_category="compliance",
            result=EligibilityResult.PASS,
            details="All required certifications and assurances have been provided.",
            evidence={"certifications": list(provided_certifications.keys())},
        )

    def check_award_amount(
        self, requested_amount: float, min_award: float, max_award: float
    ) -> CheckResult:
        """Verify requested amount is within program award range."""
        if requested_amount < min_award:
            return CheckResult(
                check_name="Award Amount Range",
                check_category="financial",
                result=EligibilityResult.FAIL,
                details=(
                    f"Requested amount ${requested_amount:,.2f} is below minimum "
                    f"award of ${min_award:,.2f}."
                ),
            )
        if requested_amount > max_award:
            return CheckResult(
                check_name="Award Amount Range",
                check_category="financial",
                result=EligibilityResult.FAIL,
                details=(
                    f"Requested amount ${requested_amount:,.2f} exceeds maximum "
                    f"award of ${max_award:,.2f}."
                ),
            )
        return CheckResult(
            check_name="Award Amount Range",
            check_category="financial",
            result=EligibilityResult.PASS,
            details=(
                f"Requested amount ${requested_amount:,.2f} is within the "
                f"${min_award:,.2f}-${max_award:,.2f} range."
            ),
        )

    def check_past_performance(
        self, past_performance: Optional[Dict[str, Any]]
    ) -> CheckResult:
        """Evaluate past performance on previous federal awards."""
        if past_performance is None:
            return CheckResult(
                check_name="Past Performance",
                check_category="organizational",
                result=EligibilityResult.WARNING,
                details="No past performance information provided. First-time applicant or data missing.",
            )
        prior_awards = past_performance.get("prior_awards", [])
        if not prior_awards:
            return CheckResult(
                check_name="Past Performance",
                check_category="organizational",
                result=EligibilityResult.WARNING,
                details="No prior federal awards listed. Limited basis for past performance evaluation.",
            )
        late_reports = sum(1 for a in prior_awards if a.get("late_reports", False))
        audit_findings = sum(1 for a in prior_awards if a.get("audit_findings", False))
        if audit_findings > 0:
            return CheckResult(
                check_name="Past Performance",
                check_category="organizational",
                result=EligibilityResult.WARNING,
                details=f"Past performance shows {audit_findings} award(s) with audit findings and {late_reports} with late reports.",
                evidence={"prior_awards_count": len(prior_awards), "audit_findings": audit_findings, "late_reports": late_reports},
            )
        if late_reports > 0:
            return CheckResult(
                check_name="Past Performance",
                check_category="organizational",
                result=EligibilityResult.WARNING,
                details=f"Past performance shows {late_reports} award(s) with late reporting.",
                evidence={"prior_awards_count": len(prior_awards), "late_reports": late_reports},
            )
        return CheckResult(
            check_name="Past Performance",
            check_category="organizational",
            result=EligibilityResult.PASS,
            details=f"Satisfactory past performance across {len(prior_awards)} prior award(s).",
            evidence={"prior_awards_count": len(prior_awards)},
        )

    def run_all_checks(
        self,
        application_data: Dict[str, Any],
        program_data: Dict[str, Any],
    ) -> EligibilityReport:
        """Run all eligibility checks and produce a comprehensive report."""
        checks: List[CheckResult] = []

        checks.append(self.check_entity_type(
            application_data.get("entity_type", ""),
            program_data.get("eligible_entity_types", []),
        ))
        checks.append(self.check_sam_registration(
            application_data.get("sam_registered", False),
            application_data.get("sam_expiration"),
        ))
        checks.append(self.check_uei(application_data.get("applicant_uei")))
        checks.append(self.check_exclusion(application_data.get("exclusion_records")))
        checks.append(self.check_federal_debt(application_data.get("has_delinquent_debt")))
        checks.append(self.check_single_audit(
            application_data.get("total_federal_expenditures"),
            application_data.get("has_single_audit"),
            application_data.get("audit_findings"),
        ))
        checks.append(self.check_matching_funds(
            program_data.get("cost_sharing_required", False),
            program_data.get("cost_sharing_ratio"),
            application_data.get("requested_amount", 0),
            application_data.get("cost_share_amount"),
        ))
        checks.append(self.check_geographic_eligibility(
            application_data.get("applicant_state"),
            program_data.get("program_specific_requirements", {}).get("eligible_states"),
        ))
        checks.append(self.check_certifications(
            application_data.get("certifications", {}),
        ))
        checks.append(self.check_award_amount(
            application_data.get("requested_amount", 0),
            program_data.get("min_award", 0),
            program_data.get("max_award", float("inf")),
        ))
        checks.append(self.check_past_performance(
            application_data.get("past_performance"),
        ))

        # Determine overall result
        results = [c.result for c in checks]
        if EligibilityResult.FAIL in results:
            overall = EligibilityResult.FAIL
        elif EligibilityResult.WARNING in results:
            overall = EligibilityResult.WARNING
        else:
            overall = EligibilityResult.PASS

        fail_count = results.count(EligibilityResult.FAIL)
        warn_count = results.count(EligibilityResult.WARNING)
        pass_count = results.count(EligibilityResult.PASS)
        na_count = results.count(EligibilityResult.NOT_APPLICABLE)

        summary = (
            f"Eligibility screening complete: {pass_count} passed, {fail_count} failed, "
            f"{warn_count} warnings, {na_count} not applicable. "
            f"Overall result: {overall.value.upper()}."
        )

        return EligibilityReport(
            application_id=application_data.get("application_id", ""),
            applicant_name=application_data.get("applicant_name", ""),
            overall_result=overall,
            checks=checks,
            summary=summary,
        )
