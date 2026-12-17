"""
Credit Underwriting Agent — Financial Statement Parser
Generates mock financial statements (income statement, balance sheet, cash flow)
for demo borrowers. In production, would ingest from OCR/ERP integrations.
"""

from __future__ import annotations

import hashlib
from datetime import date
from typing import Optional

from models.schemas import (
    BalanceSheet,
    CashFlowStatement,
    FinancialStatement,
    IncomeStatement,
)


# -- Known borrower financials (3-year mock) ----------------------------------

_KNOWN_FINANCIALS: dict[str, list[dict]] = {
    "acme manufacturing": [
        {
            "year": 2023,
            "revenue": 45_000_000, "cogs": 29_250_000, "opex": 8_100_000,
            "da": 2_700_000, "interest": 960_000, "tax_rate": 0.25,
            "cash": 3_200_000, "ar": 6_750_000, "inventory": 4_500_000,
            "other_ca": 800_000, "ppe": 18_000_000, "intangibles": 2_000_000,
            "other_lta": 1_500_000, "ap": 3_600_000, "std": 1_200_000,
            "cpltd": 1_500_000, "other_cl": 2_000_000, "ltd": 10_500_000,
            "other_ltl": 1_200_000, "equity": 16_750_000,
            "capex": -3_500_000, "div": -1_000_000,
        },
        {
            "year": 2022,
            "revenue": 42_000_000, "cogs": 27_720_000, "opex": 7_560_000,
            "da": 2_520_000, "interest": 1_050_000, "tax_rate": 0.25,
            "cash": 2_800_000, "ar": 6_300_000, "inventory": 4_200_000,
            "other_ca": 700_000, "ppe": 17_500_000, "intangibles": 2_200_000,
            "other_lta": 1_400_000, "ap": 3_360_000, "std": 1_000_000,
            "cpltd": 1_400_000, "other_cl": 1_800_000, "ltd": 11_200_000,
            "other_ltl": 1_100_000, "equity": 15_440_000,
            "capex": -3_000_000, "div": -900_000,
        },
        {
            "year": 2021,
            "revenue": 38_000_000, "cogs": 25_460_000, "opex": 6_840_000,
            "da": 2_280_000, "interest": 1_140_000, "tax_rate": 0.25,
            "cash": 2_400_000, "ar": 5_700_000, "inventory": 3_800_000,
            "other_ca": 600_000, "ppe": 17_000_000, "intangibles": 2_400_000,
            "other_lta": 1_300_000, "ap": 3_040_000, "std": 900_000,
            "cpltd": 1_300_000, "other_cl": 1_600_000, "ltd": 11_800_000,
            "other_ltl": 1_000_000, "equity": 14_160_000,
            "capex": -2_800_000, "div": -800_000,
        },
    ],
    "cornerstone builders": [
        {
            "year": 2023,
            "revenue": 6_000_000, "cogs": 4_500_000, "opex": 1_200_000,
            "da": 300_000, "interest": 380_000, "tax_rate": 0.22,
            "cash": 200_000, "ar": 1_500_000, "inventory": 800_000,
            "other_ca": 100_000, "ppe": 2_000_000, "intangibles": 100_000,
            "other_lta": 50_000, "ap": 900_000, "std": 500_000,
            "cpltd": 400_000, "other_cl": 300_000, "ltd": 3_000_000,
            "other_ltl": 200_000, "equity": -450_000,
            "capex": -200_000, "div": 0,
        },
        {
            "year": 2022,
            "revenue": 7_500_000, "cogs": 5_250_000, "opex": 1_350_000,
            "da": 280_000, "interest": 350_000, "tax_rate": 0.22,
            "cash": 350_000, "ar": 1_800_000, "inventory": 900_000,
            "other_ca": 100_000, "ppe": 2_100_000, "intangibles": 120_000,
            "other_lta": 50_000, "ap": 1_050_000, "std": 400_000,
            "cpltd": 350_000, "other_cl": 350_000, "ltd": 2_800_000,
            "other_ltl": 180_000, "equity": 290_000,
            "capex": -250_000, "div": 0,
        },
        {
            "year": 2021,
            "revenue": 8_200_000, "cogs": 5_740_000, "opex": 1_394_000,
            "da": 260_000, "interest": 320_000, "tax_rate": 0.22,
            "cash": 500_000, "ar": 1_640_000, "inventory": 820_000,
            "other_ca": 100_000, "ppe": 2_200_000, "intangibles": 140_000,
            "other_lta": 50_000, "ap": 984_000, "std": 350_000,
            "cpltd": 320_000, "other_cl": 300_000, "ltd": 2_600_000,
            "other_ltl": 160_000, "equity": 736_000,
            "capex": -300_000, "div": 0,
        },
    ],
}


def _seed(name: str) -> int:
    h = hashlib.md5(name.lower().encode()).hexdigest()
    return int(h[:8], 16)


