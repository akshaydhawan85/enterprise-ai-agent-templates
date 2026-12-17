"""MCP tool handlers mapping to pharmacovigilance backend services."""

from __future__ import annotations

import sys
import os
from typing import Any

# Add backend to path for direct service access
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.ae_extractor import extract_adverse_events, extract_concomitant_medications
from app.services.causality_assessor import assess_causality_combined
from app.services.signal_detector import detect_signal
from app.services.case_processor import triage_case, assess_seriousness, calculate_quality_score
from app.services.narrative_generator import generate_case_narrative
from app.services.literature_monitor import (
    build_pubmed_query,
    screen_literature_results,
    aggregate_literature_evidence,
)
from app.tools.check_labeling import PRODUCT_LABELING
from app.tools.calculate_expectedness import RSI_DATABASE
from app.tools.search_literature import _search_simulated_database
from app.tools.generate_icsr import handle_generate_icsr


class ToolHandlers:
    """Dispatch MCP tool calls to pharmacovigilance service implementations."""

    HANDLER_MAP = {
        "extract_adverse_events": "_handle_extract_ae",
        "assess_causality": "_handle_assess_causality",
        "detect_signals": "_handle_detect_signals",
        "generate_icsr": "_handle_generate_icsr",
        "search_literature": "_handle_search_literature",
        "check_labeling": "_handle_check_labeling",
        "calculate_expectedness": "_handle_calculate_expectedness",
        "triage_case": "_handle_triage_case",
    }

    async def dispatch(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Dispatch a tool call to the appropriate handler."""
        handler_name = self.HANDLER_MAP.get(tool_name)
        if not handler_name:
            return {"error": f"Unknown tool: {tool_name}"}

        handler = getattr(self, handler_name)
        return await handler(arguments)

    async def _handle_extract_ae(self, args: dict[str, Any]) -> dict[str, Any]:
        """Extract adverse events from narrative."""
        narrative = args.get("narrative", "")
        drug_names = args.get("drug_names", [])

        events = extract_adverse_events(narrative=narrative, drug_names=drug_names)
        concomitant = extract_concomitant_medications(narrative, drug_names)

        serialized = []
        for event in events:
            row = {}
            for k, v in event.items():
                row[k] = v.isoformat() if hasattr(v, "isoformat") else v
            serialized.append(row)

        return {
            "events": serialized,
            "event_count": len(serialized),
            "concomitant_medications": concomitant,
        }

    async def _handle_assess_causality(self, args: dict[str, Any]) -> dict[str, Any]:
        """Assess causality using WHO-UMC and Naranjo."""
        temporal = args.get("temporal_relationship", True)
        dechallenge = args.get("dechallenge_positive")
        rechallenge = args.get("rechallenge_positive")
        alt_excluded = args.get("alternative_causes_excluded", False)
        known_pharm = args.get("known_pharmacology", False)

        naranjo_answers = {
            "previous_reports": 1 if known_pharm else 0,
            "ae_after_drug": 2 if temporal else -1,
            "improved_on_withdrawal": 1 if dechallenge else 0,
            "reappeared_on_rechallenge": 2 if rechallenge is True else (-1 if rechallenge is False else 0),
            "alternative_causes": 2 if alt_excluded else -1,
            "placebo_reaction": 0,
            "toxic_concentration": 0,
            "dose_response": 0,
            "previous_similar_reaction": 0,
            "objective_evidence": 0,
        }

        result = assess_causality_combined(
            temporal_relationship=temporal,
            dechallenge_positive=dechallenge,
            rechallenge_positive=rechallenge,
            alternative_causes_excluded=alt_excluded,
            known_pharmacology=known_pharm,
            sufficient_information=True,
            naranjo_answers=naranjo_answers,
        )

        return {
            "drug_name": args.get("drug_name", ""),
            "event_pt": args.get("event_pt", ""),
            "who_umc_category": result["who_umc"]["who_umc_category"],
            "naranjo_score": result["naranjo"]["naranjo_score"],
            "naranjo_category": result["naranjo"]["naranjo_category"],
            "combined_assessment": result["combined_assessment"],
            "combined_confidence": result["combined_confidence"],
        }

    async def _handle_detect_signals(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run disproportionality signal detection."""
        result = detect_signal(
            target_drug_event_count=args.get("drug_event_count", 0),
            target_drug_total=args.get("drug_total", 0),
            target_event_total=args.get("event_total", 0),
            total_reports=args.get("total_reports", 0),
            drug_name=args.get("drug_name", ""),
            event_pt=args.get("event_pt", ""),
        )
        return {
            "is_signal": result["is_signal"],
            "priority_score": result["priority_score"],
            "prr": result["prr"].get("prr"),
            "ror": result["ror"].get("ror"),
            "ic": result["bcpnn"].get("ic"),
            "ebgm": result["mgps"].get("ebgm"),
            "recommendation": result["recommendation"],
        }

    async def _handle_generate_icsr(self, args: dict[str, Any]) -> dict[str, Any]:
        """Generate ICSR report."""
        return await handle_generate_icsr(args)

    async def _handle_search_literature(self, args: dict[str, Any]) -> dict[str, Any]:
        """Search literature for drug-event safety data."""
        drug_name = args.get("drug_name", "")
        event_term = args.get("event_term", "")
        max_results = args.get("max_results", 50)

        query = build_pubmed_query(drug_name, event_term)
        raw = _search_simulated_database(drug_name, event_term, max_results)
        screened = screen_literature_results(raw, drug_name, event_term)
        evidence = aggregate_literature_evidence(screened, drug_name, event_term)

        return {
            "query": query,
            "total_found": len(screened),
            "evidence_summary": evidence,
        }

    async def _handle_check_labeling(self, args: dict[str, Any]) -> dict[str, Any]:
        """Check product labeling for an AE."""
        drug_name = args.get("drug_name", "").lower()
        event_pt = args.get("event_pt", "")

        labeling = PRODUCT_LABELING.get(drug_name)
        if not labeling:
            return {"drug_name": drug_name, "event_pt": event_pt, "is_labeled": None, "labeling_found": False}

        labeled_events = labeling.get("labeled_events", {})
        event_info = labeled_events.get(event_pt)
        if not event_info:
            for lp, info in labeled_events.items():
                if lp.lower() == event_pt.lower():
                    event_info = info
                    break

        return {
            "drug_name": drug_name,
            "event_pt": event_pt,
            "is_labeled": event_info is not None,
            "labeling_found": True,
            "section": event_info.get("section") if event_info else None,
            "frequency": event_info.get("frequency") if event_info else None,
        }

    async def _handle_calculate_expectedness(self, args: dict[str, Any]) -> dict[str, Any]:
        """Calculate event expectedness per RSI."""
        drug_name = args.get("drug_name", "").lower()
        event_pt = args.get("event_pt", "")

        rsi = RSI_DATABASE.get(drug_name)
        if not rsi:
            return {"drug_name": drug_name, "event_pt": event_pt, "is_expected": None, "rsi_found": False}

        expected_lower = {e.lower() for e in rsi.get("expected_events", [])}
        is_expected = event_pt.lower() in expected_lower

        return {
            "drug_name": drug_name,
            "event_pt": event_pt,
            "is_expected": is_expected,
            "rsi_found": True,
            "rsi_version": rsi.get("rsi_version"),
        }

    async def _handle_triage_case(self, args: dict[str, Any]) -> dict[str, Any]:
        """Triage a case for seriousness and reportability."""
        result = triage_case({
            "narrative": args.get("narrative", ""),
            "drugs": args.get("drugs", []),
            "events": args.get("events", []),
            "patient": args.get("patient", {}),
        })
        return {
            "priority": result["priority"],
            "is_serious": result["seriousness"]["is_serious"],
            "criteria_met": result["seriousness"]["criteria_met"],
            "requires_expedited": result["requires_expedited_report"],
            "quality_score": result["quality"]["completeness_score"],
        }
