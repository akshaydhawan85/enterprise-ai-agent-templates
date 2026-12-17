"""CPT/HCPCS code engine: assignment, modifier selection, bundling rules (CCI edits)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CPTCode:
    """Represents a single CPT or HCPCS code."""
    code: str
    description: str
    category: str  # E/M, Surgery, Radiology, Pathology, Medicine, HCPCS
    subcategory: str = ""
    work_rvu: float = 0.0
    pe_rvu: float = 0.0
    mp_rvu: float = 0.0
    total_rvu: float = 0.0
    global_period: int = 0  # 0, 10, 90 days
    is_add_on: bool = False
    requires_primary: list[str] = field(default_factory=list)
    bundled_components: list[str] = field(default_factory=list)
    valid_modifiers: list[str] = field(default_factory=list)
    professional_component: bool = True
    technical_component: bool = True
    bilateral_eligible: bool = False
    multiple_procedure_discount: bool = True
    status: str = "active"  # active, deleted, revised


@dataclass
class Modifier:
    """CPT/HCPCS modifier."""
    code: str
    description: str
    applies_to: list[str] = field(default_factory=list)  # E/M, Surgery, etc.
    ncci_override: bool = False


@dataclass
class NCCIEdit:
    """NCCI Column 1/Column 2 edit pair."""
    column1_code: str  # comprehensive code
    column2_code: str  # component code
    modifier_allowed: bool  # can modifier bypass the edit
    effective_date: str = "2024-01-01"
    deletion_date: str = ""
    ptp_edit_rationale: str = ""


@dataclass
class EMLevel:
    """Evaluation and Management level determination."""
    cpt_code: str
    level: int  # 1-5
    mdm_complexity: str  # straightforward, low, moderate, high
    problems_addressed: int = 0
    data_reviewed: str = ""
    risk_level: str = ""
    time_based: bool = False
    total_time_minutes: int = 0


# ---------------------------------------------------------------------------
# CPT reference data
# ---------------------------------------------------------------------------

CPT_DATABASE: dict[str, CPTCode] = {
    # E&M - Office Visits
    "99213": CPTCode(code="99213", description="Office visit, established patient, low complexity",
                     category="E/M", subcategory="Office Visit", work_rvu=1.30, pe_rvu=1.46,
                     mp_rvu=0.10, total_rvu=2.86, global_period=0),
    "99214": CPTCode(code="99214", description="Office visit, established patient, moderate complexity",
                     category="E/M", subcategory="Office Visit", work_rvu=1.92, pe_rvu=1.82,
                     mp_rvu=0.15, total_rvu=3.89, global_period=0),
    "99215": CPTCode(code="99215", description="Office visit, established patient, high complexity",
                     category="E/M", subcategory="Office Visit", work_rvu=2.80, pe_rvu=2.11,
                     mp_rvu=0.22, total_rvu=5.13, global_period=0),
    # E&M - Hospital
    "99221": CPTCode(code="99221", description="Initial hospital care, low complexity",
                     category="E/M", subcategory="Hospital Inpatient", work_rvu=2.02, pe_rvu=1.18,
                     mp_rvu=0.30, total_rvu=3.50, global_period=0),
    "99222": CPTCode(code="99222", description="Initial hospital care, moderate complexity",
                     category="E/M", subcategory="Hospital Inpatient", work_rvu=2.61, pe_rvu=1.47,
                     mp_rvu=0.39, total_rvu=4.47, global_period=0),
    "99223": CPTCode(code="99223", description="Initial hospital care, high complexity",
                     category="E/M", subcategory="Hospital Inpatient", work_rvu=3.86, pe_rvu=2.03,
                     mp_rvu=0.57, total_rvu=6.46, global_period=0),
    "99231": CPTCode(code="99231", description="Subsequent hospital care, low complexity",
                     category="E/M", subcategory="Hospital Subsequent", work_rvu=0.76, pe_rvu=0.65,
                     mp_rvu=0.11, total_rvu=1.52, global_period=0),
    "99232": CPTCode(code="99232", description="Subsequent hospital care, moderate complexity",
                     category="E/M", subcategory="Hospital Subsequent", work_rvu=1.39, pe_rvu=0.91,
                     mp_rvu=0.19, total_rvu=2.49, global_period=0),
    "99233": CPTCode(code="99233", description="Subsequent hospital care, high complexity",
                     category="E/M", subcategory="Hospital Subsequent", work_rvu=2.00, pe_rvu=1.16,
                     mp_rvu=0.27, total_rvu=3.43, global_period=0),
    # E&M - ED
    "99281": CPTCode(code="99281", description="ED visit, self-limited problem",
                     category="E/M", subcategory="Emergency", work_rvu=0.48, pe_rvu=0.63,
                     mp_rvu=0.05, total_rvu=1.16, global_period=0),
    "99285": CPTCode(code="99285", description="ED visit, high severity/immediate threat",
                     category="E/M", subcategory="Emergency", work_rvu=3.80, pe_rvu=3.01,
                     mp_rvu=0.47, total_rvu=7.28, global_period=0),

    # Surgery - Orthopedic
    "27447": CPTCode(code="27447", description="Total knee arthroplasty",
                     category="Surgery", subcategory="Musculoskeletal", work_rvu=20.72, pe_rvu=21.79,
                     mp_rvu=3.50, total_rvu=46.01, global_period=90, bilateral_eligible=True,
                     valid_modifiers=["LT", "RT", "50", "59", "76", "77"]),
    "27130": CPTCode(code="27130", description="Total hip arthroplasty",
                     category="Surgery", subcategory="Musculoskeletal", work_rvu=20.72, pe_rvu=22.14,
                     mp_rvu=3.63, total_rvu=46.49, global_period=90, bilateral_eligible=True,
                     valid_modifiers=["LT", "RT", "50", "59", "76", "77"]),

    # Surgery - GI
    "44960": CPTCode(code="44960", description="Appendectomy, open",
                     category="Surgery", subcategory="Digestive", work_rvu=11.60, pe_rvu=9.89,
                     mp_rvu=1.71, total_rvu=23.20, global_period=90),
    "44970": CPTCode(code="44970", description="Appendectomy, laparoscopic",
                     category="Surgery", subcategory="Digestive", work_rvu=11.44, pe_rvu=10.02,
                     mp_rvu=1.62, total_rvu=23.08, global_period=90),
    "47563": CPTCode(code="47563", description="Laparoscopic cholecystectomy with cholangiography",
                     category="Surgery", subcategory="Digestive", work_rvu=12.99, pe_rvu=11.08,
                     mp_rvu=1.74, total_rvu=25.81, global_period=90),
    "45378": CPTCode(code="45378", description="Colonoscopy, diagnostic",
                     category="Surgery", subcategory="Digestive", work_rvu=3.36, pe_rvu=6.49,
                     mp_rvu=0.34, total_rvu=10.19, global_period=0),
    "45380": CPTCode(code="45380", description="Colonoscopy with biopsy",
                     category="Surgery", subcategory="Digestive", work_rvu=4.57, pe_rvu=6.73,
                     mp_rvu=0.42, total_rvu=11.72, global_period=0,
                     bundled_components=["45378"]),
    "45385": CPTCode(code="45385", description="Colonoscopy with snare polypectomy",
                     category="Surgery", subcategory="Digestive", work_rvu=5.20, pe_rvu=7.01,
                     mp_rvu=0.52, total_rvu=12.73, global_period=0,
                     bundled_components=["45378", "45380"]),

    # Surgery - Cardiac
    "33533": CPTCode(code="33533", description="CABG using arterial graft, single",
                     category="Surgery", subcategory="Cardiovascular", work_rvu=42.79, pe_rvu=50.12,
                     mp_rvu=7.51, total_rvu=100.42, global_period=90),

    # Radiology
    "71046": CPTCode(code="71046", description="Chest X-ray, 2 views",
                     category="Radiology", subcategory="Diagnostic Radiology", work_rvu=0.22, pe_rvu=0.54,
                     mp_rvu=0.02, total_rvu=0.78, global_period=0),
    "74177": CPTCode(code="74177", description="CT abdomen and pelvis with contrast",
                     category="Radiology", subcategory="Diagnostic Radiology", work_rvu=1.82, pe_rvu=5.92,
                     mp_rvu=0.14, total_rvu=7.88, global_period=0),

    # Medicine - Cardiology
    "93000": CPTCode(code="93000", description="Electrocardiogram, 12-lead, with interpretation",
                     category="Medicine", subcategory="Cardiology", work_rvu=0.17, pe_rvu=0.43,
                     mp_rvu=0.01, total_rvu=0.61, global_period=0),
    "93306": CPTCode(code="93306", description="Echocardiography, transthoracic, complete",
                     category="Medicine", subcategory="Cardiology", work_rvu=1.50, pe_rvu=4.23,
                     mp_rvu=0.08, total_rvu=5.81, global_period=0),
    "93458": CPTCode(code="93458", description="Left heart catheterization with ventriculography",
                     category="Medicine", subcategory="Cardiology", work_rvu=5.25, pe_rvu=24.80,
                     mp_rvu=0.54, total_rvu=30.59, global_period=0),

    # Procedures
    "36556": CPTCode(code="36556", description="Central venous catheter placement, non-tunneled",
                     category="Surgery", subcategory="Cardiovascular", work_rvu=2.50, pe_rvu=4.22,
                     mp_rvu=0.25, total_rvu=6.97, global_period=0),
    "31500": CPTCode(code="31500", description="Intubation, endotracheal",
                     category="Surgery", subcategory="Respiratory", work_rvu=2.05, pe_rvu=1.32,
                     mp_rvu=0.32, total_rvu=3.69, global_period=0),
    "62270": CPTCode(code="62270", description="Lumbar puncture",
                     category="Surgery", subcategory="Nervous", work_rvu=1.98, pe_rvu=3.95,
                     mp_rvu=0.21, total_rvu=6.14, global_period=0),
}

# Modifier definitions
MODIFIERS: dict[str, Modifier] = {
    "25": Modifier(code="25", description="Significant, separately identifiable E/M service on same day as procedure",
                   applies_to=["E/M"]),
    "26": Modifier(code="26", description="Professional component",
                   applies_to=["Radiology", "Pathology"]),
    "TC": Modifier(code="TC", description="Technical component",
                   applies_to=["Radiology", "Pathology"]),
    "50": Modifier(code="50", description="Bilateral procedure",
                   applies_to=["Surgery"]),
    "51": Modifier(code="51", description="Multiple procedures",
                   applies_to=["Surgery"]),
    "59": Modifier(code="59", description="Distinct procedural service",
                   applies_to=["Surgery", "Medicine"], ncci_override=True),
    "76": Modifier(code="76", description="Repeat procedure by same physician",
                   applies_to=["Surgery", "Radiology", "Medicine"]),
    "77": Modifier(code="77", description="Repeat procedure by another physician",
                   applies_to=["Surgery", "Radiology", "Medicine"]),
    "78": Modifier(code="78", description="Unplanned return to OR during global period",
                   applies_to=["Surgery"]),
    "79": Modifier(code="79", description="Unrelated procedure during global period",
                   applies_to=["Surgery"]),
    "LT": Modifier(code="LT", description="Left side",
                   applies_to=["Surgery", "Radiology"]),
    "RT": Modifier(code="RT", description="Right side",
                   applies_to=["Surgery", "Radiology"]),
    "XE": Modifier(code="XE", description="Separate encounter",
                   applies_to=["Surgery", "Medicine"], ncci_override=True),
    "XS": Modifier(code="XS", description="Separate structure",
                   applies_to=["Surgery", "Medicine"], ncci_override=True),
    "XP": Modifier(code="XP", description="Separate practitioner",
                   applies_to=["Surgery", "Medicine"], ncci_override=True),
    "XU": Modifier(code="XU", description="Unusual non-overlapping service",
                   applies_to=["Surgery", "Medicine"], ncci_override=True),
}

# NCCI Procedure-to-Procedure edits
NCCI_PTP_EDITS: list[NCCIEdit] = [
    NCCIEdit(column1_code="45385", column2_code="45378", modifier_allowed=False,
             ptp_edit_rationale="Diagnostic colonoscopy is component of polypectomy"),
    NCCIEdit(column1_code="45385", column2_code="45380", modifier_allowed=True,
             ptp_edit_rationale="Biopsy may be separate from polypectomy at different site"),
    NCCIEdit(column1_code="45380", column2_code="45378", modifier_allowed=False,
             ptp_edit_rationale="Diagnostic colonoscopy is component of biopsy colonoscopy"),
    NCCIEdit(column1_code="93458", column2_code="93000", modifier_allowed=True,
             ptp_edit_rationale="EKG may be separately identifiable from catheterization"),
    NCCIEdit(column1_code="44970", column2_code="49320", modifier_allowed=True,
             ptp_edit_rationale="Diagnostic laparoscopy is component of lap appendectomy"),
    NCCIEdit(column1_code="27447", column2_code="27446", modifier_allowed=False,
             ptp_edit_rationale="Arthroplasty includes arthroplasty component"),
    NCCIEdit(column1_code="99223", column2_code="99213", modifier_allowed=True,
             ptp_edit_rationale="E/M on same day may be separately identifiable with mod-25"),
]

# E&M MDM complexity mapping (2021+ guidelines)
MDM_LEVELS = {
    "straightforward": {"level": 2, "outpatient_new": "99202", "outpatient_est": "99212",
                        "inpatient_initial": "99221", "inpatient_subsequent": "99231",
                        "emergency": "99282",
                        "problems": "1 self-limited", "data": "minimal", "risk": "minimal"},
    "low": {"level": 3, "outpatient_new": "99203", "outpatient_est": "99213",
            "inpatient_initial": "99221", "inpatient_subsequent": "99231",
            "emergency": "99283",
            "problems": "2+ self-limited or 1 chronic stable",
            "data": "limited", "risk": "low"},
    "moderate": {"level": 4, "outpatient_new": "99204", "outpatient_est": "99214",
                 "inpatient_initial": "99222", "inpatient_subsequent": "99232",
                 "emergency": "99284",
                 "problems": "1+ chronic with exacerbation or 2+ chronic stable",
                 "data": "moderate", "risk": "moderate (prescription drug management)"},
    "high": {"level": 5, "outpatient_new": "99205", "outpatient_est": "99215",
             "inpatient_initial": "99223", "inpatient_subsequent": "99233",
             "emergency": "99285",
             "problems": "1+ chronic illness with severe exacerbation or acute life-threatening",
             "data": "extensive", "risk": "high (hospitalization, drug requiring intensive monitoring)"},
}


class CPTEngine:
    """CPT/HCPCS code assignment, modifier selection, and bundling validation."""

    def __init__(self) -> None:
        self._db = CPT_DATABASE
        self._ncci = NCCI_PTP_EDITS

    def lookup(self, code: str) -> Optional[CPTCode]:
        """Look up a CPT code."""
        return self._db.get(code)

    def search(self, query: str, max_results: int = 20) -> list[CPTCode]:
        """Search codes by description or code prefix."""
        query_lower = query.lower().strip()
        results: list[CPTCode] = []
        for code_obj in self._db.values():
            if (query_lower in code_obj.code.lower() or
                    query_lower in code_obj.description.lower()):
                results.append(code_obj)
                if len(results) >= max_results:
                    break
        return results

    def determine_em_level(
        self,
        encounter_type: str,
        patient_type: str,
        mdm_complexity: str,
        total_time_minutes: int = 0,
    ) -> EMLevel:
        """Determine E&M level based on MDM complexity or time.

        Args:
            encounter_type: outpatient, inpatient_initial, inpatient_subsequent, emergency
            patient_type: new or established
            mdm_complexity: straightforward, low, moderate, high
            total_time_minutes: if >0, may upgrade level via time-based billing
        """
        mdm_data = MDM_LEVELS.get(mdm_complexity.lower())
        if mdm_data is None:
            mdm_data = MDM_LEVELS["moderate"]

        # Select the CPT code based on encounter context
        if encounter_type == "outpatient":
            key = "outpatient_new" if patient_type == "new" else "outpatient_est"
        elif encounter_type == "inpatient_initial":
            key = "inpatient_initial"
        elif encounter_type == "inpatient_subsequent":
            key = "inpatient_subsequent"
        elif encounter_type == "emergency":
            key = "emergency"
        else:
            key = "outpatient_est"

        cpt_code = mdm_data.get(key, "99214")

        return EMLevel(
            cpt_code=cpt_code,
            level=mdm_data["level"],
            mdm_complexity=mdm_complexity.lower(),
            data_reviewed=mdm_data["data"],
            risk_level=mdm_data["risk"],
            time_based=total_time_minutes > 0,
            total_time_minutes=total_time_minutes,
        )

    def check_ncci_edits(self, code1: str, code2: str) -> Optional[NCCIEdit]:
        """Check if two codes have an NCCI PTP edit (in either direction)."""
        for edit in self._ncci:
            if ((edit.column1_code == code1 and edit.column2_code == code2) or
                    (edit.column1_code == code2 and edit.column2_code == code1)):
                return edit
        return None

    def check_bundling(self, codes: list[str]) -> list[dict]:
        """Check all code pairs for bundling conflicts."""
        issues: list[dict] = []
        checked: set[tuple] = set()
        for i, c1 in enumerate(codes):
            for j, c2 in enumerate(codes):
                if i >= j:
                    continue
                pair = (min(c1, c2), max(c1, c2))
                if pair in checked:
                    continue
                checked.add(pair)

                edit = self.check_ncci_edits(c1, c2)
                if edit:
                    issues.append({
                        "column1": edit.column1_code,
                        "column2": edit.column2_code,
                        "modifier_allowed": edit.modifier_allowed,
                        "rationale": edit.ptp_edit_rationale,
                    })

                # Check component bundling
                code1_obj = self._db.get(c1)
                if code1_obj and c2 in code1_obj.bundled_components:
                    issues.append({
                        "comprehensive": c1,
                        "component": c2,
                        "type": "component_bundling",
                        "rationale": f"{c2} is a component of {c1} and should not be separately reported",
                    })
                code2_obj = self._db.get(c2)
                if code2_obj and c1 in code2_obj.bundled_components:
                    issues.append({
                        "comprehensive": c2,
                        "component": c1,
                        "type": "component_bundling",
                        "rationale": f"{c1} is a component of {c2} and should not be separately reported",
                    })
        return issues

    def suggest_modifiers(self, code: str, context: dict) -> list[str]:
        """Suggest appropriate modifiers based on code and context.

        Context keys: laterality, same_day_em, repeat_procedure, distinct_service,
                      bilateral, global_period_return, professional_only, technical_only
        """
        suggestions: list[str] = []
        code_obj = self._db.get(code)

        if context.get("laterality") == "left":
            suggestions.append("LT")
        elif context.get("laterality") == "right":
            suggestions.append("RT")
        elif context.get("bilateral") and (code_obj and code_obj.bilateral_eligible):
            suggestions.append("50")

        if context.get("same_day_em") and code_obj and code_obj.category == "E/M":
            suggestions.append("25")

        if context.get("distinct_service"):
            suggestions.append("59")

        if context.get("repeat_procedure"):
            if context.get("same_physician", True):
                suggestions.append("76")
            else:
                suggestions.append("77")

        if context.get("global_period_return"):
            if context.get("related"):
                suggestions.append("78")
            else:
                suggestions.append("79")

        if context.get("professional_only"):
            suggestions.append("26")
        elif context.get("technical_only"):
            suggestions.append("TC")

        return suggestions

    def validate_modifier(self, code: str, modifier: str) -> dict:
        """Validate a modifier is appropriate for the given code."""
        code_obj = self._db.get(code)
        mod_obj = MODIFIERS.get(modifier)

        result = {"code": code, "modifier": modifier, "valid": False, "reason": ""}

        if mod_obj is None:
            result["reason"] = f"Unknown modifier: {modifier}"
            return result

        if code_obj is None:
            result["valid"] = True
            result["reason"] = "Code not in reference database; modifier accepted"
            return result

        if code_obj.valid_modifiers and modifier not in code_obj.valid_modifiers:
            result["reason"] = f"Modifier {modifier} is not in the valid modifier list for {code}"
            return result

        if code_obj.category not in mod_obj.applies_to:
            result["reason"] = f"Modifier {modifier} does not apply to {code_obj.category} codes"
            return result

        if modifier == "50" and not code_obj.bilateral_eligible:
            result["reason"] = f"Code {code} is not eligible for bilateral modifier"
            return result

        result["valid"] = True
        result["reason"] = f"Modifier {modifier} is appropriate for {code}"
        return result

    def get_add_on_requirements(self, code: str) -> Optional[list[str]]:
        """Check if a code is an add-on and return required primary codes."""
        code_obj = self._db.get(code)
        if code_obj and code_obj.is_add_on:
            return code_obj.requires_primary
        return None

    def calculate_multiple_procedure_reduction(self, codes: list[str]) -> list[dict]:
        """Apply MPPR: highest-RVU procedure at 100%, subsequent at 50%."""
        priced: list[tuple[str, CPTCode]] = []
        for c in codes:
            code_obj = self._db.get(c)
            if code_obj and code_obj.category == "Surgery" and not code_obj.is_add_on:
                priced.append((c, code_obj))

        if len(priced) <= 1:
            return [{"code": c, "reduction": 0, "factor": 1.0} for c, _ in priced]

        priced.sort(key=lambda x: x[1].total_rvu, reverse=True)
        result = []
        for i, (c, obj) in enumerate(priced):
            if i == 0:
                result.append({"code": c, "reduction": 0, "factor": 1.0})
            else:
                result.append({"code": c, "reduction": 50, "factor": 0.5})
        return result


# Module-level singleton
_engine: CPTEngine | None = None


def get_cpt_engine() -> CPTEngine:
    global _engine
    if _engine is None:
        _engine = CPTEngine()
    return _engine
