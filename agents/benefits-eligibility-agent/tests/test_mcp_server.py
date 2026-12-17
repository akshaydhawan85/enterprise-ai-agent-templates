"""Tests for the MCP server tools – 16 tests."""

import pytest

from app.tools.screen_programs import screen_programs
from app.tools.calculate_income import calculate_income
from app.tools.calculate_benefit import calculate_benefit
from app.tools.check_resources import check_resources
from app.tools.verify_documents import verify_documents
from app.tools.schedule_review import schedule_review
from app.tools.generate_notice import generate_notice
from app.tools.determine_eligibility import determine_eligibility


class TestScreenProgramsTool:
    @pytest.mark.asyncio
    async def test_basic_screening(self):
        result = await screen_programs(
            applicant={"name": "Test User", "date_of_birth": "1990-01-01"},
            income=[{"type": "earned_wages", "amount_monthly": 1500}],
        )
        assert "programs" in result
        assert "eligible_programs" in result

    @pytest.mark.asyncio
    async def test_with_household(self):
        result = await screen_programs(
            applicant={"name": "Test", "date_of_birth": "1990-01-01"},
            household_members=[
                {"name": "Child", "date_of_birth": "2020-01-01", "relationship": "child"},
            ],
            income=[{"type": "earned_wages", "amount_monthly": 1000}],
        )
        assert len(result["programs"]) > 0

    @pytest.mark.asyncio
    async def test_specific_programs(self):
        result = await screen_programs(
            applicant={"name": "Test", "date_of_birth": "1990-01-01"},
            programs=["SNAP", "Medicaid"],
        )
        assert "SNAP" in result["programs"]
        assert "Medicaid" in result["programs"]


class TestCalculateIncomeTool:
    @pytest.mark.asyncio
    async def test_basic_income(self):
        result = await calculate_income(
            income_items=[{"type": "earned_wages", "amount_monthly": 2000}],
            household_size=1,
        )
        assert result["gross_income"]["total_earned"] == 2000
        assert result["net_income"] < 2000

    @pytest.mark.asyncio
    async def test_with_deductions(self):
        result = await calculate_income(
            income_items=[{"type": "earned_wages", "amount_monthly": 2000}],
            household_size=3,
            shelter_costs=800,
            dependent_care_costs=200,
        )
        assert result["deductions"]["total_deductions"] > 0


class TestCalculateBenefitTool:
    @pytest.mark.asyncio
    async def test_snap_benefit(self):
        result = await calculate_benefit(program="SNAP", household_size=3, net_income=900)
        assert result["monthly_amount"] > 0

    @pytest.mark.asyncio
    async def test_medicaid_coverage(self):
        result = await calculate_benefit(program="Medicaid", coverage_group="adult_expansion")
        assert result["coverage_type"] is not None


class TestCheckResourcesTool:
    @pytest.mark.asyncio
    async def test_passes_snap(self):
        result = await check_resources(bank_accounts=1000, cash_on_hand=200)
        assert result["passes_resource_test"]

    @pytest.mark.asyncio
    async def test_fails_snap(self):
        result = await check_resources(bank_accounts=3000, stocks_bonds=500)
        assert not result["passes_resource_test"]


class TestVerifyDocumentsTool:
    @pytest.mark.asyncio
    async def test_generates_checklist(self):
        result = await verify_documents(programs=["SNAP"], has_earned_income=True)
        assert len(result["requirements"]) > 0
        assert result["total_required"] > 0

    @pytest.mark.asyncio
    async def test_expedited_checklist(self):
        result = await verify_documents(programs=["SNAP"], is_expedited=True)
        assert result["is_expedited"]
        assert result["can_approve_partial"]


class TestScheduleReviewTool:
    @pytest.mark.asyncio
    async def test_schedule_snap(self):
        result = await schedule_review(case_id="C-1", program="SNAP", certification_start="2024-01-01")
        assert result["certification_period"]["months"] == 12

    @pytest.mark.asyncio
    async def test_schedule_tanf_time_limit(self):
        result = await schedule_review(case_id="C-1", program="TANF", certification_start="2024-01-01", tanf_months_used=55)
        assert "Warning" in result["tanf_time_limit"]["message"]


class TestGenerateNoticeTool:
    @pytest.mark.asyncio
    async def test_approval(self):
        result = await generate_notice(notice_type="approval", program="SNAP", applicant_name="John Doe")
        assert "APPROVED" in result["content"]

    @pytest.mark.asyncio
    async def test_denial(self):
        result = await generate_notice(notice_type="denial", program="SNAP", applicant_name="John Doe", denial_reasons=["Over income"])
        assert "DENIED" in result["content"]


class TestDetermineEligibilityTool:
    @pytest.mark.asyncio
    async def test_snap_determination(self):
        result = await determine_eligibility(
            program="SNAP",
            applicant={"name": "Test", "date_of_birth": "1990-01-01"},
            income=[{"type": "earned_wages", "amount_monthly": 1000}],
        )
        assert "is_eligible" in result
        assert "household_size" in result
