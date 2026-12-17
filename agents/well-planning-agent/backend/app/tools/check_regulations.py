"""Tool handler: check_regulations - Regulatory compliance checking."""

from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession


# State regulatory bodies and requirements
STATE_REGULATIONS: dict[str, dict[str, Any]] = {
    "Texas": {
        "regulatory_body": "Railroad Commission of Texas (RRC)",
        "permit_form": "Form W-1 (Drilling Permit Application)",
        "filing_fee_usd": 300,
        "review_days": 3,
        "surface_casing_requirement": "Must be set through all usable-quality water zones and cemented to surface",
        "bop_requirements": {
            "surface_testing": "Weekly per Statewide Rule 13",
            "components": ["Annular preventer", "Pipe ram", "Blind ram"],
            "test_pressure_psi": "70% of rated working pressure or expected surface pressure, whichever is less",
        },
        "reporting": [
            "Drilling completion report (Form W-2) within 30 days of completion",
            "Monthly production report (Form PR)",
            "Well plugging report when P&A",
        ],
        "spacing_rules": "Statewide Rule 37 - minimum 467 ft from property line, 1200 ft between wells (40-acre unit)",
        "environmental": [
            "No open pits for oil-based mud in sensitive areas",
            "Saltwater disposal well permits required (UIC Class II)",
            "Stormwater permits (TPDES) may be required",
        ],
        "h2s_requirements": "Statewide Rule 36 - H2S contingency plan required if >100 ppm H2S possible",
    },
    "Louisiana": {
        "regulatory_body": "Louisiana Department of Natural Resources (LDNR) - Office of Conservation",
        "permit_form": "Form MD-10-R (Application for Permit to Drill)",
        "filing_fee_usd": 250,
        "review_days": 5,
        "surface_casing_requirement": "Set below base of freshwater and cemented to surface per LAC 43:XIX.103",
        "bop_requirements": {
            "surface_testing": "Weekly",
            "components": ["Annular preventer", "Double ram (pipe + blind)"],
            "test_pressure_psi": "Rated working pressure or as directed by LDNR",
        },
        "reporting": [
            "Completion report (Form DM-4R) within 30 days",
            "Monthly production reports",
            "Workover permits required for re-entry",
        ],
        "spacing_rules": "Per field-specific orders from Commissioner of Conservation",
        "environmental": [
            "Coastal Use Permit if within Coastal Zone",
            "Commercial disposal well permits for saltwater disposal",
            "Air permit may be required for emissions",
        ],
        "h2s_requirements": "LAC 43:XIX.119 - H2S plan required if H2S anticipated",
    },
    "New Mexico": {
        "regulatory_body": "New Mexico Oil Conservation Division (OCD)",
        "permit_form": "Form C-101 (Application for Permit to Drill)",
        "filing_fee_usd": 250,
        "review_days": 10,
        "surface_casing_requirement": "Set below USDW and cemented to surface per 19.15.16.9 NMAC",
        "bop_requirements": {
            "surface_testing": "Weekly",
            "components": ["Annular preventer", "Pipe ram", "Blind/shear ram"],
            "test_pressure_psi": "Per OCD requirements",
        },
        "reporting": [
            "Completion report (C-105) within 30 days",
            "Sundry notice (C-103) for operational changes",
        ],
        "spacing_rules": "Per applicable pool order or 40-acre default",
        "environmental": [
            "Pit permits for open mud pits",
            "WQCC permits for discharges",
            "BLM NEPA compliance for federal lands",
        ],
        "h2s_requirements": "H2S plan required per OCD rules if H2S area",
    },
    "North Dakota": {
        "regulatory_body": "North Dakota Industrial Commission - Department of Mineral Resources",
        "permit_form": "Application for Permit to Drill",
        "filing_fee_usd": 100,
        "review_days": 5,
        "surface_casing_requirement": "Below all freshwater zones and cemented to surface",
        "bop_requirements": {
            "surface_testing": "Weekly",
            "components": ["Annular preventer", "Double ram BOP stack"],
            "test_pressure_psi": "Per NDIC rules",
        },
        "reporting": [
            "Completion report within 30 days",
            "Sundry notices for operational changes",
            "Daily drilling reports if required",
        ],
        "spacing_rules": "1280-acre spacing units for Bakken/Three Forks",
        "environmental": [
            "Spill reporting within 24 hours",
            "Produced water disposal permits",
            "Flaring restrictions (NDIC Order 24665)",
        ],
        "h2s_requirements": "H2S contingency plan required per NDIC",
    },
    "Colorado": {
        "regulatory_body": "Colorado Energy and Carbon Management Commission (ECMC)",
        "permit_form": "Form 2 (Application for Permit to Drill)",
        "filing_fee_usd": 500,
        "review_days": 30,
        "surface_casing_requirement": "Below all fresh water and cemented to surface per Rule 317",
        "bop_requirements": {
            "surface_testing": "Weekly",
            "components": ["Annular preventer", "Pipe ram", "Blind/shear ram", "Kill/choke lines"],
            "test_pressure_psi": "Per ECMC Rule 603",
        },
        "reporting": [
            "Completion report (Form 5A) within 30 days",
            "COGIS well log submission",
            "Bradenhead test results",
        ],
        "spacing_rules": "Per SB 19-181 and comprehensive area plans",
        "environmental": [
            "2000 ft setback from occupied buildings",
            "Comprehensive drilling plan for multi-well pads",
            "Air quality monitoring required",
            "Noise monitoring at sensitive receptors",
        ],
        "h2s_requirements": "H2S plan per Rule 604",
    },
}

