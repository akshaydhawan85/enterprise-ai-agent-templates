"""Tests for CPT engine: 27 tests covering CPT assignment, bundling, modifier selection."""

import pytest
from app.services.cpt_engine import CPTEngine


@pytest.fixture
def engine():
    return CPTEngine()


class TestCodeLookup:
    def test_lookup_em_code(self, engine):
        result = engine.lookup("99214")
        assert result is not None
        assert result.category == "E/M"
        assert result.work_rvu > 0

    def test_lookup_surgical_code(self, engine):
        result = engine.lookup("27447")
        assert result is not None
        assert result.category == "Surgery"
        assert result.global_period == 90

    def test_lookup_nonexistent(self, engine):
        assert engine.lookup("00000") is None

    def test_lookup_radiology(self, engine):
        result = engine.lookup("71046")
        assert result is not None
        assert result.category == "Radiology"

    def test_lookup_colonoscopy(self, engine):
        result = engine.lookup("45385")
        assert result is not None
        assert "polypectomy" in result.description.lower()

    def test_code_has_rvu(self, engine):
        result = engine.lookup("99215")
        assert result.work_rvu > 0
        assert result.pe_rvu > 0
        assert result.total_rvu > 0


class TestCodeSearch:
    def test_search_by_description(self, engine):
        results = engine.search("knee")
        assert len(results) > 0

    def test_search_by_code(self, engine):
        results = engine.search("9921")
        assert len(results) > 0

    def test_search_colonoscopy(self, engine):
        results = engine.search("colonoscopy")
        assert len(results) >= 2


class TestEMLevel:
    def test_em_outpatient_moderate(self, engine):
        result = engine.determine_em_level("outpatient", "established", "moderate")
        assert result.cpt_code == "99214"
        assert result.level == 4

    def test_em_outpatient_high(self, engine):
        result = engine.determine_em_level("outpatient", "established", "high")
        assert result.cpt_code == "99215"
        assert result.level == 5

    def test_em_inpatient_high(self, engine):
        result = engine.determine_em_level("inpatient_initial", "new", "high")
        assert result.cpt_code == "99223"

    def test_em_emergency_high(self, engine):
        result = engine.determine_em_level("emergency", "new", "high")
        assert result.cpt_code == "99285"

    def test_em_low_complexity(self, engine):
        result = engine.determine_em_level("outpatient", "established", "low")
        assert result.cpt_code == "99213"
        assert result.level == 3


class TestNCCIEdits:
    def test_ncci_colonoscopy_bundling(self, engine):
        edit = engine.check_ncci_edits("45385", "45378")
        assert edit is not None
        assert edit.modifier_allowed is False

    def test_ncci_colonoscopy_biopsy_mod_allowed(self, engine):
        edit = engine.check_ncci_edits("45385", "45380")
        assert edit is not None
        assert edit.modifier_allowed is True

    def test_ncci_no_edit(self, engine):
        edit = engine.check_ncci_edits("99214", "71046")
        assert edit is None

    def test_ncci_reverse_order(self, engine):
        edit = engine.check_ncci_edits("45378", "45385")
        assert edit is not None


class TestBundling:
    def test_check_bundling_colonoscopy_set(self, engine):
        issues = engine.check_bundling(["45385", "45378"])
        assert len(issues) > 0

    def test_check_bundling_no_issues(self, engine):
        issues = engine.check_bundling(["99214", "71046"])
        assert len(issues) == 0

    def test_component_bundling_detected(self, engine):
        issues = engine.check_bundling(["45385", "45380", "45378"])
        assert len(issues) >= 2  # Multiple bundling issues


class TestModifiers:
    def test_suggest_laterality_left(self, engine):
        mods = engine.suggest_modifiers("27447", {"laterality": "left"})
        assert "LT" in mods

    def test_suggest_bilateral(self, engine):
        mods = engine.suggest_modifiers("27447", {"bilateral": True})
        assert "50" in mods

    def test_suggest_distinct_service(self, engine):
        mods = engine.suggest_modifiers("45380", {"distinct_service": True})
        assert "59" in mods

    def test_validate_valid_modifier(self, engine):
        result = engine.validate_modifier("27447", "LT")
        assert result["valid"] is True

    def test_validate_invalid_modifier(self, engine):
        result = engine.validate_modifier("27447", "25")
        # Modifier 25 is for E/M, not surgery
        assert result["valid"] is False or "E/M" in result["reason"]


class TestMPPR:
    def test_mppr_single_procedure(self, engine):
        result = engine.calculate_multiple_procedure_reduction(["27447"])
        assert len(result) == 1
        assert result[0]["factor"] == 1.0

    def test_mppr_multiple_procedures(self, engine):
        result = engine.calculate_multiple_procedure_reduction(["27447", "44970"])
        assert len(result) == 2
        factors = [r["factor"] for r in result]
        assert 1.0 in factors
        assert 0.5 in factors
