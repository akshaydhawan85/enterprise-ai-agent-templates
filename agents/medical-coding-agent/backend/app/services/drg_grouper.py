"""MS-DRG grouping logic: MDC assignment, CC/MCC classification, surgical hierarchy."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class DRGInfo:
    """Complete DRG grouping result."""
    drg_code: str
    description: str
    mdc: str
    mdc_description: str
    relative_weight: float
    geometric_mean_los: float
    arithmetic_mean_los: float
    is_surgical: bool
    cc_mcc_tier: str  # "MCC", "CC", "NonCC"
    soi: int = 0  # Severity of Illness 1-4
    rom: int = 0  # Risk of Mortality 1-4


@dataclass
class CCMCCClassification:
    """CC/MCC classification for a secondary diagnosis."""
    code: str
    description: str
    is_cc: bool = False
    is_mcc: bool = False
    poa_exempt: bool = False
    excluded_with: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# MDC assignment by principal diagnosis range
# ---------------------------------------------------------------------------

MDC_MAPPING: list[tuple[str, str, str, str]] = [
    # (code_start, code_end, mdc, mdc_description)
    ("A00", "B99", "18", "Infectious & Parasitic Diseases"),
    ("C00", "D49", "17", "Myeloproliferative & Neoplasms"),
    ("D50", "D89", "16", "Blood & Immunological Disorders"),
    ("E00", "E89", "10", "Endocrine, Nutritional & Metabolic"),
    ("F01", "F99", "19", "Mental Diseases & Disorders"),
    ("G00", "G99", "01", "Nervous System"),
    ("H00", "H59", "02", "Eye"),
    ("H60", "H95", "03", "Ear, Nose, Mouth & Throat"),
    ("I00", "I99", "05", "Circulatory System"),
    ("J00", "J99", "04", "Respiratory System"),
    ("K00", "K95", "06", "Digestive System"),
    ("L00", "L99", "09", "Skin, Subcutaneous Tissue & Breast"),
    ("M00", "M99", "08", "Musculoskeletal & Connective Tissue"),
    ("N00", "N99", "11", "Kidney & Urinary Tract"),
    ("O00", "O9A", "14", "Pregnancy, Childbirth & Puerperium"),
    ("P00", "P96", "15", "Newborns & Neonates"),
    ("Q00", "Q99", "15", "Newborns & Neonates"),
    ("R00", "R99", "23", "Factors Influencing Health & Other"),
    ("S00", "T88", "21", "Injuries, Poisoning & Toxic Effects"),
    ("V00", "Y99", "24", "Multiple Significant Trauma"),
    ("Z00", "Z99", "23", "Factors Influencing Health & Other"),
]

# Pre-MDC DRGs (assigned before normal MDC logic)
PRE_MDC_DRGS: dict[str, DRGInfo] = {
    "TRANSPLANT_LIVER": DRGInfo(drg_code="005", description="Liver transplant w MCC or intestinal transplant",
                                mdc="PRE", mdc_description="Pre-MDC", relative_weight=10.0193,
                                geometric_mean_los=14.2, arithmetic_mean_los=19.0, is_surgical=True,
                                cc_mcc_tier="MCC"),
    "TRANSPLANT_HEART": DRGInfo(drg_code="001", description="Heart transplant or implant of heart assist system w MCC",
                                mdc="PRE", mdc_description="Pre-MDC", relative_weight=25.3917,
                                geometric_mean_los=26.6, arithmetic_mean_los=34.9, is_surgical=True,
                                cc_mcc_tier="MCC"),
    "TRACHEOSTOMY_MCC": DRGInfo(drg_code="003", description="ECMO or tracheostomy w MV >96 hours or PDX except face, mouth & neck w MCC",
                                mdc="PRE", mdc_description="Pre-MDC", relative_weight=18.7318,
                                geometric_mean_los=29.5, arithmetic_mean_los=37.0, is_surgical=True,
                                cc_mcc_tier="MCC"),
    "TRACHEOSTOMY_CC": DRGInfo(drg_code="004", description="Tracheostomy w MV >96 hours or PDX except face, mouth & neck w/o MCC",
                               mdc="PRE", mdc_description="Pre-MDC", relative_weight=10.6142,
                               geometric_mean_los=19.4, arithmetic_mean_los=24.7, is_surgical=True,
                               cc_mcc_tier="CC"),
}

# MS-DRG database (representative subset)
DRG_DATABASE: dict[str, DRGInfo] = {
    # MDC 05 - Circulatory
    "280": DRGInfo(drg_code="280", description="Acute myocardial infarction, discharged alive w MCC",
                   mdc="05", mdc_description="Circulatory System", relative_weight=1.7917,
                   geometric_mean_los=4.5, arithmetic_mean_los=5.8, is_surgical=False,
                   cc_mcc_tier="MCC"),
    "281": DRGInfo(drg_code="281", description="Acute myocardial infarction, discharged alive w CC",
                   mdc="05", mdc_description="Circulatory System", relative_weight=1.1693,
                   geometric_mean_los=3.0, arithmetic_mean_los=3.7, is_surgical=False,
                   cc_mcc_tier="CC"),
    "282": DRGInfo(drg_code="282", description="Acute myocardial infarction, discharged alive w/o CC/MCC",
                   mdc="05", mdc_description="Circulatory System", relative_weight=0.8632,
                   geometric_mean_los=2.2, arithmetic_mean_los=2.6, is_surgical=False,
                   cc_mcc_tier="NonCC"),
    "291": DRGInfo(drg_code="291", description="Heart failure & shock w MCC",
                   mdc="05", mdc_description="Circulatory System", relative_weight=1.5371,
                   geometric_mean_los=4.7, arithmetic_mean_los=5.9, is_surgical=False,
                   cc_mcc_tier="MCC", soi=3, rom=3),
    "292": DRGInfo(drg_code="292", description="Heart failure & shock w CC",
                   mdc="05", mdc_description="Circulatory System", relative_weight=1.0011,
                   geometric_mean_los=3.5, arithmetic_mean_los=4.3, is_surgical=False,
                   cc_mcc_tier="CC", soi=2, rom=2),
    "293": DRGInfo(drg_code="293", description="Heart failure & shock w/o CC/MCC",
                   mdc="05", mdc_description="Circulatory System", relative_weight=0.6862,
                   geometric_mean_los=2.6, arithmetic_mean_los=3.1, is_surgical=False,
                   cc_mcc_tier="NonCC", soi=1, rom=1),
    "469": DRGInfo(drg_code="469", description="Major hip and knee joint replacement or reattachment of lower extremity w MCC or total ankle replacement",
                   mdc="08", mdc_description="Musculoskeletal & Connective Tissue", relative_weight=3.0958,
                   geometric_mean_los=4.4, arithmetic_mean_los=5.6, is_surgical=True,
                   cc_mcc_tier="MCC"),
    "470": DRGInfo(drg_code="470", description="Major hip and knee joint replacement or reattachment of lower extremity w/o MCC",
                   mdc="08", mdc_description="Musculoskeletal & Connective Tissue", relative_weight=1.9058,
                   geometric_mean_los=2.1, arithmetic_mean_los=2.4, is_surgical=True,
                   cc_mcc_tier="NonCC"),
    # MDC 04 - Respiratory
    "177": DRGInfo(drg_code="177", description="Respiratory infections & inflammations w MCC",
                   mdc="04", mdc_description="Respiratory System", relative_weight=2.0668,
                   geometric_mean_los=6.0, arithmetic_mean_los=7.5, is_surgical=False,
                   cc_mcc_tier="MCC"),
    "193": DRGInfo(drg_code="193", description="Simple pneumonia & pleurisy w MCC",
                   mdc="04", mdc_description="Respiratory System", relative_weight=1.4138,
                   geometric_mean_los=4.5, arithmetic_mean_los=5.5, is_surgical=False,
                   cc_mcc_tier="MCC"),
    "194": DRGInfo(drg_code="194", description="Simple pneumonia & pleurisy w CC",
                   mdc="04", mdc_description="Respiratory System", relative_weight=0.9583,
                   geometric_mean_los=3.5, arithmetic_mean_los=4.2, is_surgical=False,
                   cc_mcc_tier="CC"),
    "195": DRGInfo(drg_code="195", description="Simple pneumonia & pleurisy w/o CC/MCC",
                   mdc="04", mdc_description="Respiratory System", relative_weight=0.6675,
                   geometric_mean_los=2.6, arithmetic_mean_los=3.1, is_surgical=False,
                   cc_mcc_tier="NonCC"),
    # MDC 06 - Digestive
    "338": DRGInfo(drg_code="338", description="Appendectomy w complicated principal diag w MCC",
                   mdc="06", mdc_description="Digestive System", relative_weight=3.4021,
                   geometric_mean_los=6.8, arithmetic_mean_los=9.0, is_surgical=True,
                   cc_mcc_tier="MCC"),
    "339": DRGInfo(drg_code="339", description="Appendectomy w complicated principal diag w CC",
                   mdc="06", mdc_description="Digestive System", relative_weight=2.0216,
                   geometric_mean_los=4.3, arithmetic_mean_los=5.4, is_surgical=True,
                   cc_mcc_tier="CC"),
    "340": DRGInfo(drg_code="340", description="Appendectomy w complicated principal diag w/o CC/MCC",
                   mdc="06", mdc_description="Digestive System", relative_weight=1.4508,
                   geometric_mean_los=2.6, arithmetic_mean_los=3.2, is_surgical=True,
                   cc_mcc_tier="NonCC"),
    "341": DRGInfo(drg_code="341", description="Appendectomy w/o complicated principal diag w MCC",
                   mdc="06", mdc_description="Digestive System", relative_weight=2.3121,
                   geometric_mean_los=4.7, arithmetic_mean_los=6.5, is_surgical=True,
                   cc_mcc_tier="MCC"),
    "342": DRGInfo(drg_code="342", description="Appendectomy w/o complicated principal diag w CC",
                   mdc="06", mdc_description="Digestive System", relative_weight=1.4834,
                   geometric_mean_los=2.8, arithmetic_mean_los=3.8, is_surgical=True,
                   cc_mcc_tier="CC"),
    "343": DRGInfo(drg_code="343", description="Appendectomy w/o complicated principal diag w/o CC/MCC",
                   mdc="06", mdc_description="Digestive System", relative_weight=1.1688,
                   geometric_mean_los=1.6, arithmetic_mean_los=1.9, is_surgical=True,
                   cc_mcc_tier="NonCC"),
    # MDC 10 - Endocrine
    "637": DRGInfo(drg_code="637", description="Diabetes w MCC",
                   mdc="10", mdc_description="Endocrine, Nutritional & Metabolic", relative_weight=1.4924,
                   geometric_mean_los=4.1, arithmetic_mean_los=5.1, is_surgical=False,
                   cc_mcc_tier="MCC"),
    "638": DRGInfo(drg_code="638", description="Diabetes w CC",
                   mdc="10", mdc_description="Endocrine, Nutritional & Metabolic", relative_weight=0.9187,
                   geometric_mean_los=3.0, arithmetic_mean_los=3.7, is_surgical=False,
                   cc_mcc_tier="CC"),
    "639": DRGInfo(drg_code="639", description="Diabetes w/o CC/MCC",
                   mdc="10", mdc_description="Endocrine, Nutritional & Metabolic", relative_weight=0.6200,
                   geometric_mean_los=2.2, arithmetic_mean_los=2.7, is_surgical=False,
                   cc_mcc_tier="NonCC"),
    # MDC 18 - Infectious
    "870": DRGInfo(drg_code="870", description="Septicemia or severe sepsis w MV >96 hours",
                   mdc="18", mdc_description="Infectious & Parasitic Diseases", relative_weight=5.8461,
                   geometric_mean_los=11.5, arithmetic_mean_los=13.7, is_surgical=False,
                   cc_mcc_tier="MCC"),
    "871": DRGInfo(drg_code="871", description="Septicemia or severe sepsis w/o MV >96 hours w MCC",
                   mdc="18", mdc_description="Infectious & Parasitic Diseases", relative_weight=1.8762,
                   geometric_mean_los=5.0, arithmetic_mean_los=6.2, is_surgical=False,
                   cc_mcc_tier="MCC"),
    "872": DRGInfo(drg_code="872", description="Septicemia or severe sepsis w/o MV >96 hours w/o MCC",
                   mdc="18", mdc_description="Infectious & Parasitic Diseases", relative_weight=1.0599,
                   geometric_mean_los=3.6, arithmetic_mean_los=4.4, is_surgical=False,
                   cc_mcc_tier="NonCC"),
}

# CC/MCC classification for secondary diagnoses
CC_MCC_LIST: dict[str, CCMCCClassification] = {
    "I50.21": CCMCCClassification(code="I50.21", description="Acute systolic heart failure", is_mcc=True),
    "I50.23": CCMCCClassification(code="I50.23", description="Acute on chronic systolic HF", is_mcc=True),
    "I50.31": CCMCCClassification(code="I50.31", description="Acute diastolic heart failure", is_mcc=True),
    "I50.33": CCMCCClassification(code="I50.33", description="Acute on chronic diastolic HF", is_mcc=True),
    "I50.22": CCMCCClassification(code="I50.22", description="Chronic systolic heart failure", is_cc=True),
    "I50.32": CCMCCClassification(code="I50.32", description="Chronic diastolic heart failure", is_cc=True),
    "I50.9": CCMCCClassification(code="I50.9", description="Heart failure, unspecified", is_cc=True),
    "A41.9": CCMCCClassification(code="A41.9", description="Sepsis, unspecified organism", is_mcc=True),
    "R65.20": CCMCCClassification(code="R65.20", description="Severe sepsis without shock", is_mcc=True),
    "R65.21": CCMCCClassification(code="R65.21", description="Severe sepsis with septic shock", is_mcc=True),
    "J96.01": CCMCCClassification(code="J96.01", description="Acute respiratory failure with hypoxia", is_mcc=True),
    "N17.9": CCMCCClassification(code="N17.9", description="Acute kidney failure", is_mcc=True),
    "E11.65": CCMCCClassification(code="E11.65", description="DM type 2 with hyperglycemia", is_cc=True),
    "E11.21": CCMCCClassification(code="E11.21", description="DM type 2 with nephropathy", is_cc=True),
    "E11.311": CCMCCClassification(code="E11.311", description="DM type 2 retinopathy w macular edema", is_cc=True),
    "E66.01": CCMCCClassification(code="E66.01", description="Morbid obesity", is_cc=True),
    "I48.91": CCMCCClassification(code="I48.91", description="Unspecified atrial fibrillation", is_cc=True),
    "J44.1": CCMCCClassification(code="J44.1", description="COPD with acute exacerbation", is_cc=True),
    "K35.20": CCMCCClassification(code="K35.20", description="Acute appendicitis with peritonitis", is_mcc=True),
    "D50.9": CCMCCClassification(code="D50.9", description="Iron deficiency anemia", is_cc=True),
    "D64.9": CCMCCClassification(code="D64.9", description="Anemia, unspecified", is_cc=True),
    "N18.3": CCMCCClassification(code="N18.3", description="CKD stage 3", is_cc=True),
    "N18.6": CCMCCClassification(code="N18.6", description="ESRD", is_mcc=True),
    "I10": CCMCCClassification(code="I10", description="Essential hypertension"),  # Neither CC nor MCC
    "E11.9": CCMCCClassification(code="E11.9", description="DM type 2 without complications"),  # Neither
}

# Diagnosis to DRG mapping rules (simplified)
DIAGNOSIS_DRG_RULES: dict[str, dict[str, str]] = {
    # principal dx code prefix -> {cc_tier -> DRG}
    "I21": {"MCC": "280", "CC": "281", "NonCC": "282"},  # AMI
    "I50": {"MCC": "291", "CC": "292", "NonCC": "293"},  # Heart failure
    "J18": {"MCC": "193", "CC": "194", "NonCC": "195"},  # Pneumonia
    "J15": {"MCC": "193", "CC": "194", "NonCC": "195"},  # Bacterial pneumonia
    "A41": {"MCC": "871", "CC": "872", "NonCC": "872"},  # Sepsis
    "R65": {"MCC": "871", "CC": "872", "NonCC": "872"},  # Severe sepsis
    "E11": {"MCC": "637", "CC": "638", "NonCC": "639"},  # Diabetes
}

PROCEDURE_DRG_RULES: dict[str, dict[str, str]] = {
    "27447": {"MCC": "469", "NonCC": "470"},  # TKA
    "27130": {"MCC": "469", "NonCC": "470"},  # THA
    "44970": {"MCC": "341", "CC": "342", "NonCC": "343"},  # Lap appendectomy (uncomplicated)
    "44960": {"MCC": "341", "CC": "342", "NonCC": "343"},  # Open appendectomy (uncomplicated)
}

COMPLICATED_APPENDICITIS_CODES = {"K35.20", "K35.21", "K35.30", "K35.31"}


class DRGGrouper:
    """MS-DRG grouping engine."""

    def __init__(self) -> None:
        self._drg_db = DRG_DATABASE
        self._cc_mcc = CC_MCC_LIST

    def assign_mdc(self, principal_dx: str) -> tuple[str, str]:
        """Assign MDC based on principal diagnosis code."""
        code_prefix = principal_dx.replace(".", "")[:3]
        for start, end, mdc, desc in MDC_MAPPING:
            if start <= code_prefix <= end:
                return mdc, desc
        return "23", "Factors Influencing Health & Other"

    def classify_cc_mcc(self, secondary_codes: list[str], principal_dx: str) -> str:
        """Classify secondary diagnoses as MCC, CC, or NonCC."""
        has_mcc = False
        has_cc = False
        for code in secondary_codes:
            if code == principal_dx:
                continue
            classification = self._cc_mcc.get(code)
            if classification:
                if classification.is_mcc:
                    has_mcc = True
                elif classification.is_cc:
                    has_cc = True
        if has_mcc:
            return "MCC"
        if has_cc:
            return "CC"
        return "NonCC"

    def check_pre_mdc(
        self, principal_dx: str, procedure_codes: list[str], secondary_codes: list[str]
    ) -> Optional[DRGInfo]:
        """Check for Pre-MDC DRG assignment (transplants, tracheostomy, ECMO)."""
        proc_set = set(procedure_codes)
        if "33945" in proc_set:  # Heart transplant
            return PRE_MDC_DRGS["TRANSPLANT_HEART"]
        if "47135" in proc_set:  # Liver transplant
            return PRE_MDC_DRGS["TRANSPLANT_LIVER"]
        if "31600" in proc_set:  # Tracheostomy
            tier = self.classify_cc_mcc(secondary_codes, principal_dx)
            if tier == "MCC":
                return PRE_MDC_DRGS["TRACHEOSTOMY_MCC"]
            return PRE_MDC_DRGS["TRACHEOSTOMY_CC"]
        return None

    def group(
        self,
        principal_dx: str,
        secondary_dx_codes: list[str],
        procedure_codes: list[str],
        poa_indicators: Optional[dict[str, str]] = None,
    ) -> DRGInfo:
        """Group an encounter into an MS-DRG.

        Args:
            principal_dx: Principal diagnosis ICD-10-CM code
            secondary_dx_codes: All secondary diagnosis codes
            procedure_codes: CPT/ICD-10-PCS procedure codes
            poa_indicators: {code: Y/N/U/W} for POA status
        """
        # Filter out non-POA secondary diagnoses (HACs)
        effective_secondary = list(secondary_dx_codes)
        if poa_indicators:
            effective_secondary = [
                c for c in secondary_dx_codes
                if poa_indicators.get(c, "Y") in ("Y", "W")
            ]

        # Pre-MDC check
        pre_mdc = self.check_pre_mdc(principal_dx, procedure_codes, effective_secondary)
        if pre_mdc:
            return pre_mdc

        # Classify CC/MCC
        cc_tier = self.classify_cc_mcc(effective_secondary, principal_dx)

        # Check surgical DRGs first (surgical partition takes priority)
        for proc in procedure_codes:
            if proc in PROCEDURE_DRG_RULES:
                drg_map = PROCEDURE_DRG_RULES[proc]
                # Check for complicated appendicitis
                if proc in ("44970", "44960"):
                    if any(c in COMPLICATED_APPENDICITIS_CODES for c in [principal_dx] + effective_secondary):
                        drg_map = {"MCC": "338", "CC": "339", "NonCC": "340"}

                # For some DRGs, CC and NonCC map to same
                drg_code = drg_map.get(cc_tier)
                if drg_code is None:
                    drg_code = drg_map.get("NonCC", drg_map.get("CC", "999"))
                drg_info = self._drg_db.get(drg_code)
                if drg_info:
                    return DRGInfo(
                        drg_code=drg_info.drg_code,
                        description=drg_info.description,
                        mdc=drg_info.mdc,
                        mdc_description=drg_info.mdc_description,
                        relative_weight=drg_info.relative_weight,
                        geometric_mean_los=drg_info.geometric_mean_los,
                        arithmetic_mean_los=drg_info.arithmetic_mean_los,
                        is_surgical=True,
                        cc_mcc_tier=cc_tier,
                        soi=drg_info.soi,
                        rom=drg_info.rom,
                    )

        # Medical partition: map by principal diagnosis
        dx_prefix = principal_dx.replace(".", "")[:3]
        for prefix, drg_map in DIAGNOSIS_DRG_RULES.items():
            if dx_prefix.startswith(prefix) or principal_dx.startswith(prefix):
                drg_code = drg_map.get(cc_tier, drg_map.get("NonCC", "999"))
                drg_info = self._drg_db.get(drg_code)
                if drg_info:
                    return DRGInfo(
                        drg_code=drg_info.drg_code,
                        description=drg_info.description,
                        mdc=drg_info.mdc,
                        mdc_description=drg_info.mdc_description,
                        relative_weight=drg_info.relative_weight,
                        geometric_mean_los=drg_info.geometric_mean_los,
                        arithmetic_mean_los=drg_info.arithmetic_mean_los,
                        is_surgical=False,
                        cc_mcc_tier=cc_tier,
                        soi=drg_info.soi,
                        rom=drg_info.rom,
                    )

        # Fallback
        mdc, mdc_desc = self.assign_mdc(principal_dx)
        return DRGInfo(
            drg_code="999",
            description="Ungroupable",
            mdc=mdc,
            mdc_description=mdc_desc,
            relative_weight=0.0,
            geometric_mean_los=0.0,
            arithmetic_mean_los=0.0,
            is_surgical=len(procedure_codes) > 0,
            cc_mcc_tier=cc_tier,
        )

    def what_if_analysis(
        self,
        principal_dx: str,
        current_secondary: list[str],
        procedure_codes: list[str],
        proposed_additions: list[str],
    ) -> dict:
        """Compare DRG with and without proposed additional codes."""
        current_drg = self.group(principal_dx, current_secondary, procedure_codes)
        new_secondary = current_secondary + proposed_additions
        proposed_drg = self.group(principal_dx, new_secondary, procedure_codes)

        weight_delta = proposed_drg.relative_weight - current_drg.relative_weight
        return {
            "current_drg": current_drg,
            "proposed_drg": proposed_drg,
            "drg_changed": current_drg.drg_code != proposed_drg.drg_code,
            "weight_delta": round(weight_delta, 4),
            "tier_changed": current_drg.cc_mcc_tier != proposed_drg.cc_mcc_tier,
            "added_codes": proposed_additions,
        }


# Module-level singleton
_grouper: DRGGrouper | None = None


def get_drg_grouper() -> DRGGrouper:
    global _grouper
    if _grouper is None:
        _grouper = DRGGrouper()
    return _grouper
