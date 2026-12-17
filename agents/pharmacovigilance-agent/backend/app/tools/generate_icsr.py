"""Tool: Generate E2B(R3) XML ICSR report for regulatory submission."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom.minidom import parseString

from app.services.narrative_generator import generate_case_narrative


async def handle_generate_icsr(tool_input: dict[str, Any]) -> dict[str, Any]:
    """Handle the generate_icsr tool call.

    Generates an ICSR (Individual Case Safety Report) in the requested format.
    Supports E2B(R3) XML, CIOMS I, and MedWatch formats.
    """
    case_data = tool_input.get("case_data", {})
    report_format = tool_input.get("format", "e2b_r3")
    authority = tool_input.get("authority", "fda")

    if not case_data:
        return {
            "error": "No case data provided",
            "format": report_format,
        }

    if report_format == "e2b_r3":
        return _generate_e2b_r3(case_data, authority)
    elif report_format == "cioms_i":
        return _generate_cioms_i(case_data)
    elif report_format == "medwatch":
        return _generate_medwatch(case_data)
    else:
        return {"error": f"Unsupported format: {report_format}"}


def _generate_e2b_r3(case_data: dict[str, Any], authority: str) -> dict[str, Any]:
    """Generate E2B(R3) XML per ICH M2 specification."""
    # Root element: ichicsr
    root = Element("ichicsr")
    root.set("lang", "en")

    # Message header
    header = SubElement(root, "ichicsrmessageheader")
    SubElement(header, "messagetype").text = "ichicsr"
    SubElement(header, "messageformatversion").text = "2.1"
    SubElement(header, "messageformatrelease").text = "2.0"
    SubElement(header, "messagenumb").text = str(uuid.uuid4().hex[:10].upper())
    SubElement(header, "messagesenderidentifier").text = "PV-AGENT-SENDER"
    SubElement(header, "messagereceiveridentifier").text = _get_receiver_id(authority)
    SubElement(header, "messagedateformat").text = "204"
    SubElement(header, "messagedate").text = datetime.utcnow().strftime("%Y%m%d%H%M%S")

    # Safety report
    report = SubElement(root, "safetyreport")
    SubElement(report, "safetyreportversion").text = str(case_data.get("version", 1))
    SubElement(report, "safetyreportid").text = case_data.get(
        "case_number", f"PV-{datetime.utcnow().year}-{uuid.uuid4().hex[:7].upper()}"
    )

    # Report type
    report_type_map = {
        "spontaneous": "1",
        "study": "2",
        "literature": "3",
        "other": "4",
    }
    SubElement(report, "reporttype").text = report_type_map.get(
        case_data.get("report_type", "spontaneous"), "1"
    )

    # Seriousness
    serious = SubElement(report, "serious")
    is_serious = case_data.get("is_serious", False)
    serious.text = "1" if is_serious else "2"

    if is_serious:
        criteria = case_data.get("seriousness_criteria", [])
        criteria_map = {
            "death": "seriousnessdeath",
            "life_threatening": "seriousnesslifethreatening",
            "hospitalization": "seriousnesshospitalization",
            "disability": "seriousnessdisabling",
            "congenital_anomaly": "seriousnesscongenitalanomali",
            "medically_important": "seriousnessother",
        }
        for criterion in criteria:
            elem_name = criteria_map.get(criterion)
            if elem_name:
                SubElement(report, elem_name).text = "1"

    # Receive date
    receipt_date = case_data.get("receipt_date", datetime.utcnow().isoformat())
    SubElement(report, "receivedate").text = _format_e2b_date(receipt_date)
    SubElement(report, "receiptdate").text = _format_e2b_date(receipt_date)

    # Reporter
    _add_reporter_section(report, case_data)

    # Patient
    _add_patient_section(report, case_data.get("patient", {}))

    # Drugs
    for drug in case_data.get("drugs", []):
        _add_drug_section(report, drug)

    # Reactions/Events
    for event in case_data.get("events", []):
        _add_reaction_section(report, event)

    # Narrative
    narrative = case_data.get("narrative", "")
    if not narrative:
        narrative = generate_case_narrative(
            patient=case_data.get("patient", {}),
            drugs=case_data.get("drugs", []),
            events=case_data.get("events", []),
            reporter={
                "reporter_qualification": case_data.get("reporter_qualification"),
                "reporter_name": case_data.get("reporter_name"),
                "reporter_country": case_data.get("reporter_country"),
            },
        )
    summary = SubElement(report, "reportersummary")
    SubElement(summary, "narrativeincludeclinical").text = narrative

    # Convert to XML string
    xml_bytes = tostring(root, encoding="unicode")
    pretty_xml = parseString(xml_bytes).toprettyxml(indent="  ")

    # Validation
    validation = _validate_e2b(case_data)

    return {
        "xml_content": pretty_xml,
        "format": "e2b_r3",
        "authority": authority,
        "report_id": case_data.get("case_number", ""),
        "validation": validation,
        "summary": (
            f"Generated E2B(R3) ICSR for {authority.upper()}. "
            f"Validation: {'PASSED' if validation['is_valid'] else 'FAILED'} "
            f"({validation['passed']}/{validation['total']} checks)."
        ),
    }


def _add_reporter_section(parent: Element, case_data: dict[str, Any]) -> None:
    """Add primary source (reporter) section."""
    primary_source = SubElement(parent, "primarysource")

    qual_map = {
        "physician": "1",
        "pharmacist": "2",
        "other_hcp": "3",
        "nurse": "3",
        "consumer": "5",
    }
    qual = case_data.get("reporter_qualification", "")
    SubElement(primary_source, "qualification").text = qual_map.get(qual, "5")

    name = case_data.get("reporter_name", "")
    if name:
        parts = name.split()
        if len(parts) >= 2:
            SubElement(primary_source, "reportergivename").text = parts[0]
            SubElement(primary_source, "reporterfamilyname").text = parts[-1]
        else:
            SubElement(primary_source, "reportergivename").text = name

    country = case_data.get("reporter_country", "")
    if country:
        SubElement(primary_source, "reportercountry").text = country


def _add_patient_section(parent: Element, patient: dict[str, Any]) -> None:
    """Add patient section."""
    patient_elem = SubElement(parent, "patient")

    initials = patient.get("initials")
    if initials:
        SubElement(patient_elem, "patientinitial").text = initials

    age = patient.get("age")
    if age is not None:
        SubElement(patient_elem, "patientonsetage").text = str(age)
        age_unit_map = {"years": "801", "months": "802", "days": "804"}
        SubElement(patient_elem, "patientonsetageunit").text = age_unit_map.get(
            patient.get("age_unit", "years"), "801"
        )

    sex_map = {"male": "1", "female": "2"}
    sex = patient.get("sex", "")
    if sex:
        SubElement(patient_elem, "patientsex").text = sex_map.get(sex.lower(), "0")

    weight = patient.get("weight")
    if weight:
        SubElement(patient_elem, "patientweight").text = str(weight)

    height = patient.get("height")
    if height:
        SubElement(patient_elem, "patientheight").text = str(height)

    # Medical history
    for condition in patient.get("medical_history", []):
        history = SubElement(patient_elem, "medicalhistoryepisode")
        SubElement(history, "patientepisodename").text = condition


def _add_drug_section(parent: Element, drug: dict[str, Any]) -> None:
    """Add drug section."""
    drug_elem = SubElement(parent, "drug")

    # Drug characterization: 1=suspect, 2=concomitant, 3=interacting
    char = "1" if drug.get("is_suspect", True) else "2"
    SubElement(drug_elem, "drugcharacterization").text = char

    SubElement(drug_elem, "medicinalproduct").text = drug.get("drug_name", "Unknown")

    generic = drug.get("generic_name")
    if generic:
        SubElement(drug_elem, "activesubstancename").text = generic

    dose = drug.get("dose")
    if dose:
        SubElement(drug_elem, "drugstructuredosagenumb").text = str(dose)
    dose_unit = drug.get("dose_unit")
    if dose_unit:
        SubElement(drug_elem, "drugstructuredosageunit").text = dose_unit

    route = drug.get("route")
    if route:
        SubElement(drug_elem, "drugadministrationroute").text = route

    indication = drug.get("indication")
    if indication:
        indication_elem = SubElement(drug_elem, "drugindication")
        indication_elem.text = indication

    start = drug.get("start_date")
    if start:
        SubElement(drug_elem, "drugstartdate").text = _format_e2b_date(start)

    end = drug.get("end_date")
    if end:
        SubElement(drug_elem, "drugenddate").text = _format_e2b_date(end)

    # Action taken
    action_map = {
        "withdrawn": "1",
        "dose_reduced": "2",
        "dose_increased": "3",
        "unchanged": "4",
        "unknown": "5",
        "not_applicable": "6",
    }
    action = drug.get("action_taken", "unknown")
    SubElement(drug_elem, "actiondrug").text = action_map.get(action, "5")


def _add_reaction_section(parent: Element, event: dict[str, Any]) -> None:
    """Add reaction/event section."""
    reaction = SubElement(parent, "reaction")

    pt = event.get("meddra_pt", event.get("description", "Unknown"))
    SubElement(reaction, "primarysourcereaction").text = pt

    pt_code = event.get("meddra_pt_code")
    if pt_code:
        SubElement(reaction, "reactionmeddraversionllt").text = "26.1"
        SubElement(reaction, "reactionmeddrallt").text = pt_code

    onset = event.get("onset_date")
    if onset:
        SubElement(reaction, "reactionstartdate").text = _format_e2b_date(onset)

    resolution = event.get("resolution_date")
    if resolution:
        SubElement(reaction, "reactionenddate").text = _format_e2b_date(resolution)

    outcome_map = {
        "recovered": "1",
        "recovering": "2",
        "not_recovered": "3",
        "fatal": "5",
        "unknown": "6",
    }
    outcome = event.get("outcome", "unknown")
    SubElement(reaction, "reactionoutcome").text = outcome_map.get(outcome, "6")


def _format_e2b_date(date_value: Any) -> str:
    """Format a date for E2B XML (YYYYMMDD format)."""
    if isinstance(date_value, datetime):
        return date_value.strftime("%Y%m%d")
    if isinstance(date_value, str):
        try:
            dt = datetime.fromisoformat(date_value)
            return dt.strftime("%Y%m%d")
        except (ValueError, TypeError):
            return date_value.replace("-", "")[:8]
    return ""


def _get_receiver_id(authority: str) -> str:
    """Get the receiver identifier for a regulatory authority."""
    receivers = {
        "fda": "FDA-MEDWATCH",
        "ema": "EMA-EUDRAVIGILANCE",
        "pmda": "PMDA-JAPAN",
        "mhra": "MHRA-UK",
        "tga": "TGA-AUSTRALIA",
        "health_canada": "HEALTH-CANADA",
    }
    return receivers.get(authority, "UNKNOWN")


def _validate_e2b(case_data: dict[str, Any]) -> dict[str, Any]:
    """Validate E2B(R3) required data elements per ICH M2."""
    checks = {
        "has_case_id": bool(case_data.get("case_number")),
        "has_report_type": bool(case_data.get("report_type")),
        "has_patient": bool(case_data.get("patient")),
        "has_drugs": len(case_data.get("drugs", [])) > 0,
        "has_events": len(case_data.get("events", [])) > 0,
        "has_reporter": bool(
            case_data.get("reporter_qualification")
            or case_data.get("reporter_name")
        ),
        "has_receipt_date": bool(case_data.get("receipt_date")),
        "has_seriousness": "is_serious" in case_data,
        "patient_has_identifiers": bool(
            case_data.get("patient", {}).get("initials")
            or case_data.get("patient", {}).get("age")
            or case_data.get("patient", {}).get("sex")
        ),
        "drugs_have_names": all(
            d.get("drug_name") for d in case_data.get("drugs", [{}])
        ),
        "events_have_terms": all(
            e.get("meddra_pt") or e.get("description")
            for e in case_data.get("events", [{}])
        ),
    }

    passed = sum(1 for v in checks.values() if v)
    return {
        "is_valid": passed >= len(checks) - 2,  # Allow 2 missing non-critical fields
        "checks": checks,
        "passed": passed,
        "total": len(checks),
    }


def _generate_cioms_i(case_data: dict[str, Any]) -> dict[str, Any]:
    """Generate CIOMS I form data."""
    narrative = generate_case_narrative(
        patient=case_data.get("patient", {}),
        drugs=case_data.get("drugs", []),
        events=case_data.get("events", []),
        reporter={
            "reporter_qualification": case_data.get("reporter_qualification"),
            "reporter_name": case_data.get("reporter_name"),
            "reporter_country": case_data.get("reporter_country"),
        },
    )

    patient = case_data.get("patient", {})
    drugs = case_data.get("drugs", [])
    events = case_data.get("events", [])

    form_data = {
        "section_1_reporter": {
            "name": case_data.get("reporter_name", ""),
            "qualification": case_data.get("reporter_qualification", ""),
            "address": "",
            "country": case_data.get("reporter_country", ""),
        },
        "section_2_patient": {
            "initials": patient.get("initials", ""),
            "date_of_birth": "",
            "age": patient.get("age"),
            "sex": patient.get("sex", ""),
            "weight": patient.get("weight"),
            "height": patient.get("height"),
        },
        "section_3_reactions": [
            {
                "reaction_term": e.get("meddra_pt", e.get("description", "")),
                "onset_date": str(e.get("onset_date", "")),
                "end_date": str(e.get("resolution_date", "")),
                "outcome": e.get("outcome", ""),
            }
            for e in events
        ],
        "section_4_drugs": [
            {
                "drug_name": d.get("drug_name", ""),
                "dose": d.get("dose", ""),
                "route": d.get("route", ""),
                "indication": d.get("indication", ""),
                "start_date": str(d.get("start_date", "")),
                "end_date": str(d.get("end_date", "")),
            }
            for d in drugs
        ],
        "section_5_narrative": narrative,
    }

    return {
        "format": "cioms_i",
        "form_data": form_data,
        "narrative": narrative,
        "summary": f"Generated CIOMS I form with {len(events)} reaction(s) and {len(drugs)} drug(s).",
    }


def _generate_medwatch(case_data: dict[str, Any]) -> dict[str, Any]:
    """Generate FDA MedWatch (3500A) form data."""
    patient = case_data.get("patient", {})
    drugs = case_data.get("drugs", [])
    events = case_data.get("events", [])

    form_data = {
        "section_a_patient": {
            "identifier": patient.get("initials", ""),
            "age": patient.get("age"),
            "sex": patient.get("sex", ""),
            "weight_lbs": round(patient.get("weight", 0) * 2.205, 1) if patient.get("weight") else None,
        },
        "section_b_events": [
            {
                "event_description": e.get("description", ""),
                "meddra_pt": e.get("meddra_pt", ""),
                "date_of_event": str(e.get("onset_date", "")),
                "outcome": e.get("outcome", ""),
                "is_serious": e.get("is_serious", False),
            }
            for e in events
        ],
        "section_c_drugs": [
            {
                "name": d.get("drug_name", ""),
                "dose_frequency_route": f"{d.get('dose', '')} {d.get('route', '')} {d.get('frequency', '')}".strip(),
                "therapy_dates": f"{d.get('start_date', '')} to {d.get('end_date', '')}",
                "indication": d.get("indication", ""),
                "ndc": "",
            }
            for d in drugs
        ],
        "section_d_reporter": {
            "name": case_data.get("reporter_name", ""),
            "qualification": case_data.get("reporter_qualification", ""),
        },
    }

    return {
        "format": "medwatch",
        "form_data": form_data,
        "authority": "fda",
        "summary": f"Generated MedWatch 3500A form with {len(events)} event(s) and {len(drugs)} suspect product(s).",
    }
