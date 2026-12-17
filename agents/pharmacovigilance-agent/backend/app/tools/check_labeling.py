"""Tool: Check if AE is listed in current product labeling (SmPC/USPI)."""

from __future__ import annotations

from typing import Any

# Product labeling database (simplified representation)
# In production, this would connect to a drug labeling database (DailyMed, EMA SmPC, etc.)
PRODUCT_LABELING: dict[str, dict[str, Any]] = {
    "sertraline": {
        "brand_names": ["Zoloft"],
        "class": "SSRI",
        "labeled_events": {
            "Nausea": {"section": "common", "frequency": "very_common", "frequency_text": ">= 1/10"},
            "Headache": {"section": "common", "frequency": "very_common", "frequency_text": ">= 1/10"},
            "Diarrhoea": {"section": "common", "frequency": "very_common", "frequency_text": ">= 1/10"},
            "Hyponatraemia": {"section": "warnings", "frequency": "rare", "frequency_text": "< 1/1,000"},
            "SIADH": {"section": "warnings", "frequency": "rare", "frequency_text": "< 1/1,000"},
        },
        "boxed_warnings": ["Suicidality in children and adolescents"],
    },
    "atorvastatin": {
        "brand_names": ["Lipitor"],
        "class": "HMG-CoA reductase inhibitor (statin)",
        "labeled_events": {
            "Myalgia": {"section": "common", "frequency": "common", "frequency_text": ">= 1/100"},
            "Headache": {"section": "common", "frequency": "common", "frequency_text": ">= 1/100"},
            "Nausea": {"section": "common", "frequency": "common", "frequency_text": ">= 1/100"},
            "Creatine kinase increased": {"section": "warnings", "frequency": "uncommon", "frequency_text": ">= 1/1,000"},
            "Rhabdomyolysis": {"section": "warnings", "frequency": "very_rare", "frequency_text": "< 1/10,000"},
        },
        "boxed_warnings": [],
        "interactions_note": "Increased risk of myopathy/rhabdomyolysis with CYP3A4 inhibitors (e.g., clarithromycin)",
    },
    "lisinopril": {
        "brand_names": ["Prinivil", "Zestril"],
        "class": "ACE inhibitor",
        "labeled_events": {
            "Angioedema": {"section": "boxed_warning", "frequency": "rare", "frequency_text": "< 1/1,000"},
            "Headache": {"section": "common", "frequency": "common", "frequency_text": ">= 1/100"},
            "Diarrhoea": {"section": "common", "frequency": "common", "frequency_text": ">= 1/100"},
            "Renal impairment": {"section": "warnings", "frequency": "uncommon", "frequency_text": ">= 1/1,000"},
        },
        "boxed_warnings": ["Angioedema - can be fatal", "Fetal toxicity"],
    },
    "nivolumab": {
        "brand_names": ["Opdivo"],
        "class": "PD-1 checkpoint inhibitor",
        "labeled_events": {
            "Hepatitis": {"section": "warnings", "frequency": "common", "frequency_text": ">= 1/100"},
            "Nausea": {"section": "common", "frequency": "very_common", "frequency_text": ">= 1/10"},
            "Diarrhoea": {"section": "common", "frequency": "common", "frequency_text": ">= 1/100"},
        },
        "boxed_warnings": ["Immune-mediated adverse reactions"],
    },
    "metformin": {
        "brand_names": ["Glucophage"],
        "class": "Biguanide",
        "labeled_events": {
            "Nausea": {"section": "common", "frequency": "very_common", "frequency_text": ">= 1/10"},
            "Diarrhoea": {"section": "common", "frequency": "very_common", "frequency_text": ">= 1/10"},
            "Lactic acidosis": {"section": "boxed_warning", "frequency": "very_rare", "frequency_text": "< 1/10,000"},
        },
        "boxed_warnings": ["Lactic acidosis - risk increased with renal impairment, hepatic impairment, sepsis"],
    },
    "ondansetron": {
        "brand_names": ["Zofran"],
        "class": "5-HT3 receptor antagonist",
        "labeled_events": {
            "Headache": {"section": "common", "frequency": "very_common", "frequency_text": ">= 1/10"},
            "QT prolongation": {"section": "warnings", "frequency": "uncommon", "frequency_text": ">= 1/1,000"},
        },
        "boxed_warnings": [],
    },
}


async def handle_check_labeling(tool_input: dict[str, Any]) -> dict[str, Any]:
    """Handle the check_labeling tool call.

    Checks if an adverse event is listed in the product's approved labeling
    (SmPC for EU, USPI for US).
    """
    drug_name = tool_input.get("drug_name", "").lower()
    event_pt = tool_input.get("event_pt", "")

    # Find the drug in our labeling database
    labeling = PRODUCT_LABELING.get(drug_name)

    # Also check brand names
    if not labeling:
        for generic, info in PRODUCT_LABELING.items():
            if drug_name in [b.lower() for b in info.get("brand_names", [])]:
                labeling = info
                drug_name = generic
                break

    if not labeling:
        return {
            "drug_name": drug_name,
            "event_pt": event_pt,
            "is_labeled": None,
            "labeling_found": False,
            "message": f"No product labeling found for {drug_name} in database.",
            "summary": f"Could not check labeling for {drug_name}: product not found in database.",
        }

    # Check if the event is in the labeled events
    labeled_events = labeling.get("labeled_events", {})
    event_info = labeled_events.get(event_pt)

    # Also check case-insensitive
    if not event_info:
        for labeled_pt, info in labeled_events.items():
            if labeled_pt.lower() == event_pt.lower():
                event_info = info
                event_pt = labeled_pt  # Use canonical name
                break

    is_labeled = event_info is not None

    # Check if in boxed warnings
    is_boxed_warning = any(
        event_pt.lower() in w.lower()
        for w in labeling.get("boxed_warnings", [])
    )

    result = {
        "drug_name": drug_name,
        "event_pt": event_pt,
        "is_labeled": is_labeled,
        "labeling_found": True,
        "drug_class": labeling.get("class", ""),
        "brand_names": labeling.get("brand_names", []),
        "is_boxed_warning": is_boxed_warning,
        "boxed_warnings": labeling.get("boxed_warnings", []),
    }

    if event_info:
        result.update({
            "labeling_section": event_info.get("section", ""),
            "frequency_category": event_info.get("frequency", ""),
            "frequency_text": event_info.get("frequency_text", ""),
        })

    # Interactions note
    interactions_note = labeling.get("interactions_note")
    if interactions_note:
        result["interactions_note"] = interactions_note

    # Summary
    if is_labeled:
        section = event_info.get("section", "product labeling") if event_info else "product labeling"
        freq = event_info.get("frequency_text", "") if event_info else ""
        result["summary"] = (
            f"{event_pt} IS LABELED for {drug_name}. "
            f"Listed in {section} section"
            + (f" with frequency {freq}" if freq else "")
            + (". BOXED WARNING." if is_boxed_warning else ".")
        )
    else:
        result["summary"] = (
            f"{event_pt} is NOT LABELED for {drug_name}. "
            "This is an unlabeled adverse event that may require signal evaluation."
        )

    return result
