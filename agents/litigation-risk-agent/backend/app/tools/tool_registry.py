"""Tool registry: definitions and dispatch for the Bedrock Converse agent loop."""

from __future__ import annotations

from typing import Any, Callable, Awaitable

from app.tools.assess_liability import assess_liability
from app.tools.estimate_damages import estimate_damages_tool
from app.tools.search_precedents import search_precedents_tool
from app.tools.calculate_settlement import calculate_settlement_tool
from app.tools.estimate_reserves import estimate_reserves_tool
from app.tools.analyze_jurisdiction import analyze_jurisdiction_tool
from app.tools.assess_discovery_risk import assess_discovery_risk_tool
from app.tools.model_scenarios import model_scenarios_tool

# Tool dispatch table
TOOL_DISPATCH: dict[str, Callable[..., Awaitable[dict[str, Any]]]] = {
    "assess_liability": assess_liability,
    "estimate_damages": estimate_damages_tool,
    "search_precedents": search_precedents_tool,
    "calculate_settlement": calculate_settlement_tool,
    "estimate_reserves": estimate_reserves_tool,
    "analyze_jurisdiction": analyze_jurisdiction_tool,
    "assess_discovery_risk": assess_discovery_risk_tool,
    "model_scenarios": model_scenarios_tool,
}


