"""Tool: Estimate expected reimbursement (RVU x conversion factor)."""

from __future__ import annotations

from typing import Optional

from app.config import get_settings
from app.services.cpt_engine import get_cpt_engine
from app.services.drg_grouper import get_drg_grouper, DRG_DATABASE


# GPCI (Geographic Practice Cost Index) values by locality
GPCI_TABLE: dict[str, dict[str, float]] = {
    "0000000": {"work": 1.000, "pe": 1.000, "mp": 1.000},  # National average
    "0100101": {"work": 1.000, "pe": 0.870, "mp": 0.590},  # Alabama
    "0500101": {"work": 1.041, "pe": 1.199, "mp": 0.718},  # Los Angeles
    "1100101": {"work": 1.048, "pe": 1.232, "mp": 1.112},  # DC
    "3600101": {"work": 1.047, "pe": 1.263, "mp": 1.586},  # Manhattan, NY
    "1700101": {"work": 1.000, "pe": 1.015, "mp": 1.469},  # Chicago
    "4800101": {"work": 1.011, "pe": 1.011, "mp": 0.866},  # Houston
}

# APC (Ambulatory Payment Classification) data for outpatient
APC_DATABASE: dict[str, dict] = {
    "45378": {"apc": "5301", "description": "Upper GI Procedures", "payment_rate": 948.52,
              "national_unadjusted": 948.52},
    "45385": {"apc": "5312", "description": "Complex GI Procedures", "payment_rate": 2146.88,
              "national_unadjusted": 2146.88},
    "93306": {"apc": "5523", "description": "Level 3 Cardiology", "payment_rate": 447.60,
              "national_unadjusted": 447.60},
    "93458": {"apc": "5524", "description": "Level 4 Cardiology", "payment_rate": 5847.01,
              "national_unadjusted": 5847.01},
    "71046": {"apc": "5521", "description": "Level 1 Imaging", "payment_rate": 30.87,
              "national_unadjusted": 30.87},
}

# Medicare base DRG rate (national average for FY2024)
MEDICARE_INPATIENT_BASE_RATE = 6378.38


