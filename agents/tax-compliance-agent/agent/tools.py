"""Bedrock Converse API toolSpec definitions and tool execution dispatch."""

from __future__ import annotations

import json
import logging
from decimal import Decimal
from typing import Any

from rules.engine import TaxRulesEngine
from rules.transfer_pricing import TransferPricingEngine
from rules.treaty_network import TreatyNetwork
from filing_calendar.deadlines import DeadlineTracker
from evidence.workpaper import WorkpaperGenerator

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Bedrock Converse toolSpec definitions
# ---------------------------------------------------------------------------

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "toolSpec": {
            "name": "research_tax_rule",
            "description": (
                "Search for tax rules by jurisdiction, topic, and authority type. "
                "Returns relevant statutes, regulations, rulings, and case law."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "jurisdiction_code": {
                            "type": "string",
                            "description": "Jurisdiction code, e.g. US-FED, US-CA, UK, DE, SG",
                        },
                        "topic": {
                            "type": "string",
                            "description": "Tax topic to research, e.g. 'GILTI', 'R&D credit', 'PE rules'",
                        },
                        "authority_type": {
                            "type": "string",
                            "enum": ["statute", "regulation", "ruling", "case_law", "treaty", "guidance"],
                            "description": "Type of authority to search for",
                        },
                    },
                    "required": ["jurisdiction_code", "topic"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "get_jurisdiction_requirements",
            "description": (
                "Get filing requirements, tax rates, deadlines, and compliance "
                "rules for a specific jurisdiction."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "jurisdiction_code": {
                            "type": "string",
                            "description": "Jurisdiction code, e.g. US-FED, US-CA, UK, DE, SG",
                        },
                        "tax_type": {
                            "type": "string",
                            "enum": [
                                "corporate_income", "individual_income",
                                "vat_gst", "withholding", "transfer_pricing",
                                "payroll", "excise", "property",
                            ],
                            "description": "Specific tax type to query",
                        },
                    },
                    "required": ["jurisdiction_code"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "gather_evidence",
            "description": (
                "Collect supporting documents from the ERP or document store. "
                "Returns document references and metadata for attaching to workpapers."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "engagement_id": {
                            "type": "string",
                            "description": "Engagement identifier",
                        },
                        "document_type": {
                            "type": "string",
                            "enum": [
                                "trial_balance", "intercompany_transactions",
                                "fixed_asset_register", "ap_aging", "ar_aging",
                                "bank_statements", "invoices", "contracts",
                            ],
                            "description": "Type of document to retrieve",
                        },
                        "period_start": {
                            "type": "string",
                            "description": "Period start date (YYYY-MM-DD)",
                        },
                        "period_end": {
                            "type": "string",
                            "description": "Period end date (YYYY-MM-DD)",
                        },
                    },
                    "required": ["engagement_id", "document_type"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "calculate_tax_position",
            "description": (
                "Compute tax liability for a given scenario with full workpaper trail. "
                "Returns the calculated amount, applicable rates, and detailed breakdown."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "jurisdiction_code": {
                            "type": "string",
                            "description": "Jurisdiction code",
                        },
                        "tax_type": {
                            "type": "string",
                            "description": "Type of tax to calculate",
                        },
                        "taxable_income": {
                            "type": "number",
                            "description": "Taxable income amount",
                        },
                        "deductions": {
                            "type": "object",
                            "description": "Map of deduction type to amount",
                        },
                        "credits": {
                            "type": "object",
                            "description": "Map of credit type to amount",
                        },
                        "entity_type": {
                            "type": "string",
                            "enum": ["c_corp", "s_corp", "partnership", "llc", "individual"],
                            "description": "Entity type",
                        },
                    },
                    "required": ["jurisdiction_code", "tax_type", "taxable_income"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "check_transfer_pricing",
            "description": (
                "Analyze an intercompany transaction for arm's length compliance. "
                "Applies OECD transfer pricing methods and returns the analysis."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "transaction_type": {
                            "type": "string",
                            "enum": [
                                "tangible_goods", "services", "intangibles",
                                "financial", "cost_sharing",
                            ],
                            "description": "Type of intercompany transaction",
                        },
                        "related_party_country": {
                            "type": "string",
                            "description": "Country code of the related party",
                        },
                        "tested_party_country": {
                            "type": "string",
                            "description": "Country code of the tested party",
                        },
                        "transaction_amount": {
                            "type": "number",
                            "description": "Transaction amount in USD",
                        },
                        "profit_level_indicator": {
                            "type": "string",
                            "enum": ["operating_margin", "berry_ratio", "net_cost_plus", "return_on_assets"],
                            "description": "PLI to use for benchmarking",
                        },
                        "tested_party_pli_value": {
                            "type": "number",
                            "description": "Actual PLI value of the tested party",
                        },
                    },
                    "required": [
                        "transaction_type", "related_party_country",
                        "tested_party_country", "transaction_amount",
                    ],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "lookup_tax_treaty",
            "description": (
                "Look up tax treaty provisions between two jurisdictions. "
                "Returns WHT rates, PE definitions, tiebreaker rules, and LOB provisions."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "country_a": {
                            "type": "string",
                            "description": "First country code (ISO 2-letter)",
                        },
                        "country_b": {
                            "type": "string",
                            "description": "Second country code (ISO 2-letter)",
                        },
                        "provision_type": {
                            "type": "string",
                            "enum": [
                                "dividends", "interest", "royalties",
                                "permanent_establishment", "capital_gains",
                                "tiebreaker", "limitation_on_benefits",
                            ],
                            "description": "Specific treaty provision to look up",
                        },
                    },
                    "required": ["country_a", "country_b"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "create_workpaper",
            "description": (
                "Create a structured tax workpaper with sections for Purpose, Facts, "
                "Analysis, Conclusion, and Citations. Returns the formatted workpaper."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "title": {
                            "type": "string",
                            "description": "Workpaper title",
                        },
                        "purpose": {
                            "type": "string",
                            "description": "Why this analysis is being performed",
                        },
                        "facts": {
                            "type": "string",
                            "description": "Relevant factual background",
                        },
                        "analysis": {
                            "type": "string",
                            "description": "Legal analysis with citations",
                        },
                        "conclusion": {
                            "type": "string",
                            "description": "Summary with risk assessment",
                        },
                        "citations": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "authority_type": {"type": "string"},
                                    "citation_ref": {"type": "string"},
                                    "title": {"type": "string"},
                                },
                            },
                            "description": "List of authority citations",
                        },
                        "jurisdiction_code": {
                            "type": "string",
                            "description": "Primary jurisdiction",
                        },
                    },
                    "required": ["title", "purpose", "facts", "analysis", "conclusion", "citations"],
                },
            },
        }
    },
    {
        "toolSpec": {
            "name": "get_filing_deadlines",
            "description": (
                "Get upcoming filing deadlines for a jurisdiction or engagement. "
                "Returns deadlines with extension options and alert status."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "jurisdiction_code": {
                            "type": "string",
                            "description": "Jurisdiction code (optional if engagement_id provided)",
                        },
                        "engagement_id": {
                            "type": "string",
                            "description": "Engagement ID (optional if jurisdiction_code provided)",
                        },
                        "days_ahead": {
                            "type": "integer",
                            "description": "Number of days ahead to look (default 90)",
                        },
                    },
                    "required": [],
                },
            },
        }
    },
]