def _build_statement(data: dict) -> FinancialStatement:
    """Build a complete FinancialStatement from raw data dict."""
    year = data["year"]
    revenue = data["revenue"]
    cogs = data["cogs"]
    gross_profit = revenue - cogs
    opex = data["opex"]
    da = data["da"]
    ebitda = gross_profit - opex + da
    ebit = ebitda - da
    interest = data["interest"]
    pre_tax = ebit - interest
    tax = max(0, pre_tax * data["tax_rate"])
    net_income = pre_tax - tax

    # Balance sheet
    total_ca = data["cash"] + data["ar"] + data["inventory"] + data["other_ca"]
    total_assets = total_ca + data["ppe"] + data["intangibles"] + data["other_lta"]
    total_cl = data["ap"] + data["std"] + data["cpltd"] + data["other_cl"]
    total_liabilities = total_cl + data["ltd"] + data["other_ltl"]
    equity = data["equity"]
    total_le = total_liabilities + equity

    # Cash flow
    wc_change = -(data["ar"] * 0.05 + data["inventory"] * 0.03 - data["ap"] * 0.04)
    ocf = net_income + da + wc_change
    capex = data["capex"]
    icf = capex
    debt_issued = data.get("debt_issued", 0)
    debt_repaid = data.get("debt_repaid", -abs(data.get("cpltd", 0)))
    div = data["div"]
    fcf = capex + ocf  # capex is negative
    ncf = ocf + icf + debt_issued + debt_repaid + div

    return FinancialStatement(
        fiscal_year=year,
        income_statement=IncomeStatement(
            period_end=date(year, 12, 31),
            revenue=revenue,
            cost_of_goods_sold=cogs,
            gross_profit=gross_profit,
            operating_expenses=opex,
            ebitda=ebitda,
            depreciation_amortization=da,
            ebit=ebit,
            interest_expense=interest,
            pre_tax_income=pre_tax,
            tax_expense=tax,
            net_income=net_income,
        ),
        balance_sheet=BalanceSheet(
            as_of_date=date(year, 12, 31),
            cash_and_equivalents=data["cash"],
            accounts_receivable=data["ar"],
            inventory=data["inventory"],
            other_current_assets=data["other_ca"],
            total_current_assets=total_ca,
            property_plant_equipment=data["ppe"],
            intangible_assets=data["intangibles"],
            other_long_term_assets=data["other_lta"],
            total_assets=total_assets,
            accounts_payable=data["ap"],
            short_term_debt=data["std"],
            current_portion_ltdp=data["cpltd"],
            other_current_liabilities=data["other_cl"],
            total_current_liabilities=total_cl,
            long_term_debt=data["ltd"],
            other_long_term_liabilities=data["other_ltl"],
            total_liabilities=total_liabilities,
            total_equity=equity,
            total_liabilities_and_equity=total_le,
        ),
        cash_flow=CashFlowStatement(
            period_end=date(year, 12, 31),
            net_income=net_income,
            depreciation_amortization=da,
            changes_in_working_capital=wc_change,
            operating_cash_flow=ocf,
            capital_expenditures=capex,
            acquisitions=0,
            investing_cash_flow=icf,
            debt_issued=debt_issued,
            debt_repaid=debt_repaid,
            dividends_paid=div,
            financing_cash_flow=debt_issued + debt_repaid + div,
            net_change_in_cash=ncf,
            free_cash_flow=fcf,
        ),
    )


class FinancialStatementParser:
    """Mock financial statement parser.

    In production, this would integrate with OCR pipelines (e.g., AWS Textract)
    or ERP APIs (SAP, Oracle) to ingest financial data.
    """

    async def get_financials(
        self,
        business_name: str,
        years: int = 3,
    ) -> list[FinancialStatement]:
        """Retrieve financial statements for a business (3-year history)."""
        key = business_name.lower().strip()

        if key in _KNOWN_FINANCIALS:
            data_list = _KNOWN_FINANCIALS[key][:years]
            return [_build_statement(d) for d in data_list]

        # Generate synthetic financials
        return self._generate_synthetic(business_name, years)

    def _generate_synthetic(
        self, business_name: str, years: int
    ) -> list[FinancialStatement]:
        """Generate synthetic financial statements for unknown borrowers."""
        seed = _seed(business_name)
        base_revenue = 5_000_000 + (seed % 100_000_000)
        growth_rate = 0.03 + (seed % 15) / 100  # 3-18% growth
        gross_margin = 0.25 + (seed % 30) / 100  # 25-55%
        opex_pct = 0.10 + (seed % 15) / 100  # 10-25%
        da_pct = 0.04 + (seed % 4) / 100  # 4-8%
        interest_pct = 0.015 + (seed % 3) / 100  # 1.5-4.5%
        tax_rate = 0.21 + (seed % 8) / 100

        results = []
        current_year = date.today().year - 1

        for i in range(years):
            yr = current_year - i
            revenue = base_revenue * ((1 + growth_rate) ** (years - 1 - i))
            cogs = revenue * (1 - gross_margin)
            opex = revenue * opex_pct
            da = revenue * da_pct
            interest = base_revenue * 0.3 * interest_pct  # interest on ~30% debt load
            cash = revenue * 0.06
            ar = revenue * (0.10 + (seed % 8) / 100)
            inv = cogs * (0.08 + (seed % 6) / 100)
            ppe = revenue * 0.35
            equity = revenue * (0.15 + (seed % 20) / 100)
            ltd = revenue * 0.25
            ap = cogs * 0.08

            data = {
                "year": yr,
                "revenue": revenue, "cogs": cogs, "opex": opex,
                "da": da, "interest": interest, "tax_rate": tax_rate,
                "cash": cash, "ar": ar, "inventory": inv,
                "other_ca": revenue * 0.02, "ppe": ppe,
                "intangibles": revenue * 0.05, "other_lta": revenue * 0.02,
                "ap": ap, "std": revenue * 0.03,
                "cpltd": ltd * 0.1, "other_cl": revenue * 0.04,
                "ltd": ltd, "other_ltl": revenue * 0.02,
                "equity": equity,
                "capex": -(revenue * 0.06), "div": -(revenue * 0.02),
            }
            results.append(_build_statement(data))

        return results
