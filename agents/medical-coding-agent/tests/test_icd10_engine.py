"""Tests for ICD-10 engine: 28 tests covering code lookup, hierarchy, crosswalks, specificity."""

import pytest
from app.services.icd10_engine import ICD10Engine


@pytest.fixture
def engine():
    return ICD10Engine()


class TestCodeLookup:
    def test_lookup_existing_code(self, engine):
        result = engine.lookup("I50.9")
        assert result is not None
        assert result.code == "I50.9"
        assert "heart failure" in result.description.lower()

    def test_lookup_nonexistent_code(self, engine):
        assert engine.lookup("Z99.99") is None

    def test_lookup_category_code(self, engine):
        result = engine.lookup("I50")
        assert result is not None
        assert result.is_billable is False

    def test_lookup_billable_code(self, engine):
        result = engine.lookup("I50.21")
        assert result is not None
        assert result.is_billable is True

    def test_lookup_chest_pain(self, engine):
        result = engine.lookup("R07.9")
        assert result is not None
        assert "chest pain" in result.description.lower()

    def test_lookup_appendicitis(self, engine):
        result = engine.lookup("K35.80")
        assert result is not None
        assert "appendicitis" in result.description.lower()

    def test_lookup_diabetes(self, engine):
        result = engine.lookup("E11.65")
        assert result is not None
        assert "hyperglycemia" in result.description.lower()


class TestCodeSearch:
    def test_search_by_description(self, engine):
        results = engine.search("heart failure")
        assert len(results) > 0
        assert any("heart failure" in r.description.lower() for r in results)

    def test_search_by_code_prefix(self, engine):
        results = engine.search("I50")
        assert len(results) > 0
        assert all("I50" in r.code for r in results)

    def test_search_max_results(self, engine):
        results = engine.search("", max_results=5)
        assert len(results) <= 5

    def test_search_pneumonia(self, engine):
        results = engine.search("pneumonia")
        assert len(results) > 0


class TestHierarchy:
    def test_get_children(self, engine):
        children = engine.get_children("I50")
        assert len(children) > 0
        assert any(c.code == "I50.9" for c in children)

    def test_get_parent(self, engine):
        parent = engine.get_parent("I50.9")
        assert parent is not None
        assert parent.code == "I50"

    def test_get_parent_root(self, engine):
        parent = engine.get_parent("I10")
        assert parent is None

    def test_get_hierarchy(self, engine):
        path = engine.get_hierarchy("I50.21")
        assert len(path) >= 1
        codes = [p.code for p in path]
        assert "I50.21" in codes


class TestValidation:
    def test_validate_billable_code(self, engine):
        result = engine.validate_code("I50.21")
        assert result["valid"] is True
        assert result["billable"] is True

    def test_validate_category_not_billable(self, engine):
        result = engine.validate_code("I50")
        assert result["valid"] is True
        assert result["billable"] is False
        assert len(result["suggestions"]) > 0

    def test_validate_invalid_format(self, engine):
        result = engine.validate_code("INVALID")
        assert result["valid"] is False
        assert len(result["errors"]) > 0

    def test_validate_use_additional_warning(self, engine):
        result = engine.validate_code("E11.65")
        assert result["valid"] is True
        assert any("additional" in w.lower() for w in result["warnings"])


class TestExcludes1:
    def test_excludes1_conflict_detected(self, engine):
        conflicts = engine.check_excludes1(["I50.21", "I50.22"])
        assert len(conflicts) > 0
        assert conflicts[0]["type"] == "Excludes1"

    def test_excludes1_no_conflict(self, engine):
        conflicts = engine.check_excludes1(["I50.21", "I10"])
        assert len(conflicts) == 0

    def test_excludes1_diabetes_with_without(self, engine):
        conflicts = engine.check_excludes1(["E11.9", "E11.65"])
        assert len(conflicts) > 0


class TestSpecificity:
    def test_specificity_category_needs_child(self, engine):
        result = engine.check_specificity("I50")
        assert result["specific_enough"] is False
        assert len(result["suggestions"]) > 0

    def test_specificity_leaf_code_ok(self, engine):
        result = engine.check_specificity("I50.21")
        assert result["specific_enough"] is True


class TestCrosswalk:
    def test_crosswalk_exact(self, engine):
        result = engine.crosswalk_icd9("401.9")
        assert result is not None
        assert "I10" in result.icd10_codes

    def test_crosswalk_one_to_many(self, engine):
        result = engine.crosswalk_icd9("715.96")
        assert result is not None
        assert result.mapping_type == "one_to_many"
        assert len(result.icd10_codes) > 1

    def test_crosswalk_not_found(self, engine):
        result = engine.crosswalk_icd9("000.00")
        assert result is None


class TestLaterality:
    def test_get_laterality_right_knee(self, engine):
        result = engine.get_laterality_code("M17", "right")
        assert result == "M17.11"

    def test_get_laterality_left_knee(self, engine):
        result = engine.get_laterality_code("M17", "left")
        assert result == "M17.12"
