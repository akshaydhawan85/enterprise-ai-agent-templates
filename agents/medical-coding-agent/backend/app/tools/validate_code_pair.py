"""Tool: Check NCCI bundling edits for code pairs."""

from __future__ import annotations

from app.services.cpt_engine import get_cpt_engine
from app.services.icd10_engine import get_icd10_engine


async def validate_code_pair(code1: str, code2: str, modifiers: list[str] | None = None) -> dict:
    """Validate a pair of codes for NCCI bundling edits and Excludes1 conflicts.

    Args:
        code1: First procedure or diagnosis code.
        code2: Second procedure or diagnosis code.
        modifiers: List of modifiers applied to code2.

    Returns:
        Dictionary with validation results including edit type, whether the
        pair is allowed, and any applicable modifier overrides.
    """
    modifiers = modifiers or []
    cpt_engine = get_cpt_engine()
    icd_engine = get_icd10_engine()

    result = {
        "code1": code1,
        "code2": code2,
        "checks_performed": [],
        "issues": [],
        "overall_result": "pass",
    }

    # Check NCCI PTP edits (for CPT codes)
    ncci_edit = cpt_engine.check_ncci_edits(code1, code2)
    if ncci_edit:
        has_bypass_modifier = any(m in ("59", "XE", "XS", "XP", "XU") for m in modifiers)

        if ncci_edit.modifier_allowed and has_bypass_modifier:
            result["checks_performed"].append({
                "type": "ncci_ptp",
                "result": "warning",
                "description": (
                    f"NCCI PTP edit exists: {ncci_edit.column1_code} (Column 1) / "
                    f"{ncci_edit.column2_code} (Column 2). "
                    f"Modifier bypass applied. Ensure distinct service documentation."
                ),
                "modifier_allowed": True,
                "modifier_applied": [m for m in modifiers if m in ("59", "XE", "XS", "XP", "XU")],
            })
            result["overall_result"] = "warning"
        elif ncci_edit.modifier_allowed and not has_bypass_modifier:
            result["checks_performed"].append({
                "type": "ncci_ptp",
                "result": "fail",
                "description": (
                    f"NCCI PTP edit: {ncci_edit.column2_code} is bundled with {ncci_edit.column1_code}. "
                    f"{ncci_edit.ptp_edit_rationale}. "
                    f"Modifier bypass IS allowed - consider adding modifier 59 or XE/XS/XP/XU "
                    f"if services are truly distinct."
                ),
                "modifier_allowed": True,
                "suggestion": "Add modifier 59 or appropriate X-modifier if distinct service",
            })
            result["overall_result"] = "fail"
            result["issues"].append(f"NCCI edit: {code2} bundled with {code1}")
        else:
            result["checks_performed"].append({
                "type": "ncci_ptp",
                "result": "fail",
                "description": (
                    f"NCCI PTP edit: {ncci_edit.column2_code} is bundled with {ncci_edit.column1_code}. "
                    f"{ncci_edit.ptp_edit_rationale}. "
                    f"Modifier bypass is NOT allowed - codes cannot be reported together."
                ),
                "modifier_allowed": False,
            })
            result["overall_result"] = "fail"
            result["issues"].append(f"NCCI edit (no bypass): {code2} bundled with {code1}")
    else:
        result["checks_performed"].append({
            "type": "ncci_ptp",
            "result": "pass",
            "description": f"No NCCI PTP edit found between {code1} and {code2}.",
        })

    # Check component bundling, only where no NCCI edit covers the pair: the NCCI edit already
    # decided it, including a modifier bypass that this check would otherwise override
    code1_obj = None if ncci_edit else cpt_engine.lookup(code1)
    code2_obj = None if ncci_edit else cpt_engine.lookup(code2)
    if code1_obj and code2 in code1_obj.bundled_components:
        result["checks_performed"].append({
            "type": "component_bundling",
            "result": "fail",
            "description": f"{code2} is a component of {code1} and should not be separately reported.",
        })
        result["overall_result"] = "fail"
        result["issues"].append(f"Component bundling: {code2} included in {code1}")
    elif code2_obj and code1 in code2_obj.bundled_components:
        result["checks_performed"].append({
            "type": "component_bundling",
            "result": "fail",
            "description": f"{code1} is a component of {code2} and should not be separately reported.",
        })
        result["overall_result"] = "fail"
        result["issues"].append(f"Component bundling: {code1} included in {code2}")

    # Check ICD-10 Excludes1 (for diagnosis codes)
    excludes1_conflicts = icd_engine.check_excludes1([code1, code2])
    if excludes1_conflicts:
        for conflict in excludes1_conflicts:
            result["checks_performed"].append({
                "type": "excludes1",
                "result": "fail",
                "description": conflict["description"],
            })
            result["overall_result"] = "fail"
            result["issues"].append(conflict["description"])
    else:
        # Only run if both look like ICD-10 codes
        if any(c[0].isalpha() and "." in c for c in [code1, code2]):
            result["checks_performed"].append({
                "type": "excludes1",
                "result": "pass",
                "description": f"No Excludes1 conflict between {code1} and {code2}.",
            })

    return result
