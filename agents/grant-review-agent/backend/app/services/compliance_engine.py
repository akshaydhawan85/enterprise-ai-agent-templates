"""2 CFR 200 (Uniform Guidance) compliance checking engine.

Covers administrative requirements (Subpart D), cost principles (Subpart E),
audit requirements (Subpart F), procurement standards, reporting requirements,
closeout procedures, and subaward monitoring.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from ..config import settings
from ..models import ComplianceArea, ComplianceStatus, RiskLevel

logger = logging.getLogger(__name__)


@dataclass
class ComplianceCheckResult:
    """Result of a single compliance check."""
    area: ComplianceArea
    requirement: str
    status: ComplianceStatus
    cfr_reference: str
    details: str
    findings: Optional[Dict[str, Any]] = None
    corrective_action: Optional[str] = None


@dataclass
class ComplianceReport:
    """Complete compliance report for an application."""
    application_id: str
    overall_status: ComplianceStatus
    risk_level: RiskLevel
    checks: List[ComplianceCheckResult] = field(default_factory=list)
    summary: str = ""


class ComplianceEngine:
    """Checks grant application compliance against 2 CFR 200."""

    # -----------------------------------------------------------------------
    # Administrative Requirements (Subpart D)
    # -----------------------------------------------------------------------

    def check_financial_management(
        self, has_financial_system: bool, system_details: Optional[Dict[str, Any]] = None
    ) -> ComplianceCheckResult:
        """Check financial management system requirements (2 CFR 200.302)."""
        if not has_financial_system:
            return ComplianceCheckResult(
                area=ComplianceArea.ADMINISTRATIVE,
                requirement="Financial Management System",
                status=ComplianceStatus.NON_COMPLIANT,
                cfr_reference="2 CFR 200.302",
                details="Applicant lacks an adequate financial management system capable of tracking federal funds separately.",
                corrective_action="Implement financial management system with fund accounting, internal controls, and budget-to-actual reporting.",
            )
        if system_details:
            missing = []
            required_features = ["fund_accounting", "internal_controls", "budget_tracking", "cash_management"]
            for feat in required_features:
                if not system_details.get(feat, False):
                    missing.append(feat)
            if missing:
                return ComplianceCheckResult(
                    area=ComplianceArea.ADMINISTRATIVE,
                    requirement="Financial Management System",
                    status=ComplianceStatus.NEEDS_REVIEW,
                    cfr_reference="2 CFR 200.302",
                    details=f"Financial management system missing features: {', '.join(missing)}.",
                    findings={"missing_features": missing},
                )
        return ComplianceCheckResult(
            area=ComplianceArea.ADMINISTRATIVE,
            requirement="Financial Management System",
            status=ComplianceStatus.COMPLIANT,
            cfr_reference="2 CFR 200.302",
            details="Financial management system meets 2 CFR 200.302 requirements.",
        )

    def check_internal_controls(
        self, has_internal_controls: bool, control_details: Optional[Dict[str, Any]] = None
    ) -> ComplianceCheckResult:
        """Check internal control requirements (2 CFR 200.303)."""
        if not has_internal_controls:
            return ComplianceCheckResult(
                area=ComplianceArea.ADMINISTRATIVE,
                requirement="Internal Controls",
                status=ComplianceStatus.NON_COMPLIANT,
                cfr_reference="2 CFR 200.303",
                details="No internal controls documented. Required to provide reasonable assurance federal awards are managed in compliance.",
                corrective_action="Establish internal controls per COSO framework or Green Book standards.",
            )
        return ComplianceCheckResult(
            area=ComplianceArea.ADMINISTRATIVE,
            requirement="Internal Controls",
            status=ComplianceStatus.COMPLIANT,
            cfr_reference="2 CFR 200.303",
            details="Internal controls are documented and in place.",
        )

    def check_records_retention(
        self, retention_policy_years: Optional[int]
    ) -> ComplianceCheckResult:
        """Check records retention policy (2 CFR 200.334)."""
        required = settings.records_retention_years
        if retention_policy_years is None:
            return ComplianceCheckResult(
                area=ComplianceArea.ADMINISTRATIVE,
                requirement="Records Retention",
                status=ComplianceStatus.NEEDS_REVIEW,
                cfr_reference="2 CFR 200.334",
                details=f"Records retention policy not specified. Must retain records for {required} years after final report.",
            )
        if retention_policy_years < required:
            return ComplianceCheckResult(
                area=ComplianceArea.ADMINISTRATIVE,
                requirement="Records Retention",
                status=ComplianceStatus.NON_COMPLIANT,
                cfr_reference="2 CFR 200.334",
                details=f"Retention policy of {retention_policy_years} years is below the required {required} years.",
                corrective_action=f"Update records retention policy to minimum {required} years.",
            )
        return ComplianceCheckResult(
            area=ComplianceArea.ADMINISTRATIVE,
            requirement="Records Retention",
            status=ComplianceStatus.COMPLIANT,
            cfr_reference="2 CFR 200.334",
            details=f"Records retention policy of {retention_policy_years} years meets requirement.",
        )

    def check_property_management(
        self, has_property_tracking: bool, equipment_items: Optional[List[Dict]] = None
    ) -> ComplianceCheckResult:
        """Check property management for equipment (2 CFR 200.313)."""
        if not equipment_items:
            return ComplianceCheckResult(
                area=ComplianceArea.ADMINISTRATIVE,
                requirement="Property Management",
                status=ComplianceStatus.NOT_APPLICABLE,
                cfr_reference="2 CFR 200.313",
                details="No equipment items in budget. Property management standards not applicable.",
            )
        if not has_property_tracking:
            return ComplianceCheckResult(
                area=ComplianceArea.ADMINISTRATIVE,
                requirement="Property Management",
                status=ComplianceStatus.NON_COMPLIANT,
                cfr_reference="2 CFR 200.313",
                details=f"Budget includes {len(equipment_items)} equipment item(s) but no property tracking system is in place.",
                corrective_action="Implement equipment tracking with description, serial number, source, title holder, condition, and disposition.",
            )
        return ComplianceCheckResult(
            area=ComplianceArea.ADMINISTRATIVE,
            requirement="Property Management",
            status=ComplianceStatus.COMPLIANT,
            cfr_reference="2 CFR 200.313",
            details="Property management and equipment tracking system in place.",
        )

    # -----------------------------------------------------------------------
    # Cost Principles (Subpart E)
    # -----------------------------------------------------------------------

    def check_cost_allowability(
        self, unallowable_costs: List[Dict[str, Any]]
    ) -> ComplianceCheckResult:
        """Check for unallowable costs (2 CFR 200.403-475)."""
        if not unallowable_costs:
            return ComplianceCheckResult(
                area=ComplianceArea.COST_PRINCIPLES,
                requirement="Cost Allowability",
                status=ComplianceStatus.COMPLIANT,
                cfr_reference="2 CFR 200.403",
                details="All proposed costs appear allowable under federal cost principles.",
            )
        total = sum(c.get("amount", 0) for c in unallowable_costs)
        return ComplianceCheckResult(
            area=ComplianceArea.COST_PRINCIPLES,
            requirement="Cost Allowability",
            status=ComplianceStatus.NON_COMPLIANT,
            cfr_reference="2 CFR 200.403",
            details=f"Found {len(unallowable_costs)} unallowable cost(s) totaling ${total:,.2f}.",
            findings={"unallowable_costs": unallowable_costs},
            corrective_action="Remove or reclassify unallowable costs from federal budget.",
        )

    def check_cost_reasonableness(
        self, reasonableness_flags: List[Dict[str, Any]]
    ) -> ComplianceCheckResult:
        """Check cost reasonableness (2 CFR 200.404)."""
        if not reasonableness_flags:
            return ComplianceCheckResult(
                area=ComplianceArea.COST_PRINCIPLES,
                requirement="Cost Reasonableness",
                status=ComplianceStatus.COMPLIANT,
                cfr_reference="2 CFR 200.404",
                details="All proposed costs appear reasonable based on benchmark analysis.",
            )
        return ComplianceCheckResult(
            area=ComplianceArea.COST_PRINCIPLES,
            requirement="Cost Reasonableness",
            status=ComplianceStatus.NEEDS_REVIEW,
            cfr_reference="2 CFR 200.404",
            details=f"{len(reasonableness_flags)} cost item(s) flagged for reasonableness review.",
            findings={"flags": reasonableness_flags},
        )

    # -----------------------------------------------------------------------
    # Audit Requirements (Subpart F)
    # -----------------------------------------------------------------------

    def check_single_audit_requirement(
        self,
        total_federal_expenditures: float,
        has_single_audit: bool,
        audit_findings_count: int = 0,
    ) -> ComplianceCheckResult:
        """Check single audit threshold (2 CFR 200.501)."""
        threshold = settings.single_audit_threshold
        if total_federal_expenditures < threshold:
            return ComplianceCheckResult(
                area=ComplianceArea.AUDIT,
                requirement="Single Audit",
                status=ComplianceStatus.NOT_APPLICABLE,
                cfr_reference="2 CFR 200.501",
                details=f"Federal expenditures ${total_federal_expenditures:,.2f} below threshold ${threshold:,.2f}.",
            )
        if not has_single_audit:
            return ComplianceCheckResult(
                area=ComplianceArea.AUDIT,
                requirement="Single Audit",
                status=ComplianceStatus.NON_COMPLIANT,
                cfr_reference="2 CFR 200.501",
                details="Single audit required but not completed.",
                corrective_action="Engage independent auditor to complete single audit per 2 CFR 200 Subpart F.",
            )
        if audit_findings_count > 0:
            return ComplianceCheckResult(
                area=ComplianceArea.AUDIT,
                requirement="Single Audit",
                status=ComplianceStatus.NEEDS_REVIEW,
                cfr_reference="2 CFR 200.501",
                details=f"Single audit completed with {audit_findings_count} finding(s). Review corrective action plans.",
                findings={"findings_count": audit_findings_count},
            )
        return ComplianceCheckResult(
            area=ComplianceArea.AUDIT,
            requirement="Single Audit",
            status=ComplianceStatus.COMPLIANT,
            cfr_reference="2 CFR 200.501",
            details="Single audit completed with no findings.",
        )

    # -----------------------------------------------------------------------
    # Procurement (2 CFR 200.317-327)
    # -----------------------------------------------------------------------

    def check_procurement_standards(
        self,
        contractual_items: List[Dict[str, Any]],
        procurement_policies: Optional[Dict[str, Any]] = None,
    ) -> ComplianceCheckResult:
        """Check procurement standards based on thresholds."""
        if not contractual_items:
            return ComplianceCheckResult(
                area=ComplianceArea.PROCUREMENT,
                requirement="Procurement Standards",
                status=ComplianceStatus.NOT_APPLICABLE,
                cfr_reference="2 CFR 200.318",
                details="No contractual costs in budget. Procurement standards not applicable.",
            )
        issues = []
        micro = settings.micro_purchase_threshold
        simplified = settings.simplified_acquisition_threshold

        for item in contractual_items:
            amount = item.get("amount", item.get("federal_amount", 0))
            desc = item.get("description", "unknown")
            if amount > simplified and not procurement_policies:
                issues.append(f"'{desc}' (${amount:,.2f}) exceeds simplified acquisition threshold; competitive proposals or sealed bids required.")
            elif amount > micro and not procurement_policies:
                issues.append(f"'{desc}' (${amount:,.2f}) exceeds micro-purchase threshold; price quotes required.")

        if issues:
            return ComplianceCheckResult(
                area=ComplianceArea.PROCUREMENT,
                requirement="Procurement Standards",
                status=ComplianceStatus.NEEDS_REVIEW,
                cfr_reference="2 CFR 200.320",
                details=f"{len(issues)} procurement concern(s) identified.",
                findings={"issues": issues},
            )
        return ComplianceCheckResult(
            area=ComplianceArea.PROCUREMENT,
            requirement="Procurement Standards",
            status=ComplianceStatus.COMPLIANT,
            cfr_reference="2 CFR 200.320",
            details="Procurement standards appear to be met for all contractual items.",
        )

    # -----------------------------------------------------------------------
    # Reporting (2 CFR 200.328-329)
    # -----------------------------------------------------------------------

    def check_reporting_capability(
        self,
        can_submit_sf425: bool,
        can_submit_performance: bool,
        reporting_frequency: Optional[str] = None,
    ) -> ComplianceCheckResult:
        """Check reporting capability for SF-425 and performance reports."""
        issues = []
        if not can_submit_sf425:
            issues.append("Cannot submit SF-425 (Federal Financial Report)")
        if not can_submit_performance:
            issues.append("Cannot submit performance/progress reports")
        if issues:
            return ComplianceCheckResult(
                area=ComplianceArea.REPORTING,
                requirement="Reporting Capability",
                status=ComplianceStatus.NON_COMPLIANT,
                cfr_reference="2 CFR 200.328",
                details=f"Reporting gaps: {'; '.join(issues)}.",
                corrective_action="Develop capacity for required federal financial and performance reporting.",
            )
        return ComplianceCheckResult(
            area=ComplianceArea.REPORTING,
            requirement="Reporting Capability",
            status=ComplianceStatus.COMPLIANT,
            cfr_reference="2 CFR 200.328",
            details="Applicant can meet financial (SF-425) and performance reporting requirements.",
        )

    # -----------------------------------------------------------------------
    # Closeout (2 CFR 200.344)
    # -----------------------------------------------------------------------

    def check_closeout_capability(
        self, can_meet_closeout_deadline: bool
    ) -> ComplianceCheckResult:
        """Check ability to complete closeout within required timeframe."""
        days = settings.closeout_days
        if not can_meet_closeout_deadline:
            return ComplianceCheckResult(
                area=ComplianceArea.CLOSEOUT,
                requirement="Closeout Timeline",
                status=ComplianceStatus.NEEDS_REVIEW,
                cfr_reference="2 CFR 200.344",
                details=f"Uncertainty about meeting {days}-day closeout deadline for final reports.",
            )
        return ComplianceCheckResult(
            area=ComplianceArea.CLOSEOUT,
            requirement="Closeout Timeline",
            status=ComplianceStatus.COMPLIANT,
            cfr_reference="2 CFR 200.344",
            details=f"Applicant confirms ability to submit final reports within {days} days of project end.",
        )

    # -----------------------------------------------------------------------
    # Subaward Monitoring (2 CFR 200.332)
    # -----------------------------------------------------------------------

    def check_subaward_monitoring(
        self,
        has_subawards: bool,
        subaward_details: Optional[List[Dict[str, Any]]] = None,
        has_monitoring_plan: bool = False,
    ) -> ComplianceCheckResult:
        """Check pass-through entity subaward monitoring requirements."""
        if not has_subawards:
            return ComplianceCheckResult(
                area=ComplianceArea.SUBAWARD,
                requirement="Subaward Monitoring",
                status=ComplianceStatus.NOT_APPLICABLE,
                cfr_reference="2 CFR 200.332",
                details="No subawards in budget. Subaward monitoring not applicable.",
            )
        if not has_monitoring_plan:
            return ComplianceCheckResult(
                area=ComplianceArea.SUBAWARD,
                requirement="Subaward Monitoring",
                status=ComplianceStatus.NON_COMPLIANT,
                cfr_reference="2 CFR 200.332",
                details="Subawards present but no monitoring plan described. Pass-through entities must monitor subrecipients.",
                corrective_action="Develop subaward monitoring plan including risk assessment, site visits, and audit review.",
            )
        ffata_count = 0
        if subaward_details:
            ffata_count = sum(1 for s in subaward_details if s.get("amount", 0) >= 30_000)
        notes = "Subaward monitoring plan in place."
        if ffata_count > 0:
            notes += f" {ffata_count} subaward(s) >= $30,000 subject to FFATA reporting."
        return ComplianceCheckResult(
            area=ComplianceArea.SUBAWARD,
            requirement="Subaward Monitoring",
            status=ComplianceStatus.COMPLIANT,
            cfr_reference="2 CFR 200.332",
            details=notes,
        )

    # -----------------------------------------------------------------------
    # Risk Assessment
    # -----------------------------------------------------------------------

    def assess_risk_level(self, checks: List[ComplianceCheckResult]) -> RiskLevel:
        """Assess overall grantee risk level based on compliance checks."""
        non_compliant = sum(1 for c in checks if c.status == ComplianceStatus.NON_COMPLIANT)
        needs_review = sum(1 for c in checks if c.status == ComplianceStatus.NEEDS_REVIEW)

        if non_compliant >= 3:
            return RiskLevel.HIGH
        elif non_compliant >= 1 or needs_review >= 3:
            return RiskLevel.MODERATE
        else:
            return RiskLevel.LOW

    # -----------------------------------------------------------------------
    # Full compliance run
    # -----------------------------------------------------------------------

    def run_compliance_checks(
        self,
        application_id: str,
        application_data: Dict[str, Any],
        budget_analysis: Optional[Dict[str, Any]] = None,
    ) -> ComplianceReport:
        """Run all compliance checks and produce a report."""
        checks: List[ComplianceCheckResult] = []

        org_data = application_data.get("organizational_data", {})
        checks.append(self.check_financial_management(
            org_data.get("has_financial_system", False),
            org_data.get("financial_system_details"),
        ))
        checks.append(self.check_internal_controls(
            org_data.get("has_internal_controls", False),
        ))
        checks.append(self.check_records_retention(
            org_data.get("retention_policy_years"),
        ))
        checks.append(self.check_property_management(
            org_data.get("has_property_tracking", False),
            application_data.get("equipment_items"),
        ))

        if budget_analysis:
            checks.append(self.check_cost_allowability(
                budget_analysis.get("unallowable_costs", []),
            ))
            checks.append(self.check_cost_reasonableness(
                budget_analysis.get("reasonableness_flags", []),
            ))

        audit_data = application_data.get("audit_data", {})
        checks.append(self.check_single_audit_requirement(
            audit_data.get("total_federal_expenditures", 0),
            audit_data.get("has_single_audit", False),
            audit_data.get("audit_findings_count", 0),
        ))

        checks.append(self.check_procurement_standards(
            application_data.get("contractual_items", []),
            org_data.get("procurement_policies"),
        ))

        reporting = application_data.get("reporting_capability", {})
        checks.append(self.check_reporting_capability(
            reporting.get("can_submit_sf425", False),
            reporting.get("can_submit_performance", False),
        ))

        checks.append(self.check_closeout_capability(
            reporting.get("can_meet_closeout", True),
        ))

        checks.append(self.check_subaward_monitoring(
            application_data.get("has_subawards", False),
            application_data.get("subaward_details"),
            application_data.get("has_monitoring_plan", False),
        ))

        # Risk and overall status
        risk_level = self.assess_risk_level(checks)
        statuses = [c.status for c in checks]
        if ComplianceStatus.NON_COMPLIANT in statuses:
            overall = ComplianceStatus.NON_COMPLIANT
        elif ComplianceStatus.NEEDS_REVIEW in statuses:
            overall = ComplianceStatus.NEEDS_REVIEW
        else:
            overall = ComplianceStatus.COMPLIANT

        compliant_count = statuses.count(ComplianceStatus.COMPLIANT)
        non_compliant_count = statuses.count(ComplianceStatus.NON_COMPLIANT)
        review_count = statuses.count(ComplianceStatus.NEEDS_REVIEW)
        na_count = statuses.count(ComplianceStatus.NOT_APPLICABLE)

        summary = (
            f"Compliance review complete: {compliant_count} compliant, "
            f"{non_compliant_count} non-compliant, {review_count} needs review, "
            f"{na_count} not applicable. Risk level: {risk_level.value}."
        )

        return ComplianceReport(
            application_id=application_id,
            overall_status=overall,
            risk_level=risk_level,
            checks=checks,
            summary=summary,
        )
