"""Tool: Calculate MS-DRG from diagnosis/procedure code sets."""

from __future__ import annotations

from typing import Optional

from app.services.drg_grouper import get_drg_grouper


async def assign_drg(
    principal_diagnosis: str,
    secondary_diagnoses: list[str],
    procedure_codes: list[str],
    poa_indicators: Optional[dict[str, str]] = None,
) -> dict:
    """Calculate the MS-DRG for an inpatient encounter.

    Args:
        principal_diagnosis: The principal diagnosis ICD-10-CM code.
        secondary_diagnoses: List of secondary diagnosis codes.
        procedure_codes: List of procedure codes (CPT or ICD-10-PCS).
        poa_indicators: Optional dict mapping diagnosis codes to POA indicators (Y/N/U/W).

    Returns:
        Dictionary with DRG assignment details including code, description,
        MDC, relative weight, CC/MCC classification, and expected LOS.
    """
    grouper = get_drg_grouper()

    # Assign the DRG
    drg_result = grouper.group(
        principal_dx=principal_diagnosis,
        secondary_dx_codes=secondary_diagnoses,
        procedure_codes=procedure_codes,
        poa_indicators=poa_indicators,
    )

    # Get MDC info
    mdc_code, mdc_desc = grouper.assign_mdc(principal_diagnosis)

    # Classify each secondary diagnosis
    cc_mcc_details = []
    for code in secondary_diagnoses:
        from app.services.drg_grouper import CC_MCC_LIST
        classification = CC_MCC_LIST.get(code)
        if classification:
            cc_mcc_details.append({
                "code": code,
                "description": classification.description,
                "is_cc": classification.is_cc,
                "is_mcc": classification.is_mcc,
                "classification": "MCC" if classification.is_mcc else ("CC" if classification.is_cc else "None"),
            })
        else:
            cc_mcc_details.append({
                "code": code,
                "description": "Unknown",
                "is_cc": False,
                "is_mcc": False,
                "classification": "None",
            })

    return {
        "drg_code": drg_result.drg_code,
        "description": drg_result.description,
        "mdc": drg_result.mdc,
        "mdc_description": drg_result.mdc_description,
        "relative_weight": drg_result.relative_weight,
        "geometric_mean_los": drg_result.geometric_mean_los,
        "arithmetic_mean_los": drg_result.arithmetic_mean_los,
        "is_surgical": drg_result.is_surgical,
        "cc_mcc_tier": drg_result.cc_mcc_tier,
        "soi": drg_result.soi,
        "rom": drg_result.rom,
        "principal_diagnosis": principal_diagnosis,
        "secondary_diagnoses_detail": cc_mcc_details,
        "procedure_codes": procedure_codes,
    }
