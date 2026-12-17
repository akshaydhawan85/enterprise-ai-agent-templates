"""Tool: Extract adverse events from case narrative with MedDRA coding."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from app.services.ae_extractor import (
    extract_adverse_events,
    extract_concomitant_medications,
    extract_rechallenge_dechallenge,
)


async def handle_extract_adverse_events(tool_input: dict[str, Any]) -> dict[str, Any]:
    """Handle the extract_adverse_events tool call.

    Extracts adverse events from a case narrative, codes them to MedDRA,
    and returns structured event data with temporal information.
    """
    narrative = tool_input.get("narrative", "")
    drug_names = tool_input.get("drug_names", [])
    drug_start_dates_raw = tool_input.get("drug_start_dates", {})

    if not narrative:
        return {
            "events": [],
            "concomitant_medications": [],
            "error": "No narrative text provided",
        }

    # Parse drug start dates
    drug_start_dates: dict[str, datetime] = {}
    for drug, date_str in drug_start_dates_raw.items():
        try:
            if isinstance(date_str, str):
                drug_start_dates[drug] = datetime.fromisoformat(date_str)
            elif isinstance(date_str, datetime):
                drug_start_dates[drug] = date_str
        except (ValueError, TypeError):
            pass

    # Extract adverse events
    events = extract_adverse_events(
        narrative=narrative,
        drug_names=drug_names,
        drug_start_dates=drug_start_dates if drug_start_dates else None,
    )

    # Extract concomitant medications
    concomitant = extract_concomitant_medications(narrative, drug_names)

    # Extract rechallenge/dechallenge info
    rech_dech = extract_rechallenge_dechallenge(narrative)

    # Serialize datetime objects
    serialized_events = []
    for event in events:
        serialized = {}
        for key, value in event.items():
            if isinstance(value, datetime):
                serialized[key] = value.isoformat()
            else:
                serialized[key] = value
        serialized_events.append(serialized)

    return {
        "events": serialized_events,
        "event_count": len(serialized_events),
        "concomitant_medications": concomitant,
        "rechallenge_dechallenge": rech_dech,
        "meddra_coded_count": sum(1 for e in events if e.get("meddra_pt")),
        "summary": (
            f"Extracted {len(events)} adverse event(s) from narrative. "
            f"{sum(1 for e in events if e.get('meddra_pt'))} coded to MedDRA. "
            f"{len(concomitant)} concomitant medication(s) identified."
        ),
    }
