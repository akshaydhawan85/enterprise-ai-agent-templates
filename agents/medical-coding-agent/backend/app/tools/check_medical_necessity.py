"""Tool: Verify LCD/NCD coverage for procedure + diagnosis combination."""

from __future__ import annotations

from app.services.compliance_checker import get_compliance_checker, LCD_DATABASE


async def check_medical_necessity(
    procedure_code: str,
    diagnosis_codes: list[str],
) -> dict:
    """Check if a procedure is medically necessary based on linked diagnoses.

    Validates against Local Coverage Determinations (LCDs) and National Coverage
    Determinations (NCDs) to ensure the procedure is supported by the diagnosis.

    Args:
        procedure_code: The CPT/HCPCS procedure code to validate.
        diagnosis_codes: List of ICD-10-CM diagnosis codes linked to the procedure.

    Returns:
        Dictionary with medical necessity validation results including
        LCD/NCD references, covered status, and documentation requirements.
    """
    checker = get_compliance_checker()

    # Find applicable LCDs for this procedure
    applicable_lcds = [lcd for lcd in LCD_DATABASE if lcd.procedure_code == procedure_code]

    result = {
        "procedure_code": procedure_code,
        "diagnosis_codes": diagnosis_codes,
        "medical_necessity_met": True,
        "applicable_lcds": [],
        "documentation_requirements": [],
        "issues": [],
    }

    if not applicable_lcds:
        result["applicable_lcds"].append({
            "lcd_id": "N/A",
            "title": "No specific LCD found",
            "status": "info",
            "description": f"No specific LCD/NCD found for procedure {procedure_code}. "
                           f"General medical necessity principles apply.",
        })
        return result

    for lcd in applicable_lcds:
        dx_set = set(diagnosis_codes)
        covered_matches = []

        for dx in diagnosis_codes:
            for covered_dx in lcd.covered_diagnoses:
                if dx == covered_dx or dx.startswith(covered_dx) or covered_dx.startswith(dx):
                    covered_matches.append({"diagnosis": dx, "covered_by": covered_dx})
                    break

        is_covered = len(covered_matches) > 0

        lcd_result = {
            "lcd_id": lcd.lcd_id,
            "title": lcd.lcd_title,
            "status": "covered" if is_covered else "not_covered",
            "covered_diagnoses_matched": covered_matches,
            "covered_diagnoses_available": lcd.covered_diagnoses[:10],
            "documentation_requirements": lcd.documentation_requirements,
        }

        if not is_covered:
            lcd_result["description"] = (
                f"None of the linked diagnoses ({', '.join(diagnosis_codes)}) match the covered "
                f"diagnosis list for LCD {lcd.lcd_id} ({lcd.lcd_title}). "
                f"Covered diagnoses include: {', '.join(lcd.covered_diagnoses[:5])}."
            )
            result["medical_necessity_met"] = False
            result["issues"].append({
                "type": "lcd_not_met",
                "lcd_id": lcd.lcd_id,
                "description": lcd_result["description"],
                "suggestion": f"Link a covered diagnosis or verify documentation supports the procedure.",
            })
        else:
            lcd_result["description"] = (
                f"Medical necessity met: Diagnosis {covered_matches[0]['diagnosis']} supports "
                f"procedure {procedure_code} per LCD {lcd.lcd_id}."
            )

        result["applicable_lcds"].append(lcd_result)
        result["documentation_requirements"].extend(lcd.documentation_requirements)

    # Deduplicate documentation requirements
    result["documentation_requirements"] = list(set(result["documentation_requirements"]))

    return result
