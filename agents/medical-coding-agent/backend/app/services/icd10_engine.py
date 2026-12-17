"""ICD-10-CM/PCS code engine: lookup, hierarchy navigation, crosswalks, validation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ICD10Code:
    """Represents a single ICD-10-CM or ICD-10-PCS code."""
    code: str
    description: str
    is_billable: bool = True
    is_placeholder: bool = False
    chapter: str = ""
    block: str = ""
    category: str = ""
    parent_code: Optional[str] = None
    children: list[str] = field(default_factory=list)
    includes_notes: list[str] = field(default_factory=list)
    excludes1: list[str] = field(default_factory=list)
    excludes2: list[str] = field(default_factory=list)
    code_first: Optional[str] = None
    use_additional: Optional[str] = None
    laterality: Optional[str] = None
    seventh_char_options: dict[str, str] = field(default_factory=dict)


@dataclass
class CrosswalkResult:
    """ICD-9 to ICD-10 crosswalk mapping."""
    icd9_code: str
    icd10_codes: list[str]
    mapping_type: str  # "exact", "approximate", "one_to_many"
    notes: str = ""


# ---------------------------------------------------------------------------
# ICD-10-CM reference data (representative subset)
# ---------------------------------------------------------------------------

ICD10_CM_DATABASE: dict[str, ICD10Code] = {
    "R07": ICD10Code(code="R07", description="Pain in throat and chest", is_billable=False,
                     chapter="XVIII", block="R00-R09", category="R07",
                     children=["R07.0", "R07.1", "R07.8", "R07.9"]),
    "R07.9": ICD10Code(code="R07.9", description="Chest pain, unspecified", chapter="XVIII",
                       block="R00-R09", category="R07", parent_code="R07"),
    "R07.89": ICD10Code(code="R07.89", description="Other chest pain", chapter="XVIII",
                        block="R00-R09", category="R07", parent_code="R07"),

    "I10": ICD10Code(code="I10", description="Essential (primary) hypertension", chapter="IX",
                     block="I10-I16", category="I10"),
    "I20": ICD10Code(code="I20", description="Angina pectoris", is_billable=False,
                     chapter="IX", block="I20-I25", category="I20",
                     children=["I20.0", "I20.1", "I20.8", "I20.9"]),
    "I20.0": ICD10Code(code="I20.0", description="Unstable angina", chapter="IX",
                       block="I20-I25", category="I20", parent_code="I20"),
    "I20.9": ICD10Code(code="I20.9", description="Angina pectoris, unspecified", chapter="IX",
                       block="I20-I25", category="I20", parent_code="I20"),
    "I21.9": ICD10Code(code="I21.9", description="Acute myocardial infarction, unspecified",
                       chapter="IX", block="I20-I25", category="I21"),
    "I21.3": ICD10Code(code="I21.3", description="ST elevation (STEMI) myocardial infarction of unspecified site",
                       chapter="IX", block="I20-I25", category="I21"),
    "I21.4": ICD10Code(code="I21.4", description="Non-ST elevation (NSTEMI) myocardial infarction",
                       chapter="IX", block="I20-I25", category="I21"),
    "I48.91": ICD10Code(code="I48.91", description="Unspecified atrial fibrillation", chapter="IX",
                        block="I30-I5A", category="I48"),

    "I50": ICD10Code(code="I50", description="Heart failure", is_billable=False,
                     chapter="IX", block="I30-I5A", category="I50",
                     children=["I50.1", "I50.2", "I50.3", "I50.4", "I50.9"]),
    "I50.9": ICD10Code(code="I50.9", description="Heart failure, unspecified", chapter="IX",
                       block="I30-I5A", category="I50", parent_code="I50"),
    "I50.21": ICD10Code(code="I50.21", description="Acute systolic (congestive) heart failure",
                        chapter="IX", block="I30-I5A", category="I50", parent_code="I50"),
    "I50.22": ICD10Code(code="I50.22", description="Chronic systolic (congestive) heart failure",
                        chapter="IX", block="I30-I5A", category="I50", parent_code="I50"),
    "I50.23": ICD10Code(code="I50.23", description="Acute on chronic systolic heart failure",
                        chapter="IX", block="I30-I5A", category="I50", parent_code="I50"),
    "I50.31": ICD10Code(code="I50.31", description="Acute diastolic (congestive) heart failure",
                        chapter="IX", block="I30-I5A", category="I50", parent_code="I50"),
    "I50.32": ICD10Code(code="I50.32", description="Chronic diastolic (congestive) heart failure",
                        chapter="IX", block="I30-I5A", category="I50", parent_code="I50"),
    "I50.33": ICD10Code(code="I50.33", description="Acute on chronic diastolic heart failure",
                        chapter="IX", block="I30-I5A", category="I50", parent_code="I50"),

    "J15.1": ICD10Code(code="J15.1", description="Pneumonia due to Pseudomonas", chapter="X",
                       block="J09-J18", category="J15"),
    "J15.4": ICD10Code(code="J15.4", description="Pneumonia due to streptococcus, group B", chapter="X",
                       block="J09-J18", category="J15"),
    "J15.20": ICD10Code(code="J15.20", description="Pneumonia due to staphylococcus, unspecified",
                        chapter="X", block="J09-J18", category="J15"),
    "J18.9": ICD10Code(code="J18.9", description="Pneumonia, unspecified organism", chapter="X",
                       block="J09-J18", category="J18"),
    "J44.1": ICD10Code(code="J44.1", description="COPD with (acute) exacerbation", chapter="X",
                       block="J40-J47", category="J44"),

    "K35": ICD10Code(code="K35", description="Acute appendicitis", is_billable=False,
                     chapter="XI", block="K35-K38", category="K35",
                     children=["K35.2", "K35.20", "K35.21", "K35.3", "K35.30", "K35.31",
                               "K35.80", "K35.89", "K35.890", "K35.891"]),
    "K35.20": ICD10Code(code="K35.20", description="Acute appendicitis with generalized peritonitis, without abscess",
                        chapter="XI", block="K35-K38", category="K35", parent_code="K35"),
    "K35.80": ICD10Code(code="K35.80", description="Unspecified acute appendicitis without perforation or gangrene",
                        chapter="XI", block="K35-K38", category="K35", parent_code="K35"),
    "K63.5": ICD10Code(code="K63.5", description="Polyp of colon", chapter="XI",
                       block="K55-K64", category="K63"),

    "E11": ICD10Code(code="E11", description="Type 2 diabetes mellitus", is_billable=False,
                     chapter="IV", block="E08-E13", category="E11",
                     children=["E11.9", "E11.65", "E11.311", "E11.319", "E11.40", "E11.21"]),
    "E11.9": ICD10Code(code="E11.9", description="Type 2 diabetes mellitus without complications",
                       chapter="IV", block="E08-E13", category="E11", parent_code="E11"),
    "E11.65": ICD10Code(code="E11.65", description="Type 2 diabetes mellitus with hyperglycemia",
                        chapter="IV", block="E08-E13", category="E11", parent_code="E11",
                        use_additional="Use additional code to identify hyperglycemia (R73.9)"),
    "E11.311": ICD10Code(code="E11.311",
                         description="Type 2 diabetes with unspecified diabetic retinopathy with macular edema",
                         chapter="IV", block="E08-E13", category="E11", parent_code="E11"),
    "E11.319": ICD10Code(code="E11.319",
                         description="Type 2 diabetes with unspecified diabetic retinopathy without macular edema",
                         chapter="IV", block="E08-E13", category="E11", parent_code="E11"),
    "E11.40": ICD10Code(code="E11.40",
                        description="Type 2 diabetes with diabetic neuropathy, unspecified",
                        chapter="IV", block="E08-E13", category="E11", parent_code="E11"),
    "E11.21": ICD10Code(code="E11.21",
                        description="Type 2 diabetes with diabetic nephropathy",
                        chapter="IV", block="E08-E13", category="E11", parent_code="E11"),

    "M17": ICD10Code(code="M17", description="Osteoarthritis of knee", is_billable=False,
                     chapter="XIII", block="M15-M19", category="M17",
                     children=["M17.0", "M17.10", "M17.11", "M17.12", "M17.9"]),
    "M17.11": ICD10Code(code="M17.11", description="Primary osteoarthritis, right knee",
                        chapter="XIII", block="M15-M19", category="M17", parent_code="M17",
                        laterality="right"),
    "M17.12": ICD10Code(code="M17.12", description="Primary osteoarthritis, left knee",
                        chapter="XIII", block="M15-M19", category="M17", parent_code="M17",
                        laterality="left"),
    "M17.9": ICD10Code(code="M17.9", description="Osteoarthritis of knee, unspecified",
                       chapter="XIII", block="M15-M19", category="M17", parent_code="M17"),

    "A41.9": ICD10Code(code="A41.9", description="Sepsis, unspecified organism",
                       chapter="I", block="A30-A49", category="A41",
                       use_additional="Use additional code to identify severe sepsis (R65.2-)"),
    "R65.20": ICD10Code(code="R65.20", description="Severe sepsis without septic shock",
                        chapter="XVIII", block="R65", category="R65",
                        code_first="Code first underlying infection"),
    "R65.21": ICD10Code(code="R65.21", description="Severe sepsis with septic shock",
                        chapter="XVIII", block="R65", category="R65",
                        code_first="Code first underlying infection"),
    "N39.0": ICD10Code(code="N39.0", description="Urinary tract infection, site not specified",
                       chapter="XIV", block="N30-N39", category="N39"),
    "N17.9": ICD10Code(code="N17.9", description="Acute kidney failure, unspecified",
                       chapter="XIV", block="N17-N19", category="N17"),
    "N18.3": ICD10Code(code="N18.3", description="Chronic kidney disease, stage 3 (moderate)",
                       chapter="XIV", block="N17-N19", category="N18"),
    "N18.6": ICD10Code(code="N18.6", description="End stage renal disease",
                       chapter="XIV", block="N17-N19", category="N18"),

    "E66.01": ICD10Code(code="E66.01", description="Morbid (severe) obesity due to excess calories",
                        chapter="IV", block="E65-E68", category="E66"),
    "D50.9": ICD10Code(code="D50.9", description="Iron deficiency anemia, unspecified",
                       chapter="III", block="D50-D53", category="D50"),
    "D64.9": ICD10Code(code="D64.9", description="Anemia, unspecified",
                       chapter="III", block="D60-D64", category="D64"),
}

# Excludes1 pairs: codes that CANNOT be used together
EXCLUDES1_PAIRS: dict[str, set[str]] = {
    "I50.21": {"I50.22", "I50.23"},
    "I50.22": {"I50.21", "I50.23"},
    "I50.23": {"I50.21", "I50.22"},
    "I50.31": {"I50.32", "I50.33"},
    "I50.32": {"I50.31", "I50.33"},
    "I50.33": {"I50.31", "I50.32"},
    "E11.9": {"E11.65", "E11.311", "E11.319", "E11.40", "E11.21"},
}

# ICD-9 to ICD-10 crosswalks (common examples)
ICD9_TO_ICD10_CROSSWALK: dict[str, CrosswalkResult] = {
    "427.31": CrosswalkResult(icd9_code="427.31", icd10_codes=["I48.91"], mapping_type="approximate"),
    "401.9": CrosswalkResult(icd9_code="401.9", icd10_codes=["I10"], mapping_type="exact"),
    "250.00": CrosswalkResult(icd9_code="250.00", icd10_codes=["E11.9"], mapping_type="approximate"),
    "486": CrosswalkResult(icd9_code="486", icd10_codes=["J18.9"], mapping_type="exact"),
    "540.9": CrosswalkResult(icd9_code="540.9", icd10_codes=["K35.80"], mapping_type="approximate"),
    "715.96": CrosswalkResult(icd9_code="715.96", icd10_codes=["M17.9", "M17.11", "M17.12"],
                              mapping_type="one_to_many", notes="Laterality determines specific code"),
    "428.0": CrosswalkResult(icd9_code="428.0", icd10_codes=["I50.9"], mapping_type="approximate"),
}


class ICD10Engine:
    """ICD-10-CM/PCS code lookup, hierarchy navigation, and validation."""

    def __init__(self) -> None:
        self._db = ICD10_CM_DATABASE

    def lookup(self, code: str) -> Optional[ICD10Code]:
        """Look up a code by exact match."""
        return self._db.get(code)

    def search(self, query: str, max_results: int = 20) -> list[ICD10Code]:
        """Search codes by description or code prefix."""
        query_lower = query.lower().strip()
        results: list[ICD10Code] = []
        for code_obj in self._db.values():
            if (query_lower in code_obj.code.lower() or
                    query_lower in code_obj.description.lower()):
                results.append(code_obj)
                if len(results) >= max_results:
                    break
        return results

    def get_children(self, code: str) -> list[ICD10Code]:
        """Get child codes for a parent code."""
        parent = self._db.get(code)
        if parent is None:
            return []
        return [self._db[c] for c in parent.children if c in self._db]

    def get_parent(self, code: str) -> Optional[ICD10Code]:
        """Get parent code."""
        code_obj = self._db.get(code)
        if code_obj is None or code_obj.parent_code is None:
            return None
        return self._db.get(code_obj.parent_code)

    def get_hierarchy(self, code: str) -> list[ICD10Code]:
        """Get the full hierarchy path from chapter to the given code."""
        path: list[ICD10Code] = []
        current = self._db.get(code)
        while current is not None:
            path.insert(0, current)
            if current.parent_code:
                current = self._db.get(current.parent_code)
            else:
                break
        return path

    def is_billable(self, code: str) -> bool:
        """Check if a code is billable (not a header/category)."""
        code_obj = self._db.get(code)
        if code_obj is None:
            return self._infer_billability(code)
        return code_obj.is_billable

    def validate_code(self, code: str) -> dict:
        """Validate a code and return detailed status."""
        result = {
            "code": code,
            "valid": False,
            "billable": False,
            "errors": [],
            "warnings": [],
            "suggestions": [],
        }

        if not re.match(r"^[A-Z]\d{2}(\.\d{1,4})?$", code, re.IGNORECASE):
            result["errors"].append(f"Invalid ICD-10-CM format: {code}")
            return result

        code_obj = self._db.get(code)
        if code_obj is None:
            result["warnings"].append(f"Code {code} not in reference database (may still be valid)")
            result["valid"] = True
            result["billable"] = self._infer_billability(code)
            return result

        result["valid"] = True
        result["billable"] = code_obj.is_billable

        if not code_obj.is_billable:
            result["errors"].append(f"Code {code} is a category header, not billable")
            result["suggestions"] = [c for c in code_obj.children]

        if code_obj.code_first:
            result["warnings"].append(f"Code-first: {code_obj.code_first}")

        if code_obj.use_additional:
            result["warnings"].append(f"Use additional: {code_obj.use_additional}")

        return result

    def check_excludes1(self, codes: list[str]) -> list[dict]:
        """Check for Excludes1 conflicts among a set of codes."""
        conflicts: list[dict] = []
        code_set = set(codes)
        for code in codes:
            excluded = EXCLUDES1_PAIRS.get(code, set())
            violations = excluded & code_set
            for v in violations:
                pair = tuple(sorted([code, v]))
                conflict = {
                    "code1": pair[0],
                    "code2": pair[1],
                    "type": "Excludes1",
                    "description": f"{pair[0]} and {pair[1]} cannot be reported together (Excludes1)",
                }
                if conflict not in conflicts:
                    conflicts.append(conflict)
        return conflicts

    def check_specificity(self, code: str) -> dict:
        """Check if a code could be more specific."""
        code_obj = self._db.get(code)
        if code_obj is None:
            return {"code": code, "specific_enough": True, "suggestions": []}

        if code_obj.children:
            return {
                "code": code,
                "specific_enough": False,
                "suggestions": code_obj.children,
                "message": f"Code {code} has more specific subcategories available",
            }

        return {"code": code, "specific_enough": True, "suggestions": []}

    def crosswalk_icd9(self, icd9_code: str) -> Optional[CrosswalkResult]:
        """Map ICD-9 code to ICD-10 equivalents."""
        return ICD9_TO_ICD10_CROSSWALK.get(icd9_code)

    def get_laterality_code(self, base_code: str, laterality: str) -> Optional[str]:
        """Get the laterality-specific version of a code."""
        code_obj = self._db.get(base_code)
        if code_obj is None:
            return None
        for child_code in code_obj.children:
            child = self._db.get(child_code)
            if child and child.laterality and child.laterality.lower() == laterality.lower():
                return child.code
        return None

    def get_seventh_char_extension(self, code: str, encounter_type: str) -> Optional[str]:
        """Apply 7th character extension for injury codes."""
        extensions = {
            "initial": "A",
            "subsequent": "D",
            "sequela": "S",
        }
        ext = extensions.get(encounter_type.lower())
        if ext and code.startswith("S") and len(code) <= 6:
            padded = code.ljust(7, "X")
            return padded[:6] + ext
        return None

    def _infer_billability(self, code: str) -> bool:
        """Infer billability from code format when not in database."""
        if "." not in code:
            return len(code) == 3 and not any(
                c for c in self._db.values()
                if c.parent_code == code
            )
        decimal_part = code.split(".")[1]
        return len(decimal_part) >= 1


# Module-level singleton
_engine: ICD10Engine | None = None


def get_icd10_engine() -> ICD10Engine:
    global _engine
    if _engine is None:
        _engine = ICD10Engine()
    return _engine
