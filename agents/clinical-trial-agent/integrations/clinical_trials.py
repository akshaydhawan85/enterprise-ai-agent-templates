"""
ClinicalTrials.gov API v2 client.

Uses the real v2 endpoint: https://clinicaltrials.gov/api/v2/studies

API documentation: https://clinicaltrials.gov/data-api/api

Supports searching by condition, intervention, status, location, and phase.
Parses study protocol, eligibility criteria, contacts, and locations.
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlencode

import httpx

from config import get_settings
from models.schemas import (
    EligibilityCriteria,
    Trial,
    TrialContact,
    TrialLocation,
    TrialPhase,
    TrialStatus,
)

logger = logging.getLogger(__name__)

# ClinicalTrials.gov API v2 status values
_STATUS_MAP: dict[str, TrialStatus] = {
    "NOT_YET_RECRUITING": TrialStatus.NOT_YET_RECRUITING,
    "RECRUITING": TrialStatus.RECRUITING,
    "ENROLLING_BY_INVITATION": TrialStatus.ENROLLING_BY_INVITATION,
    "ACTIVE_NOT_RECRUITING": TrialStatus.ACTIVE_NOT_RECRUITING,
    "COMPLETED": TrialStatus.COMPLETED,
    "SUSPENDED": TrialStatus.SUSPENDED,
    "TERMINATED": TrialStatus.TERMINATED,
    "WITHDRAWN": TrialStatus.WITHDRAWN,
}

# Phase mapping
_PHASE_MAP: dict[str, TrialPhase] = {
    "EARLY_PHASE1": TrialPhase.EARLY_PHASE_1,
    "PHASE1": TrialPhase.PHASE_1,
    "PHASE2": TrialPhase.PHASE_2,
    "PHASE3": TrialPhase.PHASE_3,
    "PHASE4": TrialPhase.PHASE_4,
    "NA": TrialPhase.NOT_APPLICABLE,
}


class ClinicalTrialsError(Exception):
    """Raised when the ClinicalTrials.gov API returns an error."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"ClinicalTrials.gov API error {status_code}: {detail}")


