"""Tool: Extract CPT/HCPCS procedure codes from clinical text."""

from __future__ import annotations

from app.services.nlp_extractor import get_extractor
from app.services.cpt_engine import get_cpt_engine


async def extract_procedures(clinical_text: str, encounter_type: str = "outpatient") -> dict:
    """Extract procedures from clinical text and map to CPT/HCPCS codes.

    Args:
        clinical_text: The raw clinical documentation text.
        encounter_type: inpatient, outpatient, emergency.

    Returns:
        Dictionary with extracted procedures and E&M level recommendation.
    """
    extractor = get_extractor()
    cpt_engine = get_cpt_engine()

    extraction = extractor.extract(clinical_text)
    procedures = []

    for proc in extraction.procedures:
        code = proc.cpt_hint or "99999"
        code_info = cpt_engine.lookup(code)

        description = code_info.description if code_info else proc.term
        code_type = "CPT"
        if code.startswith(("A", "B", "C", "E", "G", "H", "J", "K", "L", "M", "P", "Q", "R", "S", "T", "V")):
            code_type = "HCPCS"

        modifiers = []
        if proc.laterality.value == "left":
            modifiers.append("LT")
        elif proc.laterality.value == "right":
            modifiers.append("RT")
        elif proc.laterality.value == "bilateral":
            modifiers.append("50")

        confidence = 0.90
        if code_info:
            # Check global period
            if code_info.global_period > 0:
                confidence = 0.92  # Surgical codes with documented procedures are high confidence

        procedures.append({
            "code": code,
            "description": description,
            "code_type": code_type,
            "confidence": round(confidence, 2),
            "approach": proc.approach.value,
            "body_part": proc.body_part,
            "laterality": proc.laterality.value,
            "modifiers": modifiers,
            "units": 1,
            "supporting_text": proc.supporting_text,
            "section": proc.section,
            "rvu": {
                "work": code_info.work_rvu if code_info else 0.0,
                "pe": code_info.pe_rvu if code_info else 0.0,
                "mp": code_info.mp_rvu if code_info else 0.0,
                "total": code_info.total_rvu if code_info else 0.0,
            } if code_info else None,
            "global_period": code_info.global_period if code_info else 0,
        })

    # Determine E&M level based on documentation complexity
    em_suggestion = None
    diagnosis_count = len(extraction.diagnoses)
    medication_count = len(extraction.medications)

    if diagnosis_count > 0:
        # Estimate MDM complexity from document characteristics
        if diagnosis_count >= 4 or medication_count >= 5:
            complexity = "high"
        elif diagnosis_count >= 2 or medication_count >= 3:
            complexity = "moderate"
        elif diagnosis_count >= 1:
            complexity = "low"
        else:
            complexity = "straightforward"

        # Map encounter type to E&M category
        if encounter_type == "inpatient":
            em_result = cpt_engine.determine_em_level("inpatient_initial", "new", complexity)
        elif encounter_type == "emergency":
            em_result = cpt_engine.determine_em_level("emergency", "new", complexity)
        else:
            em_result = cpt_engine.determine_em_level("outpatient", "established", complexity)

        em_info = cpt_engine.lookup(em_result.cpt_code)
        em_suggestion = {
            "code": em_result.cpt_code,
            "description": em_info.description if em_info else f"E&M Level {em_result.level}",
            "level": em_result.level,
            "mdm_complexity": em_result.mdm_complexity,
            "data_reviewed": em_result.data_reviewed,
            "risk_level": em_result.risk_level,
        }

    # Check bundling issues among extracted procedures
    proc_codes = [p["code"] for p in procedures]
    bundling_issues = cpt_engine.check_bundling(proc_codes)

    return {
        "procedures": procedures,
        "em_suggestion": em_suggestion,
        "total_found": len(procedures),
        "bundling_issues": bundling_issues,
        "medications_found": len(extraction.medications),
    }