# Federal offshore regulations
FEDERAL_OFFSHORE: dict[str, Any] = {
    "regulatory_body": "Bureau of Safety and Environmental Enforcement (BSEE) + Bureau of Ocean Energy Management (BOEM)",
    "permit_form": "APD (Application for Permit to Drill) via BSEE eWell",
    "filing_fee_usd": 0,
    "review_days": 30,
    "key_regulations": [
        "30 CFR 250 - Oil and Gas and Sulfur Operations in the OCS",
        "BSEE NTL requirements and Safety and Environmental Management Systems (SEMS)",
    ],
    "casing_requirements": [
        "Conductor casing: cemented to mudline",
        "Surface casing: set below abnormal pressure zones, cemented to mudline or previous shoe",
        "All casing strings: pressure tested after cementing",
        "Casing design safety factors: Burst >= 1.1, Collapse >= 1.0, Tension >= 1.6",
    ],
    "bop_requirements": {
        "surface_testing": "Every 14 days per 30 CFR 250.449",
        "subsea_testing": "Every 14 days for subsea BOP",
        "components": [
            "Two annular preventers",
            "Minimum one blind/shear ram",
            "Pipe rams for each drill pipe size",
            "Acoustically activated backup system (subsea)",
        ],
        "test_pressure_psi": "Rams to full rated working pressure, annular to 70% of RWP",
        "function_test": "Weekly BOP function test",
        "third_party_inspection": "BSEE may require third-party BOP inspection",
    },
    "reporting": [
        "Daily operations report (Morning Report)",
        "End-of-operations report within 30 days",
        "Incident notification within 2 hours (well control, injury, spill)",
        "Monthly production reports (OGOR)",
    ],
    "environmental": [
        "NEPA compliance (EIS/EA) through BOEM",
        "Biological opinion (ESA Section 7) if endangered species",
        "Oil spill response plan (OSRP) per 30 CFR 254",
        "Air emissions monitoring per 30 CFR 250.302",
        "Discharge permits (NPDES) from EPA",
    ],
    "well_control_requirements": [
        "Certified well control supervisor on location at all times",
        "Written well control procedures in drilling program",
        "Kill sheet prepared before drilling into each new zone",
        "Two independent barriers at all times (BSEE SEMS)",
    ],
    "decommissioning": [
        "Wells: plug and abandon per 30 CFR 250.1712-1717",
        "Platforms: removal within 1 year of lease expiration",
        "Pipeline decommissioning: flush, pig, and abandon or remove",
    ],
}


