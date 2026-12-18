"""Integration tests: 17 tests covering end-to-end coding workflow."""

import pytest
from app.services.nlp_extractor import get_extractor
from app.services.icd10_engine import get_icd10_engine
from app.services.cpt_engine import get_cpt_engine
from app.services.drg_grouper import get_drg_grouper
from app.services.compliance_checker import get_compliance_checker
from app.services.cdi_analyzer import get_cdi_analyzer
from app.tools.extract_diagnoses import extract_diagnoses
from app.tools.extract_procedures import extract_procedures
from app.tools.assign_drg import assign_drg
from app.tools.validate_code_pair import validate_code_pair
from app.tools.check_medical_necessity import check_medical_necessity
from app.tools.calculate_reimbursement import calculate_reimbursement
from app.tools.query_cdi import query_cdi
from app.tools.suggest_modifiers import suggest_modifiers


class TestChestPainWorkflow:
    """End-to-end coding for a chest pain encounter."""

    @pytest.mark.asyncio
    async def test_extract_diagnoses_chest_pain(self, chest_pain_note):
        result = await extract_diagnoses(chest_pain_note, "outpatient")
        assert result["total_found"] >= 2
        codes = [d["code"] for d in result["diagnoses"]]
        assert any(c in codes for c in ["R07.9", "I20.9"])
        assert "I10" in codes

    @pytest.mark.asyncio
    async def test_extract_procedures_chest_pain(self, chest_pain_note):
        result = await extract_procedures(chest_pain_note, "outpatient")
        assert result["em_suggestion"] is not None
        codes = [p["code"] for p in result["procedures"]]
        assert "93000" in codes  # EKG

    @pytest.mark.asyncio
    async def test_medical_necessity_chest_pain(self):
        result = await check_medical_necessity("93000", ["R07.9"])
        # No specific LCD for EKG with chest pain, but should not fail
        assert "issues" in result


class TestKneeReplacementWorkflow:
    """End-to-end coding for a total knee replacement."""

    @pytest.mark.asyncio
    async def test_extract_and_drg(self, knee_replacement_note):
        dx = await extract_diagnoses(knee_replacement_note, "inpatient")
        proc = await extract_procedures(knee_replacement_note, "inpatient")

        dx_codes = [d["code"] for d in dx["diagnoses"]]
        assert any(c.startswith("M17") for c in dx_codes)

        proc_codes = [p["code"] for p in proc["procedures"]]
        assert "27447" in proc_codes

        # Assign DRG
        principal = dx["diagnoses"][0]["code"]
        secondary = [d["code"] for d in dx["diagnoses"][1:]]
        drg = await assign_drg(principal, secondary, proc_codes)
        assert drg["drg_code"] in ("469", "470")
        assert drg["is_surgical"] is True

    @pytest.mark.asyncio
    async def test_modifier_suggestion_tka(self):
        result = await suggest_modifiers(procedure_code="27447", laterality="right")
        mods = [m["modifier"] for m in result["suggested_modifiers"]]
        assert "RT" in mods

    @pytest.mark.asyncio
    async def test_reimbursement_tka(self):
        result = await calculate_reimbursement(
            procedure_codes=["27447"], drg_code="470", encounter_type="inpatient",
        )
        assert result["drg_payment"] is not None
        assert result["drg_payment"]["payment"] > 10000


class TestAppendectomyWorkflow:
    """End-to-end coding for an appendectomy."""

    @pytest.mark.asyncio
    async def test_full_appendectomy_coding(self, appendectomy_note):
        dx = await extract_diagnoses(appendectomy_note, "inpatient")
        proc = await extract_procedures(appendectomy_note, "inpatient")

        assert any(d["code"] == "K35.80" for d in dx["diagnoses"])
        assert any(p["code"] == "44970" for p in proc["procedures"])

        drg = await assign_drg("K35.80", ["I10"], ["44970"])
        assert drg["drg_code"] == "343"


class TestPneumoniaWorkflow:
    @pytest.mark.asyncio
    async def test_pneumonia_specificity(self, pneumonia_note):
        dx = await extract_diagnoses(pneumonia_note, "inpatient")
        codes = [d["code"] for d in dx["diagnoses"]]

        # Should find pseudomonas pneumonia
        assert "J15.1" in codes or "J18.9" in codes

        # CDI should identify gaps if unspecified
        cdi = await query_cdi(
            diagnosis_codes=codes,
            principal_diagnosis=codes[0],
            procedure_codes=[],
        )
        assert "specificity_gaps" in cdi

    @pytest.mark.asyncio
    async def test_pneumonia_drg_tiers(self):
        drg_no_cc = await assign_drg("J18.9", ["I10"], [])
        drg_mcc = await assign_drg("J18.9", ["A41.9"], [])
        assert drg_no_cc["relative_weight"] < drg_mcc["relative_weight"]


class TestDiabetesWorkflow:
    @pytest.mark.asyncio
    async def test_diabetes_multiple_codes(self, diabetes_note):
        dx = await extract_diagnoses(diabetes_note, "outpatient")
        codes = [d["code"] for d in dx["diagnoses"]]
        # Should extract diabetes with complications
        assert any(c.startswith("E11") for c in codes)
        assert len(codes) >= 3

    @pytest.mark.asyncio
    async def test_diabetes_cdi_queries(self):
        cdi = await query_cdi(
            diagnosis_codes=["E11.9"],
            principal_diagnosis="E11.9",
            procedure_codes=[],
        )
        assert cdi["total_gaps"] > 0


class TestHeartFailureWorkflow:
    @pytest.mark.asyncio
    async def test_hf_coding(self, heart_failure_note):
        dx = await extract_diagnoses(heart_failure_note, "inpatient")
        codes = [d["code"] for d in dx["diagnoses"]]
        assert any(c.startswith("I50") for c in codes)

    @pytest.mark.asyncio
    async def test_hf_drg_with_mcc(self):
        drg = await assign_drg("I50.23", ["I48.91", "N18.3"], [])
        assert drg["drg_code"] == "292" or drg["drg_code"] == "291"


class TestColonoscopyWorkflow:
    @pytest.mark.asyncio
    async def test_colonoscopy_bundling(self, colonoscopy_note):
        proc = await extract_procedures(colonoscopy_note, "outpatient")
        codes = [p["code"] for p in proc["procedures"]]
        assert "45385" in codes

        # Check bundling
        if "45378" in codes:
            validation = await validate_code_pair("45385", "45378")
            assert validation["overall_result"] == "fail"

    @pytest.mark.asyncio
    async def test_colonoscopy_reimbursement(self):
        result = await calculate_reimbursement(
            procedure_codes=["45385"], encounter_type="outpatient",
        )
        assert result["apc_payment"] is not None
        assert result["apc_payment"]["total_facility_payment"] > 0


class TestCrossServiceIntegration:
    @pytest.mark.asyncio
    async def test_excludes1_detection_in_validation(self):
        result = await validate_code_pair("I50.21", "I50.22")
        assert result["overall_result"] == "fail"
        assert any(c["type"] == "excludes1" and c["result"] == "fail" for c in result["checks_performed"])

    @pytest.mark.asyncio
    async def test_ncci_with_modifier_bypass(self):
        result = await validate_code_pair("45385", "45380", modifiers=["59"])
        assert result["overall_result"] == "warning"
