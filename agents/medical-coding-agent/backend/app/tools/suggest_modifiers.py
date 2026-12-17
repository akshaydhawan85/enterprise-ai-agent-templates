"""Tool: Recommend appropriate modifiers for procedure codes."""

from __future__ import annotations

from app.services.cpt_engine import get_cpt_engine, MODIFIERS


async def suggest_modifiers(
    procedure_code: str,
    laterality: str = "unspecified",
    same_day_em: bool = False,
    distinct_service: bool = False,
    repeat_procedure: bool = False,
    same_physician: bool = True,
    bilateral: bool = False,
    professional_only: bool = False,
    technical_only: bool = False,
    global_period_return: bool = False,
    related: bool = False,
) -> dict:
    """Suggest appropriate modifiers for a procedure code based on context.

    Args:
        procedure_code: The CPT/HCPCS code to apply modifiers to.
        laterality: left, right, bilateral, or unspecified.
        same_day_em: Whether a significant E/M was performed same day.
        distinct_service: Whether the procedure is a distinct service from a bundled code.
        repeat_procedure: Whether this is a repeat of a procedure.
        same_physician: Whether repeat is by same physician.
        bilateral: Whether the procedure is bilateral.
        professional_only: Whether billing professional component only.
        technical_only: Whether billing technical component only.
        global_period_return: Whether returning to OR during global period.
        related: Whether the return to OR is for a related procedure.

    Returns:
        Dictionary with suggested modifiers and validation details.
    """
    cpt_engine = get_cpt_engine()
    code_info = cpt_engine.lookup(procedure_code)

    context = {
        "laterality": laterality if laterality != "unspecified" else None,
        "same_day_em": same_day_em,
        "distinct_service": distinct_service,
        "repeat_procedure": repeat_procedure,
        "same_physician": same_physician,
        "bilateral": bilateral,
        "professional_only": professional_only,
        "technical_only": technical_only,
        "global_period_return": global_period_return,
        "related": related,
    }

    suggested = cpt_engine.suggest_modifiers(procedure_code, context)
    modifier_details = []

    for mod_code in suggested:
        mod_info = MODIFIERS.get(mod_code)
        validation = cpt_engine.validate_modifier(procedure_code, mod_code)

        modifier_details.append({
            "modifier": mod_code,
            "description": mod_info.description if mod_info else "Unknown modifier",
            "valid_for_code": validation["valid"],
            "validation_note": validation["reason"],
            "ncci_override": mod_info.ncci_override if mod_info else False,
            "applies_to_categories": mod_info.applies_to if mod_info else [],
        })

    # Additional recommendations based on code analysis
    recommendations = []
    if code_info:
        if code_info.global_period > 0 and not any(m["modifier"] in ("78", "79") for m in modifier_details):
            recommendations.append(
                f"Code {procedure_code} has a {code_info.global_period}-day global period. "
                f"If another procedure is performed during this period, consider modifiers 78 or 79."
            )
        if code_info.bilateral_eligible and laterality == "unspecified":
            recommendations.append(
                f"Code {procedure_code} is eligible for bilateral modifier (50). "
                f"Ensure laterality is documented."
            )
        if code_info.is_add_on:
            recommendations.append(
                f"Code {procedure_code} is an add-on code. Must be reported with a primary procedure code."
            )

    return {
        "procedure_code": procedure_code,
        "code_description": code_info.description if code_info else "Unknown",
        "suggested_modifiers": modifier_details,
        "modifier_count": len(modifier_details),
        "recommendations": recommendations,
        "code_info": {
            "category": code_info.category if code_info else "Unknown",
            "global_period": code_info.global_period if code_info else 0,
            "bilateral_eligible": code_info.bilateral_eligible if code_info else False,
            "is_add_on": code_info.is_add_on if code_info else False,
        },
    }