async def handle_check_regulations(
    params: dict[str, Any],
    db: Optional[AsyncSession] = None,
    well_id: Optional[uuid.UUID] = None,
) -> dict[str, Any]:
    """Check regulatory compliance requirements for a drilling operation.

    Returns applicable regulations, permit requirements, BOP testing,
    casing requirements, environmental rules, and reporting obligations.
    """
    state = params["state"]
    is_offshore = params.get("is_offshore", False)
    has_h2s = params.get("has_h2s", False)
    well_type = params.get("well_type", "vertical")
    depth = params.get("depth_ft", 10000)

    result: dict[str, Any] = {
        "state": state,
        "is_offshore": is_offshore,
        "well_type": well_type,
        "planned_depth_ft": depth,
    }

    if is_offshore:
        result["federal_requirements"] = FEDERAL_OFFSHORE
        result["jurisdiction"] = "Federal (BSEE/BOEM) - Outer Continental Shelf"
    else:
        state_regs = STATE_REGULATIONS.get(state)
        if state_regs:
            result["state_requirements"] = state_regs
            result["jurisdiction"] = f"State ({state_regs['regulatory_body']})"
        else:
            result["state_requirements"] = {
                "note": f"Specific regulations for {state} not in database. Contact state oil and gas commission.",
                "general_requirements": _get_general_requirements(),
            }
            result["jurisdiction"] = f"State ({state} - contact regulatory body)"

    # H2S specific requirements
    if has_h2s:
        result["h2s_requirements"] = _get_h2s_requirements(state, is_offshore)

    # Universal requirements
    result["universal_requirements"] = _get_universal_requirements(depth, well_type)

    # Permit checklist
    result["permit_checklist"] = _generate_permit_checklist(state, is_offshore, has_h2s, well_type)

    return result


def _get_general_requirements() -> dict[str, Any]:
    """Return general drilling requirements applicable in most jurisdictions."""
    return {
        "drilling_permit": "Required before spud in all jurisdictions",
        "surface_casing": "Must protect all underground sources of drinking water (USDW)",
        "bop_equipment": "BOP required on all wells drilled below surface casing",
        "bop_testing": "Typically weekly pressure tests required",
        "well_control": "Certified well control personnel required",
        "reporting": "Completion reports required in all jurisdictions",
        "plugging": "All wells must be properly plugged and abandoned when done",
    }


def _get_h2s_requirements(state: str, is_offshore: bool) -> dict[str, Any]:
    """Return H2S-specific regulatory requirements."""
    return {
        "contingency_plan": "Written H2S contingency plan required (OSHA 29 CFR 1910.1000)",
        "action_levels": {
            "10_ppm": "Alert - notify personnel, activate wind indicators",
            "20_ppm": "STEL (Short Term Exposure Limit) - mandatory SCBA for affected areas",
            "50_ppm": "Evacuate non-essential personnel from location",
        },
        "equipment": [
            "Fixed H2S monitors at cellar, shakers, mud pits, and BOP stack",
            "Personal H2S monitors for all personnel",
            "Self-contained breathing apparatus (SCBA) for each person",
            "Wind sock/indicators visible from all work areas",
        ],
        "metallurgy": "NACE MR0175/ISO 15156 compliant materials required for all pressured equipment",
        "training": "H2S safety training (IADC-approved) required for all on-site personnel",
        "zone_classification": {
            "radius_of_exposure": "Calculated per OSHA guidelines based on maximum H2S rate and wind conditions",
            "public_protection": "Notification to affected public within radius of exposure",
        },
    }


