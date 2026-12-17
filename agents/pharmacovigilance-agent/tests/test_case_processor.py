"""Tests for case processing: intake, triage, dedup, follow-up, seriousness."""

import pytest
from datetime import datetime, timedelta
from app.services.case_processor import (
    generate_case_number,
    assess_seriousness,
    calculate_reporting_deadline,
    calculate_quality_score,
    detect_duplicates,
    triage_case,
    merge_follow_up,
    extract_reporter_info,
)


class TestGenerateCaseNumber:
    def test_format_pattern(self):
        number = generate_case_number()
        assert number.startswith("PV-")
        parts = number.split("-")
        assert len(parts) == 3
        assert parts[1].isdigit()

    def test_uniqueness(self):
        numbers = {generate_case_number() for _ in range(100)}
        assert len(numbers) == 100


class TestAssessSeriousness:
    def test_fatal_outcome(self):
        result = assess_seriousness("Patient died", [{"outcome": "fatal"}])
        assert result["is_serious"] is True
        assert "death" in result["criteria_met"]
        assert result["highest_seriousness"] == "death"

    def test_hospitalization_keyword(self):
        result = assess_seriousness("Patient was hospitalized for 3 days", [])
        assert result["is_serious"] is True
        assert "hospitalization" in result["criteria_met"]

    def test_life_threatening(self):
        result = assess_seriousness("Patient had anaphylactic shock", [])
        assert result["is_serious"] is True
        assert "life_threatening" in result["criteria_met"]

    def test_disability(self):
        result = assess_seriousness("Patient suffered permanent disability", [])
        assert result["is_serious"] is True
        assert "disability" in result["criteria_met"]

    def test_congenital_anomaly(self):
        result = assess_seriousness("Congenital malformation was noted", [])
        assert result["is_serious"] is True
        assert "congenital_anomaly" in result["criteria_met"]

    def test_medically_important(self):
        result = assess_seriousness("Patient developed rhabdomyolysis", [])
        assert result["is_serious"] is True
        assert "medically_important" in result["criteria_met"]

    def test_non_serious(self):
        result = assess_seriousness("Patient had mild headache", [])
        assert result["is_serious"] is False
        assert result["highest_seriousness"] == "non_serious"

    def test_multiple_criteria(self):
        result = assess_seriousness(
            "Patient was hospitalized and died",
            [{"outcome": "fatal"}],
        )
        assert result["is_serious"] is True
        assert "death" in result["criteria_met"]
        assert "hospitalization" in result["criteria_met"]
        assert result["highest_seriousness"] == "death"

    def test_event_level_seriousness(self):
        events = [{"is_serious": True, "seriousness": "hospitalization"}]
        result = assess_seriousness("", events)
        assert result["is_serious"] is True

    def test_empty_narrative(self):
        result = assess_seriousness("", [])
        assert result["is_serious"] is False

    def test_icu_admission(self):
        result = assess_seriousness("Patient was admitted to the ICU", [])
        assert result["is_serious"] is True

    def test_emergency_room(self):
        result = assess_seriousness("Patient visited the emergency room", [])
        assert result["is_serious"] is True


class TestCalculateReportingDeadline:
    def test_serious_unexpected_expedited(self):
        now = datetime.utcnow()
        result = calculate_reporting_deadline(now, is_serious=True, is_expected=False)
        assert result["is_expedited"] is True
        assert result["report_type"] == "expedited_15day"
        assert result["deadline"] is not None

    def test_serious_expected_periodic(self):
        now = datetime.utcnow()
        result = calculate_reporting_deadline(now, is_serious=True, is_expected=True)
        assert result["is_expedited"] is False
        assert result["report_type"] == "periodic_90day"

    def test_non_serious_periodic(self):
        result = calculate_reporting_deadline(datetime.utcnow(), is_serious=False, is_expected=True)
        assert result["is_expedited"] is False
        assert result["report_type"] == "periodic"
        assert result["deadline"] is None

    def test_deadline_15_days(self):
        now = datetime.utcnow()
        result = calculate_reporting_deadline(now, is_serious=True, is_expected=False)
        expected_deadline = now + timedelta(days=15)
        assert abs((result["deadline"] - expected_deadline).total_seconds()) < 2


class TestCalculateQualityScore:
    def test_complete_case(self):
        case = {
            "patient": {"initials": "JD", "age": 65, "sex": "male"},
            "drugs": [{"drug_name": "aspirin", "dose": "100mg", "route": "oral", "start_date": "2024-01-01"}],
            "events": [{"description": "headache", "meddra_pt": "Headache", "onset_date": "2024-01-02", "outcome": "recovered"}],
            "reporter_qualification": "physician",
            "reporter_country": "US",
            "narrative": "A 65-year-old male patient developed headache after taking aspirin. " * 5,
        }
        result = calculate_quality_score(case)
        assert result["completeness_score"] > 0.8

    def test_minimal_case(self):
        case = {"patient": {}, "drugs": [], "events": [], "narrative": ""}
        result = calculate_quality_score(case)
        assert result["completeness_score"] < 0.2

    def test_partial_patient(self):
        case = {
            "patient": {"age": 50},
            "drugs": [{"drug_name": "test"}],
            "events": [{"description": "test"}],
            "narrative": "Short.",
        }
        result = calculate_quality_score(case)
        assert 0.1 < result["completeness_score"] < 0.7

    def test_component_scores(self):
        case = {
            "patient": {"initials": "AB", "age": 30, "sex": "female"},
            "drugs": [{"drug_name": "drug"}],
            "events": [{"description": "event"}],
            "narrative": "",
        }
        result = calculate_quality_score(case)
        assert "component_scores" in result
        assert result["component_scores"]["patient"] == 1.0


