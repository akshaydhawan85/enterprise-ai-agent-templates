"""ICSR case processing: intake, triage, duplicate detection, follow-up."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from typing import Any, Optional

from app.config import get_settings

settings = get_settings()

# ── Seriousness Criteria (ICH E2A) ────────────────────────────────────────

SERIOUSNESS_CRITERIA = {
    "death": [
        "death", "died", "fatal", "deceased", "expired", "mortality",
    ],
    "life_threatening": [
        "life-threatening", "life threatening", "near fatal",
        "cardiac arrest", "respiratory failure", "anaphylactic shock",
        "status epilepticus", "torsades de pointes",
    ],
    "hospitalization": [
        "hospitalized", "hospitalised", "hospitalization", "hospitalisation",
        "admitted", "admission", "inpatient", "emergency room", "ER visit",
        "ICU", "intensive care",
    ],
    "disability": [
        "disability", "disabled", "incapacitated", "permanent damage",
        "loss of function", "paralysis", "blindness", "deafness",
    ],
    "congenital_anomaly": [
        "congenital", "birth defect", "fetal", "teratogenic",
        "malformation", "anomaly",
    ],
    "medically_important": [
        "medically important", "medically significant",
        "intervention required", "surgical intervention",
        "blood transfusion", "seizure", "anaphylaxis",
        "angioedema", "stevens-johnson", "toxic epidermal",
        "rhabdomyolysis", "lactic acidosis", "hepatitis",
        "pancreatitis", "agranulocytosis", "aplastic anemia",
    ],
}


def generate_case_number() -> str:
    """Generate a unique case number in PV-YYYY-NNNNNNN format."""
    now = datetime.utcnow()
    short_uuid = uuid.uuid4().hex[:7].upper()
    return f"PV-{now.year}-{short_uuid}"


def assess_seriousness(narrative: str, events: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate case seriousness based on ICH E2A criteria.

    Returns a dict with:
        is_serious: bool
        criteria_met: list of seriousness criteria strings
        highest_seriousness: the most severe criterion met
    """
    text = narrative.lower() if narrative else ""
    for event in events:
        desc = event.get("description", "")
        if desc:
            text += " " + desc.lower()
        outcome = event.get("outcome", "")
        if outcome:
            text += " " + outcome.lower()

    criteria_met: list[str] = []

    for criterion, keywords in SERIOUSNESS_CRITERIA.items():
        for keyword in keywords:
            if keyword.lower() in text:
                criteria_met.append(criterion)
                break

    # Check event-level seriousness flags
    for event in events:
        if event.get("is_serious"):
            event_seriousness = event.get("seriousness", "")
            if event_seriousness and event_seriousness not in criteria_met:
                criteria_met.append(event_seriousness)

    # Check outcome for death
    for event in events:
        if event.get("outcome") == "fatal" and "death" not in criteria_met:
            criteria_met.append("death")

    is_serious = len(criteria_met) > 0

    # Rank seriousness (death > life_threatening > hospitalization > etc.)
    severity_rank = [
        "death", "life_threatening", "hospitalization",
        "disability", "congenital_anomaly", "medically_important",
    ]
    highest = "non_serious"
    for rank in severity_rank:
        if rank in criteria_met:
            highest = rank
            break

    return {
        "is_serious": is_serious,
        "criteria_met": list(set(criteria_met)),
        "highest_seriousness": highest,
    }


def calculate_reporting_deadline(
    receipt_date: datetime,
    is_serious: bool,
    is_expected: bool,
) -> dict[str, Any]:
    """Calculate regulatory reporting deadline.

    Rules:
        - Serious + Unexpected: 15 calendar days (expedited)
        - Serious + Expected: 90 calendar days (periodic)
        - Non-serious: No expedited deadline (periodic reporting)
    """
    if is_serious and not is_expected:
        deadline = receipt_date + timedelta(days=settings.expedited_report_days)
        return {
            "deadline": deadline,
            "is_expedited": True,
            "report_type": "expedited_15day",
            "days_remaining": (deadline - datetime.utcnow()).days,
        }
    elif is_serious and is_expected:
        deadline = receipt_date + timedelta(days=settings.periodic_report_days)
        return {
            "deadline": deadline,
            "is_expedited": False,
            "report_type": "periodic_90day",
            "days_remaining": (deadline - datetime.utcnow()).days,
        }
    else:
        return {
            "deadline": None,
            "is_expedited": False,
            "report_type": "periodic",
            "days_remaining": None,
        }


