"""Clinical Documentation Improvement: query generation for specificity gaps."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from app.services.drg_grouper import DRGGrouper, get_drg_grouper, CC_MCC_LIST


@dataclass
class SpecificityGap:
    """An identified documentation specificity gap."""
    code: str
    current_description: str
    gap_type: str  # laterality, acuity, severity, type, organism, stage
    question: str
    clinical_indicators: list[str] = field(default_factory=list)
    potential_codes: list[str] = field(default_factory=list)
    impact: str = ""  # CC/MCC upgrade, DRG change, specificity


@dataclass
class CDIQuery:
    """A physician query generated for documentation improvement."""
    query_id: str
    query_type: str  # specificity, clinical_validation, conflicting_info, present_on_admission
    query_text: str
    clinical_indicator: str
    priority: str  # critical, high, medium, low
    impact_description: str
    related_codes: list[str] = field(default_factory=list)
    template_id: str = ""


@dataclass
class CDIOpportunity:
    """A CC/MCC capture opportunity."""
    condition: str
    clinical_indicators: list[str]
    potential_code: str
    classification: str  # CC or MCC
    drg_impact: str
    priority: str


# ---------------------------------------------------------------------------
# Specificity rules
# ---------------------------------------------------------------------------

SPECIFICITY_RULES: list[dict] = [
    {
        "trigger_codes": ["J18.9"],
        "gap_type": "organism",
        "question": "Can the type of pneumonia be specified? Is there a sputum culture, "
                    "blood culture, or respiratory pathogen panel that identifies the causative organism?",
        "potential_codes": ["J15.1", "J15.4", "J15.20", "J13", "J14"],
        "indicators": ["sputum culture", "blood culture", "respiratory panel", "gram stain"],
        "impact": "Specificity improvement; may affect DRG weight",
    },
    {
        "trigger_codes": ["I50.9"],
        "gap_type": "type",
        "question": "Can the type of heart failure be specified (systolic vs diastolic)? "
                    "Is there an echocardiogram with ejection fraction?",
        "potential_codes": ["I50.21", "I50.22", "I50.23", "I50.31", "I50.32", "I50.33"],
        "indicators": ["echocardiogram", "ejection fraction", "EF", "BNP", "pro-BNP"],
        "impact": "CC to MCC upgrade potential; DRG weight increase",
    },
    {
        "trigger_codes": ["I50.22", "I50.32"],
        "gap_type": "acuity",
        "question": "Is the heart failure acute, chronic, or acute-on-chronic? "
                    "Clinical indicators suggest possible acute exacerbation.",
        "potential_codes": ["I50.21", "I50.23", "I50.31", "I50.33"],
        "indicators": ["acute exacerbation", "worsening symptoms", "IV diuretics", "oxygen requirement",
                       "weight gain", "increased BNP"],
        "impact": "CC to MCC upgrade; significant DRG weight increase",
    },
    {
        "trigger_codes": ["E11.9"],
        "gap_type": "complications",
        "question": "Does the patient have any diabetic complications? "
                    "Review for nephropathy, retinopathy, neuropathy, or other end-organ damage.",
        "potential_codes": ["E11.21", "E11.311", "E11.319", "E11.40", "E11.65"],
        "indicators": ["HbA1c", "creatinine", "GFR", "microalbumin", "retinal exam", "monofilament test"],
        "impact": "Specificity improvement; potential CC capture",
    },
    {
        "trigger_codes": ["K35.80"],
        "gap_type": "severity",
        "question": "Was there perforation or gangrene associated with the appendicitis? "
                    "Operative findings should clarify.",
        "potential_codes": ["K35.20", "K35.21", "K35.30", "K35.31"],
        "indicators": ["perforation", "gangrene", "peritonitis", "abscess", "purulent"],
        "impact": "Non-complicated to complicated appendicitis; higher DRG weight",
    },
    {
        "trigger_codes": ["M17.9"],
        "gap_type": "laterality",
        "question": "Which knee is affected? Right, left, or bilateral? "
                    "Operative report or imaging should specify laterality.",
        "potential_codes": ["M17.11", "M17.12", "M17.0"],
        "indicators": ["right knee", "left knee", "bilateral", "x-ray", "MRI"],
        "impact": "Specificity improvement required for accurate coding",
    },
    {
        "trigger_codes": ["A41.9"],
        "gap_type": "organism",
        "question": "Can the causative organism of sepsis be identified? "
                    "Are there blood culture results available?",
        "potential_codes": ["A41.01", "A41.02", "A41.1", "A41.51", "A41.52"],
        "indicators": ["blood culture", "gram stain", "MRSA", "E. coli", "Klebsiella"],
        "impact": "Specificity improvement",
    },
    {
        "trigger_codes": ["D64.9"],
        "gap_type": "type",
        "question": "Can the type of anemia be specified? Is there an iron panel, "
                    "B12/folate levels, or reticulocyte count?",
        "potential_codes": ["D50.9", "D50.0", "D51.0", "D62", "D63.1"],
        "indicators": ["iron panel", "ferritin", "TIBC", "B12", "folate", "reticulocyte count"],
        "impact": "Specificity improvement",
    },
    {
        "trigger_codes": ["N18.9"],
        "gap_type": "stage",
        "question": "What stage is the chronic kidney disease? GFR or creatinine levels "
                    "should indicate stage 1-5.",
        "potential_codes": ["N18.1", "N18.2", "N18.3", "N18.4", "N18.5", "N18.6"],
        "indicators": ["GFR", "creatinine", "eGFR", "BUN"],
        "impact": "Specificity improvement; stage 4-5 may be CC/MCC",
    },
]

# CDI query templates
QUERY_TEMPLATES: dict[str, str] = {
    "specificity": (
        "Dear Dr. {physician},\n\n"
        "Upon review of the medical record for patient {patient} (Encounter: {encounter}), "
        "the following clinical documentation opportunity has been identified:\n\n"
        "{question}\n\n"
        "Clinical indicators found in the record: {indicators}\n\n"
        "Impact: {impact}\n\n"
        "Please clarify or provide additional documentation. "
        "This query is for coding accuracy and completeness only.\n\n"
        "Thank you,\nClinical Documentation Improvement Team"
    ),
    "clinical_validation": (
        "Dear Dr. {physician},\n\n"
        "The medical record for patient {patient} (Encounter: {encounter}) contains "
        "clinical indicators that may support an additional diagnosis:\n\n"
        "Clinical Indicators: {indicators}\n\n"
        "Could you please clarify if the patient has {condition}?\n\n"
        "Impact: {impact}\n\n"
        "Thank you,\nClinical Documentation Improvement Team"
    ),
    "conflicting_info": (
        "Dear Dr. {physician},\n\n"
        "The medical record for patient {patient} (Encounter: {encounter}) contains "
        "potentially conflicting information:\n\n"
        "{question}\n\n"
        "Please clarify the clinical intent.\n\n"
        "Thank you,\nClinical Documentation Improvement Team"
    ),
    "present_on_admission": (
        "Dear Dr. {physician},\n\n"
        "For patient {patient} (Encounter: {encounter}), please clarify whether "
        "the following condition was present on admission:\n\n"
        "Condition: {condition}\n\n"
        "This determination affects quality reporting and DRG assignment.\n\n"
        "Thank you,\nClinical Documentation Improvement Team"
    ),
}


class CDIAnalyzer:
    """Clinical Documentation Improvement analysis engine."""

    def __init__(self, drg_grouper: Optional[DRGGrouper] = None) -> None:
        self._grouper = drg_grouper or get_drg_grouper()

    def identify_specificity_gaps(self, diagnosis_codes: list[str]) -> list[SpecificityGap]:
        """Identify documentation specificity gaps from assigned codes."""
        gaps: list[SpecificityGap] = []
        code_set = set(diagnosis_codes)

        for rule in SPECIFICITY_RULES:
            trigger_match = code_set & set(rule["trigger_codes"])
            if trigger_match:
                for trigger in trigger_match:
                    gaps.append(SpecificityGap(
                        code=trigger,
                        current_description=f"Current code: {trigger}",
                        gap_type=rule["gap_type"],
                        question=rule["question"],
                        clinical_indicators=rule["indicators"],
                        potential_codes=rule["potential_codes"],
                        impact=rule["impact"],
                    ))
        return gaps

    def identify_cc_mcc_opportunities(
        self,
        principal_dx: str,
        current_secondary: list[str],
        procedure_codes: list[str],
        clinical_indicators: list[str],
    ) -> list[CDIOpportunity]:
        """Identify CC/MCC capture opportunities based on clinical indicators."""
        opportunities: list[CDIOpportunity] = []
        current_codes = set(current_secondary)

        # Map clinical indicators to potential CC/MCC codes
        indicator_to_condition: dict[str, tuple[str, str, list[str]]] = {
            "acute respiratory failure": ("Acute respiratory failure", "J96.01", ["hypoxia", "intubation", "BiPAP", "high-flow"]),
            "acute kidney injury": ("Acute kidney injury", "N17.9", ["creatinine elevation", "oliguria", "BUN"]),
            "sepsis": ("Sepsis", "A41.9", ["SIRS criteria", "positive cultures", "lactate"]),
            "severe sepsis": ("Severe sepsis", "R65.20", ["organ dysfunction", "lactate > 2"]),
            "morbid obesity": ("Morbid obesity", "E66.01", ["BMI >= 40", "BMI documented"]),
            "malnutrition": ("Severe protein-calorie malnutrition", "E43", ["albumin < 3.0", "BMI < 18.5"]),
            "encephalopathy": ("Metabolic encephalopathy", "G93.41", ["altered mental status", "confusion"]),
            "atrial fibrillation": ("Atrial fibrillation", "I48.91", ["irregular rhythm", "anticoagulation"]),
            "coagulopathy": ("Coagulopathy", "D68.9", ["INR > 1.5", "abnormal coagulation"]),
        }

        indicator_text = " ".join(i.lower() for i in clinical_indicators)

        for key, (condition, code, required_indicators) in indicator_to_condition.items():
            if code in current_codes:
                continue  # Already captured

            # Check if clinical indicators suggest this condition
            match_count = sum(1 for ri in required_indicators if ri.lower() in indicator_text)
            if match_count > 0 or key.lower() in indicator_text:
                classification_info = CC_MCC_LIST.get(code)
                if classification_info:
                    cc_type = "MCC" if classification_info.is_mcc else ("CC" if classification_info.is_cc else "None")
                else:
                    cc_type = "Unknown"

                # Calculate DRG impact
                what_if = self._grouper.what_if_analysis(
                    principal_dx, list(current_secondary), procedure_codes, [code]
                )
                impact = (f"DRG changes from {what_if['current_drg'].drg_code} to "
                          f"{what_if['proposed_drg'].drg_code} "
                          f"(weight delta: {what_if['weight_delta']:+.4f})"
                          if what_if["drg_changed"]
                          else f"No DRG change (current: {what_if['current_drg'].drg_code})")

                priority = "critical" if cc_type == "MCC" and what_if["drg_changed"] else (
                    "high" if cc_type == "MCC" else "medium"
                )

                opportunities.append(CDIOpportunity(
                    condition=condition,
                    clinical_indicators=required_indicators,
                    potential_code=code,
                    classification=cc_type,
                    drg_impact=impact,
                    priority=priority,
                ))

        opportunities.sort(key=lambda o: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(o.priority, 4))
        return opportunities

    def generate_queries(
        self,
        gaps: list[SpecificityGap],
        opportunities: list[CDIOpportunity],
        physician: str = "Attending",
        patient: str = "Patient",
        encounter: str = "N/A",
    ) -> list[CDIQuery]:
        """Generate CDI queries from identified gaps and opportunities."""
        queries: list[CDIQuery] = []
        query_counter = 0

        # Queries from specificity gaps
        for gap in gaps:
            query_counter += 1
            priority = self._score_gap_priority(gap)
            template = QUERY_TEMPLATES["specificity"]
            query_text = template.format(
                physician=physician,
                patient=patient,
                encounter=encounter,
                question=gap.question,
                indicators=", ".join(gap.clinical_indicators),
                impact=gap.impact,
            )
            queries.append(CDIQuery(
                query_id=f"CDI-{query_counter:04d}",
                query_type="specificity",
                query_text=query_text,
                clinical_indicator="; ".join(gap.clinical_indicators),
                priority=priority,
                impact_description=gap.impact,
                related_codes=[gap.code] + gap.potential_codes,
                template_id="specificity",
            ))

        # Queries from CC/MCC opportunities
        for opp in opportunities:
            query_counter += 1
            template = QUERY_TEMPLATES["clinical_validation"]
            query_text = template.format(
                physician=physician,
                patient=patient,
                encounter=encounter,
                indicators=", ".join(opp.clinical_indicators),
                condition=opp.condition,
                impact=opp.drg_impact,
            )
            queries.append(CDIQuery(
                query_id=f"CDI-{query_counter:04d}",
                query_type="clinical_validation",
                query_text=query_text,
                clinical_indicator="; ".join(opp.clinical_indicators),
                priority=opp.priority,
                impact_description=opp.drg_impact,
                related_codes=[opp.potential_code],
                template_id="clinical_validation",
            ))

        queries.sort(key=lambda q: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(q.priority, 4))
        return queries

    def calculate_soi_rom_impact(
        self,
        principal_dx: str,
        current_secondary: list[str],
        proposed_code: str,
    ) -> dict:
        """Calculate SOI/ROM impact of adding a code."""
        classification = CC_MCC_LIST.get(proposed_code)
        if not classification:
            return {"soi_change": 0, "rom_change": 0, "impact": "none"}

        soi_delta = 0
        rom_delta = 0
        if classification.is_mcc:
            soi_delta = 2
            rom_delta = 2
        elif classification.is_cc:
            soi_delta = 1
            rom_delta = 1

        return {
            "soi_change": soi_delta,
            "rom_change": rom_delta,
            "impact": "significant" if classification.is_mcc else ("moderate" if classification.is_cc else "none"),
            "classification": "MCC" if classification.is_mcc else ("CC" if classification.is_cc else "None"),
        }

    def _score_gap_priority(self, gap: SpecificityGap) -> str:
        """Score priority of a specificity gap."""
        if "MCC" in gap.impact.upper() or "DRG" in gap.impact.upper():
            return "high"
        if gap.gap_type in ("acuity", "type", "severity"):
            return "high"
        if gap.gap_type in ("organism", "complications"):
            return "medium"
        return "low"


# Module-level singleton
_analyzer: CDIAnalyzer | None = None


def get_cdi_analyzer() -> CDIAnalyzer:
    global _analyzer
    if _analyzer is None:
        _analyzer = CDIAnalyzer()
    return _analyzer
