"""Tool: Determine if AE is expected/unexpected per Reference Safety Information."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.tools.check_labeling import PRODUCT_LABELING
from app.config import get_settings

settings = get_settings()

# Reference Safety Information / Company Core Data Sheet (CCDS)
# Maps drug -> list of expected adverse events per RSI
# In production, this would come from the MAH's reference safety information
RSI_DATABASE: dict[str, dict[str, Any]] = {
    "sertraline": {
        "rsi_version": "10.0",
        "rsi_date": "2024-01-15",
        "expected_events": [
            "Nausea", "Headache", "Diarrhoea", "Insomnia", "Somnolence",
            "Dizziness", "Fatigue", "Dry mouth", "Tremor", "Hyponatraemia",
            "SIADH", "Serotonin syndrome",
        ],
    },
    "atorvastatin": {
        "rsi_version": "8.0",
        "rsi_date": "2024-03-01",
        "expected_events": [
            "Myalgia", "Headache", "Nausea", "Arthralgia", "Nasopharyngitis",
            "Creatine kinase increased", "Rhabdomyolysis", "Hepatitis",
        ],
    },
    "lisinopril": {
        "rsi_version": "12.0",
        "rsi_date": "2024-02-01",
        "expected_events": [
            "Angioedema", "Headache", "Dizziness", "Diarrhoea", "Cough",
            "Hypotension", "Renal impairment", "Hyperkalaemia",
        ],
    },
    "nivolumab": {
        "rsi_version": "15.0",
        "rsi_date": "2024-06-01",
        "expected_events": [
            "Hepatitis", "Colitis", "Pneumonitis", "Nephritis", "Rash",
            "Nausea", "Diarrhoea", "Fatigue", "Pruritus", "Hypothyroidism",
            "Hyperthyroidism", "Adrenal insufficiency", "Myocarditis",
        ],
    },
    "metformin": {
        "rsi_version": "6.0",
        "rsi_date": "2024-04-01",
        "expected_events": [
            "Nausea", "Diarrhoea", "Abdominal pain", "Lactic acidosis",
            "Vitamin B12 deficiency", "Taste disturbance",
        ],
    },
    "ondansetron": {
        "rsi_version": "7.0",
        "rsi_date": "2024-01-01",
        "expected_events": [
            "Headache", "Constipation", "QT prolongation", "Flushing",
        ],
    },
}


async def handle_calculate_expectedness(tool_input: dict[str, Any]) -> dict[str, Any]:
    """Handle the calculate_expectedness tool call.

    Determines if an adverse event is expected or unexpected based on
    the Reference Safety Information (RSI) / Company Core Data Sheet (CCDS).

    Expectedness affects:
    - Expedited reporting: Serious + Unexpected -> 15-day report
    - Periodic reporting: Serious + Expected -> 90-day periodic
    - Signal detection prioritization
    """
    drug_name = tool_input.get("drug_name", "").lower()
    event_pt = tool_input.get("event_pt", "")
    is_serious = tool_input.get("is_serious", False)

    # Look up RSI
    rsi = RSI_DATABASE.get(drug_name)

    # Also check brand names
    if not rsi:
        for generic, labeling in PRODUCT_LABELING.items():
            if drug_name in [b.lower() for b in labeling.get("brand_names", [])]:
                rsi = RSI_DATABASE.get(generic)
                drug_name = generic
                break

    if not rsi:
        return {
            "drug_name": drug_name,
            "event_pt": event_pt,
            "is_expected": None,
            "rsi_found": False,
            "reporting_type": "expedited_15day" if is_serious else "periodic",
            "message": (
                f"No RSI/CCDS found for {drug_name}. "
                "Treat as unexpected for regulatory reporting purposes."
            ),
            "summary": (
                f"Expectedness for {drug_name}/{event_pt}: UNKNOWN (no RSI). "
                f"Treating as unexpected. {'Expedited 15-day report required.' if is_serious else ''}"
            ),
        }

    # Check if event is in expected events list (case-insensitive)
    expected_events_lower = {e.lower() for e in rsi.get("expected_events", [])}
    is_expected = event_pt.lower() in expected_events_lower

    # Determine reporting timeline
    now = datetime.utcnow()
    if is_serious and not is_expected:
        reporting_type = "expedited_15day"
        deadline = now + timedelta(days=settings.expedited_report_days)
        reporting_message = (
            f"EXPEDITED REPORTING REQUIRED: Serious unexpected adverse event. "
            f"15-day regulatory report due by {deadline.strftime('%Y-%m-%d')}."
        )
    elif is_serious and is_expected:
        reporting_type = "periodic_90day"
        deadline = now + timedelta(days=settings.periodic_report_days)
        reporting_message = (
            f"Periodic reporting: Serious expected adverse event. "
            f"Include in next PSUR/PBRER. 90-day deadline: {deadline.strftime('%Y-%m-%d')}."
        )
    else:
        reporting_type = "periodic"
        deadline = None
        reporting_message = "Non-serious event: Include in periodic safety update reporting."

    return {
        "drug_name": drug_name,
        "event_pt": event_pt,
        "is_expected": is_expected,
        "rsi_found": True,
        "rsi_version": rsi.get("rsi_version"),
        "rsi_date": rsi.get("rsi_date"),
        "is_serious": is_serious,
        "reporting_type": reporting_type,
        "reporting_deadline": deadline.isoformat() if deadline else None,
        "reporting_message": reporting_message,
        "expected_events_for_drug": rsi.get("expected_events", []),
        "summary": (
            f"Expectedness for {drug_name}/{event_pt}: "
            f"{'EXPECTED' if is_expected else 'UNEXPECTED'} per RSI v{rsi.get('rsi_version')}. "
            f"{'Serious. ' if is_serious else ''}{reporting_message}"
        ),
    }
