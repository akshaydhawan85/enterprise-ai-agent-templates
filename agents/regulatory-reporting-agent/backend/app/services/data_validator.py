"""Data quality and validation engine for regulatory reports.

Supports intra-report, inter-report, trend analysis, reasonableness,
XBRL taxonomy, and calculation validation categories.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ValidationRule:
    """Definition of a single validation rule."""

    rule_id: str
    rule_name: str
    category: str  # intra_report | inter_report | trend_analysis | reasonableness | xbrl | calculation
    severity: str  # error | warning | info
    schedule_name: Optional[str] = None
    field_path: Optional[str] = None


@dataclass
class ValidationFinding:
    """Result of evaluating one validation rule."""

    rule: ValidationRule
    passed: bool
    expected_value: Optional[str] = None
    actual_value: Optional[str] = None
    message: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule.rule_id,
            "rule_name": self.rule.rule_name,
            "category": self.rule.category,
            "severity": self.rule.severity,
            "passed": self.passed,
            "expected_value": self.expected_value,
            "actual_value": self.actual_value,
            "message": self.message,
            "schedule_name": self.rule.schedule_name,
            "field_path": self.rule.field_path,
        }


@dataclass
class ValidationReport:
    """Aggregate validation run result."""

    findings: list[ValidationFinding] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.findings)

    @property
    def passed(self) -> int:
        return sum(1 for f in self.findings if f.passed)

    @property
    def failed(self) -> int:
        return sum(1 for f in self.findings if not f.passed and f.rule.severity == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if not f.passed and f.rule.severity == "warning")

    @property
    def quality_score(self) -> float:
        if self.total == 0:
            return 100.0
        # Errors count fully, warnings count half
        error_count = sum(1 for f in self.findings if not f.passed and f.rule.severity == "error")
        warning_count = sum(1 for f in self.findings if not f.passed and f.rule.severity == "warning")
        deductions = error_count + warning_count * 0.5
        score = max(0.0, 100.0 * (1 - deductions / self.total))
        return round(score, 1)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_rules": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "warnings": self.warnings,
            "quality_score": self.quality_score,
            "results": [f.to_dict() for f in self.findings],
        }


class DataValidator:
    """Run validation checks on regulatory report data."""

    def __init__(self, variance_threshold: float = 10.0):
        self.variance_threshold = variance_threshold

    # ------------------------------------------------------------------
    # Intra-report validations
    # ------------------------------------------------------------------

    def validate_balance_sheet_totals(self, data: dict[str, Any]) -> list[ValidationFinding]:
        """Assets = Liabilities + Equity (Schedule RC)."""
        findings: list[ValidationFinding] = []

        total_assets = data.get("total_assets", 0.0)
        total_liabilities = data.get("total_liabilities", 0.0)
        total_equity = data.get("total_equity", 0.0)
        expected = total_liabilities + total_equity

        rule = ValidationRule("IR001", "Balance sheet equation: Assets = Liabilities + Equity",
                              "intra_report", "error", "RC", "total_assets")
        passed = math.isclose(total_assets, expected, rel_tol=1e-6, abs_tol=0.01)
        findings.append(ValidationFinding(
            rule=rule, passed=passed,
            expected_value=str(round(expected, 2)),
            actual_value=str(round(total_assets, 2)),
            message=None if passed else f"Balance sheet out of balance by {round(total_assets - expected, 2)}",
        ))
        return findings

    def validate_asset_components(self, data: dict[str, Any]) -> list[ValidationFinding]:
        """Total assets = sum of all asset line items."""
        findings: list[ValidationFinding] = []

        asset_components = [
            data.get("cash_and_due", 0.0),
            data.get("securities", 0.0),
            data.get("fed_funds_sold", 0.0),
            data.get("loans_and_leases", 0.0),
            data.get("trading_assets", 0.0),
            data.get("premises_equipment", 0.0),
            data.get("other_real_estate", 0.0),
            data.get("goodwill", 0.0),
            data.get("intangible_assets", 0.0),
            data.get("other_assets", 0.0),
        ]
        computed = sum(asset_components)
        reported = data.get("total_assets", 0.0)

        rule = ValidationRule("IR002", "Total assets = sum of asset line items",
                              "intra_report", "error", "RC", "total_assets")
        passed = math.isclose(computed, reported, rel_tol=1e-6, abs_tol=0.01)
        findings.append(ValidationFinding(
            rule=rule, passed=passed,
            expected_value=str(round(computed, 2)),
            actual_value=str(round(reported, 2)),
            message=None if passed else f"Asset total mismatch of {round(reported - computed, 2)}",
        ))
        return findings

    def validate_income_statement(self, data: dict[str, Any]) -> list[ValidationFinding]:
        """Net income = interest income - interest expense + non-interest income - non-interest expense - provision - taxes."""
        findings: list[ValidationFinding] = []

        interest_income = data.get("interest_income", 0.0)
        interest_expense = data.get("interest_expense", 0.0)
        non_interest_income = data.get("non_interest_income", 0.0)
        non_interest_expense = data.get("non_interest_expense", 0.0)
        provision = data.get("provision_for_loan_losses", 0.0)
        taxes = data.get("income_tax_expense", 0.0)
        reported_net_income = data.get("net_income", 0.0)

        computed = interest_income - interest_expense + non_interest_income - non_interest_expense - provision - taxes

        rule = ValidationRule("IR003", "Net income computation check",
                              "intra_report", "error", "RI", "net_income")
        passed = math.isclose(computed, reported_net_income, rel_tol=1e-6, abs_tol=0.01)
        findings.append(ValidationFinding(
            rule=rule, passed=passed,
            expected_value=str(round(computed, 2)),
            actual_value=str(round(reported_net_income, 2)),
            message=None if passed else f"Net income mismatch of {round(reported_net_income - computed, 2)}",
        ))
        return findings

    def validate_capital_components(self, data: dict[str, Any]) -> list[ValidationFinding]:
        """Tier 1 = CET1 + AT1; Total Capital = Tier 1 + Tier 2."""
        findings: list[ValidationFinding] = []

        cet1 = data.get("cet1_capital", 0.0)
        at1 = data.get("additional_tier1", 0.0)
        tier1_reported = data.get("tier1_capital", 0.0)
        tier2 = data.get("tier2_capital", 0.0)
        total_reported = data.get("total_regulatory_capital", 0.0)

        tier1_computed = cet1 + at1
        total_computed = tier1_computed + tier2

        rule_t1 = ValidationRule("IR004", "Tier 1 = CET1 + Additional Tier 1",
                                 "intra_report", "error", "RC-R", "tier1_capital")
        passed_t1 = math.isclose(tier1_computed, tier1_reported, rel_tol=1e-6, abs_tol=0.01)
        findings.append(ValidationFinding(
            rule=rule_t1, passed=passed_t1,
            expected_value=str(round(tier1_computed, 2)),
            actual_value=str(round(tier1_reported, 2)),
        ))

        rule_tc = ValidationRule("IR005", "Total Capital = Tier 1 + Tier 2",
                                 "intra_report", "error", "RC-R", "total_regulatory_capital")
        passed_tc = math.isclose(total_computed, total_reported, rel_tol=1e-6, abs_tol=0.01)
        findings.append(ValidationFinding(
            rule=rule_tc, passed=passed_tc,
            expected_value=str(round(total_computed, 2)),
            actual_value=str(round(total_reported, 2)),
        ))
        return findings

    def validate_loan_detail(self, data: dict[str, Any]) -> list[ValidationFinding]:
        """Gross loans - ALLL = Net loans."""
        findings: list[ValidationFinding] = []

        gross = data.get("gross_loans", 0.0)
        alll = data.get("allowance_loan_losses", 0.0)
        net_reported = data.get("net_loans", 0.0)
        computed = gross - alll

        rule = ValidationRule("IR006", "Net loans = Gross loans - ALLL",
                              "intra_report", "error", "RC-C", "net_loans")
        passed = math.isclose(computed, net_reported, rel_tol=1e-6, abs_tol=0.01)
        findings.append(ValidationFinding(
            rule=rule, passed=passed,
            expected_value=str(round(computed, 2)),
            actual_value=str(round(net_reported, 2)),
        ))
        return findings

    def validate_off_balance_sheet(self, data: dict[str, Any]) -> list[ValidationFinding]:
        """Total off-balance sheet = sum of components."""
        findings: list[ValidationFinding] = []

        components = [
            data.get("unused_commitments", 0.0),
            data.get("standby_letters_of_credit", 0.0),
            data.get("commercial_letters_of_credit", 0.0),
            data.get("derivatives_notional", 0.0),
            data.get("other_off_balance", 0.0),
        ]
        computed = sum(components)
        reported = data.get("total_off_balance_sheet", 0.0)

        rule = ValidationRule("IR007", "Total off-balance sheet = sum of components",
                              "intra_report", "warning", "RC-L", "total_off_balance_sheet")
        passed = math.isclose(computed, reported, rel_tol=1e-6, abs_tol=0.01)
        findings.append(ValidationFinding(
            rule=rule, passed=passed,
            expected_value=str(round(computed, 2)),
            actual_value=str(round(reported, 2)),
        ))
        return findings

    # ------------------------------------------------------------------
    # Inter-report validations
    # ------------------------------------------------------------------

    def validate_cross_report_assets(
        self, call_report_data: dict[str, Any], y9c_data: dict[str, Any]
    ) -> list[ValidationFinding]:
        """Call Report total assets should match FR Y-9C consolidated total assets."""
        findings: list[ValidationFinding] = []

        cr_assets = call_report_data.get("total_assets", 0.0)
        y9c_assets = y9c_data.get("total_assets", 0.0)

        rule = ValidationRule("XR001", "Call Report total assets = FR Y-9C total assets",
                              "inter_report", "error", "RC", "total_assets")
        passed = math.isclose(cr_assets, y9c_assets, rel_tol=1e-4, abs_tol=1000)
        findings.append(ValidationFinding(
            rule=rule, passed=passed,
            expected_value=str(round(y9c_assets, 2)),
            actual_value=str(round(cr_assets, 2)),
            message=None if passed else f"Cross-report asset mismatch: {round(cr_assets - y9c_assets, 2)}",
        ))
        return findings

    def validate_cross_report_capital(
        self, call_report_data: dict[str, Any], y9c_data: dict[str, Any]
    ) -> list[ValidationFinding]:
        """Capital ratios should be consistent across reports."""
        findings: list[ValidationFinding] = []

        for field_name, label in [
            ("cet1_ratio", "CET1 ratio"),
            ("tier1_ratio", "Tier 1 ratio"),
            ("total_capital_ratio", "Total capital ratio"),
        ]:
            cr_val = call_report_data.get(field_name, 0.0)
            y9c_val = y9c_data.get(field_name, 0.0)
            rule = ValidationRule(f"XR002_{field_name}", f"Cross-report {label} consistency",
                                  "inter_report", "warning", "RC-R", field_name)
            passed = math.isclose(cr_val, y9c_val, rel_tol=1e-3, abs_tol=0.001)
            findings.append(ValidationFinding(
                rule=rule, passed=passed,
                expected_value=str(round(y9c_val, 4)),
                actual_value=str(round(cr_val, 4)),
            ))
        return findings

    # ------------------------------------------------------------------
    # Trend analysis
    # ------------------------------------------------------------------

    def validate_trend(
        self,
        current_data: dict[str, Any],
        prior_data: dict[str, Any],
        fields: Optional[list[str]] = None,
    ) -> list[ValidationFinding]:
        """Flag fields with >threshold% change between periods."""
        findings: list[ValidationFinding] = []

        check_fields = fields or [
            "total_assets", "total_liabilities", "total_equity",
            "net_income", "loans_and_leases", "total_deposits",
            "interest_income", "interest_expense", "net_interest_income",
        ]

        for field_name in check_fields:
            current_val = current_data.get(field_name, 0.0)
            prior_val = prior_data.get(field_name, 0.0)

            if prior_val == 0.0:
                if current_val != 0.0:
                    pct_change = 100.0
                else:
                    pct_change = 0.0
            else:
                pct_change = ((current_val - prior_val) / abs(prior_val)) * 100

            rule = ValidationRule(
                f"TR001_{field_name}",
                f"Trend analysis: {field_name} period-over-period change",
                "trend_analysis",
                "warning",
                field_path=field_name,
            )
            passed = abs(pct_change) <= self.variance_threshold
            findings.append(ValidationFinding(
                rule=rule, passed=passed,
                expected_value=f"≤{self.variance_threshold}% change",
                actual_value=f"{round(pct_change, 2)}% change",
                message=None if passed else f"{field_name} changed by {round(pct_change, 2)}% (threshold: {self.variance_threshold}%)",
            ))
        return findings

    # ------------------------------------------------------------------
    # Reasonableness checks
    # ------------------------------------------------------------------

    def validate_reasonableness(self, data: dict[str, Any]) -> list[ValidationFinding]:
        """Check key ratios fall within expected ranges."""
        findings: list[ValidationFinding] = []

        # Net Interest Margin (NIM) should be 1-5%
        interest_income = data.get("net_interest_income", 0.0)
        avg_earning_assets = data.get("average_earning_assets", 0.0)
        if avg_earning_assets > 0:
            nim = (interest_income / avg_earning_assets) * 100
            rule = ValidationRule("RS001", "NIM reasonableness (1-5%)",
                                  "reasonableness", "warning", "RI", "nim")
            passed = 1.0 <= nim <= 5.0
            findings.append(ValidationFinding(
                rule=rule, passed=passed,
                expected_value="1.0% - 5.0%",
                actual_value=f"{round(nim, 2)}%",
                message=None if passed else f"NIM of {round(nim, 2)}% outside expected range",
            ))

        # Efficiency ratio: non-interest expense / (NII + non-interest income) => 40-90%
        non_interest_expense = data.get("non_interest_expense", 0.0)
        non_interest_income = data.get("non_interest_income", 0.0)
        revenue = interest_income + non_interest_income
        if revenue > 0:
            efficiency = (non_interest_expense / revenue) * 100
            rule = ValidationRule("RS002", "Efficiency ratio reasonableness (40-90%)",
                                  "reasonableness", "warning", "RI", "efficiency_ratio")
            passed = 40.0 <= efficiency <= 90.0
            findings.append(ValidationFinding(
                rule=rule, passed=passed,
                expected_value="40% - 90%",
                actual_value=f"{round(efficiency, 2)}%",
                message=None if passed else f"Efficiency ratio of {round(efficiency, 2)}% outside expected range",
            ))

        # ROA: net income / average assets => -2% to 3%
        net_income = data.get("net_income", 0.0)
        avg_assets = data.get("average_total_assets", data.get("total_assets", 0.0))
        if avg_assets > 0:
            roa = (net_income / avg_assets) * 100
            rule = ValidationRule("RS003", "ROA reasonableness (-2% to 3%)",
                                  "reasonableness", "warning", "RI", "roa")
            passed = -2.0 <= roa <= 3.0
            findings.append(ValidationFinding(
                rule=rule, passed=passed,
                expected_value="-2.0% to 3.0%",
                actual_value=f"{round(roa, 2)}%",
            ))

        # Loan-to-deposit ratio: 50-100%
        total_loans = data.get("loans_and_leases", data.get("net_loans", 0.0))
        total_deposits = data.get("total_deposits", 0.0)
        if total_deposits > 0:
            ltd = (total_loans / total_deposits) * 100
            rule = ValidationRule("RS004", "Loan-to-deposit ratio reasonableness (50-100%)",
                                  "reasonableness", "warning", "RC", "loan_to_deposit")
            passed = 50.0 <= ltd <= 100.0
            findings.append(ValidationFinding(
                rule=rule, passed=passed,
                expected_value="50% - 100%",
                actual_value=f"{round(ltd, 2)}%",
            ))

        # Non-performing loan ratio: 0-5%
        npl = data.get("non_performing_loans", 0.0)
        if total_loans > 0:
            npl_ratio = (npl / total_loans) * 100
            rule = ValidationRule("RS005", "NPL ratio reasonableness (0-5%)",
                                  "reasonableness", "warning", "RC-N", "npl_ratio")
            passed = 0.0 <= npl_ratio <= 5.0
            findings.append(ValidationFinding(
                rule=rule, passed=passed,
                expected_value="0% - 5%",
                actual_value=f"{round(npl_ratio, 2)}%",
            ))

        # Capital adequacy: CET1 ratio > 0 and < 30%
        cet1_ratio = data.get("cet1_ratio", None)
        if cet1_ratio is not None:
            rule = ValidationRule("RS006", "CET1 ratio reasonableness (0-30%)",
                                  "reasonableness", "warning", "RC-R", "cet1_ratio")
            passed = 0 < cet1_ratio < 0.30
            findings.append(ValidationFinding(
                rule=rule, passed=passed,
                expected_value="0% - 30%",
                actual_value=f"{round(cet1_ratio * 100, 2)}%",
            ))

        return findings

    # ------------------------------------------------------------------
    # XBRL validation
    # ------------------------------------------------------------------

    def validate_xbrl_taxonomy(self, xbrl_data: dict[str, Any]) -> list[ValidationFinding]:
        """Validate XBRL instance against taxonomy rules."""
        findings: list[ValidationFinding] = []

        # Check required contexts
        rule_ctx = ValidationRule("XB001", "XBRL: Required context present",
                                  "xbrl", "error")
        has_context = "context" in xbrl_data and xbrl_data["context"] is not None
        findings.append(ValidationFinding(
            rule=rule_ctx, passed=has_context,
            message=None if has_context else "Missing required XBRL context element",
        ))

        # Check entity identifier
        rule_entity = ValidationRule("XB002", "XBRL: Entity identifier present",
                                     "xbrl", "error")
        has_entity = "entity_id" in xbrl_data and xbrl_data["entity_id"]
        findings.append(ValidationFinding(
            rule=rule_entity, passed=has_entity,
            message=None if has_entity else "Missing entity identifier in XBRL",
        ))

        # Check period
        rule_period = ValidationRule("XB003", "XBRL: Reporting period specified",
                                     "xbrl", "error")
        has_period = "period_end" in xbrl_data and xbrl_data["period_end"]
        findings.append(ValidationFinding(
            rule=rule_period, passed=has_period,
            message=None if has_period else "Missing reporting period in XBRL",
        ))

        # Check taxonomy namespace
        rule_ns = ValidationRule("XB004", "XBRL: Valid taxonomy namespace",
                                 "xbrl", "error")
        ns = xbrl_data.get("taxonomy_namespace", "")
        valid_ns = ns.startswith("http://") or ns.startswith("https://")
        findings.append(ValidationFinding(
            rule=rule_ns, passed=valid_ns,
            expected_value="Valid URI",
            actual_value=ns or "(empty)",
        ))

        # Check for duplicate facts
        facts = xbrl_data.get("facts", [])
        rule_dup = ValidationRule("XB005", "XBRL: No duplicate facts",
                                  "xbrl", "warning")
        seen: set[str] = set()
        duplicates = []
        for fact in facts:
            key = f"{fact.get('concept', '')}_{fact.get('context_ref', '')}"
            if key in seen:
                duplicates.append(key)
            seen.add(key)
        findings.append(ValidationFinding(
            rule=rule_dup, passed=len(duplicates) == 0,
            message=None if not duplicates else f"Duplicate facts found: {len(duplicates)}",
        ))

        # Check calculation linkbase consistency
        calc_linkbase = xbrl_data.get("calculation_linkbase", {})
        for parent_concept, children in calc_linkbase.items():
            rule_calc = ValidationRule(
                f"XB006_{parent_concept}",
                f"XBRL: Calculation linkbase - {parent_concept}",
                "xbrl", "error",
            )
            parent_val = xbrl_data.get("values", {}).get(parent_concept, 0.0)
            child_sum = sum(
                xbrl_data.get("values", {}).get(c.get("concept", ""), 0.0) * c.get("weight", 1)
                for c in children
            )
            passed = math.isclose(parent_val, child_sum, rel_tol=1e-4, abs_tol=0.01)
            findings.append(ValidationFinding(
                rule=rule_calc, passed=passed,
                expected_value=str(round(child_sum, 2)),
                actual_value=str(round(parent_val, 2)),
            ))

        return findings

    def validate_xbrl_dimensions(self, xbrl_data: dict[str, Any]) -> list[ValidationFinding]:
        """Validate dimensional consistency in XBRL facts."""
        findings: list[ValidationFinding] = []

        facts = xbrl_data.get("facts", [])
        valid_dimensions = xbrl_data.get("valid_dimensions", set())

        for fact in facts:
            dims = fact.get("dimensions", {})
            for dim_name in dims:
                rule = ValidationRule(
                    f"XB007_{fact.get('concept', 'unknown')}_{dim_name}",
                    f"XBRL: Valid dimension {dim_name}",
                    "xbrl", "error",
                )
                is_valid = dim_name in valid_dimensions if valid_dimensions else True
                findings.append(ValidationFinding(
                    rule=rule, passed=is_valid,
                    message=None if is_valid else f"Unknown dimension: {dim_name}",
                ))

        return findings

    # ------------------------------------------------------------------
    # Calculation validations
    # ------------------------------------------------------------------

    def validate_rwa_calculation(self, data: dict[str, Any]) -> list[ValidationFinding]:
        """Validate RWA computation from exposure components."""
        findings: list[ValidationFinding] = []

        gov = data.get("government_bonds_exposure", 0.0) * 0.0
        bank = data.get("bank_exposure", 0.0) * 0.20
        mortgage = data.get("mortgage_exposure", 0.0) * 0.50
        corporate = data.get("corporate_exposure", 0.0) * 1.00
        subprime = data.get("subprime_exposure", 0.0) * 1.50
        other = data.get("other_exposure", 0.0) * 1.00

        computed_rwa = gov + bank + mortgage + corporate + subprime + other
        reported_rwa = data.get("total_rwa", 0.0)

        rule = ValidationRule("CL001", "RWA computation from standardized approach",
                              "calculation", "error", "RC-R", "total_rwa")
        passed = math.isclose(computed_rwa, reported_rwa, rel_tol=1e-4, abs_tol=1.0)
        findings.append(ValidationFinding(
            rule=rule, passed=passed,
            expected_value=str(round(computed_rwa, 2)),
            actual_value=str(round(reported_rwa, 2)),
        ))
        return findings

    def validate_capital_ratios(self, data: dict[str, Any]) -> list[ValidationFinding]:
        """Validate that reported capital ratios match capital / RWA."""
        findings: list[ValidationFinding] = []

        rwa = data.get("total_rwa", 0.0)
        if rwa <= 0:
            return findings

        for cap_field, ratio_field, label in [
            ("cet1_capital", "cet1_ratio", "CET1"),
            ("tier1_capital", "tier1_ratio", "Tier 1"),
            ("total_regulatory_capital", "total_capital_ratio", "Total Capital"),
        ]:
            cap = data.get(cap_field, 0.0)
            reported_ratio = data.get(ratio_field, 0.0)
            computed_ratio = cap / rwa
            rule = ValidationRule(
                f"CL002_{ratio_field}", f"{label} ratio = {label} capital / RWA",
                "calculation", "error", "RC-R", ratio_field,
            )
            passed = math.isclose(computed_ratio, reported_ratio, rel_tol=1e-4, abs_tol=0.0001)
            findings.append(ValidationFinding(
                rule=rule, passed=passed,
                expected_value=str(round(computed_ratio, 6)),
                actual_value=str(round(reported_ratio, 6)),
            ))
        return findings

    # ------------------------------------------------------------------
    # Full validation run
    # ------------------------------------------------------------------

    def run_all(
        self,
        data: dict[str, Any],
        prior_data: Optional[dict[str, Any]] = None,
        cross_report_data: Optional[dict[str, Any]] = None,
        xbrl_data: Optional[dict[str, Any]] = None,
        categories: Optional[list[str]] = None,
    ) -> ValidationReport:
        """Run all applicable validation rules and return a ValidationReport.

        Args:
            data: Current period report data.
            prior_data: Prior period data for trend analysis.
            cross_report_data: Another report's data for inter-report checks.
            xbrl_data: XBRL instance data for taxonomy validation.
            categories: If provided, only run these categories.
        """
        report = ValidationReport()
        cats = set(categories) if categories else None

        # Intra-report
        if cats is None or "intra_report" in cats:
            report.findings.extend(self.validate_balance_sheet_totals(data))
            report.findings.extend(self.validate_asset_components(data))
            report.findings.extend(self.validate_income_statement(data))
            report.findings.extend(self.validate_capital_components(data))
            report.findings.extend(self.validate_loan_detail(data))
            report.findings.extend(self.validate_off_balance_sheet(data))

        # Inter-report
        if (cats is None or "inter_report" in cats) and cross_report_data:
            report.findings.extend(self.validate_cross_report_assets(data, cross_report_data))
            report.findings.extend(self.validate_cross_report_capital(data, cross_report_data))

        # Trend analysis
        if (cats is None or "trend_analysis" in cats) and prior_data:
            report.findings.extend(self.validate_trend(data, prior_data))

        # Reasonableness
        if cats is None or "reasonableness" in cats:
            report.findings.extend(self.validate_reasonableness(data))

        # XBRL
        if (cats is None or "xbrl" in cats) and xbrl_data:
            report.findings.extend(self.validate_xbrl_taxonomy(xbrl_data))
            report.findings.extend(self.validate_xbrl_dimensions(xbrl_data))

        # Calculation
        if cats is None or "calculation" in cats:
            report.findings.extend(self.validate_rwa_calculation(data))
            report.findings.extend(self.validate_capital_ratios(data))

        return report