class TestDetectDuplicates:
    def test_exact_match(self):
        new_case = {
            "patient": {"initials": "JD", "age": 65, "sex": "male"},
            "drugs": [{"drug_name": "sertraline"}],
            "events": [{"meddra_pt": "Hyponatraemia"}],
            "receipt_date": datetime.utcnow().isoformat(),
        }
        existing = [
            {
                "id": "case-1", "case_number": "PV-2024-001",
                "patient": {"initials": "JD", "age": 65, "sex": "male"},
                "drugs": [{"drug_name": "sertraline"}],
                "events": [{"meddra_pt": "Hyponatraemia"}],
                "receipt_date": datetime.utcnow().isoformat(),
            }
        ]
        result = detect_duplicates(new_case, existing)
        assert len(result) >= 1
        assert result[0]["match_score"] >= 0.75

    def test_no_duplicates(self):
        new_case = {
            "patient": {"initials": "AB", "age": 30, "sex": "female"},
            "drugs": [{"drug_name": "aspirin"}],
            "events": [{"meddra_pt": "Headache"}],
            "receipt_date": datetime.utcnow().isoformat(),
        }
        existing = [
            {
                "id": "case-2", "case_number": "PV-2024-002",
                "patient": {"initials": "XY", "age": 70, "sex": "male"},
                "drugs": [{"drug_name": "metformin"}],
                "events": [{"meddra_pt": "Lactic acidosis"}],
                "receipt_date": (datetime.utcnow() - timedelta(days=60)).isoformat(),
            }
        ]
        result = detect_duplicates(new_case, existing)
        assert len(result) == 0

    def test_fuzzy_drug_match(self):
        new_case = {
            "patient": {"initials": "JD", "age": 65, "sex": "male"},
            "drugs": [{"drug_name": "Sertraline HCl"}],
            "events": [{"meddra_pt": "Hyponatraemia"}],
        }
        existing = [
            {
                "id": "case-3",
                "patient": {"initials": "JD", "age": 65, "sex": "male"},
                "drugs": [{"drug_name": "sertraline"}],
                "events": [{"meddra_pt": "Hyponatraemia"}],
            }
        ]
        result = detect_duplicates(new_case, existing, threshold=0.5)
        assert len(result) >= 1


class TestTriageCase:
    def test_serious_unexpected_case(self, statin_rhabdomyolysis_case):
        result = triage_case(statin_rhabdomyolysis_case)
        assert result["seriousness"]["is_serious"] is True
        assert result["priority"] in ("critical", "high")

    def test_fatal_case_critical_priority(self, metformin_lactic_acidosis_case):
        result = triage_case(metformin_lactic_acidosis_case)
        assert result["priority"] == "critical"
        assert result["seriousness"]["highest_seriousness"] == "death"

    def test_non_serious_case(self):
        case = {
            "narrative": "Patient had mild nausea after taking aspirin.",
            "drugs": [{"drug_name": "aspirin"}],
            "events": [{"description": "nausea", "is_expected": True}],
        }
        result = triage_case(case)
        assert result["priority"] == "low"

    def test_quality_score_in_triage(self, ssri_hyponatremia_case):
        result = triage_case(ssri_hyponatremia_case)
        assert "quality" in result
        assert result["quality"]["completeness_score"] > 0


class TestMergeFollowUp:
    def test_version_increment(self):
        original = {"version": 1, "narrative": "Original case"}
        follow_up = {"narrative": "Follow-up info"}
        merged = merge_follow_up(original, follow_up)
        assert merged["version"] == 2

    def test_narrative_concatenation(self):
        original = {"version": 1, "narrative": "Original narrative"}
        follow_up = {"narrative": "Follow-up information"}
        merged = merge_follow_up(original, follow_up)
        assert "Original narrative" in merged["narrative"]
        assert "Follow-up information" in merged["narrative"]
        assert "Follow-up (v2)" in merged["narrative"]

    def test_patient_update(self):
        original = {"version": 1, "patient": {"age": 65}, "events": []}
        follow_up = {"patient": {"weight": 80}}
        merged = merge_follow_up(original, follow_up)
        assert merged["patient"]["age"] == 65
        assert merged["patient"]["weight"] == 80


class TestExtractReporterInfo:
    def test_physician_reporter(self):
        result = extract_reporter_info("Reported by a physician from the United States")
        assert result["reporter_qualification"] == "physician"
        assert result["reporter_country"] == "US"

    def test_pharmacist_reporter(self):
        result = extract_reporter_info("A pharmacist reported the event")
        assert result["reporter_qualification"] == "pharmacist"

    def test_consumer_reporter(self):
        result = extract_reporter_info("Self-reported by the patient")
        assert result["reporter_qualification"] == "consumer"
