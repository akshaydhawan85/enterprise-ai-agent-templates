"""Tests for patent claim parsing and analysis (25+ tests)."""

import pytest
from app.services.claim_analyzer import (
    ClaimAnalyzer, ParsedClaim, ClaimLimitation, TransitionalPhraseType,
)


class TestClaimSplitting:
    def test_split_numbered_claims(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        assert len(parsed) >= 8

    def test_claim_numbers_sequential(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        numbers = [c.claim_number for c in parsed]
        assert numbers == sorted(numbers)

    def test_empty_input(self, claim_analyzer):
        parsed = claim_analyzer.parse_claims_text("")
        assert len(parsed) == 0

    def test_single_claim(self, claim_analyzer):
        text = "1. A method comprising: performing a step."
        parsed = claim_analyzer.parse_claims_text(text)
        assert len(parsed) == 1
        assert parsed[0].claim_number == 1


class TestClaimType:
    def test_independent_claim_detection(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        assert claim_1.is_independent

    def test_dependent_claim_detection(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_2 = next(c for c in parsed if c.claim_number == 2)
        assert not claim_2.is_independent
        assert claim_2.parent_claim_number == 1

    def test_dependent_claim_chain(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_4 = next(c for c in parsed if c.claim_number == 4)
        assert claim_4.parent_claim_number == 3

    def test_system_claim_independent(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_6 = next(c for c in parsed if c.claim_number == 6)
        assert claim_6.is_independent


class TestTransitionalPhrase:
    def test_comprising_detection(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        assert claim_1.transitional_phrase == TransitionalPhraseType.COMPRISING

    def test_comprising_scope(self, claim_analyzer):
        text = "1. A composition consisting of: element A; and element B."
        parsed = claim_analyzer.parse_claims_text(text)
        if parsed:
            assert parsed[0].transitional_phrase == TransitionalPhraseType.CONSISTING_OF

    def test_consisting_essentially_of(self, claim_analyzer):
        text = "1. A mixture consisting essentially of: component X; and component Y."
        parsed = claim_analyzer.parse_claims_text(text)
        if parsed:
            assert parsed[0].transitional_phrase == TransitionalPhraseType.CONSISTING_ESSENTIALLY_OF


class TestPreamble:
    def test_preamble_extraction(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        assert "method" in claim_1.preamble.lower() or "securing" in claim_1.preamble.lower()

    def test_system_preamble(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_6 = next(c for c in parsed if c.claim_number == 6)
        assert "system" in claim_6.preamble.lower() or "system" in claim_6.full_text.lower()


class TestLimitations:
    def test_limitations_parsed(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        assert len(claim_1.limitations) >= 2

    def test_limitation_text_preserved(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        all_lim_text = " ".join(l.text for l in claim_1.limitations)
        assert len(all_lim_text) > 20

    def test_method_step_detection(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        assert claim_1.is_method_claim


class TestMeansPlusFunction:
    def test_means_plus_function_detection(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_9 = next((c for c in parsed if c.claim_number == 9), None)
        if claim_9:
            assert claim_9.is_means_plus_function or any(l.is_means_plus_function for l in claim_9.limitations)

    def test_no_false_mpf(self, claim_analyzer):
        text = "1. A method comprising: encrypting data; transmitting data."
        parsed = claim_analyzer.parse_claims_text(text)
        if parsed:
            assert not parsed[0].is_means_plus_function


class TestScopeAssessment:
    def test_independent_broader_than_dependent(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claim_1 = next(c for c in parsed if c.claim_number == 1)
        claim_2 = next(c for c in parsed if c.claim_number == 2)
        assert claim_1.scope_breadth >= claim_2.scope_breadth

    def test_scope_range(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        for claim in parsed:
            assert 0.0 <= claim.scope_breadth <= 1.0

    def test_comprising_broader_scope(self, claim_analyzer):
        comprising = "1. A method comprising: step A."
        consisting = "1. A method consisting of: step A."
        p_comprising = claim_analyzer.parse_claims_text(comprising)
        p_consisting = claim_analyzer.parse_claims_text(consisting)
        if p_comprising and p_consisting:
            assert p_comprising[0].scope_breadth >= p_consisting[0].scope_breadth


class TestDependencyTree:
    def test_dependency_resolution(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claims_dict = {c.claim_number: c for c in parsed}
        claim_1 = claims_dict.get(1)
        if claim_1:
            assert len(claim_1.dependent_claim_numbers) >= 2

    def test_claim_tree_structure(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        tree = claim_analyzer.build_claim_tree(parsed)
        assert "independent_claims" in tree
        assert len(tree["independent_claims"]) >= 2

    def test_inherited_limitations(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        claims_dict = {c.claim_number: c for c in parsed}
        claim_2 = claims_dict.get(2)
        if claim_2:
            all_lims = claim_2.get_all_limitations(claims_dict)
            assert len(all_lims) > len(claim_2.limitations)


class TestClaimComparison:
    def test_compare_identical_claims(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        if len(parsed) >= 1:
            result = claim_analyzer.compare_claims(parsed[0], parsed[0])
            assert result["overlap_ratio"] == 1.0

    def test_compare_different_claims(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        independent = [c for c in parsed if c.is_independent]
        if len(independent) >= 2:
            result = claim_analyzer.compare_claims(independent[0], independent[1])
            assert "common_elements" in result
            assert "only_in_a" in result
            assert "only_in_b" in result

    def test_extract_key_elements(self, claim_analyzer, sample_claims_text):
        parsed = claim_analyzer.parse_claims_text(sample_claims_text)
        if parsed:
            elements = claim_analyzer.extract_key_elements(parsed[0])
            assert len(elements) >= 1
