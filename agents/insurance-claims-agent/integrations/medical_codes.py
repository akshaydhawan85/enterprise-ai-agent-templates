"""
ICD-10 / CPT code lookup, injury severity classification, treatment cost estimation.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional


# ── ICD-10 Code Database (common auto-injury codes) ───────────

ICD10_DATABASE: dict[str, dict[str, Any]] = {
    "S12.000A": {"description": "Unspecified fracture of first cervical vertebra, initial encounter", "category": "Cervical Fracture", "severity": 4, "avg_cost": 45000.00, "treatment_duration_weeks": 16},
    "S13.4XXA": {"description": "Sprain of ligaments of cervical spine (Whiplash)", "category": "Cervical Sprain", "severity": 2, "avg_cost": 8500.00, "treatment_duration_weeks": 8},
    "S06.0X0A": {"description": "Concussion without loss of consciousness", "category": "Concussion", "severity": 2, "avg_cost": 5200.00, "treatment_duration_weeks": 4},
    "S06.0X1A": {"description": "Concussion with loss of consciousness 30 min or less", "category": "Concussion", "severity": 3, "avg_cost": 12000.00, "treatment_duration_weeks": 8},
    "S06.309A": {"description": "Unspecified focal traumatic brain injury", "category": "TBI", "severity": 5, "avg_cost": 150000.00, "treatment_duration_weeks": 52},
    "S82.001A": {"description": "Unspecified fracture of right tibia", "category": "Lower Leg Fracture", "severity": 3, "avg_cost": 28000.00, "treatment_duration_weeks": 12},
    "S82.001B": {"description": "Open fracture of right tibia", "category": "Lower Leg Fracture", "severity": 4, "avg_cost": 55000.00, "treatment_duration_weeks": 20},
    "S42.001A": {"description": "Fracture of unspecified part of right clavicle", "category": "Clavicle Fracture", "severity": 2, "avg_cost": 15000.00, "treatment_duration_weeks": 8},
    "S72.001A": {"description": "Fracture of unspecified part of neck of right femur", "category": "Hip Fracture", "severity": 4, "avg_cost": 65000.00, "treatment_duration_weeks": 24},
    "M54.5": {"description": "Low back pain", "category": "Back Pain", "severity": 2, "avg_cost": 6500.00, "treatment_duration_weeks": 12},
    "M54.2": {"description": "Cervicalgia", "category": "Neck Pain", "severity": 2, "avg_cost": 5800.00, "treatment_duration_weeks": 10},
    "S83.511A": {"description": "Sprain of anterior cruciate ligament of right knee", "category": "Knee Injury", "severity": 3, "avg_cost": 35000.00, "treatment_duration_weeks": 26},
    "S83.512A": {"description": "Sprain of anterior cruciate ligament of left knee", "category": "Knee Injury", "severity": 3, "avg_cost": 35000.00, "treatment_duration_weeks": 26},
    "S46.011A": {"description": "Strain of muscle/tendon of rotator cuff of right shoulder", "category": "Shoulder Injury", "severity": 3, "avg_cost": 22000.00, "treatment_duration_weeks": 16},
    "S46.012A": {"description": "Strain of muscle/tendon of rotator cuff of left shoulder", "category": "Shoulder Injury", "severity": 3, "avg_cost": 22000.00, "treatment_duration_weeks": 16},
    "S32.000A": {"description": "Wedge compression fracture of unspecified lumbar vertebra", "category": "Lumbar Fracture", "severity": 4, "avg_cost": 48000.00, "treatment_duration_weeks": 16},
    "G89.29": {"description": "Other chronic pain", "category": "Chronic Pain", "severity": 2, "avg_cost": 12000.00, "treatment_duration_weeks": 52},
    "F43.10": {"description": "Post-traumatic stress disorder, unspecified", "category": "PTSD", "severity": 3, "avg_cost": 15000.00, "treatment_duration_weeks": 52},
    "S09.90XA": {"description": "Unspecified injury of head, initial encounter", "category": "Head Injury", "severity": 3, "avg_cost": 18000.00, "treatment_duration_weeks": 8},
    "M79.3": {"description": "Panniculitis, unspecified (soft tissue inflammation)", "category": "Soft Tissue", "severity": 1, "avg_cost": 3500.00, "treatment_duration_weeks": 6},
}

# ── CPT Code Database ─────────────────────────────────────────

CPT_DATABASE: dict[str, dict[str, Any]] = {
    "99213": {"description": "Office visit, established patient, low complexity", "category": "Office Visit", "severity": 1, "avg_cost": 150.00},
    "99214": {"description": "Office visit, established patient, moderate complexity", "category": "Office Visit", "severity": 2, "avg_cost": 250.00},
    "99215": {"description": "Office visit, established patient, high complexity", "category": "Office Visit", "severity": 3, "avg_cost": 400.00},
    "99281": {"description": "Emergency department visit, minor", "category": "ER Visit", "severity": 1, "avg_cost": 500.00},
    "99283": {"description": "Emergency department visit, moderate severity", "category": "ER Visit", "severity": 2, "avg_cost": 1200.00},
    "99284": {"description": "Emergency department visit, high severity", "category": "ER Visit", "severity": 3, "avg_cost": 2800.00},
    "99285": {"description": "Emergency department visit, immediate threat to life", "category": "ER Visit", "severity": 5, "avg_cost": 8500.00},
    "72148": {"description": "MRI lumbar spine without contrast", "category": "Imaging", "severity": 2, "avg_cost": 2500.00},
    "72141": {"description": "MRI cervical spine without contrast", "category": "Imaging", "severity": 2, "avg_cost": 2500.00},
    "73721": {"description": "MRI lower extremity joint without contrast", "category": "Imaging", "severity": 2, "avg_cost": 2200.00},
    "70553": {"description": "MRI brain with and without contrast", "category": "Imaging", "severity": 3, "avg_cost": 3500.00},
    "27447": {"description": "Total knee arthroplasty", "category": "Surgery", "severity": 4, "avg_cost": 55000.00},
    "29881": {"description": "Arthroscopy knee, surgical, with meniscectomy", "category": "Surgery", "severity": 3, "avg_cost": 18000.00},
    "23472": {"description": "Arthroplasty, glenohumeral joint, total shoulder", "category": "Surgery", "severity": 4, "avg_cost": 48000.00},
    "22612": {"description": "Lumbar arthrodesis (spinal fusion)", "category": "Surgery", "severity": 5, "avg_cost": 110000.00},
    "63030": {"description": "Lumbar laminotomy, single interspace", "category": "Surgery", "severity": 4, "avg_cost": 65000.00},
    "97110": {"description": "Therapeutic exercises, each 15 minutes", "category": "Physical Therapy", "severity": 1, "avg_cost": 85.00},
    "97140": {"description": "Manual therapy techniques, each 15 minutes", "category": "Physical Therapy", "severity": 1, "avg_cost": 90.00},
    "97530": {"description": "Therapeutic activities, each 15 minutes", "category": "Physical Therapy", "severity": 1, "avg_cost": 80.00},
    "98940": {"description": "Chiropractic manipulative treatment, 1-2 regions", "category": "Chiropractic", "severity": 1, "avg_cost": 75.00},
    "98941": {"description": "Chiropractic manipulative treatment, 3-4 regions", "category": "Chiropractic", "severity": 1, "avg_cost": 95.00},
    "20610": {"description": "Arthrocentesis, aspiration, major joint", "category": "Injection", "severity": 2, "avg_cost": 350.00},
    "64483": {"description": "Epidural steroid injection, lumbar/sacral", "category": "Injection", "severity": 2, "avg_cost": 2000.00},
    "90837": {"description": "Psychotherapy, 60 minutes", "category": "Mental Health", "severity": 2, "avg_cost": 200.00},
}

# ── Severity Classification ──────────────────────────────────

SEVERITY_LABELS = {
    1: "Minor — resolves with minimal treatment",
    2: "Moderate — requires ongoing treatment, full recovery expected",
    3: "Significant — may require surgery or extended treatment, some permanent effects possible",
    4: "Severe — surgery likely required, partial permanent impairment expected",
    5: "Catastrophic — life-altering, significant permanent impairment or disability",
}


def lookup_icd10(code: str) -> Optional[dict[str, Any]]:
    """Look up an ICD-10 code and return its details."""
    code_upper = code.upper().strip()
    if code_upper in ICD10_DATABASE:
        result = ICD10_DATABASE[code_upper].copy()
        result["code"] = code_upper
        result["code_type"] = "ICD10"
        result["severity_label"] = SEVERITY_LABELS.get(result["severity"], "Unknown")
        return result
    return None


def lookup_cpt(code: str) -> Optional[dict[str, Any]]:
    """Look up a CPT code and return its details."""
    code_stripped = code.strip()
    if code_stripped in CPT_DATABASE:
        result = CPT_DATABASE[code_stripped].copy()
        result["code"] = code_stripped
        result["code_type"] = "CPT"
        result["severity_label"] = SEVERITY_LABELS.get(result["severity"], "Unknown")
        return result
    return None


def lookup_code(code: str) -> Optional[dict[str, Any]]:
    """Look up either ICD-10 or CPT code."""
    result = lookup_icd10(code)
    if result:
        return result
    return lookup_cpt(code)


def classify_injury_severity(codes: list[str]) -> dict[str, Any]:
    """
    Classify overall injury severity from a list of ICD-10 and CPT codes.
    Uses the highest severity among all codes.
    """
    max_severity = 0
    found_codes: list[dict[str, Any]] = []
    unfound_codes: list[str] = []

    for code in codes:
        info = lookup_code(code)
        if info:
            found_codes.append(info)
            max_severity = max(max_severity, info["severity"])
        else:
            unfound_codes.append(code)

    return {
        "overall_severity": max_severity,
        "severity_label": SEVERITY_LABELS.get(max_severity, "Unknown"),
        "codes_found": len(found_codes),
        "codes_not_found": len(unfound_codes),
        "unfound_codes": unfound_codes,
        "code_details": found_codes,
    }


def estimate_treatment_costs(codes: list[str], *, multiplier: float = 1.0) -> dict[str, Any]:
    """
    Estimate treatment costs based on medical codes.

    Args:
        codes: List of ICD-10 and CPT codes
        multiplier: Regional cost multiplier (default 1.0)

    Returns:
        Detailed cost breakdown with total estimate.
    """
    cost_items: list[dict[str, Any]] = []
    total_cost = Decimal("0")
    categories: dict[str, Decimal] = {}

    for code in codes:
        info = lookup_code(code)
        if info:
            cost = Decimal(str(info["avg_cost"])) * Decimal(str(multiplier))
            cost_items.append({
                "code": info["code"],
                "code_type": info["code_type"],
                "description": info["description"],
                "category": info["category"],
                "estimated_cost": str(cost),
            })
            total_cost += cost
            cat = info["category"]
            categories[cat] = categories.get(cat, Decimal("0")) + cost

    return {
        "items": cost_items,
        "total_estimated_cost": str(total_cost),
        "cost_by_category": {k: str(v) for k, v in categories.items()},
        "cost_multiplier": multiplier,
        "codes_processed": len(cost_items),
        "codes_submitted": len(codes),
    }


def validate_codes(codes: list[str]) -> dict[str, Any]:
    """
    Validate a list of medical codes.
    Returns validation results including which are valid, invalid, and any warnings.
    """
    valid_codes: list[dict[str, Any]] = []
    invalid_codes: list[str] = []
    warnings: list[str] = []

    for code in codes:
        info = lookup_code(code)
        if info:
            valid_codes.append({
                "code": info["code"],
                "code_type": info["code_type"],
                "description": info["description"],
                "severity": info["severity"],
                "avg_cost": info["avg_cost"],
            })
        else:
            invalid_codes.append(code)

    # Check for suspicious patterns
    severity_scores = [c["severity"] for c in valid_codes]
    if severity_scores:
        avg_severity = sum(severity_scores) / len(severity_scores)
        if avg_severity > 3.5 and len(valid_codes) > 3:
            warnings.append(
                "Unusually high average severity across multiple diagnoses — "
                "verify clinical consistency."
            )

    # Check for duplicate categories
    categories = [c["code_type"] + ":" + c.get("description", "")[:30] for c in valid_codes]
    if len(categories) != len(set(categories)):
        warnings.append("Possible duplicate codes detected — review for billing accuracy.")

    total_cost = sum(Decimal(str(c["avg_cost"])) for c in valid_codes)

    return {
        "valid_codes": valid_codes,
        "invalid_codes": invalid_codes,
        "total_estimated_cost": str(total_cost),
        "severity_assessment": SEVERITY_LABELS.get(max(severity_scores) if severity_scores else 0, "No injuries coded"),
        "warnings": warnings,
        "all_valid": len(invalid_codes) == 0,
    }


def get_treatment_plan_estimate(icd_codes: list[str]) -> dict[str, Any]:
    """
    Estimate a typical treatment plan and timeline for a set of ICD-10 diagnoses.
    """
    treatments: list[dict[str, Any]] = []
    max_duration_weeks = 0
    total_visits = 0

    for code in icd_codes:
        info = lookup_icd10(code)
        if not info:
            continue

        severity = info["severity"]
        duration = info.get("treatment_duration_weeks", 8)
        max_duration_weeks = max(max_duration_weeks, duration)

        plan: dict[str, Any] = {
            "diagnosis": info["description"],
            "severity": severity,
            "duration_weeks": duration,
            "recommended_treatments": [],
        }

        # Build treatment recommendations based on severity
        if severity <= 2:
            plan["recommended_treatments"] = [
                {"treatment": "Office visits", "frequency": "Bi-weekly", "sessions": duration // 2, "cpt": "99213"},
                {"treatment": "Physical therapy", "frequency": "2x/week", "sessions": duration * 2, "cpt": "97110"},
            ]
            total_visits += duration // 2 + duration * 2
        elif severity == 3:
            plan["recommended_treatments"] = [
                {"treatment": "Specialist consultation", "frequency": "Weekly initially", "sessions": 8, "cpt": "99214"},
                {"treatment": "Physical therapy", "frequency": "3x/week", "sessions": duration * 3, "cpt": "97110"},
                {"treatment": "Imaging (MRI)", "frequency": "As needed", "sessions": 2, "cpt": "72148"},
            ]
            total_visits += 8 + duration * 3 + 2
        elif severity >= 4:
            plan["recommended_treatments"] = [
                {"treatment": "Surgical consultation", "frequency": "Pre-op", "sessions": 3, "cpt": "99215"},
                {"treatment": "Surgery", "frequency": "One-time", "sessions": 1, "cpt": "29881"},
                {"treatment": "Post-op follow-up", "frequency": "Weekly", "sessions": 8, "cpt": "99214"},
                {"treatment": "Physical therapy", "frequency": "3x/week", "sessions": duration * 3, "cpt": "97110"},
                {"treatment": "Imaging", "frequency": "As needed", "sessions": 3, "cpt": "72148"},
            ]
            total_visits += 3 + 1 + 8 + duration * 3 + 3

        treatments.append(plan)

    return {
        "treatment_plans": treatments,
        "total_treatment_duration_weeks": max_duration_weeks,
        "estimated_total_visits": total_visits,
        "diagnoses_analyzed": len(treatments),
    }
