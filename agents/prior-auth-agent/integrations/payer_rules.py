"""
Prior Authorization Agent — Payer-Specific Rules Engine
Realistic prior auth rules for major payers: UnitedHealthcare, Aetna, Cigna, Blue Cross.
Includes medical necessity criteria, step therapy, quantity limits, age/gender restrictions.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from models.schemas import PayerRule, ServiceType


# -- UnitedHealthcare Rules --------------------------------------------------

UNITEDHEALTH_RULES: list[dict[str, Any]] = [
    {
        "id": "UHC-RULE-001",
        "payer_id": "unitedhealth",
        "payer_name": "UnitedHealthcare",
        "service_type": "procedure",
        "cpt_codes": ["27447"],
        "icd10_codes": ["M17.0", "M17.11", "M17.12"],
        "requires_prior_auth": True,
        "medical_necessity_criteria": [
            "Kellgren-Lawrence Grade III or IV osteoarthritis on weight-bearing radiograph",
            "Failure of at least 3 months of conservative treatment (PT, NSAIDs, injections)",
            "Significant functional impairment documented (e.g., inability to walk > 2 blocks)",
            "BMI < 40 or weight management program documented",
            "Age >= 50 years preferred; age < 50 requires additional justification",
        ],
        "step_therapy_required": True,
        "step_therapy_drugs": ["Acetaminophen", "NSAIDs (ibuprofen/naproxen/meloxicam)", "Corticosteroid injection", "Hyaluronic acid injection"],
        "documentation_required": ["Weight-bearing knee X-ray", "PT records", "Orthopedic evaluation", "BMI documentation"],
        "turnaround_hours": 336,
        "notes": "Total knee arthroplasty. Outpatient setting preferred for uncomplicated cases.",
    },
    {
        "id": "UHC-RULE-002",
        "payer_id": "unitedhealth",
        "payer_name": "UnitedHealthcare",
        "service_type": "medication",
        "cpt_codes": [],
        "icd10_codes": ["E11.65", "E11.9", "E11.8"],
        "requires_prior_auth": True,
        "medical_necessity_criteria": [
            "Diagnosis of Type 2 diabetes mellitus",
            "HbA1c >= 7.0% on current regimen",
            "Failure or intolerance of metformin",
            "Trial of at least one sulfonylurea or SGLT2 inhibitor",
        ],
        "step_therapy_required": True,
        "step_therapy_drugs": ["Metformin", "Glipizide or Glimepiride", "Empagliflozin or Dapagliflozin"],
        "quantity_limit": 4,
        "quantity_period_days": 28,
        "documentation_required": ["Recent HbA1c lab result", "Medication history", "Clinical notes"],
        "turnaround_hours": 336,
        "notes": "GLP-1 receptor agonist prior authorization. Step therapy required through generic alternatives.",
    },
    {
        "id": "UHC-RULE-003",
        "payer_id": "unitedhealth",
        "payer_name": "UnitedHealthcare",
        "service_type": "imaging",
        "cpt_codes": ["70553", "70551", "70552"],
        "icd10_codes": ["G43.909", "G43.001", "R51.9", "G44.1"],
        "requires_prior_auth": True,
        "medical_necessity_criteria": [
            "Headache with neurological deficit or sudden onset",
            "Failure of conservative treatment for 4+ weeks",
            "New or worsening headache pattern",
            "Suspected intracranial pathology",
        ],
        "step_therapy_required": False,
        "documentation_required": ["Clinical notes documenting symptoms", "Neurological exam findings", "Previous imaging results if any"],
        "turnaround_hours": 336,
        "notes": "Brain MRI for headache evaluation.",
    },
]

# -- Aetna Rules -------------------------------------------------------------

AETNA_RULES: list[dict[str, Any]] = [
    {
        "id": "AET-RULE-001",
        "payer_id": "aetna",
        "payer_name": "Aetna",
        "service_type": "medication",
        "cpt_codes": [],
        "icd10_codes": ["C34.11", "C34.12", "C34.31", "C34.32", "C34.90"],
        "requires_prior_auth": True,
        "medical_necessity_criteria": [
            "Histologically confirmed non-small cell lung cancer",
            "PD-L1 expression >= 50% (TPS) for first-line monotherapy",
            "OR: PD-L1 >= 1% with combination chemotherapy",
            "ECOG performance status 0-1",
            "No activating EGFR or ALK mutations",
            "Prior pathology report documenting tumor histology",
        ],
        "step_therapy_required": False,
        "documentation_required": ["Pathology report", "PD-L1 expression results", "Staging workup", "ECOG score documentation"],
        "turnaround_hours": 72,
        "notes": "Pembrolizumab (Keytruda) for NSCLC. Expedited review for oncology cases.",
    },
    {
        "id": "AET-RULE-002",
        "payer_id": "aetna",
        "payer_name": "Aetna",
        "service_type": "genetic_testing",
        "cpt_codes": ["81479", "81455", "81450"],
        "icd10_codes": ["Z15.01", "Z80.3", "C50.911", "C50.912"],
        "requires_prior_auth": True,
        "medical_necessity_criteria": [
            "Family history of breast/ovarian cancer in first-degree relative",
            "OR: Personal history of breast cancer diagnosed < age 50",
            "OR: Known BRCA mutation in family",
            "Genetic counseling completed prior to testing",
        ],
        "step_therapy_required": False,
        "age_min": 18,
        "gender_restriction": "female",
        "documentation_required": ["Family history documentation", "Genetic counseling notes", "Clinical indication"],
        "turnaround_hours": 336,
        "notes": "BRCA1/BRCA2 genetic testing.",
    },
]

# -- Cigna Rules -------------------------------------------------------------

CIGNA_RULES: list[dict[str, Any]] = [
    {
        "id": "CIG-RULE-001",
        "payer_id": "cigna",
        "payer_name": "Cigna",
        "service_type": "procedure",
        "cpt_codes": ["63030", "63047", "22612", "22630"],
        "icd10_codes": ["M51.16", "M51.17", "M54.5", "G55", "M47.816", "M47.817"],
        "requires_prior_auth": True,
        "medical_necessity_criteria": [
            "Failure of at least 6 weeks of conservative therapy (PT, medications, injections)",
            "MRI/CT evidence of disc herniation or spinal stenosis correlating with symptoms",
            "Progressive neurological deficit OR intractable pain despite conservative measures",
            "Surgical opinion documenting correlation of imaging to clinical symptoms",
        ],
        "step_therapy_required": True,
        "step_therapy_drugs": ["NSAIDs", "Gabapentin or Pregabalin", "Epidural steroid injection", "Physical therapy (6+ visits)"],
        "documentation_required": ["MRI/CT report", "PT records", "Neurosurgical evaluation", "Pain management records"],
        "turnaround_hours": 336,
        "notes": "Lumbar spine surgery. Cigna requires documented conservative therapy failure.",
    },
    {
        "id": "CIG-RULE-002",
        "payer_id": "cigna",
        "payer_name": "Cigna",
        "service_type": "imaging",
        "cpt_codes": ["72148", "72149", "72158"],
        "icd10_codes": ["M54.5", "M51.16", "M51.17", "M54.16", "M54.17", "G89.29"],
        "requires_prior_auth": True,
        "medical_necessity_criteria": [
            "Low back pain persisting > 6 weeks despite conservative treatment",
            "OR: Red flag symptoms (progressive neurological deficit, cauda equina syndrome, suspected malignancy)",
            "OR: Post-operative evaluation",
            "No repeat MRI within 6 months unless clinical change",
        ],
        "step_therapy_required": False,
        "documentation_required": ["Clinical notes with symptom duration", "Neurological exam", "Conservative treatment documentation"],
        "turnaround_hours": 168,
        "notes": "Lumbar MRI. Expedited for red flag symptoms.",
    },
]

# -- Blue Cross Blue Shield Rules --------------------------------------------

BLUECROSS_RULES: list[dict[str, Any]] = [
    {
        "id": "BCBS-RULE-001",
        "payer_id": "bluecross",
        "payer_name": "Blue Cross Blue Shield",
        "service_type": "procedure",
        "cpt_codes": ["27447"],
        "icd10_codes": ["M17.0", "M17.11", "M17.12", "M17.9"],
        "requires_prior_auth": True,
        "medical_necessity_criteria": [
            "Radiographic evidence of moderate to severe osteoarthritis (KL Grade III-IV)",
            "Minimum 3 months of failed conservative therapy documented",
            "Functional impairment on validated outcome measure (WOMAC or KOOS)",
            "Medically optimized for surgery (cardiac clearance if indicated)",
            "Tobacco cessation counseling documented if smoker",
        ],
        "step_therapy_required": True,
        "step_therapy_drugs": ["Acetaminophen", "Oral NSAIDs", "Topical NSAIDs", "Corticosteroid injection", "Physical therapy (12+ visits)"],
        "documentation_required": ["Weight-bearing X-ray", "PT records", "Orthopedic evaluation", "WOMAC/KOOS score", "Pre-op clearance"],
        "turnaround_hours": 336,
        "notes": "Total knee replacement. BCBS requires validated outcome measures.",
    },
    {
        "id": "BCBS-RULE-002",
        "payer_id": "bluecross",
        "payer_name": "Blue Cross Blue Shield",
        "service_type": "dme",
        "cpt_codes": ["E0601", "E0470", "E0471"],
        "icd10_codes": ["G47.33", "G47.30"],
        "requires_prior_auth": True,
        "medical_necessity_criteria": [
            "Polysomnography (sleep study) documenting AHI >= 15 events/hour",
            "OR: AHI >= 5 with documented symptoms (excessive daytime sleepiness, impaired cognition)",
            "CPAP trial of at least 90 days with documented compliance issues",
            "Face-to-face evaluation by prescribing physician within 90 days",
        ],
        "step_therapy_required": True,
        "step_therapy_drugs": ["CPAP therapy (90+ day trial)"],
        "documentation_required": ["Sleep study report", "CPAP compliance data", "Physician face-to-face note"],
        "turnaround_hours": 336,
        "notes": "BiPAP/ASV device. Requires documented CPAP failure.",
    },
]

# -- All Rules Combined -------------------------------------------------------

ALL_RULES: dict[str, list[dict[str, Any]]] = {
    "unitedhealth": UNITEDHEALTH_RULES,
    "aetna": AETNA_RULES,
    "cigna": CIGNA_RULES,
    "bluecross": BLUECROSS_RULES,
}


def _dict_to_payer_rule(d: dict[str, Any]) -> PayerRule:
    """Convert a raw rule dict to a PayerRule model."""
    return PayerRule(
        id=d["id"],
        payer_id=d["payer_id"],
        payer_name=d["payer_name"],
        service_type=ServiceType(d["service_type"]),
        cpt_codes=d.get("cpt_codes", []),
        icd10_codes=d.get("icd10_codes", []),
        requires_prior_auth=d.get("requires_prior_auth", True),
        medical_necessity_criteria=d.get("medical_necessity_criteria", []),
        step_therapy_required=d.get("step_therapy_required", False),
        step_therapy_drugs=d.get("step_therapy_drugs", []),
        quantity_limit=d.get("quantity_limit"),
        quantity_period_days=d.get("quantity_period_days"),
        age_min=d.get("age_min"),
        age_max=d.get("age_max"),
        gender_restriction=d.get("gender_restriction"),
        documentation_required=d.get("documentation_required", []),
        turnaround_hours=d.get("turnaround_hours", 336),
        notes=d.get("notes"),
    )


class PayerRulesEngine:
    """Payer-specific prior authorization rules lookup."""

    def get_all_payers(self) -> list[dict[str, str]]:
        """List all payers with available rules."""
        payer_info = []
        for payer_id, rules in ALL_RULES.items():
            if rules:
                payer_info.append({
                    "payer_id": payer_id,
                    "payer_name": rules[0]["payer_name"],
                    "rule_count": len(rules),
                })
        return payer_info

    def get_payer_rules(self, payer_id: str) -> list[PayerRule]:
        """Get all rules for a specific payer."""
        raw_rules = ALL_RULES.get(payer_id.lower(), [])
        return [_dict_to_payer_rule(r) for r in raw_rules]

    def find_matching_rules(
        self,
        payer_id: str,
        cpt_codes: Optional[list[str]] = None,
        icd10_codes: Optional[list[str]] = None,
        service_type: Optional[str] = None,
    ) -> list[PayerRule]:
        """Find payer rules matching the given codes/service type."""
        raw_rules = ALL_RULES.get(payer_id.lower(), [])
        matches = []

        for rule_dict in raw_rules:
            matched = False

            # Match by CPT code
            if cpt_codes:
                rule_cpts = set(rule_dict.get("cpt_codes", []))
                if rule_cpts & set(cpt_codes):
                    matched = True

            # Match by ICD-10 code
            if icd10_codes:
                rule_icds = set(rule_dict.get("icd10_codes", []))
                if rule_icds & set(icd10_codes):
                    matched = True

            # Match by service type
            if service_type and rule_dict.get("service_type") == service_type:
                matched = True

            if matched:
                matches.append(_dict_to_payer_rule(rule_dict))

        return matches

    def get_rule_by_id(self, rule_id: str) -> Optional[PayerRule]:
        """Get a specific rule by ID."""
        for payer_id, rules in ALL_RULES.items():
            for rule_dict in rules:
                if rule_dict["id"] == rule_id:
                    return _dict_to_payer_rule(rule_dict)
        return None


# Singleton instance
payer_rules_engine = PayerRulesEngine()
