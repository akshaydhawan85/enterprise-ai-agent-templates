"""
Tool definitions for the Bedrock Converse API.

Defines the tools available to the orchestrator agent,
matching the MCP server tool implementations.
"""

from __future__ import annotations

TOOL_DEFINITIONS = [
    {
        "toolSpec": {
            "name": "search_documents",
            "description": (
                "Search across all ingested documents in the deal room using hybrid "
                "vector + keyword search. Returns relevant document chunks with page "
                "numbers and section titles. Use this to find specific clauses, terms, "
                "or topics across the data room."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search query -- can be a legal term, clause type, or natural language question.",
                        },
                        "doc_type": {
                            "type": "string",
                            "description": "Optional filter by document type (contract, financial_statement, litigation, etc.).",
                        },
                        "document_ids": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Optional list of specific document IDs to search within.",
                        },
                        "top_k": {
                            "type": "integer",
                            "description": "Number of results to return (default 10, max 50).",
                            "default": 10,
                        },
                    },
                    "required": ["query"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "extract_clauses",
            "description": (
                "Extract specific types of legal clauses from documents. Returns "
                "structured clause data including parties, obligations, dates, amounts, "
                "and exact source citations."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Description of what clauses to extract (e.g., 'change of control provisions').",
                        },
                        "clause_types": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Specific clause types to look for (change_of_control, termination, indemnification, etc.).",
                        },
                        "document_ids": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Specific documents to extract from. If empty, searches all documents.",
                        },
                    },
                    "required": ["query"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "detect_red_flags",
            "description": (
                "Scan documents for red flags in specific risk categories. "
                "Available categories: change_of_control, mac_clause, ip_assignment_gap, "
                "consent_requirement, litigation_contingency, environmental_liability, "
                "tax_exposure, employment_obligation, data_privacy, anti_corruption, "
                "insurance_gap, guarantee_indemnity."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "categories": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Risk categories to scan. Omit for all categories.",
                        },
                        "document_ids": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Specific documents to scan. Omit for all documents.",
                        },
                    },
                    "required": [],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "cross_reference_findings",
            "description": (
                "Run cross-reference checks across document types to find "
                "inconsistencies, gaps, and contradictions. Compares contracts vs. "
                "financials, litigation vs. reserves, IP schedules vs. assignments, etc."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "check_names": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Specific checks to run: contract_vs_financial, litigation_vs_reserves, ip_schedule_vs_assignments, insurance_vs_risks, employment_vs_disclosures. Omit for all.",
                        },
                    },
                    "required": [],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "get_deal_summary",
            "description": (
                "Get current deal room statistics including document counts by type, "
                "finding counts by severity/category, and processing status."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "create_finding",
            "description": (
                "Create a new draft finding with citations. Every finding requires "
                "at least one citation with document_id, page number, and exact quote."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "title": {
                            "type": "string",
                            "description": "Concise finding title.",
                        },
                        "description": {
                            "type": "string",
                            "description": "Detailed finding description including risk implications.",
                        },
                        "category": {
                            "type": "string",
                            "description": "Red flag category.",
                        },
                        "severity": {
                            "type": "string",
                            "description": "Severity: critical, high, medium, low, informational.",
                        },
                        "citations": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "document_id": {"type": "string"},
                                    "filename": {"type": "string"},
                                    "page": {"type": "integer"},
                                    "exact_quote": {"type": "string"},
                                },
                                "required": ["document_id", "filename", "page", "exact_quote"],
                            },
                            "description": "Source citations -- at least one required.",
                        },
                        "financial_impact_low": {"type": "number"},
                        "financial_impact_high": {"type": "number"},
                        "recommended_action": {"type": "string"},
                    },
                    "required": ["title", "description", "category", "severity", "citations"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "update_finding_status",
            "description": (
                "Update a finding's content or submit it for review. "
                "Use this to refine findings before attorney review."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "finding_id": {
                            "type": "string",
                            "description": "The finding ID to update.",
                        },
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "severity": {"type": "string"},
                        "citations": {
                            "type": "array",
                            "items": {"type": "object"},
                        },
                        "recommended_action": {"type": "string"},
                        "change_reason": {
                            "type": "string",
                            "description": "Reason for the update (required).",
                        },
                        "submit_for_review": {
                            "type": "boolean",
                            "description": "If true, also submit the finding for attorney review.",
                            "default": False,
                        },
                    },
                    "required": ["finding_id", "change_reason"],
                }
            },
        }
    },
]
