"""Tool: Side-by-side RFP response comparison and scoring."""
from __future__ import annotations

from typing import Any

from app.services.rfp_analyzer import (
    ComplianceLevel,
    EvaluationCriteria,
    ProposalData,
    Requirement,
    RequirementResponse,
    RequirementType,
    analyze_proposals,
    generate_recommendation,
)

TOOL_DEFINITION = {
    "name": "compare_proposals",
    "description": (
        "Compare multiple vendor proposals for an RFP side-by-side. "
        "Scores technical merit, commercial terms, compliance, and qualifications. "
        "Returns ranked comparison with recommendation."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "requirements": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "description": {"type": "string"},
                        "type": {"type": "string", "enum": ["mandatory", "desirable"]},
                        "weight": {"type": "number"},
                    },
                },
                "description": "RFP requirements list",
            },
            "proposals": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "vendor_id": {"type": "string"},
                        "vendor_name": {"type": "string"},
                        "total_price": {"type": "number"},
                        "payment_terms": {"type": "string"},
                        "delivery_timeline_days": {"type": "integer"},
                        "warranty_months": {"type": "integer"},
                        "certifications": {"type": "array", "items": {"type": "string"}},
                        "experience_years": {"type": "integer"},
                        "references": {"type": "array", "items": {"type": "string"}},
                        "requirement_responses": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "requirement_id": {"type": "string"},
                                    "compliance": {"type": "string", "enum": ["met", "partially_met", "not_met"]},
                                },
                            },
                        },
                    },
                },
                "description": "Vendor proposals to compare",
            },
            "technical_weight": {"type": "number", "description": "Weight for technical scoring (default 0.40)"},
            "commercial_weight": {"type": "number", "description": "Weight for commercial scoring (default 0.35)"},
        },
        "required": ["requirements", "proposals"],
    },
}


async def execute(params: dict[str, Any]) -> dict[str, Any]:
    """Execute proposal comparison tool."""
    # Build requirements
    requirements = []
    for req in params.get("requirements", []):
        requirements.append(Requirement(
            id=req.get("id", ""),
            description=req.get("description", ""),
            req_type=RequirementType(req.get("type", "desirable")),
            weight=req.get("weight", 1.0),
        ))

    # Build proposals
    proposals = []
    for prop in params.get("proposals", []):
        responses = []
        for resp in prop.get("requirement_responses", []):
            responses.append(RequirementResponse(
                requirement_id=resp.get("requirement_id", ""),
                compliance=ComplianceLevel(resp.get("compliance", "not_met")),
            ))

        proposals.append(ProposalData(
            vendor_id=prop.get("vendor_id", ""),
            vendor_name=prop.get("vendor_name", ""),
            total_price=prop.get("total_price", 0.0),
            payment_terms=prop.get("payment_terms", "net 30"),
            delivery_timeline_days=prop.get("delivery_timeline_days", 0),
            warranty_months=prop.get("warranty_months", 0),
            certifications=prop.get("certifications", []),
            experience_years=prop.get("experience_years", 0),
            references=prop.get("references", []),
            requirement_responses=responses,
        ))

    criteria = EvaluationCriteria(
        technical_weight=params.get("technical_weight", 0.40),
        commercial_weight=params.get("commercial_weight", 0.35),
    )

    scored = analyze_proposals(requirements, proposals, criteria)
    recommendation = generate_recommendation(scored)

    return {
        "proposals": [
            {
                "rank": sp.rank,
                "vendor_id": sp.vendor_id,
                "vendor_name": sp.vendor_name,
                "technical_score": sp.technical_score,
                "commercial_score": sp.commercial_score,
                "compliance_score": sp.compliance_score,
                "qualification_score": sp.qualification_score,
                "overall_score": sp.overall_score,
                "tag": sp.recommendation_tag,
                "strengths": sp.strengths,
                "weaknesses": sp.weaknesses,
                "mandatory_failures": sp.mandatory_failures,
            }
            for sp in scored
        ],
        **recommendation,
    }
