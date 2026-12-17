"""End-to-end integration tests: research -> position -> evidence -> workpaper -> approval -> filing."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from agent.tools import ToolExecutor
from approval.four_eyes import FourEyesApproval, FourEyesError
from filing_calendar.deadlines import DeadlineTracker
from evidence.chain import EvidenceChain
from evidence.workpaper import WorkpaperGenerator
from models.schemas import (
    ApprovalTier,
    AuthorityCitation,
    AuthorityType,
    EvidenceDocument,
    EvidenceLink,
    RiskLevel,
    TaxPosition,
    TaxType,
    Workpaper,
    WorkpaperStatus,
)
from rules.engine import TaxRulesEngine
from rules.transfer_pricing import TransferPricingEngine
from rules.treaty_network import TreatyNetwork
from xbrl.generator import XBRLGenerator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
@pytest.fixture
def tool_executor() -> ToolExecutor:
    return ToolExecutor()


@pytest.fixture
def rules_engine() -> TaxRulesEngine:
    return TaxRulesEngine()


@pytest.fixture
def tp_engine() -> TransferPricingEngine:
    return TransferPricingEngine()


@pytest.fixture
def treaties() -> TreatyNetwork:
    return TreatyNetwork()


@pytest.fixture
def xbrl_gen() -> XBRLGenerator:
    return XBRLGenerator()


@pytest.fixture
def four_eyes() -> FourEyesApproval:
    return FourEyesApproval()


@pytest.fixture
def evidence_chain() -> EvidenceChain:
    return EvidenceChain()


@pytest.fixture
def deadline_tracker() -> DeadlineTracker:
    return DeadlineTracker()


# ---------------------------------------------------------------------------
# Integration: Research -> Rules -> Calculation
# ---------------------------------------------------------------------------
class TestResearchToCalculation:
    @pytest.mark.asyncio
    async def test_research_gilti_then_calculate(
        self, tool_executor: ToolExecutor, rules_engine: TaxRulesEngine
    ):
        """Research GILTI rules, then calculate US federal tax with GILTI context."""
        # Step 1: Research GILTI
        research = await tool_executor.execute("research_tax_rule", {
            "jurisdiction_code": "US-FED",
            "topic": "GILTI",
        })
        assert research["result_count"] > 0
        gilti_rules = [r for r in research["results"] if "951A" in r["citation_ref"]]
        assert len(gilti_rules) >= 1

        # Step 2: Calculate tax using the rules engine
        calc = rules_engine.calculate_tax(
            "US-FED", "corporate_income",
            taxable_income=Decimal("10000000"),
            deductions={"gilti_deduction": Decimal("500000")},
            credits={"ftc": Decimal("200000")},
        )
        assert Decimal(calc["net_tax_liability"]) > 0
        assert calc["jurisdiction"] == "US-FED"
        assert "IRC" in calc["authority"]

    @pytest.mark.asyncio
    async def test_multi_jurisdiction_research(self, tool_executor: ToolExecutor):
        """Research across multiple jurisdictions."""
        us_result = await tool_executor.execute("research_tax_rule", {
            "jurisdiction_code": "US-FED",
            "topic": "transfer pricing",
        })
        assert us_result["result_count"] > 0

        uk_result = await tool_executor.execute("get_jurisdiction_requirements", {
            "jurisdiction_code": "UK",
        })
        assert uk_result["code"] == "UK"
        assert "corporate_income" in uk_result.get("tax_types", {})


# ---------------------------------------------------------------------------
# Integration: Transfer pricing -> Treaty lookup
# ---------------------------------------------------------------------------
class TestTransferPricingToTreaty:
    @pytest.mark.asyncio
    async def test_tp_analysis_then_treaty_check(
        self, tool_executor: ToolExecutor, tp_engine: TransferPricingEngine, treaties: TreatyNetwork
    ):
        """Run TP analysis, then check treaty for WHT on royalty payments."""
        # Step 1: TP analysis for intercompany services
        tp_result = await tool_executor.execute("check_transfer_pricing", {
            "transaction_type": "services",
            "related_party_country": "GB",
            "tested_party_country": "US",
            "transaction_amount": 5000000,
            "profit_level_indicator": "operating_margin",
            "tested_pli_value": 8.0,
        })
        assert "selected_method" in tp_result
        assert tp_result["tested_party_result"]["within_interquartile_range"] is True

        # Step 2: Check treaty for WHT on potential royalty component
        treaty = treaties.lookup("US", "GB", "royalties")
        assert treaty["treaty_exists"] is True
        assert treaty["provision"]["rate"] == Decimal("0")  # US-UK royalties exempt

        # Step 3: Get WHT rate for dividends
        wht = treaties.get_wht_rate("US", "GB", "dividends", ownership_pct=Decimal("100"))
        assert Decimal(wht["rate"]) == Decimal("0")  # 80%+ ownership -> 0% under treaty


# ---------------------------------------------------------------------------
# Integration: Workpaper -> Evidence chain -> Approval -> Filing
# ---------------------------------------------------------------------------
class TestWorkpaperToFiling:
    @pytest.mark.asyncio
    async def test_full_workpaper_lifecycle(
        self,
        four_eyes: FourEyesApproval,
        evidence_chain: EvidenceChain,
        db_session,
        make_workpaper,
        make_tax_position,
        make_citation,
        make_evidence_document,
        make_evidence_link,
    ):
        """Full lifecycle: create WP -> add position -> add evidence -> prepare -> submit -> review -> approve -> file."""
        # Step 1: Create workpaper
        wp = make_workpaper(
            materiality_amount=Decimal("500000"),
            title="GILTI Workpaper - Full Lifecycle",
        )
        db_session.add(wp)
        await db_session.flush()
        assert wp.status == WorkpaperStatus.DRAFT

        # Step 2: Add tax position
        pos = make_tax_position(
            wp.id,
            description="GILTI inclusion for SG subsidiary",
            amount=Decimal("2350000"),
            risk_level=RiskLevel.MEDIUM,
        )
        db_session.add(pos)
        await db_session.flush()

        # Step 3: Add citation
        cit = make_citation(
            pos.id,
            authority_type=AuthorityType.STATUTE,
            citation_ref="IRC Sec. 951A",
            title="GILTI",
        )
        db_session.add(cit)
        await db_session.flush()

        # Step 4: Add evidence document
        doc = make_evidence_document(
            filename="gilti_calculation.xlsx",
            content_type="application/vnd.ms-excel",
        )
        db_session.add(doc)
        await db_session.flush()

        link = make_evidence_link(pos.id, doc.id, link_type="calculation")
        db_session.add(link)
        await db_session.flush()

        # Step 5: Verify evidence chain
        chain = await evidence_chain.get_chain(db_session, pos.id)
        assert chain["chain_complete"] is True
        assert len(chain["citations"]) == 1
        assert len(chain["supporting_documents"]) == 1
        chain_hash = chain["chain_hash"]
        assert len(chain_hash) == 64

        # Step 6: Verify chain integrity
        integrity = await evidence_chain.verify_chain_integrity(db_session, pos.id, chain_hash)
        assert integrity["integrity_valid"] is True

        # Step 7: Prepare workpaper
        wp = await four_eyes.prepare(db_session, wp.id, "preparer_a")
        assert wp.status == WorkpaperStatus.PREPARED
        assert wp.approval_tier == ApprovalTier.MANAGER

        # Step 8: Submit for review
        wp = await four_eyes.submit_for_review(db_session, wp.id, "preparer_a", "Ready for manager review")
        assert wp.status == WorkpaperStatus.SUBMITTED

        # Step 9: Begin review (different person)
        wp = await four_eyes.begin_review(db_session, wp.id, "manager_b")
        assert wp.status == WorkpaperStatus.UNDER_REVIEW

        # Step 10: Approve
        wp = await four_eyes.approve(db_session, wp.id, "manager_b", "GILTI analysis is correct")
        assert wp.status == WorkpaperStatus.APPROVED

        # Step 11: File
        wp = await four_eyes.mark_filed(db_session, wp.id, "filer_c", "E-filed to IRS")
        assert wp.status == WorkpaperStatus.FILED

        # Step 12: Verify review history
        history = await four_eyes.get_review_history(db_session, wp.id)
        assert len(history) == 5  # prepare, submit, begin_review, approve, file
        statuses = [(e["from_status"], e["to_status"]) for e in history]
        assert statuses == [
            ("draft", "prepared"),
            ("prepared", "submitted"),
            ("submitted", "under_review"),
            ("under_review", "approved"),
            ("approved", "filed"),
        ]


# ---------------------------------------------------------------------------
# Integration: Return-and-resubmit flow
# ---------------------------------------------------------------------------
class TestReturnAndResubmit:
    @pytest.mark.asyncio
    async def test_return_revise_resubmit_approve(
        self,
        four_eyes: FourEyesApproval,
        db_session,
        make_workpaper,
    ):
        """WP returned for revision, revised, resubmitted, approved."""
        wp = make_workpaper(materiality_amount=Decimal("1500000"))
        db_session.add(wp)
        await db_session.flush()

        # Prepare and submit
        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        assert wp.approval_tier == ApprovalTier.PARTNER
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")
        await four_eyes.begin_review(db_session, wp.id, "partner_b")

        # Return
        wp = await four_eyes.return_for_revision(
            db_session, wp.id, "partner_b", "Missing BEAT analysis"
        )
        assert wp.status == WorkpaperStatus.RETURNED

        # Re-prepare (transition: returned -> prepared)
        wp.status = WorkpaperStatus.PREPARED
        await db_session.flush()

        # Resubmit
        wp = await four_eyes.submit_for_review(db_session, wp.id, "preparer_a", "Added BEAT analysis")
        assert wp.status == WorkpaperStatus.SUBMITTED

        # Re-review and approve
        await four_eyes.begin_review(db_session, wp.id, "partner_b")
        wp = await four_eyes.approve(db_session, wp.id, "partner_b", "Complete now")
        assert wp.status == WorkpaperStatus.APPROVED


# ---------------------------------------------------------------------------
# Integration: Calculation -> XBRL generation
# ---------------------------------------------------------------------------
class TestCalculationToXBRL:
    def test_us_calculation_to_xbrl(self, rules_engine: TaxRulesEngine, xbrl_gen: XBRLGenerator):
        """Calculate US tax, then generate XBRL with the results."""
        # Step 1: Calculate
        calc = rules_engine.calculate_tax(
            "US-FED", "corporate_income",
            taxable_income=Decimal("10000000"),
            deductions={"depreciation": Decimal("1000000")},
            credits={"ftc": Decimal("300000")},
        )
        net_tax = Decimal(calc["net_tax_liability"])
        pretax = Decimal(calc["adjusted_taxable_income"])

        # Step 2: Generate XBRL
        from datetime import date
        xml_str = xbrl_gen.generate_us_gaap_instance(
            entity_name="Test Corp",
            entity_cik="0001234567",
            period_start=date(2025, 1, 1),
            period_end=date(2025, 12, 31),
            line_items={
                "income_loss_before_income_taxes": pretax,
                "income_tax_expense_benefit": net_tax,
                "current_federal_tax_expense_benefit": net_tax,
            },
        )
        assert str(net_tax) in xml_str
        assert str(pretax) in xml_str
        assert "us-gaap:IncomeTaxExpenseBenefit" in xml_str

    def test_uk_calculation_to_ixbrl(self, rules_engine: TaxRulesEngine, xbrl_gen: XBRLGenerator):
        """Calculate UK tax, then generate iXBRL CT600."""
        calc = rules_engine.calculate_tax("UK", "corporate_income", taxable_income=Decimal("5000000"))
        net_tax = Decimal(calc["net_tax_liability"])

        from datetime import date
        html = xbrl_gen.generate_uk_ixbrl(
            entity_name="UK Test Ltd",
            company_number="12345678",
            utr="1234567890",
            period_start=date(2025, 4, 1),
            period_end=date(2026, 3, 31),
            line_items={
                "turnover": Decimal("20000000"),
                "trading_profits": Decimal("5000000"),
                "total_profits": Decimal("5000000"),
                "corporation_tax_chargeable": net_tax,
                "tax_payable": net_tax,
            },
        )
        assert str(net_tax) in html
        assert "uk-ct:NetCorporationTaxLiability" in html
        assert "ix:nonFraction" in html


# ---------------------------------------------------------------------------
# Integration: Batch evidence validation for workpaper
# ---------------------------------------------------------------------------
class TestBatchEvidenceValidation:
    @pytest.mark.asyncio
    async def test_batch_validate_complete_workpaper(
        self,
        evidence_chain: EvidenceChain,
        db_session,
        make_workpaper,
        make_tax_position,
        make_citation,
    ):
        """All positions in a workpaper have complete evidence chains."""
        wp = make_workpaper()
        db_session.add(wp)
        await db_session.flush()

        for i in range(3):
            pos = make_tax_position(wp.id, description=f"Position {i + 1}")
            db_session.add(pos)
            await db_session.flush()
            cit = make_citation(pos.id)
            db_session.add(cit)
            await db_session.flush()

        result = await evidence_chain.batch_validate(db_session, wp.id)
        assert result["total_positions"] == 3
        assert result["complete_chains"] == 3
        assert result["incomplete_chains"] == 0
        assert result["all_chains_complete"] is True

    @pytest.mark.asyncio
    async def test_batch_validate_incomplete_workpaper(
        self,
        evidence_chain: EvidenceChain,
        db_session,
        make_workpaper,
        make_tax_position,
        make_citation,
    ):
        """One position lacks a citation, making the workpaper incomplete."""
        wp = make_workpaper()
        db_session.add(wp)
        await db_session.flush()

        pos1 = make_tax_position(wp.id, description="With citation")
        pos2 = make_tax_position(wp.id, description="Without citation")
        db_session.add_all([pos1, pos2])
        await db_session.flush()

        cit = make_citation(pos1.id)
        db_session.add(cit)
        await db_session.flush()

        result = await evidence_chain.batch_validate(db_session, wp.id)
        assert result["all_chains_complete"] is False
        assert result["incomplete_chains"] == 1


# ---------------------------------------------------------------------------
# Integration: Treaty -> Filing deadlines
# ---------------------------------------------------------------------------
class TestTreatyToDeadlines:
    @pytest.mark.asyncio
    async def test_treaty_check_then_deadlines(
        self, tool_executor: ToolExecutor, treaties: TreatyNetwork, deadline_tracker: DeadlineTracker
    ):
        """Check a treaty, then look up filing deadlines for the relevant jurisdictions."""
        # Step 1: Look up US-UK treaty
        treaty = treaties.lookup("US", "GB")
        assert treaty["treaty_exists"] is True

        # Step 2: Get filing deadlines for both jurisdictions
        us_deadlines = deadline_tracker.get_upcoming(
            jurisdiction_code="US-FED", days_ahead=365, tax_year=2025
        )
        assert len(us_deadlines["deadlines"]) > 0

        uk_deadlines = deadline_tracker.get_upcoming(
            jurisdiction_code="UK", days_ahead=365, tax_year=2025
        )
        assert len(uk_deadlines["deadlines"]) > 0


# ---------------------------------------------------------------------------
# Integration: Multi-state US tax calculation
# ---------------------------------------------------------------------------
class TestMultiStateCalculation:
    def test_us_fed_plus_state_calculation(self, rules_engine: TaxRulesEngine):
        """Calculate federal + state (CA + NY) tax for a multi-state entity."""
        taxable_income = Decimal("5000000")

        fed_calc = rules_engine.calculate_tax(
            "US-FED", "corporate_income", taxable_income=taxable_income
        )
        ca_calc = rules_engine.calculate_tax(
            "US-CA", "corporate_income", taxable_income=taxable_income
        )
        ny_calc = rules_engine.calculate_tax(
            "US-NY", "corporate_income", taxable_income=taxable_income
        )

        fed_tax = Decimal(fed_calc["net_tax_liability"])
        ca_tax = Decimal(ca_calc["net_tax_liability"])
        ny_tax = Decimal(ny_calc["net_tax_liability"])

        # Federal 21% = 1,050,000
        assert fed_tax == Decimal("1050000.00")
        # CA 8.84% = 442,000
        assert ca_tax == Decimal("442000.00")
        # NY 7.25% = 362,500
        assert ny_tax == Decimal("362500.00")

        total = fed_tax + ca_tax + ny_tax
        assert total > Decimal("1800000")

    def test_all_9_jurisdictions_calculate(self, rules_engine: TaxRulesEngine):
        """Every jurisdiction in the engine can compute a tax amount."""
        codes = ["US-FED", "US-CA", "US-NY", "US-TX", "US-DE", "US-IL", "UK", "DE", "SG"]
        for code in codes:
            calc = rules_engine.calculate_tax(
                code, "corporate_income", taxable_income=Decimal("1000000")
            )
            assert "error" not in calc, f"Error for {code}: {calc.get('error')}"
            assert Decimal(calc["net_tax_liability"]) > 0, f"Zero tax for {code}"


# ---------------------------------------------------------------------------
# Integration: Separation of duties across full flow
# ---------------------------------------------------------------------------
class TestSeparationOfDuties:
    @pytest.mark.asyncio
    async def test_preparer_blocked_at_every_review_stage(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        """Preparer is blocked from reviewing at begin_review stage."""
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        await four_eyes.prepare(db_session, wp.id, "preparer_a")
        await four_eyes.submit_for_review(db_session, wp.id, "preparer_a")

        with pytest.raises(FourEyesError, match="cannot review their own"):
            await four_eyes.begin_review(db_session, wp.id, "preparer_a")

    @pytest.mark.asyncio
    async def test_different_people_for_prepare_review_file(
        self, four_eyes: FourEyesApproval, db_session, make_workpaper
    ):
        """Three different people handle prepare, review, and filing."""
        wp = make_workpaper(materiality_amount=Decimal("200000"))
        db_session.add(wp)
        await db_session.flush()

        wp = await four_eyes.prepare(db_session, wp.id, "analyst_1")
        wp = await four_eyes.submit_for_review(db_session, wp.id, "analyst_1")
        wp = await four_eyes.begin_review(db_session, wp.id, "manager_2")
        wp = await four_eyes.approve(db_session, wp.id, "manager_2")
        wp = await four_eyes.mark_filed(db_session, wp.id, "admin_3")

        assert wp.status == WorkpaperStatus.FILED
        assert wp.preparer_id == "analyst_1"

        history = await four_eyes.get_review_history(db_session, wp.id)
        actors = [e["actor_id"] for e in history]
        assert "analyst_1" in actors
        assert "manager_2" in actors
        assert "admin_3" in actors


# ---------------------------------------------------------------------------
# Integration: Evidence chain integrity across modifications
# ---------------------------------------------------------------------------
class TestChainIntegrityAcrossChanges:
    @pytest.mark.asyncio
    async def test_chain_hash_changes_when_citation_added(
        self,
        evidence_chain: EvidenceChain,
        db_session,
        make_workpaper,
        make_tax_position,
        make_citation,
    ):
        """Adding a citation changes the chain hash, proving tamper detection works."""
        wp = make_workpaper()
        db_session.add(wp)
        await db_session.flush()

        pos = make_tax_position(wp.id)
        db_session.add(pos)
        await db_session.flush()

        cit1 = make_citation(pos.id, citation_ref="IRC Sec. 11(b)")
        db_session.add(cit1)
        await db_session.flush()

        chain1 = await evidence_chain.get_chain(db_session, pos.id)
        hash1 = chain1["chain_hash"]

        # Add a second citation
        cit2 = make_citation(
            pos.id,
            citation_ref="IRC Sec. 951A",
            title="GILTI",
            authority_type=AuthorityType.STATUTE,
        )
        db_session.add(cit2)
        await db_session.flush()

        chain2 = await evidence_chain.get_chain(db_session, pos.id)
        hash2 = chain2["chain_hash"]

        # Hashes must differ
        assert hash1 != hash2
        assert len(chain2["citations"]) == 2

        # Old hash should now fail integrity check
        verify = await evidence_chain.verify_chain_integrity(db_session, pos.id, hash1)
        assert verify["integrity_valid"] is False
        assert "INTEGRITY FAILURE" in verify["note"]

        # New hash should pass
        verify2 = await evidence_chain.verify_chain_integrity(db_session, pos.id, hash2)
        assert verify2["integrity_valid"] is True
