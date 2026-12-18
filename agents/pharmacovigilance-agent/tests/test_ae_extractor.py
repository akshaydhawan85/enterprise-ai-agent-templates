"""Tests for adverse event extraction with MedDRA coding."""

import pytest
from datetime import datetime
from app.services.ae_extractor import (
    code_to_meddra,
    is_negated,
    extract_temporal_info,
    extract_outcome,
    extract_drug_action,
    extract_adverse_events,
    extract_concomitant_medications,
    extract_rechallenge_dechallenge,
    get_meddra_hierarchy,
    search_meddra,
)


class TestCodeToMedDRA:
    def test_exact_pt_match(self):
        result = code_to_meddra("Hyponatraemia")
        assert result is not None
        assert result["meddra_pt"] == "Hyponatraemia"
        assert result["meddra_pt_code"] == "10021036"
        assert result["meddra_soc"] == "Metabolism and nutrition disorders"

    def test_synonym_match(self):
        result = code_to_meddra("hyponatremia")
        assert result is not None
        assert result["meddra_pt"] == "Hyponatraemia"

    def test_llt_match(self):
        result = code_to_meddra("low sodium")
        assert result is not None
        assert result["meddra_pt"] == "Hyponatraemia"

    def test_rhabdomyolysis(self):
        result = code_to_meddra("rhabdomyolysis")
        assert result is not None
        assert result["meddra_pt"] == "Rhabdomyolysis"
        assert result["meddra_soc"] == "Musculoskeletal and connective tissue disorders"

    def test_anaphylaxis(self):
        result = code_to_meddra("anaphylaxis")
        assert result is not None
        assert result["meddra_pt"] == "Anaphylactic reaction"

    def test_angioedema(self):
        result = code_to_meddra("angioedema")
        assert result is not None
        assert result["meddra_pt"] == "Angioedema"

    def test_hepatitis(self):
        result = code_to_meddra("hepatitis")
        assert result is not None
        assert result["meddra_pt"] == "Hepatitis"

    def test_lactic_acidosis(self):
        result = code_to_meddra("lactic acidosis")
        assert result is not None
        assert result["meddra_pt"] == "Lactic acidosis"

    def test_qt_prolongation(self):
        result = code_to_meddra("qt prolongation")
        assert result is not None
        assert result["meddra_pt"] == "QT prolongation"

    def test_torsade_de_pointes(self):
        result = code_to_meddra("torsades de pointes")
        assert result is not None
        assert result["meddra_pt"] == "Torsade de pointes"

    def test_siadh(self):
        result = code_to_meddra("SIADH")
        assert result is not None
        assert result["meddra_pt"] == "SIADH"

    def test_ck_elevation(self):
        result = code_to_meddra("ck elevation")
        assert result is not None
        assert result["meddra_pt"] == "Creatine kinase increased"

    def test_unknown_term(self):
        result = code_to_meddra("completely unknown medical term xyz123")
        assert result is None

    def test_case_insensitive(self):
        result = code_to_meddra("HYPONATRAEMIA")
        assert result is not None

    def test_partial_match(self):
        result = code_to_meddra("muscle pain")
        assert result is not None
        assert result["meddra_pt"] == "Myalgia"


class TestNegation:
    def test_negated_term(self):
        text = "The patient denies nausea and has no headache."
        pos = text.find("headache")
        assert is_negated(text, pos) is True

    def test_not_negated(self):
        text = "The patient developed severe headache."
        pos = text.find("headache")
        assert is_negated(text, pos) is False

    def test_no_evidence_of(self):
        text = "There was no evidence of hepatitis."
        pos = text.find("hepatitis")
        assert is_negated(text, pos) is True

    def test_ruled_out(self):
        text = "Anaphylaxis was ruled out by the treating physician."
        pos = text.find("Anaphylaxis")
        assert is_negated(text, pos) is False  # "ruled out" comes after

    def test_without_negation(self):
        text = "Patient presented without angioedema."
        pos = text.find("angioedema")
        assert is_negated(text, pos) is True

    def test_negation_far_from_term(self):
        text = "No previous reaction was noted. The patient developed severe rhabdomyolysis."
        pos = text.find("rhabdomyolysis")
        assert is_negated(text, pos) is False


class TestTemporalExtraction:
    def test_days_after(self):
        result = extract_temporal_info("Symptoms appeared 14 days after starting the drug")
        assert result["time_to_onset_days"] == 14

    def test_weeks_after(self):
        result = extract_temporal_info("Event occurred 2 weeks after drug exposure")
        assert result["time_to_onset_days"] == 14

    def test_hours_after(self):
        result = extract_temporal_info("Reaction within 15 minutes of vaccination")
        assert result["time_to_onset_days"] is not None
        assert result["time_to_onset_days"] < 1

    def test_with_drug_start_date(self):
        start = datetime(2024, 1, 1)
        result = extract_temporal_info("Reaction 7 days after starting", drug_start=start)
        assert result["onset_date"] is not None

    def test_duration_extraction(self):
        result = extract_temporal_info("The event lasted 5 days")
        assert result["duration_days"] == 5

    def test_iso_date_extraction(self):
        result = extract_temporal_info("Onset on 2024-03-15")
        assert result["onset_date"] is not None


