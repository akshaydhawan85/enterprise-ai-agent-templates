"""Tests for reimbursement calculation: 17 tests covering RVU, conversion factors, fee schedules."""

import pytest
from app.tools.calculate_reimbursement import calculate_reimbursement, GPCI_TABLE, MEDICARE_INPATIENT_BASE_RATE


class TestProfessionalReimbursement:
    @pytest.mark.asyncio
    async def test_single_em_code(self):
        result = await calculate_reimbursement(procedure_codes=["99214"])
        assert result["summary"]["professional_payment"] > 0
        assert result["summary"]["total_rvu"] > 0

    @pytest.mark.asyncio
    async def test_surgical_code(self):
        result = await calculate_reimbursement(procedure_codes=["27447"])
        assert result["summary"]["professional_payment"] > 100
        assert result["line_items"][0]["global_period"] == 90

    @pytest.mark.asyncio
    async def test_multiple_codes(self):
        result = await calculate_reimbursement(procedure_codes=["99214", "93000"])
        assert len(result["line_items"]) == 2
        total = sum(item["payment"] for item in result["line_items"])
        assert total > 0

    @pytest.mark.asyncio
    async def test_rvu_components(self):
        result = await calculate_reimbursement(procedure_codes=["99214"])
        summary = result["summary"]
        assert summary["total_work_rvu"] > 0
        assert summary["total_pe_rvu"] > 0
        assert summary["total_mp_rvu"] > 0

    @pytest.mark.asyncio
    async def test_unknown_code(self):
        result = await calculate_reimbursement(procedure_codes=["00000"])
        assert result["line_items"][0]["payment"] == 0.0


class TestGPCIAdjustment:
    @pytest.mark.asyncio
    async def test_national_average(self):
        result = await calculate_reimbursement(procedure_codes=["99214"], locality="0000000")
        assert result["gpci"]["work_gpci"] == 1.0

    @pytest.mark.asyncio
    async def test_high_cost_area(self):
        result = await calculate_reimbursement(procedure_codes=["99214"], locality="3600101")
        assert result["gpci"]["work_gpci"] > 1.0
        # Manhattan should have higher payment
        nat_result = await calculate_reimbursement(procedure_codes=["99214"], locality="0000000")
        assert result["summary"]["professional_payment"] > nat_result["summary"]["professional_payment"]

    @pytest.mark.asyncio
    async def test_gpci_fallback(self):
        result = await calculate_reimbursement(procedure_codes=["99214"], locality="9999999")
        assert result["gpci"]["work_gpci"] == 1.0  # Falls back to national


class TestDRGPayment:
    @pytest.mark.asyncio
    async def test_drg_inpatient(self):
        result = await calculate_reimbursement(
            procedure_codes=["27447"], drg_code="470", encounter_type="inpatient",
        )
        assert result["drg_payment"] is not None
        assert result["drg_payment"]["relative_weight"] > 0
        expected = MEDICARE_INPATIENT_BASE_RATE * result["drg_payment"]["relative_weight"]
        assert abs(result["drg_payment"]["payment"] - expected) < 0.01

    @pytest.mark.asyncio
    async def test_drg_not_for_outpatient(self):
        result = await calculate_reimbursement(
            procedure_codes=["99214"], drg_code="470", encounter_type="outpatient",
        )
        assert result["drg_payment"] is None


class TestAPCPayment:
    @pytest.mark.asyncio
    async def test_apc_outpatient(self):
        result = await calculate_reimbursement(
            procedure_codes=["45385"], encounter_type="outpatient",
        )
        assert result["apc_payment"] is not None
        assert result["apc_payment"]["total_facility_payment"] > 0

    @pytest.mark.asyncio
    async def test_no_apc_inpatient(self):
        result = await calculate_reimbursement(
            procedure_codes=["45385"], encounter_type="inpatient",
        )
        assert result["apc_payment"] is None


class TestModifierAdjustments:
    @pytest.mark.asyncio
    async def test_bilateral_modifier(self):
        result = await calculate_reimbursement(
            procedure_codes=["27447"], modifiers={"27447": ["50"]},
        )
        # Bilateral should be 150%
        single = await calculate_reimbursement(procedure_codes=["27447"])
        assert result["line_items"][0]["payment"] > single["line_items"][0]["payment"]

    @pytest.mark.asyncio
    async def test_professional_component(self):
        result = await calculate_reimbursement(
            procedure_codes=["71046"], modifiers={"71046": ["26"]},
        )
        assert any("Professional" in a for a in result["line_items"][0]["adjustments"])


class TestMPPR:
    @pytest.mark.asyncio
    async def test_mppr_reduction(self):
        result = await calculate_reimbursement(procedure_codes=["27447", "44970"])
        adjustments = []
        for item in result["line_items"]:
            adjustments.extend(item["adjustments"])
        assert any("MPPR" in a for a in adjustments)