def calculate_quality_score(case_data: dict[str, Any]) -> dict[str, float]:
    """Score case completeness and consistency (0.0 to 1.0).

    Evaluates presence of required fields per ICH E2B(R3):
        - Patient: initials, age, sex (weight: 10)
        - Drug: name, dose, route, dates (weight: 30)
        - Event: description, MedDRA code, onset, outcome (weight: 30)
        - Reporter: qualification, country (weight: 15)
        - Narrative: presence and minimum length (weight: 15)
    """
    scores: dict[str, float] = {}

    # Patient completeness
    patient = case_data.get("patient", {})
    patient_fields = ["initials", "age", "sex"]
    patient_present = sum(1 for f in patient_fields if patient.get(f))
    scores["patient"] = patient_present / len(patient_fields) if patient_fields else 0

    # Drug completeness
    drugs = case_data.get("drugs", [])
    if drugs:
        drug_scores = []
        for drug in drugs:
            drug_fields = ["drug_name", "dose", "route", "start_date"]
            present = sum(1 for f in drug_fields if drug.get(f))
            drug_scores.append(present / len(drug_fields))
        scores["drugs"] = sum(drug_scores) / len(drug_scores)
    else:
        scores["drugs"] = 0.0

    # Event completeness
    events = case_data.get("events", [])
    if events:
        event_scores = []
        for event in events:
            event_fields = ["description", "meddra_pt", "onset_date", "outcome"]
            present = sum(1 for f in event_fields if event.get(f))
            event_scores.append(present / len(event_fields))
        scores["events"] = sum(event_scores) / len(event_scores)
    else:
        scores["events"] = 0.0

    # Reporter completeness
    reporter_fields = ["reporter_qualification", "reporter_country"]
    reporter_present = sum(1 for f in reporter_fields if case_data.get(f))
    scores["reporter"] = reporter_present / len(reporter_fields)

    # Narrative completeness
    narrative = case_data.get("narrative", "")
    if narrative and len(narrative) >= 100:
        scores["narrative"] = 1.0
    elif narrative and len(narrative) >= 50:
        scores["narrative"] = 0.7
    elif narrative:
        scores["narrative"] = 0.4
    else:
        scores["narrative"] = 0.0

    # Weighted overall score
    weights = {
        "patient": 0.10,
        "drugs": 0.30,
        "events": 0.30,
        "reporter": 0.15,
        "narrative": 0.15,
    }
    overall = sum(scores[k] * weights[k] for k in weights)

    return {
        "completeness_score": round(overall, 3),
        "component_scores": {k: round(v, 3) for k, v in scores.items()},
    }


