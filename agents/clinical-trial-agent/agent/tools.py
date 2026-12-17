"""
Bedrock Converse API tool definitions and implementations.

Tools are defined in the ``toolSpec`` format required by the Bedrock Converse
API. Each tool has a specification (schema) and an async execution function.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from integrations.clinical_trials import ClinicalTrialsClient
from integrations.fhir_client import FHIRClient
from models.schemas import (
    CriterionScore,
    Match,
    MatchStatus,
    TrialPhase,
    TrialStatus,
)
from phi.anonymizer import PHIAnonymizer

logger = logging.getLogger(__name__)


# ── Tool specifications (Bedrock Converse toolSpec format) ──────────────

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "toolSpec": {
            "name": "search_patient_records",
            "description": (
                "Search the Electronic Health Record (FHIR R4) for a patient's "
                "clinical data including Condition, Medication, Observation, "
                "Procedure, and AllergyIntolerance resources. Returns de-identified "
                "patient data only."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "patient_token": {
                            "type": "string",
                            "description": "De-identified patient token (e.g. PT-abc123).",
                        },
                        "resource_types": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": (
                                "FHIR resource types to query. Options: Condition, "
                                "MedicationStatement, Observation, Procedure, AllergyIntolerance. "
                                "Defaults to all if not specified."
                            ),
                        },
                        "condition_code": {
                            "type": "string",
                            "description": "Optional SNOMED CT or ICD-10 code to filter conditions.",
                        },
                    },
                    "required": ["patient_token"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "search_clinical_trials",
            "description": (
                "Search ClinicalTrials.gov for open clinical trials matching "
                "the specified criteria. Returns trial details including "
                "eligibility criteria, phase, status, and locations."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "condition": {
                            "type": "string",
                            "description": "Medical condition to search for (e.g. 'breast cancer', 'type 2 diabetes').",
                        },
                        "intervention": {
                            "type": "string",
                            "description": "Intervention or drug name to search for.",
                        },
                        "status": {
                            "type": "string",
                            "description": "Trial status filter. Default: RECRUITING.",
                            "enum": [s.value for s in TrialStatus],
                        },
                        "location_state": {
                            "type": "string",
                            "description": "US state for location filtering.",
                        },
                        "phase": {
                            "type": "string",
                            "description": "Trial phase filter.",
                            "enum": [p.value for p in TrialPhase],
                        },
                        "max_results": {
                            "type": "integer",
                            "description": "Maximum number of results. Default: 10.",
                        },
                    },
                    "required": ["condition"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "assess_eligibility",
            "description": (
                "Perform a criterion-by-criterion eligibility assessment of "
                "a patient against a specific clinical trial's inclusion and "
                "exclusion criteria. Checks each criterion individually."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "patient_token": {
                            "type": "string",
                            "description": "De-identified patient token.",
                        },
                        "nct_id": {
                            "type": "string",
                            "description": "ClinicalTrials.gov NCT identifier.",
                        },
                        "patient_summary": {
                            "type": "object",
                            "description": "De-identified patient clinical summary.",
                        },
                        "eligibility_criteria": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "criterion_id": {"type": "string"},
                                    "category": {"type": "string"},
                                    "description": {"type": "string"},
                                },
                            },
                            "description": "List of eligibility criteria to check.",
                        },
                    },
                    "required": ["patient_token", "nct_id", "patient_summary", "eligibility_criteria"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "check_contraindications",
            "description": (
                "Check for drug interactions and condition conflicts between "
                "the patient's current medications/conditions and the trial's "
                "intervention. Returns a list of potential contraindications."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "patient_medications": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "code": {"type": "string"},
                                    "display": {"type": "string"},
                                },
                            },
                            "description": "Patient's current medications.",
                        },
                        "patient_conditions": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "code": {"type": "string"},
                                    "display": {"type": "string"},
                                },
                            },
                            "description": "Patient's active conditions.",
                        },
                        "patient_allergies": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "code": {"type": "string"},
                                    "display": {"type": "string"},
                                },
                            },
                            "description": "Patient's known allergies.",
                        },
                        "trial_interventions": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Trial interventions / drugs.",
                        },
                    },
                    "required": ["patient_medications", "patient_conditions", "trial_interventions"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "get_matching_score",
            "description": (
                "Calculate a weighted eligibility score for a patient-trial "
                "pair. Returns an overall score (0-1) with per-criterion "
                "breakdown showing which criteria contributed to the score."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "inclusion_results": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "criterion_id": {"type": "string"},
                                    "criterion_text": {"type": "string"},
                                    "met": {"type": ["boolean", "null"]},
                                    "confidence": {"type": "number"},
                                    "evidence": {"type": "string"},
                                },
                            },
                            "description": "Results from inclusion criteria assessment.",
                        },
                        "exclusion_results": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "criterion_id": {"type": "string"},
                                    "criterion_text": {"type": "string"},
                                    "met": {"type": ["boolean", "null"]},
                                    "confidence": {"type": "number"},
                                    "evidence": {"type": "string"},
                                },
                            },
                            "description": "Results from exclusion criteria assessment.",
                        },
                        "contraindications": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of identified contraindications.",
                        },
                    },
                    "required": ["inclusion_results", "exclusion_results"],
                },
            },
        },
    },
    {
        "toolSpec": {
            "name": "request_irb_review",
            "description": (
                "Submit a patient-trial match for Institutional Review Board "
                "(IRB) committee review. This should only be called for matches "
                "with sufficiently high scores that warrant formal review."
            ),
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {
                        "patient_token": {
                            "type": "string",
                            "description": "De-identified patient token.",
                        },
                        "nct_id": {
                            "type": "string",
                            "description": "ClinicalTrials.gov NCT identifier.",
                        },
                        "match_score": {
                            "type": "number",
                            "description": "Overall match score (0-1).",
                        },
                        "justification": {
                            "type": "string",
                            "description": "Clinical justification for why this match warrants IRB review.",
                        },
                        "inclusion_summary": {
                            "type": "string",
                            "description": "Summary of inclusion criteria assessment.",
                        },
                        "exclusion_summary": {
                            "type": "string",
                            "description": "Summary of exclusion criteria assessment.",
                        },
                    },
                    "required": ["patient_token", "nct_id", "match_score", "justification"],
                },
            },
        },
    },
]


# ── Tool execution functions ────────────────────────────────────────────

class ToolExecutor:
    """
    Executes agent tool calls against real backends (FHIR, ClinicalTrials.gov).
    All outputs are de-identified before returning to the agent.
    """

    def __init__(
        self,
        fhir_client: FHIRClient,
        trials_client: ClinicalTrialsClient,
        anonymizer: PHIAnonymizer,
    ) -> None:
        self._fhir = fhir_client
        self._trials = trials_client
        self._anonymizer = anonymizer
        self._handlers: dict[str, Any] = {
            "search_patient_records": self._search_patient_records,
            "search_clinical_trials": self._search_clinical_trials,
            "assess_eligibility": self._assess_eligibility,
            "check_contraindications": self._check_contraindications,
            "get_matching_score": self._get_matching_score,
            "request_irb_review": self._request_irb_review,
        }

    async def execute(self, tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
        """Execute a tool call and return the result."""
        handler = self._handlers.get(tool_name)
        if not handler:
            return {"error": f"Unknown tool: {tool_name}"}

        try:
            result = await handler(tool_input)
            return result
        except Exception as exc:
            logger.exception("Tool execution error: %s", tool_name)
            return {"error": f"Tool execution failed: {str(exc)}"}

    # ── Tool implementations ────────────────────────────────────────────

    async def _search_patient_records(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """Search FHIR for patient clinical data, return de-identified."""
        patient_token = input_data["patient_token"]

        # Resolve the real patient ID internally.
        real_patient_id = await self._anonymizer.resolve_patient_token(patient_token)
        if not real_patient_id:
            return {"error": "Patient token could not be resolved. Ensure the patient exists."}

        # Fetch clinical summary from FHIR.
        summary = await self._fhir.get_patient_clinical_summary(real_patient_id)

        # De-identify the entire summary before returning to agent.
        safe_summary = await self._anonymizer.de_identify_record(summary)

        # Replace real patient ID with token.
        safe_summary["patient_token"] = patient_token
        safe_summary.pop("patient_id", None)
        safe_summary.pop("name", None)
        safe_summary.pop("city", None)
        safe_summary.pop("postal_code", None)

        # Cap age at 89.
        if safe_summary.get("age") is not None:
            safe_summary["age"] = await self._anonymizer.cap_age(safe_summary["age"])

        # Filter to requested resource types if specified.
        requested_types = input_data.get("resource_types")
        if requested_types:
            type_map = {
                "Condition": "conditions",
                "MedicationStatement": "medications",
                "Observation": "observations",
                "Procedure": "procedures",
                "AllergyIntolerance": "allergies",
            }
            for fhir_type, key in type_map.items():
                if fhir_type not in requested_types:
                    safe_summary.pop(key, None)

        return safe_summary

    async def _search_clinical_trials(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """Search ClinicalTrials.gov for matching trials."""
        condition = input_data.get("condition")
        intervention = input_data.get("intervention")
        status_str = input_data.get("status", "RECRUITING")
        location_state = input_data.get("location_state")
        phase_str = input_data.get("phase")
        max_results = input_data.get("max_results", 10)

        status = TrialStatus(status_str) if status_str else None
        phase = None
        if phase_str:
            try:
                phase = TrialPhase(phase_str)
            except ValueError:
                pass

        trials, total_count, next_token = await self._trials.search_studies(
            condition=condition,
            intervention=intervention,
            status=status,
            location_state=location_state,
            phase=phase,
            page_size=max_results,
        )

        return {
            "trials": [t.model_dump(mode="json") for t in trials],
            "total_count": total_count,
            "next_page_token": next_token,
        }

    async def _assess_eligibility(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """
        Assess eligibility criterion by criterion.

        This performs a structured check of each criterion against the
        patient's clinical data. The actual clinical reasoning is done
        by the LLM — this tool provides the data framework.
        """
        patient_summary = input_data["patient_summary"]
        criteria = input_data["eligibility_criteria"]

        inclusion_results: list[dict[str, Any]] = []
        exclusion_results: list[dict[str, Any]] = []

        for criterion in criteria:
            category = criterion.get("category", "inclusion")
            description = criterion.get("description", "")
            criterion_id = criterion.get("criterion_id", "")

            # Build evidence from patient data.
            evidence = self._find_evidence(patient_summary, description)

            result = {
                "criterion_id": criterion_id,
                "criterion_text": description,
                "met": None,  # Agent will determine this
                "confidence": 0.0,
                "evidence": evidence,
                "notes": "Requires agent clinical reasoning to determine.",
            }

            if category == "inclusion":
                inclusion_results.append(result)
            else:
                exclusion_results.append(result)

        return {
            "patient_token": input_data["patient_token"],
            "nct_id": input_data["nct_id"],
            "inclusion_results": inclusion_results,
            "exclusion_results": exclusion_results,
            "assessment_note": (
                "Criteria have been structured with available evidence. "
                "Clinical determination of met/not-met status requires "
                "review of the evidence against each criterion."
            ),
        }

    async def _check_contraindications(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """Check for drug interactions and condition conflicts."""
        medications = input_data.get("patient_medications", [])
        conditions = input_data.get("patient_conditions", [])
        allergies = input_data.get("patient_allergies", [])
        interventions = input_data.get("trial_interventions", [])

        contraindications: list[dict[str, str]] = []
        warnings: list[str] = []

        # Check allergies against trial interventions.
        for allergy in allergies:
            allergy_name = allergy.get("display", "").lower()
            for intervention in interventions:
                if allergy_name and allergy_name in intervention.lower():
                    contraindications.append({
                        "type": "allergy",
                        "severity": "high",
                        "description": (
                            f"Patient has documented allergy to '{allergy.get('display')}' "
                            f"which may conflict with trial intervention '{intervention}'."
                        ),
                    })

        # Check for common drug class interactions.
        med_names = [m.get("display", "").lower() for m in medications]
        for intervention in interventions:
            intervention_lower = intervention.lower()

            # Immunosuppressants + immunotherapy conflict.
            immunosuppressants = ["methotrexate", "azathioprine", "cyclosporine", "tacrolimus", "mycophenolate"]
            immunotherapies = ["pembrolizumab", "nivolumab", "atezolizumab", "ipilimumab", "durvalumab"]

            if any(ims in intervention_lower for ims in immunotherapies):
                for med in med_names:
                    if any(imsup in med for imsup in immunosuppressants):
                        contraindications.append({
                            "type": "drug_interaction",
                            "severity": "high",
                            "description": (
                                f"Patient is on immunosuppressant which may conflict "
                                f"with immunotherapy trial intervention '{intervention}'."
                            ),
                        })

            # Anticoagulants + surgery trials.
            anticoagulants = ["warfarin", "heparin", "enoxaparin", "apixaban", "rivaroxaban"]
            if "surgery" in intervention_lower or "surgical" in intervention_lower:
                for med in med_names:
                    if any(ac in med for ac in anticoagulants):
                        warnings.append(
                            f"Patient is on anticoagulant which may require "
                            f"management before surgical intervention '{intervention}'."
                        )

        # Check condition conflicts.
        condition_names = [c.get("display", "").lower() for c in conditions]
        for condition_name in condition_names:
            # Severe liver/kidney disease with hepatotoxic/nephrotoxic drugs.
            if "liver failure" in condition_name or "hepatic failure" in condition_name:
                warnings.append(
                    "Patient has liver failure — trial interventions must be "
                    "evaluated for hepatotoxicity."
                )
            if "renal failure" in condition_name or "kidney failure" in condition_name:
                warnings.append(
                    "Patient has renal failure — trial interventions must be "
                    "evaluated for nephrotoxicity and dosing adjustments."
                )

        return {
            "contraindications": contraindications,
            "warnings": warnings,
            "recommendation": (
                "STOP — contraindications found. Clinician review required."
                if contraindications
                else "No major contraindications identified. Proceed with eligibility assessment."
            ),
        }

    async def _get_matching_score(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """Calculate a weighted eligibility score."""
        inclusion_results = input_data.get("inclusion_results", [])
        exclusion_results = input_data.get("exclusion_results", [])
        contraindications = input_data.get("contraindications", [])

        # Scoring weights.
        INCLUSION_WEIGHT = 0.6
        EXCLUSION_WEIGHT = 0.3
        CONTRAINDICATION_WEIGHT = 0.1

        # Inclusion score: proportion of criteria met (weighted by confidence).
        inclusion_score = 0.0
        if inclusion_results:
            met_scores = []
            for r in inclusion_results:
                if r.get("met") is True:
                    met_scores.append(r.get("confidence", 0.5))
                elif r.get("met") is False:
                    met_scores.append(0.0)
                else:  # None / unknown
                    met_scores.append(0.25)  # Partial credit for unknown
            inclusion_score = sum(met_scores) / len(met_scores) if met_scores else 0.0

        # Exclusion score: proportion of criteria that are clear (not triggered).
        exclusion_score = 0.0
        if exclusion_results:
            clear_scores = []
            for r in exclusion_results:
                if r.get("met") is False:  # Exclusion criterion NOT met = good
                    clear_scores.append(r.get("confidence", 0.5))
                elif r.get("met") is True:  # Exclusion criterion met = disqualifying
                    clear_scores.append(0.0)
                else:
                    clear_scores.append(0.25)
            exclusion_score = sum(clear_scores) / len(clear_scores) if clear_scores else 1.0
        else:
            exclusion_score = 1.0  # No exclusion criteria = full score

        # Contraindication penalty.
        contra_score = 1.0
        if contraindications:
            high_severity = sum(
                1 for c in contraindications
                if isinstance(c, dict) and c.get("severity") == "high"
            )
            if high_severity > 0:
                contra_score = 0.0  # Any high-severity contraindication = zero
            else:
                contra_score = max(0.0, 1.0 - (len(contraindications) * 0.3))

        # Weighted overall score.
        overall = (
            inclusion_score * INCLUSION_WEIGHT
            + exclusion_score * EXCLUSION_WEIGHT
            + contra_score * CONTRAINDICATION_WEIGHT
        )

        # Determine status.
        if overall >= 0.7 and contra_score > 0:
            status = "potential_match"
        elif overall >= 0.4:
            status = "review_required"
        else:
            status = "no_match"

        return {
            "overall_score": round(overall, 3),
            "inclusion_score": round(inclusion_score, 3),
            "exclusion_score": round(exclusion_score, 3),
            "contraindication_score": round(contra_score, 3),
            "status": status,
            "score_breakdown": {
                "inclusion_weight": INCLUSION_WEIGHT,
                "exclusion_weight": EXCLUSION_WEIGHT,
                "contraindication_weight": CONTRAINDICATION_WEIGHT,
            },
            "recommendation": (
                "This match assessment is for clinician review only and does "
                "not constitute an enrollment recommendation."
            ),
        }

    async def _request_irb_review(self, input_data: dict[str, Any]) -> dict[str, Any]:
        """Submit match for IRB review."""
        patient_token = input_data["patient_token"]
        nct_id = input_data["nct_id"]
        match_score = input_data.get("match_score", 0.0)
        justification = input_data.get("justification", "")

        if match_score < 0.5:
            return {
                "submitted": False,
                "reason": (
                    "Match score is below the minimum threshold (0.5) for "
                    "IRB submission. Consider reviewing eligibility assessment."
                ),
            }

        import uuid

        submission_id = str(uuid.uuid4())

        return {
            "submitted": True,
            "submission_id": submission_id,
            "patient_token": patient_token,
            "nct_id": nct_id,
            "match_score": match_score,
            "status": "pending",
            "message": (
                f"IRB review request submitted (ID: {submission_id}). "
                f"The IRB committee will review this match. "
                f"No enrollment action should be taken until IRB approval."
            ),
        }

    # ── Helpers ─────────────────────────────────────────────────────────

    @staticmethod
    def _find_evidence(patient_summary: dict[str, Any], criterion_text: str) -> str:
        """
        Find relevant evidence in the patient summary for a given criterion.
        Returns a text summary of relevant clinical data points.
        """
        evidence_parts: list[str] = []
        criterion_lower = criterion_text.lower()

        # Check conditions.
        for condition in patient_summary.get("conditions", []):
            if any(
                term in criterion_lower
                for term in [
                    condition.get("display", "").lower(),
                    condition.get("code", "").lower(),
                ]
            ):
                evidence_parts.append(
                    f"Condition: {condition.get('display')} "
                    f"(code: {condition.get('code')}, status: {condition.get('clinical_status')})"
                )

        # Check medications.
        for med in patient_summary.get("medications", []):
            if any(
                term in criterion_lower
                for term in [
                    med.get("display", "").lower(),
                    med.get("code", "").lower(),
                ]
            ):
                evidence_parts.append(
                    f"Medication: {med.get('display')} "
                    f"(status: {med.get('status')}, dosage: {med.get('dosage', 'N/A')})"
                )

        # Check observations (lab values).
        for obs in patient_summary.get("observations", []):
            if any(
                term in criterion_lower
                for term in [
                    obs.get("display", "").lower(),
                    obs.get("code", "").lower(),
                ]
            ):
                evidence_parts.append(
                    f"Observation: {obs.get('display')} = "
                    f"{obs.get('value', 'N/A')} {obs.get('unit', '')}"
                )

        # Check age.
        age = patient_summary.get("age")
        if age is not None and ("age" in criterion_lower or "years" in criterion_lower):
            evidence_parts.append(f"Patient age: {age}")

        # Check gender.
        gender = patient_summary.get("gender")
        if gender and ("gender" in criterion_lower or "sex" in criterion_lower or "male" in criterion_lower or "female" in criterion_lower):
            evidence_parts.append(f"Patient gender: {gender}")

        if not evidence_parts:
            return "No directly matching evidence found in patient records."

        return "; ".join(evidence_parts)