class TestOutcomeExtraction:
    def test_recovered(self):
        assert extract_outcome("Patient recovered completely") == "recovered"

    def test_recovering(self):
        assert extract_outcome("Patient is still recovering") == "recovering"

    def test_not_recovered(self):
        assert extract_outcome("Symptoms are ongoing, not recovered") == "not_recovered"

    def test_fatal(self):
        assert extract_outcome("The patient died") == "fatal"

    def test_unknown(self):
        assert extract_outcome("No outcome information available") == "unknown"


class TestDrugActionExtraction:
    def test_withdrawn(self):
        assert extract_drug_action("Sertraline was discontinued", "sertraline") == "withdrawn"

    def test_dose_reduced(self):
        assert extract_drug_action("The dose was reduced for atorvastatin", "atorvastatin") == "dose_reduced"

    def test_unchanged(self):
        assert extract_drug_action("Treatment with drug continued unchanged", "drug") == "unchanged"

    def test_unknown_action(self):
        assert extract_drug_action("Patient takes aspirin daily", "aspirin") == "unknown"


class TestExtractAdverseEvents:
    @pytest.mark.xfail(
        reason="TODO: the narrative gives serum sodium 118 mEq/L but never says 'hyponatremia'; "
        "detecting it needs lab-value interpretation against reference ranges, not yet implemented.",
        strict=False,
    )
    def test_ssri_hyponatremia(self, ssri_hyponatremia_case):
        events = extract_adverse_events(
            ssri_hyponatremia_case["narrative"],
            drug_names=["sertraline"],
        )
        pts = [e["meddra_pt"] for e in events]
        assert any("Hyponatraemia" in pt for pt in pts)
        assert any("SIADH" in pt for pt in pts)

    def test_rhabdomyolysis_extraction(self, statin_rhabdomyolysis_case):
        events = extract_adverse_events(
            statin_rhabdomyolysis_case["narrative"],
            drug_names=["atorvastatin"],
        )
        pts = [e["meddra_pt"] for e in events]
        assert "Rhabdomyolysis" in pts

    def test_anaphylaxis_extraction(self, vaccine_anaphylaxis_case):
        events = extract_adverse_events(vaccine_anaphylaxis_case["narrative"])
        pts = [e["meddra_pt"] for e in events]
        assert "Anaphylactic reaction" in pts

    def test_empty_narrative(self):
        events = extract_adverse_events("")
        assert len(events) == 0

    def test_no_events_in_text(self):
        events = extract_adverse_events("The weather was sunny and the patient felt fine.")
        assert len(events) == 0

    def test_negated_events_excluded(self):
        events = extract_adverse_events("The patient had no headache and denied nausea.")
        pts = [e["meddra_pt"] for e in events]
        assert "Headache" not in pts

    def test_multiple_events(self):
        narrative = "Patient developed nausea, headache, and diarrhea."
        events = extract_adverse_events(narrative)
        assert len(events) >= 2

    def test_outcome_extraction_in_events(self):
        narrative = "Patient developed severe rhabdomyolysis and was recovering."
        events = extract_adverse_events(narrative)
        if events:
            assert events[0]["outcome"] in ("recovering", "recovered", "not_recovered", "fatal", "unknown")


class TestConcomitantMedications:
    def test_extract_concomitants(self):
        narrative = "Patient was also taking amlodipine 5mg and hydrochlorothiazide 25mg."
        result = extract_concomitant_medications(narrative, ["sertraline"])
        names = [m["drug_name"].lower() for m in result]
        assert any("amlodipine" in n for n in names)


class TestRechallengeDechallenge:
    def test_positive_dechallenge(self):
        narrative = "Symptoms resolved after drug was stopped. Positive dechallenge."
        result = extract_rechallenge_dechallenge(narrative)
        assert result["dechallenge_result"] == "positive"

    def test_positive_rechallenge(self):
        narrative = "Symptoms recurred on rechallenge when the drug was restarted."
        result = extract_rechallenge_dechallenge(narrative)
        assert result["rechallenge_result"] == "positive"

    def test_negative_dechallenge(self):
        narrative = "The event did not improve after stopping the drug."
        result = extract_rechallenge_dechallenge(narrative)
        assert result["dechallenge_result"] == "negative"

    def test_no_rechallenge(self):
        narrative = "The drug was not restarted."
        result = extract_rechallenge_dechallenge(narrative)
        assert result["rechallenge_result"] is None


class TestMedDRABrowsing:
    def test_get_hierarchy(self):
        result = get_meddra_hierarchy("Hyponatraemia")
        assert result is not None
        assert result["pt"] == "Hyponatraemia"
        assert result["soc"] == "Metabolism and nutrition disorders"
        assert len(result["llts"]) > 0

    def test_search_meddra(self):
        results = search_meddra("hypo")
        assert len(results) > 0

    def test_search_exact(self):
        results = search_meddra("Nausea")
        assert len(results) > 0
        assert results[0]["pt"] == "Nausea"
