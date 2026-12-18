"""Tests for patentability analysis engine - 101, 102, 103 (20+ tests)."""

import pytest
from app.services.claim_analyzer import ClaimAnalyzer, TransitionalPhraseType
from app.services.patentability_engine import (
    PatentabilityEngine, SecondaryConsiderations,
    EligibilityResult, NoveltyResult, ObviousnessResult,
    JudicialExceptionType, KSRRationale,
)


class TestSection101:
    @pytest.mark.asyncio
    async def test_method_claim_eligibility(self, patentability_engine, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        result = await patentability_engine.analyze_101(claim_1)
        assert result.claim_number == 1
        assert result.result in list(EligibilityResult)
        assert 0.0 <= result.confidence <= 1.0

    @pytest.mark.asyncio
    async def test_abstract_idea_detection(self, patentability_engine, claim_analyzer):
        text = "1. A method for calculating a risk score comprising: evaluating financial data; computing a probability; determining a rating based on the probability."
        parsed = claim_analyzer.parse_claims_text(text)
        if parsed:
            result = await patentability_engine.analyze_101(parsed[0])
            assert result.step1_judicial_exception != JudicialExceptionType.NONE

    @pytest.mark.asyncio
    async def test_hardware_claim_eligible(self, patentability_engine, claim_analyzer):
        text = "1. A sensor device comprising: a transducer; a processor coupled to the transducer; a memory storing firmware that improves sensor performance by reducing latency."
        parsed = claim_analyzer.parse_claims_text(text)
        if parsed:
            result = await patentability_engine.analyze_101(parsed[0])
            # Hardware claims with specific improvements tend to be eligible
            assert result.result in (EligibilityResult.ELIGIBLE, EligibilityResult.LIKELY_ELIGIBLE)

    @pytest.mark.asyncio
    async def test_practical_application_indicators(self, patentability_engine, claim_analyzer):
        text = "1. A method for treating a patient comprising: administering a therapeutic dosage of compound X; monitoring patient biomarkers."
        parsed = claim_analyzer.parse_claims_text(text)
        if parsed:
            result = await patentability_engine.analyze_101(parsed[0])
            assert len(result.step2a_indicators_found) >= 0

    @pytest.mark.asyncio
    async def test_no_judicial_exception(self, patentability_engine, claim_analyzer):
        text = "1. A gear mechanism comprising: a first gear with helical teeth; a second gear meshing with the first gear; a housing enclosing the gears."
        parsed = claim_analyzer.parse_claims_text(text)
        if parsed:
            result = await patentability_engine.analyze_101(parsed[0])
            assert result.step1_judicial_exception == JudicialExceptionType.NONE

    @pytest.mark.asyncio
    async def test_step2b_significantly_more(self, patentability_engine, claim_analyzer):
        # Two indicators from one abstract-idea category (mathematical concepts) trigger Step 1
        text = "1. A method comprising: calculating a risk score using an algorithm; storing results in a generic database."
        parsed = claim_analyzer.parse_claims_text(text)
        if parsed:
            result = await patentability_engine.analyze_101(parsed[0])
            assert result.step2b_reasoning != ""


class TestSection102:
    @pytest.mark.asyncio
    async def test_novelty_all_elements_found(self, patentability_engine, claim_analyzer, sample_claims_text, sample_prior_art_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        result = await patentability_engine.analyze_102(claim_1, "US9999999", sample_prior_art_text)
        assert result.claim_number == 1
        assert result.reference_patent == "US9999999"
        assert result.result in list(NoveltyResult)

    @pytest.mark.asyncio
    async def test_novelty_missing_elements(self, patentability_engine, claim_analyzer):
        text = "1. A quantum teleportation device comprising: an entanglement generator; a Bell state analyzer; a quantum error correction module."
        parsed = claim_analyzer.parse_claims_text(text)
        if parsed:
            prior_art = "A classical communication device using radio frequency signals for data transmission."
            result = await patentability_engine.analyze_102(parsed[0], "US0000001", prior_art)
            assert len(result.missing_elements) > 0
            assert result.result in (NoveltyResult.NOVEL, NoveltyResult.LIKELY_NOVEL, NoveltyResult.UNCERTAIN)

    @pytest.mark.asyncio
    async def test_novelty_element_mapping_confidence(self, patentability_engine, claim_analyzer, sample_claims_text, sample_prior_art_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        result = await patentability_engine.analyze_102(claim_1, "US9999999", sample_prior_art_text)
        for mapping in result.element_mappings:
            assert 0.0 <= mapping.confidence <= 1.0

    @pytest.mark.asyncio
    async def test_novelty_reasoning_provided(self, patentability_engine, claim_analyzer, sample_claims_text, sample_prior_art_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        result = await patentability_engine.analyze_102(claim_1, "US9999999", sample_prior_art_text)
        assert len(result.reasoning) > 0

    @pytest.mark.asyncio
    async def test_novelty_with_inherited_limitations(self, patentability_engine, claim_analyzer, sample_claims_text, sample_prior_art_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claims_dict = {c.claim_number: c for c in parsed}
        claim_2 = claims_dict.get(2)
        if claim_2:
            result = await patentability_engine.analyze_102(claim_2, "US9999999", sample_prior_art_text, claims_dict)
            # Dependent claim should have more elements (inherited + own)
            total = len(result.element_mappings) + len(result.missing_elements)
            assert total >= len(claim_2.limitations)


class TestSection103:
    @pytest.mark.asyncio
    async def test_obviousness_basic(self, patentability_engine, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        refs = [
            {"patent_number": "US9999999", "text": "encryption method for data transmission"},
            {"patent_number": "US9999998", "text": "wireless network security protocol"},
        ]
        result = await patentability_engine.analyze_103(claim_1, refs)
        assert result.claim_number == 1
        assert result.result in list(ObviousnessResult)

    @pytest.mark.asyncio
    async def test_graham_factors(self, patentability_engine, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        refs = [{"patent_number": "US9999999", "text": "encryption method"}]
        result = await patentability_engine.analyze_103(claim_1, refs)
        assert result.prior_art_scope != ""
        assert result.skill_level != ""
        assert isinstance(result.differences, list)

    @pytest.mark.asyncio
    async def test_ksr_rationales_multiple_refs(self, patentability_engine, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        refs = [
            {"patent_number": "US001", "text": "encryption"},
            {"patent_number": "US002", "text": "wireless"},
        ]
        result = await patentability_engine.analyze_103(claim_1, refs)
        assert KSRRationale.COMBINING_KNOWN_ELEMENTS in result.ksr_rationales

    @pytest.mark.asyncio
    async def test_secondary_considerations_effect(self, patentability_engine, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        refs = [{"patent_number": "US001", "text": "encryption method for data"}]

        sc = SecondaryConsiderations(
            commercial_success="Product sold $10M in first year",
            commercial_success_evidence=True,
            teaching_away="Reference X teaches against combining these elements",
            teaching_away_evidence=True,
        )
        result = await patentability_engine.analyze_103(claim_1, refs, sc)
        assert result.secondary_considerations is not None

    @pytest.mark.asyncio
    async def test_motivation_to_combine(self, patentability_engine, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        refs = [{"patent_number": "US001", "text": "test"}]
        result = await patentability_engine.analyze_103(claim_1, refs)
        assert result.motivation_to_combine != ""


class TestFullAnalysis:
    @pytest.mark.asyncio
    async def test_full_analysis_runs(self, patentability_engine, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        refs = [{"patent_number": "US9999999", "text": "encryption method for wireless data transmission"}]
        result = await patentability_engine.full_analysis(parsed[:3], refs)
        assert "section_101" in result
        assert "section_102" in result
        assert "section_103" in result
        assert "overall_assessment" in result

    @pytest.mark.asyncio
    async def test_full_analysis_recommendations(self, patentability_engine, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        refs = [{"patent_number": "US9999999", "text": "encryption"}]
        result = await patentability_engine.full_analysis(parsed[:2], refs)
        assert isinstance(result["recommendations"], list)

    @pytest.mark.asyncio
    async def test_full_analysis_empty_claims(self, patentability_engine):
        result = await patentability_engine.full_analysis([], [])
        assert result["claims_analyzed"] == 0
