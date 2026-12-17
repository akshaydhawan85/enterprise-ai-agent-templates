"""Auto-generate regulatory-format case narratives from structured data."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional


def generate_case_narrative(
    patient: dict[str, Any],
    drugs: list[dict[str, Any]],
    events: list[dict[str, Any]],
    reporter: dict[str, Any],
    causality: Optional[list[dict[str, Any]]] = None,
    lab_results: Optional[list[dict[str, Any]]] = None,
) -> str:
    """Generate a CIOMS I-compliant case narrative from structured data.

    The narrative follows the standard pharmacovigilance format:
    1. Patient demographics and relevant medical history
    2. Drug information (suspect and concomitant)
    3. Adverse event description with temporal relationship
    4. Laboratory/diagnostic findings
    5. Treatment and outcome
    6. Reporter assessment and causality
    """
    sections = []

    # 1. Patient demographics
    sections.append(_generate_patient_section(patient))

    # 2. Medical history
    if patient.get("medical_history"):
        sections.append(_generate_medical_history_section(patient))

    # 3. Drug information
    sections.append(_generate_drug_section(drugs))

    # 4. Adverse event description
    sections.append(_generate_event_section(events, drugs))

    # 5. Laboratory findings
    if lab_results or patient.get("lab_results"):
        labs = lab_results or patient.get("lab_results", [])
        sections.append(_generate_lab_section(labs))

    # 6. Treatment and outcome
    sections.append(_generate_outcome_section(events, drugs))

    # 7. Causality assessment
    if causality:
        sections.append(_generate_causality_section(causality))

    # 8. Reporter information
    sections.append(_generate_reporter_section(reporter))

    return "\n\n".join(sections)


def _generate_patient_section(patient: dict[str, Any]) -> str:
    """Generate the patient demographics paragraph."""
    parts = []

    # Basic demographics
    age = patient.get("age")
    age_unit = patient.get("age_unit", "years")
    sex = patient.get("sex")
    initials = patient.get("initials")

    if initials:
        parts.append(f"This case involves patient (initials: {initials})")
    else:
        parts.append("This case involves a patient")

    demo_parts = []
    if age is not None:
        demo_parts.append(f"{age}-{age_unit}-old")
    if sex:
        demo_parts.append(sex.lower())

    if demo_parts:
        parts[0] += f", a {' '.join(demo_parts)}"

    # Weight and height
    weight = patient.get("weight")
    height = patient.get("height")
    if weight or height:
        measurements = []
        if weight:
            measurements.append(f"weight {weight} {patient.get('weight_unit', 'kg')}")
        if height:
            measurements.append(f"height {height} {patient.get('height_unit', 'cm')}")
        parts.append(f"({', '.join(measurements)})")

    # Allergies
    allergies = patient.get("allergies", [])
    if allergies:
        parts.append(f"with known allergies to {', '.join(allergies)}")
    else:
        parts.append("with no known drug allergies")

    return " ".join(parts) + "."


def _generate_medical_history_section(patient: dict[str, Any]) -> str:
    """Generate the medical history paragraph."""
    history = patient.get("medical_history", [])
    if not history:
        return "No relevant medical history was reported."

    if len(history) == 1:
        return f"Relevant medical history includes {history[0]}."

    history_text = ", ".join(history[:-1]) + f", and {history[-1]}"
    return f"Relevant medical history includes {history_text}."


def _generate_drug_section(drugs: list[dict[str, Any]]) -> str:
    """Generate the drug information paragraph."""
    if not drugs:
        return "No drug information was provided."

    suspect_drugs = [d for d in drugs if d.get("is_suspect", True)]
    concomitant_drugs = [d for d in drugs if not d.get("is_suspect", True)]

    paragraphs = []

    for i, drug in enumerate(suspect_drugs):
        drug_desc = _format_drug_description(drug, is_suspect=True, index=i + 1)
        paragraphs.append(drug_desc)

    if concomitant_drugs:
        conc_names = [d.get("drug_name", "Unknown") for d in concomitant_drugs]
        conc_details = []
        for d in concomitant_drugs:
            detail = d.get("drug_name", "Unknown")
            if d.get("dose"):
                detail += f" {d['dose']}"
                if d.get("dose_unit"):
                    detail += f" {d['dose_unit']}"
            if d.get("indication"):
                detail += f" for {d['indication']}"
            conc_details.append(detail)
        paragraphs.append(
            f"Concomitant medications included: {'; '.join(conc_details)}."
        )

    return "\n".join(paragraphs)


def _format_drug_description(drug: dict[str, Any], is_suspect: bool = True, index: int = 1) -> str:
    """Format a single drug description for the narrative."""
    parts = []

    name = drug.get("drug_name") or drug.get("generic_name", "Unknown drug")
    brand = drug.get("brand_name")

    drug_label = f"Suspect drug #{index}: " if is_suspect else ""
    name_str = name
    if brand:
        name_str = f"{brand} ({name})"

    parts.append(f"{drug_label}{name_str}")

    # Dose and route
    dose_parts = []
    if drug.get("dose"):
        dose_str = drug["dose"]
        if drug.get("dose_unit"):
            dose_str += f" {drug['dose_unit']}"
        dose_parts.append(dose_str)
    if drug.get("route"):
        dose_parts.append(drug["route"])
    if drug.get("frequency"):
        dose_parts.append(drug["frequency"])
    if dose_parts:
        parts.append(f"({', '.join(dose_parts)})")

    # Indication
    if drug.get("indication"):
        parts.append(f"prescribed for {drug['indication']}")

    # Dates
    start = drug.get("start_date")
    end = drug.get("end_date")
    if start:
        start_str = _format_date(start)
        parts.append(f"was started on {start_str}")
    if end:
        end_str = _format_date(end)
        parts.append(f"and stopped on {end_str}")

    # Action taken
    action = drug.get("action_taken")
    if action and action != "unknown":
        action_text = {
            "withdrawn": "The drug was withdrawn",
            "dose_reduced": "The dose was reduced",
            "dose_increased": "The dose was increased",
            "unchanged": "The drug was continued unchanged",
        }
        if action in action_text:
            parts.append(f". {action_text[action]}")

    # Dechallenge / rechallenge
    dech = drug.get("dechallenge_result")
    rech = drug.get("rechallenge_result")
    if dech:
        parts.append(f". Dechallenge was {dech}")
    if rech:
        parts.append(f". Rechallenge was {rech}")

    return " ".join(parts) + "."


def _generate_event_section(events: list[dict[str, Any]], drugs: list[dict[str, Any]]) -> str:
    """Generate the adverse event description paragraph."""
    if not events:
        return "No adverse events were reported."

    paragraphs = []

    for event in events:
        parts = []

        # Event description with MedDRA coding
        desc = event.get("description", "An adverse event")
        pt = event.get("meddra_pt")
        soc = event.get("meddra_soc")

        if pt:
            parts.append(f"The patient experienced {pt} (MedDRA PT)")
            if soc:
                parts.append(f"under SOC: {soc}")
        else:
            parts.append(f"The patient experienced {desc}")

        # Onset and temporal relationship
        onset = event.get("onset_date")
        if onset:
            onset_str = _format_date(onset)
            parts.append(f"with onset on {onset_str}")

        # Time to onset
        tto = event.get("time_to_onset_days")
        if tto is not None:
            if tto < 1:
                hours = int(tto * 24)
                parts.append(f"(approximately {hours} hours after drug exposure)")
            else:
                parts.append(f"(approximately {int(tto)} days after drug exposure)")

        # Seriousness
        seriousness = event.get("seriousness", "non_serious")
        if seriousness != "non_serious":
            seriousness_text = seriousness.replace("_", " ")
            parts.append(f". The event was serious (criterion: {seriousness_text})")

        # Severity grade
        grade = event.get("severity_grade")
        if grade:
            parts.append(f", Grade {grade}")

        # Duration
        duration = event.get("duration_days")
        if duration:
            parts.append(f". The event lasted approximately {duration} days")

        paragraphs.append(" ".join(parts) + ".")

    return "\n".join(paragraphs)


def _generate_lab_section(lab_results: list[dict[str, Any]]) -> str:
    """Generate the laboratory findings paragraph."""
    if not lab_results:
        return ""

    parts = ["Relevant laboratory findings:"]

    for lab in lab_results:
        test_name = lab.get("test_name", lab.get("name", "Unknown test"))
        value = lab.get("value", "N/A")
        unit = lab.get("unit", "")
        ref_range = lab.get("reference_range", "")
        date = lab.get("date")

        lab_str = f"- {test_name}: {value}"
        if unit:
            lab_str += f" {unit}"
        if ref_range:
            lab_str += f" (reference: {ref_range})"
        if date:
            lab_str += f" on {_format_date(date)}"

        parts.append(lab_str)

    return "\n".join(parts)


def _generate_outcome_section(events: list[dict[str, Any]], drugs: list[dict[str, Any]]) -> str:
    """Generate the treatment and outcome paragraph."""
    parts = []

    # Treatment
    treatments = []
    for event in events:
        treatment = event.get("treatment")
        if treatment:
            treatments.append(treatment)

    if treatments:
        parts.append(f"Treatment included {'; '.join(treatments)}.")

    # Outcome for each event
    outcome_text = {
        "recovered": "recovered/resolved",
        "recovering": "recovering/resolving",
        "not_recovered": "not recovered/not resolved",
        "fatal": "fatal",
        "unknown": "unknown",
    }

    for event in events:
        outcome = event.get("outcome", "unknown")
        pt = event.get("meddra_pt", event.get("description", "the event"))
        resolution = event.get("resolution_date")

        outcome_str = f"Outcome of {pt}: {outcome_text.get(outcome, outcome)}"
        if resolution:
            outcome_str += f" (resolved on {_format_date(resolution)})"
        parts.append(outcome_str + ".")

    if not parts:
        return "Outcome information was not provided."

    return " ".join(parts)


def _generate_causality_section(assessments: list[dict[str, Any]]) -> str:
    """Generate the causality assessment paragraph."""
    parts = ["Causality assessment:"]

    for assessment in assessments:
        who = assessment.get("who_umc_category", "Not assessed")
        naranjo_score = assessment.get("naranjo_score")
        naranjo_cat = assessment.get("naranjo_category")
        drug = assessment.get("drug_name", "the suspect drug")
        event = assessment.get("event_pt", "the adverse event")

        line = f"- {drug} / {event}: WHO-UMC: {who}"
        if naranjo_score is not None:
            line += f", Naranjo score: {naranjo_score} ({naranjo_cat})"
        parts.append(line)

    return "\n".join(parts)


def _generate_reporter_section(reporter: dict[str, Any]) -> str:
    """Generate the reporter information paragraph."""
    parts = []

    qual = reporter.get("reporter_qualification", "Not specified")
    name = reporter.get("reporter_name")
    country = reporter.get("reporter_country")

    parts.append(f"This case was reported by a {qual}")
    if name:
        parts.append(f"({name})")
    if country:
        parts.append(f"from {country}")

    return " ".join(parts) + "."


def _format_date(date_value: Any) -> str:
    """Format a date value to YYYY-MM-DD string."""
    if isinstance(date_value, datetime):
        return date_value.strftime("%Y-%m-%d")
    if isinstance(date_value, str):
        return date_value
    return str(date_value)


def generate_cioms_narrative(case_data: dict[str, Any]) -> str:
    """Generate a CIOMS I format narrative from complete case data."""
    return generate_case_narrative(
        patient=case_data.get("patient", {}),
        drugs=case_data.get("drugs", []),
        events=case_data.get("events", []),
        reporter={
            "reporter_qualification": case_data.get("reporter_qualification"),
            "reporter_name": case_data.get("reporter_name"),
            "reporter_country": case_data.get("reporter_country"),
        },
        causality=case_data.get("causality_assessments"),
        lab_results=case_data.get("patient", {}).get("lab_results"),
    )


def generate_summary_narrative(case_data: dict[str, Any]) -> str:
    """Generate a brief summary narrative (1-2 sentences) for listings."""
    patient = case_data.get("patient", {})
    drugs = case_data.get("drugs", [])
    events = case_data.get("events", [])

    age = patient.get("age", "Unknown age")
    sex = patient.get("sex", "unknown sex")

    suspect_drugs = [d.get("drug_name", "Unknown") for d in drugs if d.get("is_suspect", True)]
    drug_str = ", ".join(suspect_drugs) if suspect_drugs else "Unknown drug"

    event_pts = [e.get("meddra_pt", e.get("description", "Unknown")) for e in events]
    event_str = ", ".join(event_pts) if event_pts else "Unknown event"

    # Get most serious outcome
    outcomes = [e.get("outcome", "unknown") for e in events]
    if "fatal" in outcomes:
        outcome = "fatal outcome"
    elif "not_recovered" in outcomes:
        outcome = "not recovered"
    elif "recovering" in outcomes:
        outcome = "recovering"
    elif "recovered" in outcomes:
        outcome = "recovered"
    else:
        outcome = "outcome unknown"

    is_serious = case_data.get("is_serious", False)
    serious_text = "Serious" if is_serious else "Non-serious"

    return (
        f"{serious_text} case of {event_str} in a {age}-year-old {sex} patient "
        f"receiving {drug_str}. Patient {outcome}."
    )


def validate_narrative_completeness(narrative: str) -> dict[str, Any]:
    """Validate that a narrative contains all required elements for regulatory submission.

    Checks for:
    - Patient description
    - Drug information
    - Event description
    - Temporal relationship
    - Outcome
    - Reporter information
    """
    checks = {
        "has_patient_info": False,
        "has_drug_info": False,
        "has_event_description": False,
        "has_temporal_info": False,
        "has_outcome": False,
        "has_reporter_info": False,
        "minimum_length": len(narrative) >= 100,
    }

    text_lower = narrative.lower()

    # Patient info
    patient_terms = ["patient", "year-old", "years old", "male", "female", "initials"]
    checks["has_patient_info"] = any(term in text_lower for term in patient_terms)

    # Drug info
    drug_terms = ["drug", "medication", "prescribed", "mg", "dose", "started"]
    checks["has_drug_info"] = any(term in text_lower for term in drug_terms)

    # Event description
    event_terms = ["experienced", "developed", "adverse", "event", "reaction", "symptom"]
    checks["has_event_description"] = any(term in text_lower for term in event_terms)

    # Temporal info
    temporal_terms = ["days after", "weeks after", "onset", "following", "started on"]
    checks["has_temporal_info"] = any(term in text_lower for term in temporal_terms)

    # Outcome
    outcome_terms = ["recovered", "resolved", "fatal", "ongoing", "outcome", "improved"]
    checks["has_outcome"] = any(term in text_lower for term in outcome_terms)

    # Reporter
    reporter_terms = ["reported by", "reporter", "physician", "pharmacist", "nurse", "consumer"]
    checks["has_reporter_info"] = any(term in text_lower for term in reporter_terms)

    passed = sum(1 for v in checks.values() if v)
    total = len(checks)

    return {
        "checks": checks,
        "passed": passed,
        "total": total,
        "score": round(passed / total, 2),
        "is_complete": passed >= total - 1,  # Allow 1 missing element
    }