class ClinicalTrialsClient:
    """
    Async client for the ClinicalTrials.gov API v2.

    Endpoint format:
        GET https://clinicaltrials.gov/api/v2/studies
            ?query.cond={condition}
            &query.intr={intervention}
            &filter.overallStatus={status}
            &filter.geo={location}
            &filter.phase={phase}
            &pageSize={pageSize}
            &pageToken={pageToken}
            &fields=NCTId,BriefTitle,BriefSummary,...
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._base_url = settings.CLINICAL_TRIALS_API_URL
        self._timeout = settings.CLINICAL_TRIALS_TIMEOUT_SECONDS
        self._page_size = settings.CLINICAL_TRIALS_DEFAULT_PAGE_SIZE
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self._timeout),
                headers={"Accept": "application/json"},
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # ── Search studies ──────────────────────────────────────────────────

    async def search_studies(
        self,
        condition: str | None = None,
        intervention: str | None = None,
        status: TrialStatus | None = TrialStatus.RECRUITING,
        location_state: str | None = None,
        phase: TrialPhase | None = None,
        page_size: int | None = None,
        page_token: str | None = None,
        term: str | None = None,
    ) -> tuple[list[Trial], int | None, str | None]:
        """
        Search ClinicalTrials.gov for studies matching the given criteria.

        Returns:
            Tuple of (list of Trial objects, total count, next page token).
        """
        client = await self._get_client()
        params: dict[str, Any] = {
            "format": "json",
            "pageSize": page_size or self._page_size,
        }

        # Condition search (e.g. "breast cancer", "type 2 diabetes")
        if condition:
            params["query.cond"] = condition

        # Intervention search (e.g. "pembrolizumab", "radiation therapy")
        if intervention:
            params["query.intr"] = intervention

        # Free text term
        if term:
            params["query.term"] = term

        # Status filter
        if status:
            params["filter.overallStatus"] = status.value

        # Phase filter
        if phase:
            # Reverse lookup the API phase key.
            api_phase = next(
                (k for k, v in _PHASE_MAP.items() if v == phase),
                None,
            )
            if api_phase:
                params["filter.phase"] = api_phase

        # Geographic filter (US state)
        if location_state:
            params["filter.geo"] = f"distance(0,0,{location_state})"
            # Note: ClinicalTrials.gov v2 uses more complex geo filtering;
            # for state-level filtering we use the location search parameter.
            del params["filter.geo"]
            params["query.locn"] = location_state

        if page_token:
            params["pageToken"] = page_token

        # Request specific fields for efficiency.
        params["fields"] = ",".join([
            "NCTId",
            "BriefTitle",
            "OfficialTitle",
            "BriefSummary",
            "DetailedDescription",
            "OverallStatus",
            "Phase",
            "Condition",
            "InterventionName",
            "EligibilityCriteria",
            "MinimumAge",
            "MaximumAge",
            "Gender",
            "LeadSponsorName",
            "CentralContactName",
            "CentralContactPhone",
            "CentralContactEMail",
            "LocationFacility",
            "LocationCity",
            "LocationState",
            "LocationCountry",
            "LocationStatus",
            "StartDate",
            "PrimaryCompletionDate",
            "EnrollmentCount",
        ])

        logger.debug("ClinicalTrials.gov search: %s", urlencode(params, doseq=True))

        response = await client.get(self._base_url, params=params)

        if response.status_code != 200:
            raise ClinicalTrialsError(response.status_code, response.text[:500])

        data = response.json()
        studies = data.get("studies", [])
        total_count = data.get("totalCount")
        next_page_token = data.get("nextPageToken")

        trials = [self._parse_study(study) for study in studies]
        return trials, total_count, next_page_token

    # ── Get single study ────────────────────────────────────────────────

    async def get_study(self, nct_id: str) -> Trial:
        """Fetch a single study by NCT ID."""
        client = await self._get_client()
        url = f"{self._base_url}/{nct_id}"
        response = await client.get(url, params={"format": "json"})

        if response.status_code != 200:
            raise ClinicalTrialsError(response.status_code, response.text[:500])

        return self._parse_study(response.json())

    # ── Parsing ─────────────────────────────────────────────────────────

    def _parse_study(self, study: dict[str, Any]) -> Trial:
        """Parse a ClinicalTrials.gov v2 study response into a Trial model."""
        protocol = study.get("protocolSection", {})
        id_module = protocol.get("identificationModule", {})
        status_module = protocol.get("statusModule", {})
        description_module = protocol.get("descriptionModule", {})
        design_module = protocol.get("designModule", {})
        eligibility_module = protocol.get("eligibilityModule", {})
        contacts_module = protocol.get("contactsLocationsModule", {})
        sponsor_module = protocol.get("sponsorCollaboratorsModule", {})
        arms_module = protocol.get("armsInterventionsModule", {})
        conditions_module = protocol.get("conditionsModule", {})

        nct_id = id_module.get("nctId", "UNKNOWN")

        # Status
        overall_status_str = status_module.get("overallStatus", "")
        trial_status = _STATUS_MAP.get(overall_status_str, TrialStatus.RECRUITING)

        # Phase
        phases = design_module.get("phases", [])
        trial_phase: TrialPhase | None = None
        if phases:
            trial_phase = _PHASE_MAP.get(phases[0])

        # Conditions
        conditions = conditions_module.get("conditions", [])

        # Interventions
        interventions_list = arms_module.get("interventions", [])
        interventions = [
            i.get("name", "Unknown")
            for i in interventions_list
        ]

        # Eligibility criteria — parse the text block into structured criteria
        eligibility_text = eligibility_module.get("eligibilityCriteria", "")
        eligibility_criteria = self._parse_eligibility_criteria(eligibility_text)

        # Contacts
        central_contacts = contacts_module.get("centralContacts", [])
        contacts = [
            TrialContact(
                name=c.get("name"),
                role=c.get("role"),
                phone=c.get("phone"),
                email=c.get("email"),
            )
            for c in central_contacts
        ]

        # Locations
        locations_raw = contacts_module.get("locations", [])
        locations = [
            TrialLocation(
                facility=loc.get("facility"),
                city=loc.get("city"),
                state=loc.get("state"),
                country=loc.get("country"),
                status=loc.get("status"),
            )
            for loc in locations_raw
        ]

        # Sponsor
        lead_sponsor = sponsor_module.get("leadSponsor", {})
        sponsor_name = lead_sponsor.get("name")

        # Dates
        start_date_struct = status_module.get("startDateStruct", {})
        completion_date_struct = status_module.get("primaryCompletionDateStruct", {})

        # Enrollment
        enrollment_info = design_module.get("enrollmentInfo", {})

        return Trial(
            nct_id=nct_id,
            title=id_module.get("briefTitle", id_module.get("officialTitle", "Untitled")),
            brief_summary=description_module.get("briefSummary"),
            detailed_description=description_module.get("detailedDescription"),
            phase=trial_phase,
            status=trial_status,
            conditions=conditions,
            interventions=interventions,
            eligibility_criteria=eligibility_criteria,
            eligibility_criteria_text=eligibility_text,
            sponsor=sponsor_name,
            contacts=contacts,
            locations=locations,
            start_date=start_date_struct.get("date"),
            completion_date=completion_date_struct.get("date"),
            enrollment=enrollment_info.get("count"),
            url=f"https://clinicaltrials.gov/study/{nct_id}",
        )

    @staticmethod
    def _parse_eligibility_criteria(text: str) -> list[EligibilityCriteria]:
        """
        Parse the eligibility criteria text block into structured criteria.

        The text typically has sections:
            Inclusion Criteria:
            - criterion 1
            - criterion 2
            Exclusion Criteria:
            - criterion 1
        """
        criteria: list[EligibilityCriteria] = []
        if not text:
            return criteria

        current_category = "inclusion"
        lines = text.strip().split("\n")

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            lower = stripped.lower()
            if "inclusion criteria" in lower:
                current_category = "inclusion"
                continue
            if "exclusion criteria" in lower:
                current_category = "exclusion"
                continue

            # Strip leading bullet markers
            if stripped.startswith(("-", "*", "\u2022")):
                stripped = stripped[1:].strip()
            if not stripped:
                continue

            # Skip section headers that aren't actual criteria.
            if stripped.endswith(":") and len(stripped) < 40:
                continue

            criteria.append(
                EligibilityCriteria(
                    category=current_category,
                    description=stripped,
                )
            )

        return criteria
