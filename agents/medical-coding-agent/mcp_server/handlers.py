"""Tool handlers mapping MCP tool calls to backend services."""

from __future__ import annotations

import sys
import os

# Add backend to Python path for service imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.tools.extract_diagnoses import extract_diagnoses
from app.tools.extract_procedures import extract_procedures
from app.tools.validate_code_pair import validate_code_pair
from app.tools.assign_drg import assign_drg
from app.tools.check_medical_necessity import check_medical_necessity
from app.tools.suggest_modifiers import suggest_modifiers
from app.tools.query_cdi import query_cdi
from app.tools.calculate_reimbursement import calculate_reimbursement

# Handler registry
TOOL_HANDLERS = {
    "extract_diagnoses": extract_diagnoses,
    "extract_procedures": extract_procedures,
    "validate_code_pair": validate_code_pair,
    "assign_drg": assign_drg,
    "check_medical_necessity": check_medical_necessity,
    "suggest_modifiers": suggest_modifiers,
    "query_cdi": query_cdi,
    "calculate_reimbursement": calculate_reimbursement,
}


def get_tool_list() -> list[dict]:
    """Return MCP tool definitions in the MCP protocol format."""
    return [
        {
            "name": "extract_diagnoses",
            "description": (
                "Extract ICD-10-CM diagnosis codes from clinical text. Parses the document, "
                "identifies diagnoses with laterality, severity, acuity, negation detection, "
                "and maps them to ICD-10-CM codes with confidence scores."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "clinical_text": {"type": "string", "description": "Raw clinical documentation text."},
                    "encounter_type": {
                        "type": "string", "enum": ["inpatient", "outpatient", "emergency"],
                        "description": "Type of clinical encounter.",
                    },
                },
                "required": ["clinical_text"],
            },
        },
        {
            "name": "extract_procedures",
            "description": (
                "Extract CPT/HCPCS procedure codes from clinical text. Identifies procedures, "
                "surgical approach, body part, and recommends E&M level."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "clinical_text": {"type": "string", "description": "Raw clinical documentation text."},
                    "encounter_type": {"type": "string", "enum": ["inpatient", "outpatient", "emergency"]},
                },
                "required": ["clinical_text"],
            },
        },
        {
            "name": "validate_code_pair",
            "description": "Check NCCI bundling edits and Excludes1 conflicts between two codes.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "code1": {"type": "string", "description": "First code."},
                    "code2": {"type": "string", "description": "Second code."},
                    "modifiers": {"type": "array", "items": {"type": "string"}, "description": "Modifiers on code2."},
                },
                "required": ["code1", "code2"],
            },
        },
        {
            "name": "assign_drg",
            "description": "Calculate MS-DRG from diagnosis and procedure codes for inpatient encounters.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "principal_diagnosis": {"type": "string"},
                    "secondary_diagnoses": {"type": "array", "items": {"type": "string"}},
                    "procedure_codes": {"type": "array", "items": {"type": "string"}},
                    "poa_indicators": {"type": "object"},
                },
                "required": ["principal_diagnosis", "secondary_diagnoses", "procedure_codes"],
            },
        },
        {
            "name": "check_medical_necessity",
            "description": "Verify LCD/NCD medical necessity for a procedure with linked diagnoses.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "procedure_code": {"type": "string"},
                    "diagnosis_codes": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["procedure_code", "diagnosis_codes"],
            },
        },
        {
            "name": "suggest_modifiers",
            "description": "Recommend appropriate CPT modifiers for a procedure based on clinical context.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "procedure_code": {"type": "string"},
                    "laterality": {"type": "string", "enum": ["left", "right", "bilateral", "unspecified"]},
                    "same_day_em": {"type": "boolean"},
                    "distinct_service": {"type": "boolean"},
                    "repeat_procedure": {"type": "boolean"},
                    "bilateral": {"type": "boolean"},
                    "professional_only": {"type": "boolean"},
                    "technical_only": {"type": "boolean"},
                },
                "required": ["procedure_code"],
            },
        },
        {
            "name": "query_cdi",
            "description": "Generate CDI queries for documentation specificity gaps and CC/MCC opportunities.",
            "inputSchema": {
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
            },
        },
        {
            "name": "calculate_reimbursement",
            "description": "Calculate estimated Medicare reimbursement using RVU fee schedule or DRG payment.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "procedure_codes": {"type": "array", "items": {"type": "string"}},
                    "drg_code": {"type": "string"},
                    "encounter_type": {"type": "string", "enum": ["inpatient", "outpatient", "emergency"]},
                    "locality": {"type": "string"},
                    "modifiers": {"type": "object"},
                },
                "required": ["procedure_codes"],
            },
        },
    ]