async def calculate_reimbursement(
    procedure_codes: list[str],
    drg_code: Optional[str] = None,
    encounter_type: str = "outpatient",
    locality: str = "0000000",
    modifiers: Optional[dict[str, list[str]]] = None,
) -> dict:
    """Calculate estimated reimbursement for an encounter.

    For professional services: Work RVU * Work GPCI + PE RVU * PE GPCI + MP RVU * MP GPCI
    multiplied by the Medicare Conversion Factor.

    For inpatient (DRG): Base rate * relative weight * adjustments.
    For outpatient (APC): APC payment rate * adjustments.

    Args:
        procedure_codes: List of CPT/HCPCS codes to price.
        drg_code: Optional MS-DRG code for inpatient encounters.
        encounter_type: inpatient, outpatient, emergency.
        locality: GPCI locality code for geographic adjustment.
        modifiers: Dict mapping code to list of modifiers.

    Returns:
        Dictionary with detailed reimbursement breakdown.
    """
    settings = get_settings()
    cpt_engine = get_cpt_engine()
    modifiers = modifiers or {}

    conversion_factor = settings.medicare_conversion_factor
    gpci = GPCI_TABLE.get(locality, GPCI_TABLE["0000000"])

    line_items = []
    total_work_rvu = 0.0
    total_pe_rvu = 0.0
    total_mp_rvu = 0.0
    adjustments = []

    # Calculate MPPR (Multiple Procedure Payment Reduction) if applicable
    mppr = cpt_engine.calculate_multiple_procedure_reduction(procedure_codes)
    mppr_map = {item["code"]: item["factor"] for item in mppr}

    for code in procedure_codes:
        code_info = cpt_engine.lookup(code)
        if not code_info:
            line_items.append({
                "code": code,
                "description": "Unknown code",
                "work_rvu": 0.0, "pe_rvu": 0.0, "mp_rvu": 0.0,
                "total_rvu": 0.0, "payment": 0.0,
                "adjustments": ["Code not in fee schedule"],
            })
            continue

        work = code_info.work_rvu
        pe = code_info.pe_rvu
        mp = code_info.mp_rvu
        line_adjustments = []

        # Apply MPPR reduction
        mppr_factor = mppr_map.get(code, 1.0)
        if mppr_factor < 1.0:
            pe = pe * mppr_factor
            line_adjustments.append(f"MPPR: PE reduced to {mppr_factor * 100:.0f}%")

        # Apply bilateral modifier
        code_mods = modifiers.get(code, [])
        if "50" in code_mods and code_info.bilateral_eligible:
            work *= 1.5
            pe *= 1.5
            mp *= 1.5
            line_adjustments.append("Bilateral (50): 150% payment")
        elif "26" in code_mods:
            pe = 0.0  # Professional component only
            line_adjustments.append("Professional component only (26)")
        elif "TC" in code_mods:
            work = 0.0  # Technical component only
            line_adjustments.append("Technical component only (TC)")

        # GPCI adjustment
        adjusted_work = work * gpci["work"]
        adjusted_pe = pe * gpci["pe"]
        adjusted_mp = mp * gpci["mp"]
        total_rvu = adjusted_work + adjusted_pe + adjusted_mp

        payment = total_rvu * conversion_factor

        total_work_rvu += adjusted_work
        total_pe_rvu += adjusted_pe
        total_mp_rvu += adjusted_mp

        line_items.append({
            "code": code,
            "description": code_info.description,
            "work_rvu": round(adjusted_work, 4),
            "pe_rvu": round(adjusted_pe, 4),
            "mp_rvu": round(adjusted_mp, 4),
            "total_rvu": round(total_rvu, 4),
            "payment": round(payment, 2),
            "adjustments": line_adjustments,
            "global_period": code_info.global_period,
        })

    total_rvu = total_work_rvu + total_pe_rvu + total_mp_rvu
    professional_payment = round(total_rvu * conversion_factor, 2)

    # DRG-based payment for inpatient
    drg_payment = None
    if drg_code and encounter_type == "inpatient":
        drg_info = DRG_DATABASE.get(drg_code)
        if drg_info:
            drg_payment = {
                "drg_code": drg_code,
                "description": drg_info.description,
                "relative_weight": drg_info.relative_weight,
                "base_rate": MEDICARE_INPATIENT_BASE_RATE,
                "payment": round(MEDICARE_INPATIENT_BASE_RATE * drg_info.relative_weight, 2),
                "geometric_mean_los": drg_info.geometric_mean_los,
            }
            adjustments.append(f"DRG {drg_code}: weight {drg_info.relative_weight:.4f}")

    # APC-based payment for outpatient facility
    apc_payment = None
    if encounter_type in ("outpatient", "ambulatory_surgery"):
        apc_items = []
        apc_total = 0.0
        for code in procedure_codes:
            apc_data = APC_DATABASE.get(code)
            if apc_data:
                apc_items.append({
                    "code": code,
                    "apc": apc_data["apc"],
                    "description": apc_data["description"],
                    "payment_rate": apc_data["payment_rate"],
                })
                apc_total += apc_data["payment_rate"]
        if apc_items:
            apc_payment = {
                "apc_items": apc_items,
                "total_facility_payment": round(apc_total, 2),
            }

    return {
        "line_items": line_items,
        "summary": {
            "total_work_rvu": round(total_work_rvu, 4),
            "total_pe_rvu": round(total_pe_rvu, 4),
            "total_mp_rvu": round(total_mp_rvu, 4),
            "total_rvu": round(total_rvu, 4),
            "conversion_factor": conversion_factor,
            "professional_payment": professional_payment,
        },
        "drg_payment": drg_payment,
        "apc_payment": apc_payment,
        "gpci": {
            "locality": locality,
            "work_gpci": gpci["work"],
            "pe_gpci": gpci["pe"],
            "mp_gpci": gpci["mp"],
        },
        "encounter_type": encounter_type,
        "adjustments": adjustments,
        "estimated_total_payment": (
            drg_payment["payment"] if drg_payment else professional_payment
        ),
    }
