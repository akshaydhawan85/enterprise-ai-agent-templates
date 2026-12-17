"""Compliance checking: NCCI edits, LCD/NCD medical necessity, modifier validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from app.services.cpt_engine import CPTEngine, get_cpt_engine


@dataclass
class ComplianceIssue:
    """A single compliance finding."""
    check_type: str  # ncci_ptp, ncci_mue, lcd_ncd, age_sex, global_period, modifier
    code1: str
    code2: Optional[str] = None
    result: str = "fail"  # pass, fail, warning
    description: str = ""
    modifier_override: Optional[str] = None
    severity: str = "error"  # error, warning, info


@dataclass
class MUELimit:
    """Medically Unlikely Edit unit limit."""
    code: str
    max_units: int
    adjudication: str  # claim_line, day, encounter
    rationale: str = ""


@dataclass
class LCDCoverage:
    """Local Coverage Determination coverage rule."""
    lcd_id: str
    lcd_title: str
    procedure_code: str
    covered_diagnoses: list[str] = field(default_factory=list)
    non_covered_diagnoses: list[str] = field(default_factory=list)
    documentation_requirements: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# MUE reference data
# ---------------------------------------------------------------------------

MUE_DATABASE: dict[str, MUELimit] = {
    "99213": MUELimit(code="99213", max_units=1, adjudication="day", rationale="One E/M per day per provider"),
    "99214": MUELimit(code="99214", max_units=1, adjudication="day"),
    "99215": MUELimit(code="99215", max_units=1, adjudication="day"),
    "99223": MUELimit(code="99223", max_units=1, adjudication="encounter"),
    "99232": MUELimit(code="99232", max_units=1, adjudication="day"),
    "27447": MUELimit(code="27447", max_units=1, adjudication="day",
                      rationale="One TKA per side per encounter"),
    "27130": MUELimit(code="27130", max_units=1, adjudication="day"),
    "44970": MUELimit(code="44970", max_units=1, adjudication="encounter",
                      rationale="One appendectomy per patient lifetime"),
    "45378": MUELimit(code="45378", max_units=1, adjudication="day"),
    "45380": MUELimit(code="45380", max_units=4, adjudication="day",
                      rationale="Up to 4 biopsy sites per session"),
    "45385": MUELimit(code="45385", max_units=4, adjudication="day",
                      rationale="Up to 4 polypectomy sites per session"),
    "93000": MUELimit(code="93000", max_units=3, adjudication="day",
                      rationale="Repeat EKG if clinical change"),
    "71046": MUELimit(code="71046", max_units=2, adjudication="day"),
    "36556": MUELimit(code="36556", max_units=2, adjudication="day",
                      rationale="Up to 2 central lines"),
    "93306": MUELimit(code="93306", max_units=1, adjudication="day"),
    "93458": MUELimit(code="93458", max_units=1, adjudication="day"),
}

# ---------------------------------------------------------------------------
# LCD/NCD medical necessity rules
# ---------------------------------------------------------------------------

LCD_DATABASE: list[LCDCoverage] = [
    LCDCoverage(
        lcd_id="L33224",
        lcd_title="Colonoscopy and Flexible Sigmoidoscopy",
        procedure_code="45378",
        covered_diagnoses=["K63.5", "K92.1", "K92.2", "Z12.11", "Z86.010", "Z80.0", "D12.0", "D12.6"],
        documentation_requirements=["Indication for procedure documented", "Prior screening date if applicable"],
    ),
    LCDCoverage(
        lcd_id="L33224",
        lcd_title="Colonoscopy with Polypectomy",
        procedure_code="45385",
        covered_diagnoses=["K63.5", "D12.0", "D12.2", "D12.3", "D12.6", "K92.1"],
        documentation_requirements=["Polyp location documented", "Pathology ordered"],
    ),
    LCDCoverage(
        lcd_id="L35064",
        lcd_title="Cardiac Catheterization",
        procedure_code="93458",
        covered_diagnoses=["I20.0", "I20.9", "I21.9", "I25.10", "I25.110", "R07.9", "I50.9"],
        documentation_requirements=["Chest pain evaluation documented", "Non-invasive testing results"],
    ),
    LCDCoverage(
        lcd_id="L33757",
        lcd_title="Total Knee Arthroplasty",
        procedure_code="27447",
        covered_diagnoses=["M17.0", "M17.10", "M17.11", "M17.12", "M17.9"],
        documentation_requirements=["Failed conservative treatment documented",
                                    "X-ray findings documented",
                                    "Functional limitation assessment"],
    ),
    LCDCoverage(
        lcd_id="L35936",
        lcd_title="Echocardiography",
        procedure_code="93306",
        covered_diagnoses=["I50.9", "I50.21", "I50.22", "I50.23", "R00.0", "R00.1", "I34.0", "I35.0"],
        documentation_requirements=["Clinical indication documented"],
    ),
    LCDCoverage(
        lcd_id="L35089",
        lcd_title="Chest X-Ray",
        procedure_code="71046",
        covered_diagnoses=["R05.9", "R06.00", "J18.9", "R07.9", "J44.1", "J45.909"],
        documentation_requirements=["Clinical indication documented"],
    ),
]

# Age/sex edits
AGE_SEX_EDITS: list[dict] = [
    {"code": "27447", "min_age": 18, "max_age": None, "sex": None,
     "reason": "Total knee arthroplasty generally performed on adults"},
    {"code": "99381", "min_age": 0, "max_age": 1, "sex": None,
     "reason": "Preventive visit for infant/child under 1 year"},
    {"code": "59400", "min_age": 12, "max_age": 55, "sex": "F",
     "reason": "Obstetric care applicable to females of reproductive age"},
]

# Global surgery period data
GLOBAL_PERIOD_MAP: dict[str, int] = {
    "27447": 90, "27130": 90, "44970": 90, "44960": 90,
    "47563": 90, "33533": 90,
    "45378": 0, "45380": 0, "45385": 0,
    "93000": 0, "93306": 0, "93458": 0,
    "36556": 0, "31500": 0,
    "71046": 0, "74177": 0,
}


class ComplianceChecker:
    """Compliance validation engine for medical coding."""

    def __init__(self, cpt_engine: Optional[CPTEngine] = None) -> None:
        self._cpt = cpt_engine or get_cpt_engine()

    def check_all(
        self,
        procedure_codes: list[str],
        diagnosis_codes: list[str],
        modifiers: Optional[dict[str, list[str]]] = None,
        units: Optional[dict[str, int]] = None,
        patient_age: Optional[int] = None,
        patient_sex: Optional[str] = None,
    ) -> list[ComplianceIssue]:
        """Run all compliance checks and return findings."""
        issues: list[ComplianceIssue] = []
        modifiers = modifiers or {}
        units = units or {}

        # NCCI PTP edits
        issues.extend(self.check_ncci_ptp(procedure_codes, modifiers))

        # NCCI MUE
        issues.extend(self.check_mue(procedure_codes, units))

        # LCD/NCD medical necessity
        issues.extend(self.check_medical_necessity(procedure_codes, diagnosis_codes))

        # Modifier validation
        for code, mods in modifiers.items():
            for mod in mods:
                issues.extend(self.validate_modifier_compliance(code, mod))

        # Age/sex edits
        if patient_age is not None or patient_sex is not None:
            issues.extend(self.check_age_sex(procedure_codes, patient_age, patient_sex))

        # Global surgery period (check pairs of surgical codes)
        issues.extend(self.check_global_period_conflicts(procedure_codes))

        return issues

    def check_ncci_ptp(
        self, codes: list[str], modifiers: Optional[dict[str, list[str]]] = None
    ) -> list[ComplianceIssue]:
        """Check NCCI Procedure-to-Procedure edits."""
        modifiers = modifiers or {}
        issues: list[ComplianceIssue] = []
        checked: set[tuple] = set()

        for i, c1 in enumerate(codes):
            for j, c2 in enumerate(codes):
                if i >= j:
                    continue
                pair = (min(c1, c2), max(c1, c2))
                if pair in checked:
                    continue
                checked.add(pair)

                edit = self._cpt.check_ncci_edits(c1, c2)
                if edit:
                    # Check if modifier can bypass
                    c2_mods = modifiers.get(edit.column2_code, [])
                    has_bypass = edit.modifier_allowed and any(
                        m in ("59", "XE", "XS", "XP", "XU") for m in c2_mods
                    )

                    if has_bypass:
                        issues.append(ComplianceIssue(
                            check_type="ncci_ptp",
                            code1=edit.column1_code,
                            code2=edit.column2_code,
                            result="warning",
                            description=f"NCCI edit between {edit.column1_code} and {edit.column2_code} "
                                        f"bypassed with modifier. Ensure documentation supports distinct service.",
                            modifier_override=c2_mods[0] if c2_mods else None,
                            severity="warning",
                        ))
                    else:
                        result = "fail" if not edit.modifier_allowed else "fail"
                        issues.append(ComplianceIssue(
                            check_type="ncci_ptp",
                            code1=edit.column1_code,
                            code2=edit.column2_code,
                            result=result,
                            description=f"NCCI PTP edit: {edit.column2_code} is bundled with "
                                        f"{edit.column1_code}. {edit.ptp_edit_rationale}. "
                                        f"Modifier bypass: {'allowed' if edit.modifier_allowed else 'NOT allowed'}.",
                            severity="error",
                        ))
        return issues

    def check_mue(
        self, codes: list[str], units: Optional[dict[str, int]] = None
    ) -> list[ComplianceIssue]:
        """Check Medically Unlikely Edits (unit limits)."""
        units = units or {}
        issues: list[ComplianceIssue] = []

        for code in codes:
            mue = MUE_DATABASE.get(code)
            if mue:
                reported_units = units.get(code, 1)
                if reported_units > mue.max_units:
                    issues.append(ComplianceIssue(
                        check_type="ncci_mue",
                        code1=code,
                        result="fail",
                        description=f"MUE violation: {code} reported with {reported_units} units, "
                                    f"max allowed is {mue.max_units} per {mue.adjudication}. "
                                    f"{mue.rationale}",
                        severity="error",
                    ))
                elif reported_units == mue.max_units and mue.max_units > 1:
                    issues.append(ComplianceIssue(
                        check_type="ncci_mue",
                        code1=code,
                        result="warning",
                        description=f"MUE notice: {code} at maximum allowed units ({mue.max_units}). "
                                    f"Ensure documentation supports each unit.",
                        severity="warning",
                    ))
        return issues

    def check_medical_necessity(
        self, procedure_codes: list[str], diagnosis_codes: list[str]
    ) -> list[ComplianceIssue]:
        """Check LCD/NCD medical necessity (procedure supported by diagnosis)."""
        issues: list[ComplianceIssue] = []

        for lcd in LCD_DATABASE:
            if lcd.procedure_code not in procedure_codes:
                continue

            # Check if any linked diagnosis supports the procedure
            dx_set = set(diagnosis_codes)
            covered = any(dx in dx_set for dx in lcd.covered_diagnoses)

            if not covered:
                # Check prefix match (e.g., K63.5 covers K63.5x)
                prefix_covered = False
                for dx in diagnosis_codes:
                    for covered_dx in lcd.covered_diagnoses:
                        if dx.startswith(covered_dx) or covered_dx.startswith(dx):
                            prefix_covered = True
                            break
                    if prefix_covered:
                        break

                if not prefix_covered:
                    issues.append(ComplianceIssue(
                        check_type="lcd_ncd",
                        code1=lcd.procedure_code,
                        result="fail",
                        description=f"LCD {lcd.lcd_id} ({lcd.lcd_title}): Procedure {lcd.procedure_code} "
                                    f"is not supported by any linked diagnosis. "
                                    f"Covered diagnoses include: {', '.join(lcd.covered_diagnoses[:5])}",
                        severity="error",
                    ))
        return issues

    def validate_modifier_compliance(self, code: str, modifier: str) -> list[ComplianceIssue]:
        """Validate a modifier is appropriate for the given code."""
        issues: list[ComplianceIssue] = []
        validation = self._cpt.validate_modifier(code, modifier)

        if not validation["valid"]:
            issues.append(ComplianceIssue(
                check_type="modifier",
                code1=code,
                result="fail",
                description=f"Invalid modifier {modifier} for {code}: {validation['reason']}",
                severity="error",
            ))
        return issues

    def check_age_sex(
        self, codes: list[str], age: Optional[int], sex: Optional[str]
    ) -> list[ComplianceIssue]:
        """Check age and sex appropriateness for procedure codes."""
        issues: list[ComplianceIssue] = []
        for edit in AGE_SEX_EDITS:
            if edit["code"] not in codes:
                continue
            if age is not None:
                if edit["min_age"] is not None and age < edit["min_age"]:
                    issues.append(ComplianceIssue(
                        check_type="age_sex",
                        code1=edit["code"],
                        result="fail",
                        description=f"Age edit: Patient age {age} is below minimum {edit['min_age']} "
                                    f"for {edit['code']}. {edit['reason']}",
                        severity="error",
                    ))
                if edit["max_age"] is not None and age > edit["max_age"]:
                    issues.append(ComplianceIssue(
                        check_type="age_sex",
                        code1=edit["code"],
                        result="fail",
                        description=f"Age edit: Patient age {age} exceeds maximum {edit['max_age']} "
                                    f"for {edit['code']}. {edit['reason']}",
                        severity="error",
                    ))
            if sex is not None and edit["sex"] is not None:
                if sex.upper() != edit["sex"]:
                    issues.append(ComplianceIssue(
                        check_type="age_sex",
                        code1=edit["code"],
                        result="fail",
                        description=f"Sex edit: {edit['code']} is restricted to sex={edit['sex']}, "
                                    f"but patient sex is {sex}. {edit['reason']}",
                        severity="error",
                    ))
        return issues

    def check_global_period_conflicts(self, codes: list[str]) -> list[ComplianceIssue]:
        """Check for procedures that conflict with another procedure's global period."""
        issues: list[ComplianceIssue] = []
        surgical_codes = [c for c in codes if GLOBAL_PERIOD_MAP.get(c, 0) > 0]
        if len(surgical_codes) > 1:
            for i, c1 in enumerate(surgical_codes):
                for j, c2 in enumerate(surgical_codes):
                    if i >= j:
                        continue
                    issues.append(ComplianceIssue(
                        check_type="global_period",
                        code1=c1,
                        code2=c2,
                        result="warning",
                        description=f"Both {c1} (global={GLOBAL_PERIOD_MAP[c1]}d) and {c2} "
                                    f"(global={GLOBAL_PERIOD_MAP[c2]}d) are major surgical procedures. "
                                    f"Verify they are not within each other's global period. "
                                    f"Consider modifier -79 if unrelated.",
                        severity="warning",
                    ))
        return issues


# Module-level singleton
_checker: ComplianceChecker | None = None


def get_compliance_checker() -> ComplianceChecker:
    global _checker
    if _checker is None:
        _checker = ComplianceChecker()
    return _checker