def _get_universal_requirements(depth: float, well_type: str) -> dict[str, Any]:
    """Return requirements applicable regardless of jurisdiction."""
    reqs: dict[str, Any] = {
        "safe_drinking_water_act": {
            "requirement": "Protect all underground sources of drinking water (USDW)",
            "enforcement": "EPA Underground Injection Control (UIC) program",
            "casing_implication": "Surface casing set below deepest USDW and cemented to surface",
        },
        "clean_water_act": {
            "requirement": "No unpermitted discharge of pollutants to waters of the US",
            "permits": ["NPDES/TPDES for stormwater", "Spill prevention (SPCC) plan for >1,320 gal capacity"],
        },
        "clean_air_act": {
            "requirement": "Control emissions of VOCs, HAPs, methane",
            "permits": ["Minor source permit or Title V (major source)", "Green completion requirements"],
        },
        "osha": {
            "requirement": "Workplace safety per 29 CFR 1910 and 1926",
            "key_areas": ["Fall protection", "Confined space", "H2S (if applicable)", "PPE", "Emergency action plan"],
        },
    }

    if depth > 15000:
        reqs["deep_well_considerations"] = {
            "casing_design": "Enhanced casing design review for HPHT conditions",
            "well_control": "Tertiary well control contingency may be required",
            "bop_rating": "BOP working pressure must exceed anticipated MASP",
        }

    if well_type in ("horizontal", "extended_reach"):
        reqs["directional_considerations"] = {
            "anti_collision": "Anti-collision analysis required near offset wells",
            "survey_program": "MWD/Gyro surveys at regular intervals",
            "target_tolerance": "Must stay within lease/unit boundaries",
        }

    return reqs


def _generate_permit_checklist(
    state: str,
    is_offshore: bool,
    has_h2s: bool,
    well_type: str,
) -> list[dict[str, Any]]:
    """Generate a permit checklist for the drilling operation."""
    checklist = [
        {"item": "Drilling permit application", "required": True, "status": "pending",
         "note": "Submit to state agency or BSEE (offshore)"},
        {"item": "Surface use / land access agreement", "required": True, "status": "pending",
         "note": "Signed agreement with surface owner (onshore)"},
        {"item": "Road use permit", "required": True, "status": "pending",
         "note": "County/state road use permit for heavy equipment"},
        {"item": "Stormwater permit", "required": True, "status": "pending",
         "note": "NPDES/TPDES general permit for construction stormwater"},
        {"item": "SPCC plan", "required": True, "status": "pending",
         "note": "Spill Prevention Control and Countermeasure plan"},
        {"item": "Casing program approval", "required": True, "status": "pending",
         "note": "Casing design reviewed and approved by engineer of record"},
        {"item": "BOP inspection certificate", "required": True, "status": "pending",
         "note": "Third-party BOP inspection before rig-up"},
        {"item": "Well control certification", "required": True, "status": "pending",
         "note": "Current IADC/WellCAP certification for key personnel"},
    ]

    if has_h2s:
        checklist.append({
            "item": "H2S contingency plan", "required": True, "status": "pending",
            "note": "Filed with regulatory body and reviewed with all personnel",
        })
        checklist.append({
            "item": "H2S monitor calibration records", "required": True, "status": "pending",
            "note": "All monitors calibrated within 90 days",
        })

    if is_offshore:
        checklist.extend([
            {"item": "BSEE APD approval", "required": True, "status": "pending",
             "note": "Application for Permit to Drill via eWell"},
            {"item": "Oil Spill Response Plan (OSRP)", "required": True, "status": "pending",
             "note": "Approved OSRP per 30 CFR 254"},
            {"item": "BOEM lease compliance", "required": True, "status": "pending",
             "note": "Verify lease is in good standing"},
            {"item": "USCG vessel inspections", "required": True, "status": "pending",
             "note": "All vessels COI current"},
        ])

    if well_type in ("horizontal", "extended_reach"):
        checklist.append({
            "item": "Anti-collision plan", "required": True, "status": "pending",
            "note": "Offset well survey data collected, separation criteria defined",
        })

    return checklist