def get_tool_config() -> dict[str, Any]:
    """Return the toolConfig block for Bedrock Converse API."""
    return {"tools": TOOL_SPECS}


# ---------------------------------------------------------------------------
# Tool execution dispatcher
# ---------------------------------------------------------------------------
class ToolExecutor:
    """Dispatches tool calls from the Bedrock Converse loop to implementation."""

    def __init__(self) -> None:
        self._rules = TaxRulesEngine()
        self._tp = TransferPricingEngine()
        self._treaties = TreatyNetwork()
        self._deadlines = DeadlineTracker()
        self._workpapers = WorkpaperGenerator()
        self._handlers: dict[str, Any] = {
            "research_tax_rule": self._handle_research,
            "get_jurisdiction_requirements": self._handle_jurisdiction,
            "gather_evidence": self._handle_evidence,
            "calculate_tax_position": self._handle_calculate,
            "check_transfer_pricing": self._handle_tp,
            "lookup_tax_treaty": self._handle_treaty,
            "create_workpaper": self._handle_workpaper,
            "get_filing_deadlines": self._handle_deadlines,
        }

    async def execute(self, tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
        """Execute a tool call and return the result."""
        handler = self._handlers.get(tool_name)
        if handler is None:
            return {"error": f"Unknown tool: {tool_name}"}
        try:
            result = handler(tool_input)
            logger.info("Tool %s executed successfully", tool_name)
            return result
        except Exception as exc:
            logger.exception("Tool %s failed", tool_name)
            return {"error": str(exc)}

    def _handle_research(self, inp: dict[str, Any]) -> dict[str, Any]:
        code = inp["jurisdiction_code"].upper()
        topic = inp["topic"]
        auth_type = inp.get("authority_type")
        rules = self._rules.search_rules(code, topic, auth_type)
        return {
            "jurisdiction": code,
            "topic": topic,
            "results": rules,
            "result_count": len(rules),
        }

    def _handle_jurisdiction(self, inp: dict[str, Any]) -> dict[str, Any]:
        code = inp["jurisdiction_code"].upper()
        tax_type = inp.get("tax_type")
        info = self._rules.get_jurisdiction_info(code, tax_type)
        return info

    def _handle_evidence(self, inp: dict[str, Any]) -> dict[str, Any]:
        return {
            "engagement_id": inp["engagement_id"],
            "document_type": inp["document_type"],
            "status": "retrieved",
            "documents": [
                {
                    "id": "doc-001",
                    "name": f"{inp['document_type']}_extract.xlsx",
                    "period": f"{inp.get('period_start', 'N/A')} to {inp.get('period_end', 'N/A')}",
                    "source": "ERP",
                    "retrieved_at": "2026-01-15T10:30:00Z",
                }
            ],
            "note": "Document references retrieved. Actual data requires ERP connection.",
        }

    def _handle_calculate(self, inp: dict[str, Any]) -> dict[str, Any]:
        code = inp["jurisdiction_code"].upper()
        income = Decimal(str(inp["taxable_income"]))
        deductions = {k: Decimal(str(v)) for k, v in inp.get("deductions", {}).items()}
        credits = {k: Decimal(str(v)) for k, v in inp.get("credits", {}).items()}
        return self._rules.calculate_tax(
            jurisdiction_code=code,
            tax_type=inp.get("tax_type", "corporate_income"),
            taxable_income=income,
            deductions=deductions,
            credits=credits,
        )

    def _handle_tp(self, inp: dict[str, Any]) -> dict[str, Any]:
        return self._tp.analyze_transaction(
            transaction_type=inp["transaction_type"],
            related_party_country=inp["related_party_country"],
            tested_party_country=inp["tested_party_country"],
            transaction_amount=Decimal(str(inp["transaction_amount"])),
            pli=inp.get("profit_level_indicator", "operating_margin"),
            tested_pli_value=Decimal(str(inp["tested_pli_value"])) if inp.get("tested_pli_value") else None,
        )

    def _handle_treaty(self, inp: dict[str, Any]) -> dict[str, Any]:
        country_a = inp["country_a"].upper()
        country_b = inp["country_b"].upper()
        provision = inp.get("provision_type")
        return self._treaties.lookup(country_a, country_b, provision)

    def _handle_workpaper(self, inp: dict[str, Any]) -> dict[str, Any]:
        return self._workpapers.generate(
            title=inp["title"],
            purpose=inp["purpose"],
            facts=inp["facts"],
            analysis=inp["analysis"],
            conclusion=inp["conclusion"],
            citations=inp.get("citations", []),
            jurisdiction_code=inp.get("jurisdiction_code"),
        )

    def _handle_deadlines(self, inp: dict[str, Any]) -> dict[str, Any]:
        code = inp.get("jurisdiction_code")
        days = inp.get("days_ahead", 90)
        return self._deadlines.get_upcoming(jurisdiction_code=code, days_ahead=days)
