"""
Prior Authorization Agent — Appeal Letter Generator
Generates evidence-based appeal letters when prior auth requests are denied.
Cites clinical evidence, peer-reviewed studies, and medical necessity arguments.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from auth.audit_trail import audit_trail
from integrations.auth_db import db
from models.schemas import (
    AppealLetter,
    AuthRequest,
    AuthStatus,
    ClinicalGuidelineSource,
    DenialReason,
    MedicalNecessityResult,
)


# -- Peer-Reviewed References ------------------------------------------------

PEER_REVIEWED_REFERENCES: dict[str, list[str]] = {
    "M17.0": [
        "Skou ST, et al. A Randomized Trial of Total Knee Replacement. N Engl J Med. 2015;373(17):1597-1606.",
        "Carr AJ, et al. Knee Replacement. Lancet. 2012;379(9823):1331-1340.",
        "American Academy of Orthopaedic Surgeons. Management of Osteoarthritis of the Knee (Non-Arthroplasty). Clinical Practice Guideline. 2021.",
        "Losina E, et al. Cost-effectiveness of Total Knee Arthroplasty. Arthritis Care Res. 2015;67(2):203-215.",
    ],
    "M17.11": [
        "Skou ST, et al. A Randomized Trial of Total Knee Replacement. N Engl J Med. 2015;373(17):1597-1606.",
        "Carr AJ, et al. Knee Replacement. Lancet. 2012;379(9823):1331-1340.",
    ],
    "C34.11": [
        "Reck M, et al. Pembrolizumab versus Chemotherapy for PD-L1-Positive Non-Small-Cell Lung Cancer. N Engl J Med. 2016;375(19):1823-1833.",
        "Gandhi L, et al. Pembrolizumab plus Chemotherapy in Metastatic NSCLC. N Engl J Med. 2018;378(22):2078-2092.",
        "Herbst RS, et al. Pembrolizumab versus docetaxel for previously treated NSCLC. Lancet. 2016;387:1540-1550.",
        "NCCN Clinical Practice Guidelines in Oncology: Non-Small Cell Lung Cancer. Version 5.2024.",
    ],
    "M51.16": [
        "Weinstein JN, et al. Surgical vs Nonoperative Treatment for Lumbar Disk Herniation: SPORT. JAMA. 2006;296(20):2441-2450.",
        "Atlas SJ, et al. Long-term Outcomes of Surgical and Nonsurgical Management of Lumbar Spinal Stenosis. Spine. 2005;30(8):936-943.",
        "North American Spine Society. Clinical Guidelines for Lumbar Disc Herniation with Radiculopathy. 2020.",
    ],
    "E11.65": [
        "Davies MJ, et al. Management of Hyperglycemia in Type 2 Diabetes: ADA/EASD Consensus Report. Diabetes Care. 2022;45(11):2753-2786.",
        "American Diabetes Association. Standards of Medical Care in Diabetes 2024. Diabetes Care. 2024;47(Suppl 1).",
        "Marso SP, et al. Liraglutide and Cardiovascular Outcomes in Type 2 Diabetes. N Engl J Med. 2016;375(4):311-322.",
    ],
    "M54.5": [
        "Chou R, et al. Diagnosis and Treatment of Low Back Pain: ACP Clinical Practice Guideline. Ann Intern Med. 2017;166(7):514-530.",
        "American College of Radiology. ACR Appropriateness Criteria: Low Back Pain. 2024.",
        "Jarvik JG, et al. Rapid MRI vs Radiographs for Patients With Low Back Pain. JAMA. 2003;289(21):2810-2818.",
    ],
}


DENIAL_REASON_ARGUMENTS: dict[DenialReason, str] = {
    DenialReason.NOT_MEDICALLY_NECESSARY: (
        "We respectfully disagree with the determination that the requested service is not medically necessary. "
        "As documented in the enclosed clinical evidence, the patient meets established medical necessity criteria "
        "per current clinical guidelines. The patient's condition has been thoroughly evaluated, and the requested "
        "service represents the appropriate standard of care."
    ),
    DenialReason.STEP_THERAPY_REQUIRED: (
        "The patient has completed the required step therapy protocol as documented in the enclosed medication history. "
        "Prior therapeutic interventions have been trialed and have either failed to provide adequate relief or "
        "resulted in documented adverse effects. Continuation of failed therapies would not be medically appropriate "
        "and would delay necessary care."
    ),
    DenialReason.QUANTITY_LIMIT_EXCEEDED: (
        "The requested quantity exceeds the standard plan limit; however, the patient's clinical condition requires "
        "the requested quantity as medically necessary. Clinical documentation supports that a lower quantity would "
        "be insufficient to achieve therapeutic benefit."
    ),
    DenialReason.MISSING_DOCUMENTATION: (
        "We are providing additional clinical documentation to support this request. The enclosed records include "
        "all required documentation as specified in the plan's prior authorization requirements."
    ),
    DenialReason.EXPERIMENTAL: (
        "The requested service is supported by robust peer-reviewed evidence and is endorsed by recognized clinical "
        "guidelines. Multiple major medical societies include this intervention in their treatment recommendations. "
        "This service represents established medical practice, not experimental treatment."
    ),
    DenialReason.FORMULARY_EXCLUSION: (
        "While the requested medication may not be on the plan formulary, it is medically necessary for this patient. "
        "Formulary alternatives have been trialed and documented as inadequate. Per state and federal parity laws, "
        "medically necessary treatments should not be denied solely based on formulary exclusion when alternatives "
        "have been exhausted."
    ),
}


class AppealGenerator:
    """Generates evidence-based appeal letters for denied prior auth requests."""

    def _build_patient_summary(self, auth_request: AuthRequest) -> str:
        """Build patient demographic and clinical summary."""
        patient = auth_request.patient
        parts = [
            f"Patient: {patient.first_name} {patient.last_name}",
            f"Date of Birth: {patient.date_of_birth.isoformat()}",
        ]
        if patient.gender:
            parts.append(f"Gender: {patient.gender}")
        if patient.mrn:
            parts.append(f"MRN: {patient.mrn}")
        parts.append(f"Member ID: {auth_request.coverage.member_id}")
        parts.append(f"Payer: {auth_request.coverage.payer_name}")

        if auth_request.diagnoses:
            dx_list = "; ".join(f"{d.icd10_code} - {d.description}" for d in auth_request.diagnoses)
            parts.append(f"Diagnoses: {dx_list}")

        if auth_request.procedures:
            proc_list = "; ".join(f"CPT {p.cpt_code} - {p.description}" for p in auth_request.procedures)
            parts.append(f"Requested Services: {proc_list}")

        return ". ".join(parts) + "."

    def _build_clinical_argument(
        self,
        auth_request: AuthRequest,
        denial_reasons: list[DenialReason],
    ) -> str:
        """Build the main clinical argument section."""
        sections = []

        for reason in denial_reasons:
            argument = DENIAL_REASON_ARGUMENTS.get(reason)
            if argument:
                sections.append(argument)

        # Add medical necessity evidence
        if auth_request.medical_necessity:
            mn = auth_request.medical_necessity
            if mn.criteria_met:
                met_text = "; ".join(mn.criteria_met)
                sections.append(
                    f"Clinical criteria met include: {met_text}. "
                    f"Medical necessity score: {mn.score}/100."
                )
            if mn.guideline_reference:
                sections.append(
                    f"This assessment is based on {mn.guideline_reference}."
                )

        # Add clinical evidence summaries
        if auth_request.clinical_evidence:
            sections.append("Supporting clinical documentation includes:")
            for ev in auth_request.clinical_evidence[:5]:
                sections.append(f"  - [{ev.evidence_type}] {ev.title}: {ev.content[:200]}")

        # Add medication history if step therapy is relevant
        if DenialReason.STEP_THERAPY_REQUIRED in denial_reasons:
            stopped_meds = [m for m in auth_request.medications if m.status == "stopped"]
            if stopped_meds:
                med_text = "; ".join(f"{m.name} (discontinued)" for m in stopped_meds)
                sections.append(f"Failed/discontinued medications: {med_text}.")

        return "\n\n".join(sections)

    def _get_peer_references(self, auth_request: AuthRequest) -> list[str]:
        """Retrieve peer-reviewed references for the patient's diagnoses."""
        refs = []
        for dx in auth_request.diagnoses:
            dx_refs = PEER_REVIEWED_REFERENCES.get(dx.icd10_code, [])
            for ref in dx_refs:
                if ref not in refs:
                    refs.append(ref)
        return refs

    def _build_full_letter(
        self,
        patient_summary: str,
        clinical_argument: str,
        references: list[str],
        auth_request: AuthRequest,
        appeal_number: int,
    ) -> str:
        """Assemble the full appeal letter."""
        payer = auth_request.coverage.payer_name
        ref_num = auth_request.payer_reference_number or "N/A"
        denial_text = ", ".join(r.value.replace("_", " ") for r in auth_request.denial_reasons)

        refs_section = ""
        if references:
            refs_list = "\n".join(f"  {i+1}. {r}" for i, r in enumerate(references))
            refs_section = f"""
PEER-REVIEWED REFERENCES:
{refs_list}"""

        letter = f"""APPEAL FOR PRIOR AUTHORIZATION DENIAL
Appeal Level: {'First' if appeal_number == 1 else 'Second' if appeal_number == 2 else f'Level {appeal_number}'}
Date: {datetime.utcnow().strftime('%B %d, %Y')}

TO: {payer}
    Utilization Management / Appeals Department

RE: Appeal of Prior Authorization Denial
    Reference Number: {ref_num}

PATIENT INFORMATION:
{patient_summary}

DENIAL REASON(S): {denial_text}

CLINICAL ARGUMENT:

{clinical_argument}

REQUESTED ACTION:
We respectfully request that {payer} reverse the denial of the prior authorization request
(Reference: {ref_num}) and approve the requested services as medically necessary. The enclosed
clinical documentation demonstrates that the patient meets all applicable medical necessity
criteria as defined by current clinical guidelines and evidence-based medicine.
{refs_section}

REGULATORY NOTICE:
This appeal is submitted pursuant to applicable state and federal regulations, including but
not limited to the Patient Protection and Affordable Care Act (ACA), Employee Retirement
Income Security Act (ERISA) where applicable, and relevant state insurance regulations
regarding appeals of adverse benefit determinations. The patient reserves all rights to
external review as provided by law.

Respectfully submitted,

_______________________________
Requesting Provider
NPI: {auth_request.requesting_provider_npi or 'On file'}
Contact: {auth_request.requesting_provider_name or 'Provider office'}

Enclosures:
- Clinical records and supporting documentation
- Peer-reviewed literature references
- Previous authorization request and denial letter"""

        return letter

    async def generate(
        self,
        auth_request_id: str,
        additional_evidence: Optional[str] = None,
        additional_clinical_notes: Optional[str] = None,
        analyst_id: str = "system",
    ) -> AppealLetter:
        """Generate a complete appeal letter for a denied auth request."""
        auth_req = await db.get_auth_request(auth_request_id)
        if auth_req is None:
            raise ValueError(f"Auth request '{auth_request_id}' not found.")

        if auth_req.status != AuthStatus.DENIED and auth_req.payer_decision != "denied":
            if auth_req.status != AuthStatus.APPEAL:
                raise ValueError(
                    f"Auth request '{auth_request_id}' has not been denied. "
                    f"Current status: {auth_req.status.value}"
                )

        # Increment appeal count
        appeal_number = auth_req.appeal_count + 1

        # Build letter components
        patient_summary = self._build_patient_summary(auth_req)
        clinical_argument = self._build_clinical_argument(auth_req, auth_req.denial_reasons)
        references = self._get_peer_references(auth_req)

        # Add any additional evidence/notes
        cited_evidence = [ev.title for ev in auth_req.clinical_evidence]
        if additional_evidence:
            clinical_argument += f"\n\nADDITIONAL EVIDENCE:\n{additional_evidence}"
            cited_evidence.append("Additional evidence provided with appeal")
        if additional_clinical_notes:
            clinical_argument += f"\n\nADDITIONAL CLINICAL NOTES:\n{additional_clinical_notes}"

        full_letter = self._build_full_letter(
            patient_summary, clinical_argument, references, auth_req, appeal_number
        )

        appeal = AppealLetter(
            auth_request_id=auth_request_id,
            appeal_number=appeal_number,
            denial_reasons=auth_req.denial_reasons,
            clinical_argument=clinical_argument,
            cited_evidence=cited_evidence,
            peer_reviewed_references=references,
            full_letter=full_letter,
        )

        await db.create_appeal(appeal)

        # Update auth request
        await db.update_auth_request(
            auth_request_id,
            status=AuthStatus.APPEAL,
            appeal_count=appeal_number,
        )

        # Audit trail
        await audit_trail.record(
            entity_type="appeal",
            entity_id=appeal.id,
            action="created",
            actor=analyst_id,
            new_state={
                "appeal_number": appeal_number,
                "auth_request_id": auth_request_id,
            },
            metadata={
                "denial_reasons": [r.value for r in auth_req.denial_reasons],
                "reference_count": len(references),
            },
        )

        return appeal


# Singleton instance
appeal_generator = AppealGenerator()
