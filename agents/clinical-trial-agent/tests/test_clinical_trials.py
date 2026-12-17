"""
Tests for integrations/clinical_trials.py — ClinicalTrials.gov API v2 client.

Covers:
- Study search with various filter combinations
- Single study fetch
- Response parsing (protocol, eligibility, locations, sponsor)
- Eligibility criteria parsing (inclusion/exclusion sections)
- Status and phase mapping
- Pagination (nextPageToken)
- HTTP error handling
- Empty results
- Edge cases in parsing (missing fields, empty criteria text)
"""

from __future__ import annotations

import pytest
import respx
from httpx import Response

from integrations.clinical_trials import (
    ClinicalTrialsClient,
    ClinicalTrialsError,
    _PHASE_MAP,
    _STATUS_MAP,
)
from models.schemas import TrialPhase, TrialStatus
from tests.conftest import SAMPLE_CT_GOV_RESPONSE

CT_BASE = "https://clinicaltrials.gov/api/v2/studies"


@pytest.fixture
def ct_client() -> ClinicalTrialsClient:
    return ClinicalTrialsClient()


# ---------------------------------------------------------------------------
# Search studies
# ---------------------------------------------------------------------------

class TestSearchStudies:
    async def test_search_by_condition(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, total, next_token = await ct_client.search_studies(condition="breast cancer")
        assert len(trials) == 1
        assert trials[0].nct_id == "NCT00001234"
        assert total == 1

    async def test_search_by_intervention(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, total, _ = await ct_client.search_studies(
            condition="cancer", intervention="pembrolizumab"
        )
        assert len(trials) >= 1

    async def test_search_with_status_filter(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, _, _ = await ct_client.search_studies(
            condition="cancer", status=TrialStatus.RECRUITING
        )
        assert all(t.status == TrialStatus.RECRUITING for t in trials)

    async def test_search_with_phase_filter(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, _, _ = await ct_client.search_studies(
            condition="cancer", phase=TrialPhase.PHASE_3
        )
        assert len(trials) >= 1

    async def test_search_with_location(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, _, _ = await ct_client.search_studies(
            condition="cancer", location_state="Massachusetts"
        )
        assert len(trials) >= 1

    async def test_search_with_max_results(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, _, _ = await ct_client.search_studies(
            condition="cancer", page_size=5
        )
        assert len(trials) <= 5

    async def test_search_with_page_token(self, ct_client: ClinicalTrialsClient):
        with respx.mock:
            respx.get(CT_BASE).mock(
                return_value=Response(200, json={
                    "studies": [],
                    "totalCount": 100,
                    "nextPageToken": "token-page-3",
                })
            )
            trials, total, next_token = await ct_client.search_studies(
                condition="cancer", page_token="token-page-2"
            )
            assert total == 100
            assert next_token == "token-page-3"
        await ct_client.close()

    async def test_search_empty_results(self, ct_client: ClinicalTrialsClient):
        with respx.mock:
            respx.get(CT_BASE).mock(
                return_value=Response(200, json={
                    "studies": [],
                    "totalCount": 0,
                })
            )
            trials, total, next_token = await ct_client.search_studies(condition="raredisease12345")
            assert trials == []
            assert total == 0
            assert next_token is None
        await ct_client.close()


# ---------------------------------------------------------------------------
# Single study fetch
# ---------------------------------------------------------------------------

class TestGetStudy:
    async def test_get_study_by_nct_id(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trial = await ct_client.get_study("NCT00001234")
        assert trial.nct_id == "NCT00001234"
        assert trial.title == "Phase 3 Study of Pembrolizumab in Breast Cancer"

    async def test_get_study_not_found(self, ct_client: ClinicalTrialsClient):
        with respx.mock:
            respx.get(f"{CT_BASE}/NCT99999999").mock(
                return_value=Response(404, text="Not Found")
            )
            with pytest.raises(ClinicalTrialsError) as exc_info:
                await ct_client.get_study("NCT99999999")
            assert exc_info.value.status_code == 404
        await ct_client.close()


# ---------------------------------------------------------------------------
# Response parsing
# ---------------------------------------------------------------------------

class TestStudyParsing:
    async def test_parse_trial_fields(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, _, _ = await ct_client.search_studies(condition="cancer")
        trial = trials[0]
        assert trial.phase == TrialPhase.PHASE_3
        assert trial.status == TrialStatus.RECRUITING
        assert "Breast Cancer" in trial.conditions
        assert "Pembrolizumab" in trial.interventions
        assert trial.sponsor == "National Cancer Institute"
        assert trial.enrollment == 500
        assert trial.start_date == "2024-01"

    async def test_parse_contacts(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, _, _ = await ct_client.search_studies(condition="cancer")
        trial = trials[0]
        assert len(trial.contacts) == 1
        assert trial.contacts[0].name == "Dr. Contact"
        assert trial.contacts[0].email == "pi@nci.nih.gov"

    async def test_parse_locations(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, _, _ = await ct_client.search_studies(condition="cancer")
        trial = trials[0]
        assert len(trial.locations) == 1
        assert trial.locations[0].state == "MA"
        assert trial.locations[0].facility == "MGH"

    async def test_parse_url(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        trials, _, _ = await ct_client.search_studies(condition="cancer")
        assert trials[0].url == "https://clinicaltrials.gov/study/NCT00001234"


# ---------------------------------------------------------------------------
# Eligibility criteria parsing
# ---------------------------------------------------------------------------

class TestEligibilityCriteriaParsing:
    def test_parse_inclusion_and_exclusion(self):
        text = (
            "Inclusion Criteria:\n"
            "- Age 18 or older\n"
            "- Confirmed diagnosis\n"
            "\n"
            "Exclusion Criteria:\n"
            "- Prior treatment with drug X\n"
            "- Pregnant or breastfeeding\n"
        )
        criteria = ClinicalTrialsClient._parse_eligibility_criteria(text)
        inclusion = [c for c in criteria if c.category == "inclusion"]
        exclusion = [c for c in criteria if c.category == "exclusion"]
        assert len(inclusion) == 2
        assert len(exclusion) == 2
        assert "Age 18 or older" in inclusion[0].description

    def test_parse_empty_text(self):
        criteria = ClinicalTrialsClient._parse_eligibility_criteria("")
        assert criteria == []

    def test_parse_no_sections(self):
        text = "- Must be adult\n- Must have condition X"
        criteria = ClinicalTrialsClient._parse_eligibility_criteria(text)
        # All default to inclusion.
        assert all(c.category == "inclusion" for c in criteria)

    def test_parse_bullet_styles(self):
        text = (
            "Inclusion Criteria:\n"
            "- Criterion with dash\n"
            "* Criterion with asterisk\n"
        )
        criteria = ClinicalTrialsClient._parse_eligibility_criteria(text)
        assert len(criteria) == 2

    def test_parse_skips_short_headers(self):
        text = (
            "Inclusion Criteria:\n"
            "Key Requirements:\n"
            "- Real criterion here\n"
        )
        criteria = ClinicalTrialsClient._parse_eligibility_criteria(text)
        # "Key Requirements:" should be skipped (short header ending with colon)
        assert len(criteria) == 1

    def test_criteria_have_unique_ids(self):
        text = (
            "Inclusion Criteria:\n"
            "- Criterion A\n"
            "- Criterion B\n"
        )
        criteria = ClinicalTrialsClient._parse_eligibility_criteria(text)
        ids = [c.criterion_id for c in criteria]
        assert len(set(ids)) == len(ids)


# ---------------------------------------------------------------------------
# Status and phase mapping
# ---------------------------------------------------------------------------

class TestMappings:
    def test_all_status_values_mapped(self):
        expected_statuses = [
            "NOT_YET_RECRUITING", "RECRUITING", "ENROLLING_BY_INVITATION",
            "ACTIVE_NOT_RECRUITING", "COMPLETED", "SUSPENDED",
            "TERMINATED", "WITHDRAWN",
        ]
        for s in expected_statuses:
            assert s in _STATUS_MAP

    def test_all_phase_values_mapped(self):
        expected_phases = [
            "EARLY_PHASE1", "PHASE1", "PHASE2", "PHASE3", "PHASE4", "NA",
        ]
        for p in expected_phases:
            assert p in _PHASE_MAP

    def test_status_map_returns_correct_enum(self):
        assert _STATUS_MAP["RECRUITING"] == TrialStatus.RECRUITING
        assert _STATUS_MAP["COMPLETED"] == TrialStatus.COMPLETED

    def test_phase_map_returns_correct_enum(self):
        assert _PHASE_MAP["PHASE3"] == TrialPhase.PHASE_3
        assert _PHASE_MAP["NA"] == TrialPhase.NOT_APPLICABLE


# ---------------------------------------------------------------------------
# HTTP error handling
# ---------------------------------------------------------------------------

class TestClinicalTrialsErrors:
    async def test_500_error(self, ct_client: ClinicalTrialsClient):
        with respx.mock:
            respx.get(CT_BASE).mock(
                return_value=Response(500, text="Internal Server Error")
            )
            with pytest.raises(ClinicalTrialsError) as exc_info:
                await ct_client.search_studies(condition="cancer")
            assert exc_info.value.status_code == 500
        await ct_client.close()

    async def test_429_rate_limit(self, ct_client: ClinicalTrialsClient):
        with respx.mock:
            respx.get(CT_BASE).mock(
                return_value=Response(429, text="Too Many Requests")
            )
            with pytest.raises(ClinicalTrialsError) as exc_info:
                await ct_client.search_studies(condition="cancer")
            assert exc_info.value.status_code == 429
        await ct_client.close()

    async def test_error_message_format(self):
        err = ClinicalTrialsError(503, "Service Unavailable")
        assert "503" in str(err)
        assert "Service Unavailable" in str(err)


# ---------------------------------------------------------------------------
# Client lifecycle
# ---------------------------------------------------------------------------

class TestClientLifecycle:
    async def test_close_before_request(self, ct_client: ClinicalTrialsClient):
        await ct_client.close()  # Should not raise

    async def test_close_after_request(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        await ct_client.search_studies(condition="cancer")
        await ct_client.close()

    async def test_reuse_after_close(self, ct_client: ClinicalTrialsClient, mock_ct_gov):
        await ct_client.search_studies(condition="cancer")
        await ct_client.close()
        trials, _, _ = await ct_client.search_studies(condition="cancer")
        assert len(trials) >= 1
        await ct_client.close()
