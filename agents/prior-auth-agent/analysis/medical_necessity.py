"""
Prior Authorization Agent — Medical Necessity Determination
Evaluates whether a requested service meets medical necessity criteria using
diagnosis-procedure matching, clinical guidelines, and InterQual-style criteria.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from config import settings
from models.schemas import (
    AuthRequest,
    ClinicalEvidence,
    ClinicalGuidelineSource,
    Condition,
    MedicalNecessityResult,
    Medication,
    PayerRule,
    Procedure,
    ServiceType,
)


# -- Diagnosis-Procedure Mapping (InterQual-style) ---------------------------

DIAGNOSIS_PROCEDURE_MAP: dict[str, dict[str, Any]] = {
    # Knee osteoarthritis -> Total knee replacement
    "M17.0": {
        "valid_procedures": ["27447", "27446"],
        "service_types": ["procedure"],
        "guideline_source": "interqual",
        "guideline_ref": "InterQual Orthopedic: Knee Replacement 2024.1",
        "base_score": 70,
        "criteria": [
            {"name": "Radiographic severity KL Grade III-IV", "weight": 20},
            {"name": "Failed conservative therapy >= 3 months", "weight": 25},
            {"name": "Functional impairment documented", "weight": 20},
            {"name": "BMI optimization documented", "weight": 10},
            {"name": "Pain severity documented (VAS >= 7)", "weight": 15},
            {"name": "Age-appropriate candidacy", "weight": 10},
        ],
    },
    "M17.11": {
        "valid_procedures": ["27447", "27446"],
        "service_types": ["procedure"],
        "guideline_source": "interqual",
        "guideline_ref": "InterQual Orthopedic: Knee Replacement 2024.1",
        "base_score": 70,
        "criteria": [
            {"name": "Radiographic severity KL Grade III-IV", "weight": 20},
            {"name": "Failed conservative therapy >= 3 months", "weight": 25},
            {"name": "Functional impairment documented", "weight": 20},
            {"name": "BMI optimization documented", "weight": 10},
            {"name": "Pain severity documented (VAS >= 7)", "weight": 15},
            {"name": "Age-appropriate candidacy", "weight": 10},
        ],
    },
    # NSCLC -> Immunotherapy
    "C34.11": {
        "valid_procedures": ["96413", "96415"],
        "service_types": ["medication"],
        "guideline_source": "nccn",
        "guideline_ref": "NCCN NSCLC Guidelines v5.2024",
        "base_score": 75,
        "criteria": [
            {"name": "Histological confirmation of NSCLC", "weight": 25},
            {"name": "PD-L1 expression documented", "weight": 25},
            {"name": "ECOG performance status 0-1", "weight": 15},
            {"name": "No activating EGFR/ALK mutations", "weight": 15},
            {"name": "Staging workup complete", "weight": 10},
            {"name": "Appropriate line of therapy", "weight": 10},
        ],
    },
    # Lumbar disc herniation -> Spine surgery
    "M51.16": {
        "valid_procedures": ["63030", "63047", "22612", "22630"],
        "service_types": ["procedure"],
        "guideline_source": "mcg",
        "guideline_ref": "MCG Spine Surgery: Lumbar Disc Herniation 2024",
        "base_score": 60,
        "criteria": [
            {"name": "MRI/CT evidence correlating with symptoms", "weight": 25},
            {"name": "Failed conservative therapy >= 6 weeks", "weight": 25},
            {"name": "Progressive neurological deficit OR intractable pain", "weight": 20},
            {"name": "Surgical opinion with imaging correlation", "weight": 15},
            {"name": "EMG/nerve conduction study if indicated", "weight": 10},
            {"name": "Non-operative pain management attempted", "weight": 5},
        ],
    },
    # Type 2 Diabetes -> GLP-1 agonist
    "E11.65": {
        "valid_procedures": [],
        "service_types": ["medication"],
        "guideline_source": "ama",
        "guideline_ref": "ADA Standards of Medical Care in Diabetes 2024",
        "base_score": 65,
        "criteria": [
            {"name": "Confirmed T2DM diagnosis", "weight": 20},
            {"name": "HbA1c >= 7.0% on current regimen", "weight": 25},
            {"name": "Metformin tried and failed/intolerant", "weight": 20},
            {"name": "Step therapy compliance documented", "weight": 20},
            {"name": "Cardiovascular risk assessment", "weight": 10},
            {"name": "Recent lab work within 3 months", "weight": 5},
        ],
    },
    # Low back pain -> MRI
    "M54.5": {
        "valid_procedures": ["72148", "72149", "72158"],
        "service_types": ["imaging"],
        "guideline_source": "acr",
        "guideline_ref": "ACR Appropriateness Criteria: Low Back Pain 2024",
        "base_score": 55,
        "criteria": [
            {"name": "Symptoms persisting > 6 weeks", "weight": 25},
            {"name": "Red flag symptoms present OR conservative treatment failed", "weight": 25},
            {"name": "Neurological exam documented", "weight": 15},
            {"name": "No prior imaging within 6 months", "weight": 15},
            {"name": "Clinical suspicion of serious pathology", "weight": 10},
            {"name": "Functional limitation documented", "weight": 10},
        ],
    },
}


class MedicalNecessityEngine:
    """Determines medical necessity based on clinical guidelines and evidence."""

    def _calculate_criteria_score(
        self,
        dx_map: dict[str, Any],
        auth_request: AuthRequest,
    ) -> tuple[int, list[str], list[str]]:
        """Score how well the request meets clinical criteria.

        Uses heuristic matching based on available documentation, clinical notes,
        and medication/procedure history.
        """
        criteria_met: list[str] = []
        criteria_not_met: list[str] = []
        score = 0

        for criterion in dx_map.get("criteria", []):
            name = criterion["name"]
            weight = criterion["weight"]

            # Heuristic evaluation based on available evidence
            met = self._evaluate_criterion(name, auth_request)

            if met:
                criteria_met.append(name)
                score += weight
            else:
                criteria_not_met.append(name)

        return score, criteria_met, criteria_not_met

    def _evaluate_criterion(self, criterion_name: str, auth_request: AuthRequest) -> bool:
        """Heuristic evaluation of whether a criterion is met based on available data."""
        name_lower = criterion_name.lower()
        notes = (auth_request.clinical_notes or "").lower()
        evidence_text = " ".join(
            e.content.lower() for e in auth_request.clinical_evidence
        )
        combined = notes + " " + evidence_text

        # Radiographic / imaging evidence
        if "radiographic" in name_lower or "mri" in name_lower or "ct evidence" in name_lower:
            has_imaging = any(
                e.evidence_type in ("imaging_report", "lab_result")
                for e in auth_request.clinical_evidence
            )
            return has_imaging or "x-ray" in combined or "mri" in combined or "radiograph" in combined

        # Failed conservative therapy
        if "failed conservative" in name_lower or "conservative therapy" in name_lower:
            stopped_meds = [m for m in auth_request.medications if m.status == "stopped"]
            has_pt = any("therapy" in p.description.lower() or "pt" in p.description.lower()
                         for p in auth_request.procedures)
            return len(stopped_meds) >= 2 or has_pt or "conservative" in combined

        # Functional impairment
        if "functional impairment" in name_lower or "functional limitation" in name_lower:
            return "functional" in combined or "limitation" in combined or "unable" in combined

        # BMI
        if "bmi" in name_lower:
            return "bmi" in combined or "weight" in combined

        # Pain severity
        if "pain severity" in name_lower or "intractable pain" in name_lower:
            return "pain" in combined or "vas" in combined or "intractable" in combined

        # Age-appropriate
        if "age" in name_lower:
            return True  # Default to met

        # Histological / pathology confirmation
        if "histolog" in name_lower or "pathology" in name_lower:
            return any(e.evidence_type == "pathology" for e in auth_request.clinical_evidence) or "pathology" in combined

        # PD-L1 expression
        if "pd-l1" in name_lower:
            return "pd-l1" in combined or "pdl1" in combined

        # ECOG performance
        if "ecog" in name_lower:
            return "ecog" in combined

        # Mutation testing
        if "egfr" in name_lower or "alk" in name_lower:
            return "egfr" in combined or "alk" in combined or "mutation" in combined

        # Staging
        if "staging" in name_lower:
            return "stage" in combined or "staging" in combined

        # Lab work / HbA1c
        if "hba1c" in name_lower or "lab" in name_lower:
            return any(e.evidence_type == "lab_result" for e in auth_request.clinical_evidence) or "hba1c" in combined

        # Step therapy
        if "step therapy" in name_lower or "metformin" in name_lower:
            return len(auth_request.medications) >= 2

        # Neurological exam
        if "neurological" in name_lower:
            return "neurological" in combined or "neuro" in combined

        # Red flag symptoms
        if "red flag" in name_lower:
            return "red flag" in combined or "progressive" in combined or "cauda equina" in combined

        # Genetic counseling
        if "genetic counseling" in name_lower:
            return "genetic counseling" in combined or "counseling" in combined

        # Cardiovascular risk
        if "cardiovascular" in name_lower:
            return "cardiovascular" in combined or "cardiac" in combined

        # Default: met if clinical notes or evidence mention related terms
        search_terms = name_lower.split()
        return any(term in combined for term in search_terms if len(term) > 4)

    async def assess(
        self,
        auth_request: AuthRequest,
        payer_rule: Optional[PayerRule] = None,
    ) -> MedicalNecessityResult:
        """Assess medical necessity for a prior auth request."""
        best_score = 0
        best_criteria_met: list[str] = []
        best_criteria_not_met: list[str] = []
        best_source: Optional[ClinicalGuidelineSource] = None
        best_reference: Optional[str] = None

        # Check each diagnosis against known mappings
        for dx in auth_request.diagnoses:
            dx_map = DIAGNOSIS_PROCEDURE_MAP.get(dx.icd10_code)
            if dx_map is None:
                continue

            score, met, not_met = self._calculate_criteria_score(dx_map, auth_request)

            if score > best_score:
                best_score = score
                best_criteria_met = met
                best_criteria_not_met = not_met
                source_str = dx_map.get("guideline_source", "custom")
                best_source = ClinicalGuidelineSource(source_str)
                best_reference = dx_map.get("guideline_ref")

        # Incorporate payer rule criteria if available
        if payer_rule and payer_rule.medical_necessity_criteria:
            for criterion in payer_rule.medical_necessity_criteria:
                is_met = self._evaluate_criterion(criterion, auth_request)
                if is_met and criterion not in best_criteria_met:
                    best_criteria_met.append(criterion)
                    best_score = min(100, best_score + 5)
                elif not is_met and criterion not in best_criteria_not_met:
                    best_criteria_not_met.append(criterion)

        # Clamp score
        final_score = min(100, max(0, best_score))

        # Determine recommendation
        if final_score >= settings.auto_approve_score_threshold:
            recommendation = "approve"
        elif final_score <= settings.auto_deny_score_threshold:
            recommendation = "deny"
        elif len(best_criteria_not_met) > len(best_criteria_met):
            recommendation = "request_info"
        else:
            recommendation = "peer_review"

        # Build evidence summary
        evidence_summary = []
        for ev in auth_request.clinical_evidence:
            evidence_summary.append(f"[{ev.evidence_type}] {ev.title}: {ev.content[:150]}")

        # Build clinical rationale
        rationale_parts = []
        if best_criteria_met:
            rationale_parts.append(f"Criteria met ({len(best_criteria_met)}): {'; '.join(best_criteria_met)}")
        if best_criteria_not_met:
            rationale_parts.append(f"Criteria not met ({len(best_criteria_not_met)}): {'; '.join(best_criteria_not_met)}")
        rationale_parts.append(f"Medical necessity score: {final_score}/100. Recommendation: {recommendation}.")

        return MedicalNecessityResult(
            score=final_score,
            recommendation=recommendation,
            criteria_met=best_criteria_met,
            criteria_not_met=best_criteria_not_met,
            guideline_source=best_source,
            guideline_reference=best_reference,
            clinical_rationale=" ".join(rationale_parts),
            evidence_summary=evidence_summary,
        )


# Singleton instance
medical_necessity_engine = MedicalNecessityEngine()
