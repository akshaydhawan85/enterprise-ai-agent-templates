"""Tool definitions for Bedrock Converse tool_use configuration."""

from __future__ import annotations

from typing import Any


def get_tool_definitions() -> list[dict[str, Any]]:
    """Return all tool definitions in Bedrock Converse toolConfig format."""
    return [
        {
            "toolSpec": {
                "name": "extract_adverse_events",
                "description": (
                    "Extract adverse events from a case narrative and code them to MedDRA "
                    "terminology. Identifies event terms, codes them to Preferred Terms (PT) "
                    "and full SOC hierarchy, extracts temporal relationships, outcomes, and "
                    "dechallenge/rechallenge information."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "narrative": {
                                "type": "string",
                                "description": "The case narrative text to extract adverse events from",
                            },
                            "drug_names": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of suspect drug names for context",
                            },
                            "drug_start_dates": {
                                "type": "object",
                                "description": "Map of drug name to ISO start date for time-to-onset calculation",
                            },
                        },
                        "required": ["narrative"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "assess_causality",
                "description": (
                    "Assess the causal relationship between a suspect drug and an adverse event "
                    "using the WHO-UMC system and Naranjo algorithm. Provides combined assessment "
                    "with confidence scoring."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "drug_name": {
                                "type": "string",
                                "description": "Name of the suspect drug",
                            },
                            "event_pt": {
                                "type": "string",
                                "description": "MedDRA Preferred Term of the adverse event",
                            },
                            "temporal_relationship": {
                                "type": "boolean",
                                "description": "Whether event occurred after drug exposure",
                            },
                            "dechallenge_positive": {
                                "type": "boolean",
                                "description": "Whether event improved on drug withdrawal (null if not done)",
                            },
                            "rechallenge_positive": {
                                "type": "boolean",
                                "description": "Whether event recurred on re-exposure (null if not done)",
                            },
                            "alternative_causes_excluded": {
                                "type": "boolean",
                                "description": "Whether alternative causes have been excluded",
                            },
                            "known_pharmacology": {
                                "type": "boolean",
                                "description": "Whether the reaction is a known pharmacological effect",
                            },
                            "naranjo_answers": {
                                "type": "object",
                                "description": "Pre-filled Naranjo algorithm answers",
                            },
                        },
                        "required": ["drug_name", "event_pt", "temporal_relationship"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "detect_signals",
                "description": (
                    "Run disproportionality analysis on a drug-event pair using PRR, ROR, "
                    "BCPNN, and MGPS methods. Determines if a safety signal exists based on "
                    "established thresholds."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "drug_name": {
                                "type": "string",
                                "description": "Name of the drug",
                            },
                            "event_pt": {
                                "type": "string",
                                "description": "MedDRA Preferred Term of the event",
                            },
                            "drug_event_count": {
                                "type": "integer",
                                "description": "Number of reports with this drug-event pair",
                            },
                            "drug_total": {
                                "type": "integer",
                                "description": "Total reports for this drug",
                            },
                            "event_total": {
                                "type": "integer",
                                "description": "Total reports for this event",
                            },
                            "total_reports": {
                                "type": "integer",
                                "description": "Total number of reports in the database",
                            },
                        },
                        "required": ["drug_name", "event_pt", "drug_event_count", "drug_total", "event_total", "total_reports"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "generate_icsr",
                "description": (
                    "Generate an ICSR (Individual Case Safety Report) in E2B(R3) XML format "
                    "per ICH M2 specification. Includes all required data elements for regulatory "
                    "submission."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "case_data": {
                                "type": "object",
                                "description": "Complete case data including patient, drugs, events, reporter",
                            },
                            "format": {
                                "type": "string",
                                "enum": ["e2b_r3", "cioms_i", "medwatch"],
                                "description": "Report format to generate",
                            },
                            "authority": {
                                "type": "string",
                                "enum": ["fda", "ema", "pmda", "mhra", "tga", "health_canada"],
                                "description": "Target regulatory authority",
                            },
                        },
                        "required": ["case_data"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "search_literature",
                "description": (
                    "Search PubMed and safety databases for published cases related to a "
                    "drug-event combination. Returns relevance-scored results with study type "
                    "classification and evidence grading."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "drug_name": {
                                "type": "string",
                                "description": "Drug name to search for",
                            },
                            "event_term": {
                                "type": "string",
                                "description": "Adverse event term to search for",
                            },
                            "max_results": {
                                "type": "integer",
                                "description": "Maximum number of results to return",
                            },
                        },
                        "required": ["drug_name", "event_term"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "check_labeling",
                "description": (
                    "Check if an adverse event is listed in the current product labeling "
                    "(SmPC/USPI) for a given drug. Determines if the event is labeled or unlabeled."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "drug_name": {
                                "type": "string",
                                "description": "Drug name to check labeling for",
                            },
                            "event_pt": {
                                "type": "string",
                                "description": "MedDRA Preferred Term to look up in labeling",
                            },
                        },
                        "required": ["drug_name", "event_pt"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "calculate_expectedness",
                "description": (
                    "Determine if an adverse event is expected or unexpected per the Reference "
                    "Safety Information (RSI) / Company Core Data Sheet (CCDS). Affects reporting "
                    "timelines and expedited reporting requirements."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "drug_name": {
                                "type": "string",
                                "description": "Drug name",
                            },
                            "event_pt": {
                                "type": "string",
                                "description": "MedDRA Preferred Term",
                            },
                            "is_serious": {
                                "type": "boolean",
                                "description": "Whether the event is serious",
                            },
                        },
                        "required": ["drug_name", "event_pt"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "triage_case",
                "description": (
                    "Classify a case for seriousness, expectedness, and reportability. "
                    "Determines reporting timeline (15-day expedited vs 90-day periodic) "
                    "and case priority."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "narrative": {
                                "type": "string",
                                "description": "Case narrative",
                            },
                            "drugs": {
                                "type": "array",
                                "items": {"type": "object"},
                                "description": "List of drug information",
                            },
                            "events": {
                                "type": "array",
                                "items": {"type": "object"},
                                "description": "List of adverse events with MedDRA coding",
                            },
                            "reporter_info": {
                                "type": "object",
                                "description": "Reporter information",
                            },
                        },
                        "required": ["narrative", "events"],
                    }
                },
            }
        },
    ]


def get_all_tool_names() -> list[str]:
    """Return a list of all registered tool names."""
    return [t["toolSpec"]["name"] for t in get_tool_definitions()]
