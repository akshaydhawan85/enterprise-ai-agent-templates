"""End-to-end integration tests for case processing workflows."""

import pytest
from datetime import datetime
from app.services.ae_extractor import extract_adverse_events
from app.services.causality_assessor import auto_assess_from_case_data
from app.services.case_processor import triage_case, assess_seriousness, calculate_quality_score
from app.services.signal_detector import detect_signal
from app.services.narrative_generator import generate_case_narrative, generate_summary_narrative
from app.services.literature_monitor import screen_literature_results, aggregate_literature_evidence
from app.tools.check_labeling import handle_check_labeling
from app.tools.calculate_expectedness import handle_calculate_expectedness


class TestSSRIHyponatremiaWorkflow:
    """End-to-end workflow: SSRI-induced hyponatremia case."""

    def test_extract_events(self, ssri_hyponatremia_case):
        events = extract_adverse_events(
            ssri_hyponatremia_case["narrative"],
            drug_names=["sertraline"],
        )
        assert len(events) >= 1
        pts = [e["meddra_pt"] for e in events]
        assert "Hyponatraemia" in pts or "SIADH" in pts

    def test_assess_seriousness(self, ssri_hyponatremia_case):
        result = assess_seriousness(
            ssri_hyponatremia_case["narrative"],
            ssri_hyponatremia_case["events"],
        )
        assert result["is_serious"] is True

    def test_causality_assessment(self, ssri_hyponatremia_case):
        drug = ssri_hyponatremia_case["drugs"][0]
        event = ssri_hyponatremia_case["events"][0]
        result = auto_assess_from_case_data(drug, event, ssri_hyponatremia_case["narrative"])
        assert result["naranjo"]["naranjo_category"] in ("probable", "possible", "definite")

    @pytest.mark.asyncio
    async def test_check_labeling(self, ssri_hyponatremia_case):
        result = await handle_check_labeling({
            "drug_name": "sertraline", "event_pt": "Hyponatraemia",
        })
        assert result["is_labeled"] is True

    @pytest.mark.asyncio
    async def test_expectedness(self, ssri_hyponatremia_case):
        result = await handle_calculate_expectedness({
            "drug_name": "sertraline", "event_pt": "Hyponatraemia", "is_serious": True,
        })
        assert result["is_expected"] is True
        assert result["reporting_type"] == "periodic_90day"

    def test_generate_narrative(self, ssri_hyponatremia_case):
        narrative = generate_case_narrative(
            patient=ssri_hyponatremia_case["patient"],
            drugs=ssri_hyponatremia_case["drugs"],
            events=ssri_hyponatremia_case["events"],
            reporter={"reporter_qualification": "physician"},
        )
        assert "sertraline" in narrative.lower() or "zoloft" in narrative.lower()
        assert len(narrative) > 100


class TestStatinRhabdomyolysisWorkflow:
    """End-to-end workflow: Statin + macrolide -> rhabdomyolysis."""

    def test_extract_events(self, statin_rhabdomyolysis_case):
        events = extract_adverse_events(
            statin_rhabdomyolysis_case["narrative"],
            drug_names=["atorvastatin", "clarithromycin"],
        )
        pts = [e["meddra_pt"] for e in events]
        assert "Rhabdomyolysis" in pts

    def test_serious_unexpected(self, statin_rhabdomyolysis_case):
        result = triage_case(statin_rhabdomyolysis_case)
        assert result["seriousness"]["is_serious"] is True
        assert result["priority"] in ("critical", "high")

    def test_signal_detection(self):
        result = detect_signal(
            target_drug_event_count=85,
            target_drug_total=5000,
            target_event_total=200,
            total_reports=100000,
            drug_name="atorvastatin",
            event_pt="Rhabdomyolysis",
        )
        assert result["is_signal"] is True


class TestVaccineAnaphylaxisWorkflow:
    """End-to-end workflow: mRNA vaccine anaphylaxis."""

    def test_extract_events(self, vaccine_anaphylaxis_case):
        events = extract_adverse_events(vaccine_anaphylaxis_case["narrative"])
        pts = [e["meddra_pt"] for e in events]
        assert "Anaphylactic reaction" in pts

    def test_life_threatening_seriousness(self, vaccine_anaphylaxis_case):
        result = assess_seriousness(
            vaccine_anaphylaxis_case["narrative"],
            vaccine_anaphylaxis_case["events"],
        )
        assert result["is_serious"] is True
        assert "life_threatening" in result["criteria_met"]


class TestFatalCaseWorkflow:
    """End-to-end workflow: Fatal metformin lactic acidosis."""

    def test_fatal_seriousness(self, metformin_lactic_acidosis_case):
        result = assess_seriousness(
            metformin_lactic_acidosis_case["narrative"],
            metformin_lactic_acidosis_case["events"],
        )
        assert result["is_serious"] is True
        assert result["highest_seriousness"] == "death"

    def test_critical_priority(self, metformin_lactic_acidosis_case):
        result = triage_case(metformin_lactic_acidosis_case)
        assert result["priority"] == "critical"

    @pytest.mark.asyncio
    async def test_labeled_event(self):
        result = await handle_check_labeling({
            "drug_name": "metformin", "event_pt": "Lactic acidosis",
        })
        assert result["is_labeled"] is True
        assert result["is_boxed_warning"] is True


class TestQTProlongationWorkflow:
    """End-to-end: Ondansetron QT prolongation."""

    def test_extract_events(self, qt_prolongation_case):
        events = extract_adverse_events(qt_prolongation_case["narrative"])
        pts = [e["meddra_pt"] for e in events]
        assert any("Torsade" in pt or "QT" in pt for pt in pts)

    def test_quality_score(self, qt_prolongation_case):
        result = calculate_quality_score(qt_prolongation_case)
        assert result["completeness_score"] > 0


class TestLiteratureSignalWorkflow:
    """End-to-end: Literature evidence for signal evaluation."""

    def test_screen_literature(self, literature_signal_case):
        results = [
            {
                "title": "Immune-mediated hepatitis with nivolumab case series",
                "abstract": "15 cases of hepatotoxicity with checkpoint inhibitor nivolumab",
            },
        ]
        screened = screen_literature_results(
            results,
            literature_signal_case["drug_name"],
            literature_signal_case["event_term"],
        )
        assert len(screened) > 0
        assert screened[0]["relevance_score"] > 0.3

    def test_aggregate_evidence(self, literature_signal_case):
        screened = [
            {"classification": "relevant", "study_type": "case_series", "relevance_score": 0.8},
            {"classification": "relevant", "study_type": "cohort", "relevance_score": 0.7},
        ]
        evidence = aggregate_literature_evidence(
            screened,
            literature_signal_case["drug_name"],
            literature_signal_case["event_term"],
        )
        assert evidence["relevant_count"] == 2
        assert evidence["signal_support"] in ("weak", "moderate", "strong")
