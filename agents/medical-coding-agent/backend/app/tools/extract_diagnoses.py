"""Tool: Extract ICD-10-CM diagnosis codes from clinical text."""

from __future__ import annotations

from app.services.nlp_extractor import get_extractor
from app.services.icd10_engine import get_icd10_engine


async def extract_diagnoses(clinical_text: str, encounter_type: str = "outpatient") -> dict:
    """Extract diagnoses from clinical text and map to ICD-10-CM codes.

    Args:
        clinical_text: The raw clinical documentation text.
        encounter_type: inpatient, outpatient, emergency.

    Returns:
        Dictionary with extracted diagnoses, each containing code, description,
        confidence, certainty, and supporting text.
    """
    extractor = get_extractor()
    icd_engine = get_icd10_engine()

    extraction = extractor.extract(clinical_text)
    diagnoses = []

    for i, dx in enumerate(extraction.diagnoses):
        if dx.certainty.value == "negated":
            continue

        code = dx.icd10_hint or "R69"
        description = dx.term

        # Validate and potentially refine the code
        icd_info = icd_engine.lookup(code)
        if icd_info:
            description = icd_info.description
            # Check if more specific code needed
            specificity = icd_engine.check_specificity(code)
            if not specificity["specific_enough"] and dx.laterality.value != "unspecified":
                lateral_code = icd_engine.get_laterality_code(code, dx.laterality.value)
                if lateral_code:
                    code = lateral_code
                    lat_info = icd_engine.lookup(code)
                    if lat_info:
                        description = lat_info.description

        # Validate code
        validation = icd_engine.validate_code(code)

        # Determine role
        if i == 0:
            role = "principal_diagnosis"
        elif dx.certainty.value in ("possible", "rule_out"):
            role = "secondary_diagnosis" if encounter_type == "inpatient" else "secondary_diagnosis"
        else:
            role = "secondary_diagnosis"

        # Confidence scoring
        confidence = 0.95 if dx.certainty.value == "confirmed" else (
            0.80 if dx.certainty.value == "probable" else 0.65
        )
        if not validation["billable"]:
            confidence *= 0.7

        diagnoses.append({
            "code": code,
            "description": description,
            "confidence": round(confidence, 2),
            "role": role,
            "certainty": dx.certainty.value,
            "acuity": dx.acuity.value,
            "laterality": dx.laterality.value,
            "severity": dx.severity.value,
            "poa_indicator": "Y" if encounter_type == "inpatient" else None,
            "supporting_text": dx.supporting_text,
            "section": dx.section,
            "validation": validation,
        })

    # Check Excludes1 conflicts
    all_codes = [d["code"] for d in diagnoses]
    conflicts = icd_engine.check_excludes1(all_codes)

    return {
        "diagnoses": diagnoses,
        "total_found": len(diagnoses),
        "excludes1_conflicts": conflicts,
        "sections_parsed": [s.name for s in extraction.sections],
    }