def get_tool_definitions() -> list[dict[str, Any]]:
    """Return Bedrock Converse tool definitions for all registered tools."""
    return [
        {
            "toolSpec": {
                "name": "assess_liability",
                "description": "Evaluate liability exposure based on case facts and applicable law. Scores 16 risk factors across liability, damages, procedural, and strategic categories to produce a composite risk score (0-100).",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "case_facts": {"type": "string", "description": "Description of the case facts"},
                            "claim_types": {"type": "array", "items": {"type": "string"}, "description": "Legal claims being asserted"},
                            "case_type": {"type": "string", "description": "Type of case (employment, patent, securities, etc.)"},
                            "jurisdiction": {"type": "string", "description": "Applicable jurisdiction"},
                            "factors": {
                                "type": "object",
                                "description": "Optional manual factor scores (1-10)",
                                "properties": {
                                    "legal_theory_strength": {"type": "number"},
                                    "factual_support": {"type": "number"},
                                    "adverse_evidence": {"type": "number"},
                                    "comparative_fault": {"type": "number"},
                                    "damages_quantum": {"type": "number"},
                                    "damages_certainty": {"type": "number"},
                                    "punitive_risk": {"type": "number"},
                                    "fee_shifting": {"type": "number"},
                                    "jurisdiction_favorability": {"type": "number"},
                                    "judge_history": {"type": "number"},
                                    "litigation_stage": {"type": "number"},
                                    "class_certification_risk": {"type": "number"},
                                    "publicity_risk": {"type": "number"},
                                    "regulatory_exposure": {"type": "number"},
                                    "precedent_risk": {"type": "number"},
                                    "business_impact": {"type": "number"},
                                },
                            },
                        },
                        "required": ["case_facts", "claim_types", "case_type"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "estimate_damages",
                "description": "Calculate damages ranges (low/mid/high) across compensatory, punitive, and statutory categories. Returns probability-weighted expected value.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "claimed_amount": {"type": "number", "description": "Total claimed damages amount"},
                            "claim_types": {"type": "array", "items": {"type": "string"}, "description": "Legal claims"},
                            "jurisdiction_state": {"type": "string", "description": "State jurisdiction"},
                            "fact_strength": {"type": "number", "description": "Strength of facts (1-10)"},
                            "documentation_quality": {"type": "number", "description": "Quality of damages documentation (1-10)"},
                            "conduct_egregiousness": {"type": "number", "description": "Egregiousness for punitive (1-10)"},
                            "num_plaintiffs": {"type": "integer", "description": "Number of plaintiffs"},
                            "liability_probability": {"type": "number", "description": "Probability of liability (0-1)"},
                        },
                        "required": ["claimed_amount", "claim_types"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "search_precedents",
                "description": "Find relevant case precedents and analyze outcomes. Returns similarity-scored precedents with outcome statistics and trend analysis.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "case_type": {"type": "string", "description": "Type of case"},
                            "claim_types": {"type": "array", "items": {"type": "string"}, "description": "Legal claims"},
                            "fact_tags": {"type": "array", "items": {"type": "string"}, "description": "Key fact pattern tags"},
                            "jurisdiction": {"type": "string", "description": "Target jurisdiction"},
                            "max_results": {"type": "integer", "description": "Maximum results to return"},
                        },
                        "required": ["case_type", "claim_types"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "calculate_settlement",
                "description": "Perform BATNA/ZOPA settlement range analysis with Nash bargaining solution and decision tree.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "expected_judgment": {"type": "number", "description": "Expected judgment amount"},
                            "probability_of_liability": {"type": "number", "description": "Probability of liability (0-1)"},
                            "defense_costs": {"type": "number", "description": "Estimated remaining defense costs"},
                            "plaintiff_costs": {"type": "number", "description": "Estimated plaintiff litigation costs"},
                            "time_to_trial_months": {"type": "integer", "description": "Months until trial"},
                            "discount_rate": {"type": "number", "description": "Annual discount rate"},
                        },
                        "required": ["expected_judgment", "probability_of_liability", "defense_costs"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "estimate_reserves",
                "description": "Calculate litigation reserves per ASC 450 / IAS 37 with disclosure language generation.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "case_title": {"type": "string", "description": "Case title for disclosure"},
                            "case_type": {"type": "string", "description": "Case type"},
                            "damages_low": {"type": "number", "description": "Low damages estimate"},
                            "damages_mid": {"type": "number", "description": "Mid damages estimate"},
                            "damages_high": {"type": "number", "description": "High damages estimate"},
                            "remaining_defense_costs": {"type": "number", "description": "Remaining defense costs"},
                            "probability_of_loss": {"type": "number", "description": "Probability of loss (0-1)"},
                            "quarter": {"type": "string", "description": "Quarter identifier (e.g., 2024Q4)"},
                            "standard": {"type": "string", "description": "Accounting standard (ASC 450 or IAS 37)"},
                        },
                        "required": ["case_title", "damages_low", "damages_mid", "damages_high", "probability_of_loss"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "analyze_jurisdiction",
                "description": "Evaluate jurisdictional advantages and disadvantages including jury pool tendencies, judicial precedent, and procedural rules.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "jurisdiction_state": {"type": "string", "description": "State jurisdiction"},
                            "is_federal": {"type": "boolean", "description": "Whether in federal court"},
                            "case_type": {"type": "string", "description": "Type of case"},
                            "claim_types": {"type": "array", "items": {"type": "string"}, "description": "Legal claims"},
                        },
                        "required": ["jurisdiction_state", "case_type"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "assess_discovery_risk",
                "description": "Evaluate risk from discovery phase including smoking gun documents, bad witnesses, and privilege issues.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "document_risk_level": {"type": "number", "description": "Risk from documents (1-10)"},
                            "witness_risk_level": {"type": "number", "description": "Risk from witnesses (1-10)"},
                            "privilege_issues": {"type": "boolean", "description": "Whether privilege issues exist"},
                            "electronic_discovery_volume": {"type": "string", "description": "Volume of e-discovery (low/medium/high)"},
                            "case_type": {"type": "string", "description": "Type of case"},
                        },
                        "required": ["document_risk_level", "witness_risk_level", "case_type"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "model_scenarios",
                "description": "Run Monte Carlo simulations for outcome ranges. Returns expected value, VaR, CVaR, histogram, and tornado chart data.",
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "liability_probability": {"type": "number", "description": "Probability of liability (0-1)"},
                            "damages_mean": {"type": "number", "description": "Mean damages estimate"},
                            "damages_std": {"type": "number", "description": "Damages standard deviation"},
                            "num_simulations": {"type": "integer", "description": "Number of Monte Carlo simulations"},
                            "duration_mean_months": {"type": "integer", "description": "Mean duration in months"},
                            "include_settlement": {"type": "boolean", "description": "Include settlement scenario"},
                            "seed": {"type": "integer", "description": "Random seed for reproducibility"},
                        },
                        "required": ["liability_probability", "damages_mean", "damages_std"],
                    }
                },
            }
        },
    ]


async def dispatch_tool(tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    """Dispatch a tool call to the appropriate handler.

    Args:
        tool_name: Name of the tool to invoke.
        tool_input: Input parameters for the tool.

    Returns:
        Tool result dictionary.

    Raises:
        ValueError: If tool name is not recognized.
    """
    handler = TOOL_DISPATCH.get(tool_name)
    if handler is None:
        raise ValueError(f"Unknown tool: {tool_name}")
    return await handler(**tool_input)