def detect_duplicates(
    new_case: dict[str, Any],
    existing_cases: list[dict[str, Any]],
    threshold: float = 0.75,
) -> list[dict[str, Any]]:
    """Detect potential duplicate cases using fuzzy matching.

    Matching criteria:
        - Patient demographics (initials, age, sex): 25%
        - Drug name: 25%
        - Event (MedDRA PT or description): 25%
        - Date proximity (receipt date within 30 days): 25%
    """
    potential_duplicates = []

    new_patient = new_case.get("patient", {})
    new_drugs = {d.get("drug_name", "").lower() for d in new_case.get("drugs", [])}
    new_events = {e.get("meddra_pt", e.get("description", "")).lower() for e in new_case.get("events", [])}
    new_date = new_case.get("receipt_date")
    if isinstance(new_date, str):
        try:
            new_date = datetime.fromisoformat(new_date)
        except (ValueError, TypeError):
            new_date = None

    for existing in existing_cases:
        match_score = 0.0

        # Patient match
        existing_patient = existing.get("patient", {})
        patient_score = 0.0
        if new_patient.get("initials") and existing_patient.get("initials"):
            if new_patient["initials"].upper() == existing_patient["initials"].upper():
                patient_score += 0.4
        if new_patient.get("age") and existing_patient.get("age"):
            if abs(new_patient["age"] - existing_patient["age"]) <= 1:
                patient_score += 0.3
        if new_patient.get("sex") and existing_patient.get("sex"):
            if new_patient["sex"].lower() == existing_patient["sex"].lower():
                patient_score += 0.3
        match_score += patient_score * 0.25

        # Drug match
        existing_drugs = {d.get("drug_name", "").lower() for d in existing.get("drugs", [])}
        if new_drugs and existing_drugs:
            drug_overlap = len(new_drugs & existing_drugs) / max(len(new_drugs), len(existing_drugs))
            # Also check fuzzy match on drug names
            if drug_overlap == 0:
                best_fuzzy = 0.0
                for nd in new_drugs:
                    for ed in existing_drugs:
                        ratio = SequenceMatcher(None, nd, ed).ratio()
                        best_fuzzy = max(best_fuzzy, ratio)
                drug_overlap = best_fuzzy * 0.8
            match_score += drug_overlap * 0.25

        # Event match
        existing_events = {
            e.get("meddra_pt", e.get("description", "")).lower()
            for e in existing.get("events", [])
        }
        if new_events and existing_events:
            event_overlap = len(new_events & existing_events) / max(len(new_events), len(existing_events))
            if event_overlap == 0:
                best_fuzzy = 0.0
                for ne in new_events:
                    for ee in existing_events:
                        ratio = SequenceMatcher(None, ne, ee).ratio()
                        best_fuzzy = max(best_fuzzy, ratio)
                event_overlap = best_fuzzy * 0.7
            match_score += event_overlap * 0.25

        # Date proximity
        existing_date = existing.get("receipt_date")
        if isinstance(existing_date, str):
            try:
                existing_date = datetime.fromisoformat(existing_date)
            except (ValueError, TypeError):
                existing_date = None
        if new_date and existing_date:
            day_diff = abs((new_date - existing_date).days)
            if day_diff <= 7:
                match_score += 0.25
            elif day_diff <= 14:
                match_score += 0.20
            elif day_diff <= 30:
                match_score += 0.10

        if match_score >= threshold:
            potential_duplicates.append({
                "case_id": existing.get("id"),
                "case_number": existing.get("case_number"),
                "match_score": round(match_score, 3),
                "match_details": {
                    "patient_score": round(patient_score, 3),
                    "drug_overlap": round(match_score, 3),
                },
            })

    potential_duplicates.sort(key=lambda x: x["match_score"], reverse=True)
    return potential_duplicates


def triage_case(case_data: dict[str, Any]) -> dict[str, Any]:
    """Triage a case: classify seriousness, expectedness, reportability.

    Returns:
        triage result with seriousness, expectedness, and reporting requirements
    """
    narrative = case_data.get("narrative", "")
    events = case_data.get("events", [])
    drugs = case_data.get("drugs", [])

    # Assess seriousness
    seriousness = assess_seriousness(narrative, events)

    # Determine expectedness from event flags or labels
    is_expected = True
    unexpected_events = []
    for event in events:
        if event.get("is_expected") is False:
            is_expected = False
            unexpected_events.append(event.get("meddra_pt", event.get("description", "Unknown")))
        elif event.get("is_expected") is None:
            is_expected = False  # Treat unknown as unexpected for safety

    # Calculate reporting deadline
    receipt_date = case_data.get("receipt_date", datetime.utcnow())
    if isinstance(receipt_date, str):
        try:
            receipt_date = datetime.fromisoformat(receipt_date)
        except (ValueError, TypeError):
            receipt_date = datetime.utcnow()

    deadline_info = calculate_reporting_deadline(
        receipt_date, seriousness["is_serious"], is_expected,
    )

    # Quality score
    quality = calculate_quality_score(case_data)

    # Priority assignment
    priority = "low"
    if seriousness["highest_seriousness"] == "death":
        priority = "critical"
    elif seriousness["highest_seriousness"] == "life_threatening":
        priority = "high"
    elif seriousness["is_serious"] and not is_expected:
        priority = "high"
    elif seriousness["is_serious"]:
        priority = "medium"

    return {
        "seriousness": seriousness,
        "is_expected": is_expected,
        "unexpected_events": unexpected_events,
        "reporting": deadline_info,
        "quality": quality,
        "priority": priority,
        "recommended_status": "processing" if priority in ("critical", "high") else "triage",
        "requires_expedited_report": deadline_info["is_expedited"],
        "drug_count": len(drugs),
        "event_count": len(events),
    }


