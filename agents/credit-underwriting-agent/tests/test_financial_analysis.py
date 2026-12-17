"""
Tests for integrations/financial_analysis.py — Financial statement parser and mock data.
"""

import pytest
from integrations.financial_analysis import FinancialStatementParser, _KNOWN_FINANCIALS
from models.schemas import FinancialStatement


class TestKnownFinancials:

    @pytest.mark.asyncio
    async def test_acme_returns_three_years(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=3)
        assert len(stmts) == 3

    @pytest.mark.asyncio
    async def test_acme_years_correct(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=3)
        years = {s.fiscal_year for s in stmts}
        assert years == {2021, 2022, 2023}

    @pytest.mark.asyncio
    async def test_acme_revenue_values(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=3)
        latest = next(s for s in stmts if s.fiscal_year == 2023)
        assert latest.income_statement.revenue == 45_000_000

    @pytest.mark.asyncio
    async def test_cornerstone_negative_equity(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Cornerstone Builders", years=3)
        latest = next(s for s in stmts if s.fiscal_year == 2023)
        assert latest.balance_sheet.total_equity < 0

    @pytest.mark.asyncio
    async def test_case_insensitive_lookup(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("ACME MANUFACTURING", years=3)
        assert len(stmts) == 3

    @pytest.mark.asyncio
    async def test_fewer_years_requested(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=1)
        assert len(stmts) == 1


class TestStatementStructure:

    @pytest.mark.asyncio
    async def test_income_statement_populated(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=1)
        inc = stmts[0].income_statement
        assert inc.revenue > 0
        assert inc.cost_of_goods_sold > 0
        assert inc.gross_profit > 0
        assert inc.ebitda > 0
        assert inc.ebit > 0
        assert inc.net_income != 0

    @pytest.mark.asyncio
    async def test_balance_sheet_populated(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=1)
        bal = stmts[0].balance_sheet
        assert bal.total_assets > 0
        assert bal.total_current_assets > 0
        assert bal.total_current_liabilities > 0
        assert bal.total_liabilities > 0

    @pytest.mark.asyncio
    async def test_cash_flow_populated(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=1)
        cf = stmts[0].cash_flow
        assert cf.operating_cash_flow != 0
        assert cf.capital_expenditures < 0  # CapEx is negative

    @pytest.mark.asyncio
    async def test_accounting_identity(self):
        """Total Assets should approximately equal Total Liabilities + Equity."""
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Acme Manufacturing", years=1)
        bal = stmts[0].balance_sheet
        assert abs(bal.total_assets - bal.total_liabilities_and_equity) < 1.0


class TestSyntheticFinancials:

    @pytest.mark.asyncio
    async def test_unknown_generates_data(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Totally Unknown Corp", years=3)
        assert len(stmts) == 3

    @pytest.mark.asyncio
    async def test_synthetic_deterministic(self):
        parser = FinancialStatementParser()
        stmts1 = await parser.get_financials("Synthetic Corp ABC", years=3)
        stmts2 = await parser.get_financials("Synthetic Corp ABC", years=3)
        assert stmts1[0].income_statement.revenue == stmts2[0].income_statement.revenue

    @pytest.mark.asyncio
    async def test_synthetic_different_for_different_names(self):
        parser = FinancialStatementParser()
        stmts_a = await parser.get_financials("Company Alpha", years=1)
        stmts_b = await parser.get_financials("Company Beta", years=1)
        assert stmts_a[0].income_statement.revenue != stmts_b[0].income_statement.revenue

    @pytest.mark.asyncio
    async def test_synthetic_positive_revenue(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Random Business Inc", years=3)
        for s in stmts:
            assert s.income_statement.revenue > 0

    @pytest.mark.asyncio
    async def test_synthetic_balance_sheet_valid(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Random Business Inc", years=1)
        bal = stmts[0].balance_sheet
        assert bal.total_assets > 0
        assert bal.total_current_assets > 0

    @pytest.mark.asyncio
    async def test_synthetic_growth_over_years(self):
        parser = FinancialStatementParser()
        stmts = await parser.get_financials("Growth Corp", years=3)
        revenues = sorted([(s.fiscal_year, s.income_statement.revenue) for s in stmts])
        # Revenue should grow year over year
        assert revenues[-1][1] > revenues[0][1]
