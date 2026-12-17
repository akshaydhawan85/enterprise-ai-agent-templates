"""Tool: Run disproportionality analysis for signal detection."""

from __future__ import annotations

from typing import Any

from app.services.signal_detector import detect_signal


async def handle_detect_signals(tool_input: dict[str, Any]) -> dict[str, Any]:
    """Handle the detect_signals tool call.

    Runs PRR, ROR, BCPNN, and MGPS disproportionality analyses on a
    drug-event pair and determines if a safety signal exists.
    """
    drug_name = tool_input.get("drug_name", "Unknown drug")
    event_pt = tool_input.get("event_pt", "Unknown event")
    drug_event_count = tool_input.get("drug_event_count", 0)
    drug_total = tool_input.get("drug_total", 0)
    event_total = tool_input.get("event_total", 0)
    total_reports = tool_input.get("total_reports", 0)

    if drug_event_count == 0 or total_reports == 0:
        return {
            "drug_name": drug_name,
            "event_pt": event_pt,
            "is_signal": False,
            "error": "Insufficient data for signal detection",
            "summary": f"Cannot perform signal detection for {drug_name}/{event_pt}: insufficient data.",
        }

    result = detect_signal(
        target_drug_event_count=drug_event_count,
        target_drug_total=drug_total,
        target_event_total=event_total,
        total_reports=total_reports,
        drug_name=drug_name,
        event_pt=event_pt,
    )

    # Build concise summary
    methods_positive = []
    if result["prr"].get("is_signal"):
        methods_positive.append(f"PRR={result['prr'].get('prr', 'N/A')}")
    if result["ror"].get("is_signal"):
        methods_positive.append(f"ROR={result['ror'].get('ror', 'N/A')}")
    if result["bcpnn"].get("is_signal"):
        methods_positive.append(f"IC={result['bcpnn'].get('ic', 'N/A')}")
    if result["mgps"].get("is_signal"):
        methods_positive.append(f"EBGM={result['mgps'].get('ebgm', 'N/A')}")

    signal_text = "SIGNAL DETECTED" if result["is_signal"] else "No signal"
    methods_text = ", ".join(methods_positive) if methods_positive else "None"

    return {
        "drug_name": drug_name,
        "event_pt": event_pt,
        "is_signal": result["is_signal"],
        "signal_methods_positive": result["signal_methods_positive"],
        "priority_score": result["priority_score"],
        "prr": result["prr"].get("prr"),
        "prr_chi_squared": result["prr"].get("chi_squared"),
        "ror": result["ror"].get("ror"),
        "ror_ci_lower": result["ror"].get("ror_ci_lower"),
        "ror_ci_upper": result["ror"].get("ror_ci_upper"),
        "ic": result["bcpnn"].get("ic"),
        "ic025": result["bcpnn"].get("ic025"),
        "ebgm": result["mgps"].get("ebgm"),
        "eb05": result["mgps"].get("eb05"),
        "case_count": drug_event_count,
        "recommendation": result["recommendation"],
        "summary": (
            f"{signal_text} for {drug_name}/{event_pt} "
            f"(N={drug_event_count}, methods positive: {methods_text}). "
            f"Priority score: {result['priority_score']:.1f}/100."
        ),
    }