def merge_follow_up(
    original_case: dict[str, Any],
    follow_up_data: dict[str, Any],
) -> dict[str, Any]:
    """Merge follow-up information into an existing case.

    Strategy:
        - New events are appended
        - Updated events replace existing ones (matched by MedDRA PT)
        - Patient info is updated with non-null values
        - Drug info is updated with non-null values
        - Narrative is concatenated with follow-up separator
        - Version is incremented
    """
    merged = {**original_case}
    merged["version"] = original_case.get("version", 1) + 1

    # Merge patient data
    if follow_up_data.get("patient"):
        original_patient = merged.get("patient", {})
        for key, value in follow_up_data["patient"].items():
            if value is not None:
                original_patient[key] = value
        merged["patient"] = original_patient

    # Merge drugs
    if follow_up_data.get("drugs"):
        existing_drugs = {d.get("drug_name", "").lower(): d for d in merged.get("drugs", [])}
        for new_drug in follow_up_data["drugs"]:
            drug_key = new_drug.get("drug_name", "").lower()
            if drug_key in existing_drugs:
                # Update existing drug info
                for k, v in new_drug.items():
                    if v is not None:
                        existing_drugs[drug_key][k] = v
            else:
                merged.setdefault("drugs", []).append(new_drug)
        merged["drugs"] = list(existing_drugs.values())

    # Merge events
    if follow_up_data.get("events"):
        existing_events = {
            e.get("meddra_pt", e.get("description", "")).lower(): e
            for e in merged.get("events", [])
        }
        for new_event in follow_up_data["events"]:
            event_key = new_event.get("meddra_pt", new_event.get("description", "")).lower()
            if event_key in existing_events:
                for k, v in new_event.items():
                    if v is not None:
                        existing_events[event_key][k] = v
            else:
                merged.setdefault("events", []).append(new_event)
        merged["events"] = list(existing_events.values())

    # Merge narrative
    if follow_up_data.get("narrative"):
        follow_up_header = f"\n\n--- Follow-up (v{merged['version']}) ---\n"
        original_narrative = merged.get("narrative", "") or ""
        merged["narrative"] = original_narrative + follow_up_header + follow_up_data["narrative"]

    # Re-assess seriousness with merged data
    seriousness = assess_seriousness(
        merged.get("narrative", ""),
        merged.get("events", []),
    )
    merged["is_serious"] = seriousness["is_serious"]
    merged["seriousness_criteria"] = seriousness["criteria_met"]

    # Re-calculate quality
    quality = calculate_quality_score(merged)
    merged["quality_score"] = quality["completeness_score"]

    return merged


def extract_reporter_info(narrative: str) -> dict[str, Optional[str]]:
    """Extract reporter information from a case narrative using pattern matching."""
    info: dict[str, Optional[str]] = {
        "reporter_name": None,
        "reporter_qualification": None,
        "reporter_country": None,
    }

    # Reporter qualification patterns
    qualification_patterns = {
        "physician": r"\b(?:physician|doctor|MD|DO|Dr\.)\b",
        "pharmacist": r"\b(?:pharmacist|PharmD|RPh)\b",
        "nurse": r"\b(?:nurse|RN|NP|nurse practitioner)\b",
        "consumer": r"\b(?:patient|consumer|self-reported|caregiver|family member)\b",
        "other_hcp": r"\b(?:healthcare professional|HCP|dentist|optometrist)\b",
    }

    text = narrative if narrative else ""
    for qual, pattern in qualification_patterns.items():
        if re.search(pattern, text, re.IGNORECASE):
            info["reporter_qualification"] = qual
            break

    # Country patterns
    country_patterns = {
        "US": r"\b(?:United States|USA|U\.S\.A\.?|U\.S\.)\b",
        "GB": r"\b(?:United Kingdom|UK|U\.K\.)\b",
        "DE": r"\b(?:Germany)\b",
        "FR": r"\b(?:France)\b",
        "JP": r"\b(?:Japan)\b",
        "CA": r"\b(?:Canada)\b",
        "AU": r"\b(?:Australia)\b",
    }

    for code, pattern in country_patterns.items():
        if re.search(pattern, text, re.IGNORECASE):
            info["reporter_country"] = code
            break

    # Reporter name (look for "reported by" or "Dr." patterns)
    name_match = re.search(
        r"(?:reported by|report from|reporter:?)\s+(?:Dr\.?\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})",
        text,
    )
    if name_match:
        info["reporter_name"] = name_match.group(1)

    return info
