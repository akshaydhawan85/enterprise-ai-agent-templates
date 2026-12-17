"""Tool: Generate CDI queries for documentation gaps."""

from __future__ import annotations

from typing import Optional

from app.services.cdi_analyzer import get_cdi_analyzer


async def query_cdi(
    diagnosis_codes: list[str],
    principal_diagnosis: str,
    procedure_codes: list[str],
    clinical_indicators: list[str] | None = None,
    physician: str = "Attending Physician",
    patient: str = "Patient",
    encounter_number: str = "N/A",
) -> dict:
    """Generate CDI queries for documentation specificity gaps and CC/MCC opportunities.

    Analyzes assigned codes for specificity gaps, identifies CC/MCC capture
    opportunities, and generates physician queries.

    Args:
        diagnosis_codes: All assigned ICD-10-CM codes.
        principal_diagnosis: The principal diagnosis code.
        procedure_codes: All assigned procedure codes.
        clinical_indicators: Optional list of clinical indicators found in the documentation.
        physician: Attending physician name.
        patient: Patient identifier.
        encounter_number: Encounter reference number.

    Returns:
        Dictionary with specificity gaps, CC/MCC opportunities, and generated queries.
    """
    analyzer = get_cdi_analyzer()
    clinical_indicators = clinical_indicators or []

    # Identify specificity gaps
    secondary_dx = [c for c in diagnosis_codes if c != principal_diagnosis]
    gaps = analyzer.identify_specificity_gaps(diagnosis_codes)

    # Identify CC/MCC opportunities
    opportunities = analyzer.identify_cc_mcc_opportunities(
        principal_dx=principal_diagnosis,
        current_secondary=secondary_dx,
        procedure_codes=procedure_codes,
        clinical_indicators=clinical_indicators,
    )

    # Generate queries
    queries = analyzer.generate_queries(
        gaps=gaps,
        opportunities=opportunities,
        physician=physician,
        patient=patient,
        encounter=encounter_number,
    )

    # Calculate SOI/ROM impact for opportunities
    impact_details = []
    for opp in opportunities:
        impact = analyzer.calculate_soi_rom_impact(
            principal_dx=principal_diagnosis,
            current_secondary=secondary_dx,
            proposed_code=opp.potential_code,
        )
        impact_details.append({
            "condition": opp.condition,
            "potential_code": opp.potential_code,
            "soi_change": impact["soi_change"],
            "rom_change": impact["rom_change"],
            "classification": impact["classification"],
        })

    return {
        "specificity_gaps": [
            {
                "code": g.code,
                "gap_type": g.gap_type,
                "question": g.question,
                "potential_codes": g.potential_codes,
                "clinical_indicators": g.clinical_indicators,
                "impact": g.impact,
            }
            for g in gaps
        ],
        "cc_mcc_opportunities": [
            {
                "condition": o.condition,
                "potential_code": o.potential_code,
                "classification": o.classification,
                "clinical_indicators": o.clinical_indicators,
                "drg_impact": o.drg_impact,
                "priority": o.priority,
            }
            for o in opportunities
        ],
        "generated_queries": [
            {
                "query_id": q.query_id,
                "query_type": q.query_type,
                "query_text": q.query_text,
                "priority": q.priority,
                "impact_description": q.impact_description,
                "related_codes": q.related_codes,
            }
            for q in queries
        ],
        "impact_analysis": impact_details,
        "total_gaps": len(gaps),
        "total_opportunities": len(opportunities),
        "total_queries": len(queries),
    }
