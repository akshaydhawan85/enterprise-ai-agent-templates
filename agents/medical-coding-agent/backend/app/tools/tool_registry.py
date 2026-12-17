"""Tool definitions for Bedrock tool_use and dispatch logic."""

from __future__ import annotations

from typing import Any

from app.tools.extract_diagnoses import extract_diagnoses
from app.tools.extract_procedures import extract_procedures
from app.tools.validate_code_pair import validate_code_pair
from app.tools.assign_drg import assign_drg
from app.tools.check_medical_necessity import check_medical_necessity
from app.tools.suggest_modifiers import suggest_modifiers
from app.tools.query_cdi import query_cdi
from app.tools.calculate_reimbursement import calculate_reimbursement


def get_tool_definitions() -> list[dict]:
    """Return Bedrock Converse toolSpec definitions for all 8 tools."""
    return [
        {
            "toolSpec": {
                "name": "extract_diagnoses",
                "description": (
                    "Extract ICD-10-CM diagnosis codes from clinical text. Parses the document, "
                    "identifies diagnoses with laterality, severity, acuity, negation detection, "
                    "and maps them to ICD-10-CM codes with confidence scores."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "clinical_text": {
                                "type": "string",
                                "description": "The raw clinical documentation text to analyze.",
                            },
                            "encounter_type": {
                                "type": "string",
                                "enum": ["inpatient", "outpatient", "emergency"],
                                "description": "Type of encounter for coding context.",
                            },
                        },
                        "required": ["clinical_text"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "extract_procedures",
                "description": (
                    "Extract CPT/HCPCS procedure codes from clinical text. Identifies procedures, "
                    "surgical approach, body part, and recommends E&M level based on MDM complexity."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "clinical_text": {
                                "type": "string",
                                "description": "The raw clinical documentation text to analyze.",
                            },
                            "encounter_type": {
                                "type": "string",
                                "enum": ["inpatient", "outpatient", "emergency"],
                                "description": "Type of encounter.",
                            },
                        },
                        "required": ["clinical_text"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "validate_code_pair",
                "description": (
                    "Check NCCI bundling edits and Excludes1 conflicts between two codes. "
                    "Returns whether the codes can be reported together and if modifiers can bypass edits."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "code1": {"type": "string", "description": "First code."},
                            "code2": {"type": "string", "description": "Second code."},
                            "modifiers": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Modifiers applied to code2.",
                            },
                        },
                        "required": ["code1", "code2"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "assign_drg",
                "description": (
                    "Calculate the MS-DRG for an inpatient encounter from diagnosis and procedure codes. "
                    "Determines MDC, CC/MCC classification, surgical/medical partition, and relative weight."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "principal_diagnosis": {"type": "string", "description": "Principal ICD-10-CM code."},
                            "secondary_diagnoses": {
                                "type": "array", "items": {"type": "string"},
                                "description": "Secondary diagnosis codes.",
                            },
                            "procedure_codes": {
                                "type": "array", "items": {"type": "string"},
                                "description": "Procedure codes.",
                            },
                            "poa_indicators": {
                                "type": "object",
                                "description": "Map of diagnosis code to POA indicator (Y/N/U/W).",
                            },
                        },
                        "required": ["principal_diagnosis", "secondary_diagnoses", "procedure_codes"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "check_medical_necessity",
                "description": (
                    "Verify LCD/NCD medical necessity for a procedure with its linked diagnoses. "
                    "Checks if the diagnosis supports the procedure per Medicare coverage rules."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "procedure_code": {"type": "string", "description": "CPT/HCPCS code."},
                            "diagnosis_codes": {
                                "type": "array", "items": {"type": "string"},
                                "description": "Linked ICD-10-CM diagnosis codes.",
                            },
                        },
                        "required": ["procedure_code", "diagnosis_codes"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "suggest_modifiers",
                "description": (
                    "Recommend appropriate CPT modifiers based on procedure context: laterality, "
                    "bilateral, distinct service, repeat procedure, global period, etc."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "procedure_code": {"type": "string"},
                            "laterality": {"type": "string", "enum": ["left", "right", "bilateral", "unspecified"]},
                            "same_day_em": {"type": "boolean"},
                            "distinct_service": {"type": "boolean"},
                            "repeat_procedure": {"type": "boolean"},
                            "same_physician": {"type": "boolean"},
                            "bilateral": {"type": "boolean"},
                            "professional_only": {"type": "boolean"},
                            "technical_only": {"type": "boolean"},
                            "global_period_return": {"type": "boolean"},
                            "related": {"type": "boolean"},
                        },
                        "required": ["procedure_code"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "query_cdi",
                "description": (
                    "Generate CDI queries for documentation specificity gaps and CC/MCC capture "
                    "opportunities. Analyzes codes for missing specificity and generates physician queries."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "diagnosis_codes": {"type": "array", "items": {"type": "string"}},
                            "principal_diagnosis": {"type": "string"},
                            "procedure_codes": {"type": "array", "items": {"type": "string"}},
                            "clinical_indicators": {"type": "array", "items": {"type": "string"}},
                            "physician": {"type": "string"},
                            "patient": {"type": "string"},
                            "encounter_number": {"type": "string"},
                        },
                        "required": ["diagnosis_codes", "principal_diagnosis", "procedure_codes"],
                    }
                },
            }
        },
        {
            "toolSpec": {
                "name": "calculate_reimbursement",
                "description": (
                    "Calculate estimated Medicare reimbursement using RVU-based fee schedule, "
                    "DRG payment for inpatient, or APC for outpatient. Applies GPCI geographic "
                    "adjustment and MPPR reduction."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "procedure_codes": {"type": "array", "items": {"type": "string"}},
                            "drg_code": {"type": "string"},
                            "encounter_type": {"type": "string", "enum": ["inpatient", "outpatient", "emergency"]},
                            "locality": {"type": "string", "description": "GPCI locality code."},
                            "modifiers": {
                                "type": "object",
                                "description": "Map of procedure code to list of modifiers.",
                            },
                        },
                        "required": ["procedure_codes"],
                    }
                },
            }
        },
    ]


# Dispatch map
TOOL_DISPATCH: dict[str, Any] = {
    "extract_diagnoses": extract_diagnoses,
    "extract_procedures": extract_procedures,
    "validate_code_pair": validate_code_pair,
    "assign_drg": assign_drg,
    "check_medical_necessity": check_medical_necessity,
    "suggest_modifiers": suggest_modifiers,
    "query_cdi": query_cdi,
    "calculate_reimbursement": calculate_reimbursement,
}


async def dispatch_tool(tool_name: str, tool_input: dict) -> dict:
    """Dispatch a tool call to the appropriate handler.

    Args:
        tool_name: The name of the tool to invoke.
        tool_input: The input parameters for the tool.

    Returns:
        The tool's output dictionary.

    Raises:
        ValueError: If the tool name is not recognized.
    """
    handler = TOOL_DISPATCH.get(tool_name)
    if handler is None:
        raise ValueError(f"Unknown tool: {tool_name}. Available tools: {list(TOOL_DISPATCH.keys())}")
    return await handler(**tool_input)
