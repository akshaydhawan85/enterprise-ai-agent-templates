"""XBRL taxonomy mapping and instance document generation."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom.minidom import parseString


# ---------------------------------------------------------------------------
# US GAAP XBRL Taxonomy Mapping (Income Tax related)
# ---------------------------------------------------------------------------
US_GAAP_TAX_TAGS: dict[str, dict[str, str]] = {
    "income_tax_expense_benefit": {
        "tag": "us-gaap:IncomeTaxExpenseBenefit",
        "label": "Income Tax Expense (Benefit)",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "debit",
    },
    "current_income_tax_expense_benefit": {
        "tag": "us-gaap:CurrentIncomeTaxExpenseBenefit",
        "label": "Current Income Tax Expense (Benefit)",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "debit",
    },
    "deferred_income_tax_expense_benefit": {
        "tag": "us-gaap:DeferredIncomeTaxExpenseBenefit",
        "label": "Deferred Income Tax Expense (Benefit)",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "debit",
    },
    "current_federal_tax_expense_benefit": {
        "tag": "us-gaap:CurrentFederalTaxExpenseBenefit",
        "label": "Current Federal Tax Expense (Benefit)",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "debit",
    },
    "current_state_and_local_tax_expense_benefit": {
        "tag": "us-gaap:CurrentStateAndLocalTaxExpenseBenefit",
        "label": "Current State and Local Tax Expense (Benefit)",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "debit",
    },
    "current_foreign_tax_expense_benefit": {
        "tag": "us-gaap:CurrentForeignTaxExpenseBenefit",
        "label": "Current Foreign Tax Expense (Benefit)",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "debit",
    },
    "deferred_federal_income_tax_expense_benefit": {
        "tag": "us-gaap:DeferredFederalIncomeTaxExpenseBenefit",
        "label": "Deferred Federal Income Tax Expense (Benefit)",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "debit",
    },
    "deferred_state_and_local_income_tax_expense_benefit": {
        "tag": "us-gaap:DeferredStateAndLocalIncomeTaxExpenseBenefit",
        "label": "Deferred State and Local Income Tax Expense (Benefit)",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "debit",
    },
    "deferred_foreign_income_tax_expense_benefit": {
        "tag": "us-gaap:DeferredForeignIncomeTaxExpenseBenefit",
        "label": "Deferred Foreign Income Tax Expense (Benefit)",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "debit",
    },
    "effective_income_tax_rate_reconciliation": {
        "tag": "us-gaap:EffectiveIncomeTaxRateReconciliationAtFederalStatutoryIncomeTaxRate",
        "label": "Effective Income Tax Rate, Federal Statutory Rate",
        "type": "xbrli:percentItemType",
        "period": "duration",
        "balance": None,
    },
    "income_tax_receivable": {
        "tag": "us-gaap:IncomeTaxReceivable",
        "label": "Income Tax Receivable",
        "type": "xbrli:monetaryItemType",
        "period": "instant",
        "balance": "debit",
    },
    "accrued_income_taxes": {
        "tag": "us-gaap:AccruedIncomeTaxes",
        "label": "Accrued Income Taxes",
        "type": "xbrli:monetaryItemType",
        "period": "instant",
        "balance": "credit",
    },
    "deferred_tax_assets_net": {
        "tag": "us-gaap:DeferredTaxAssetsNet",
        "label": "Deferred Tax Assets, Net",
        "type": "xbrli:monetaryItemType",
        "period": "instant",
        "balance": "debit",
    },
    "deferred_tax_liabilities_net": {
        "tag": "us-gaap:DeferredIncomeTaxLiabilities",
        "label": "Deferred Income Tax Liabilities",
        "type": "xbrli:monetaryItemType",
        "period": "instant",
        "balance": "credit",
    },
    "unrecognized_tax_benefits": {
        "tag": "us-gaap:UnrecognizedTaxBenefits",
        "label": "Unrecognized Tax Benefits (ASC 740-10)",
        "type": "xbrli:monetaryItemType",
        "period": "instant",
        "balance": "credit",
    },
    "income_loss_before_income_taxes": {
        "tag": "us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "label": "Income (Loss) Before Income Taxes",
        "type": "xbrli:monetaryItemType",
        "period": "duration",
        "balance": "credit",
    },
}


# ---------------------------------------------------------------------------
# UK iXBRL Taxonomy Mapping (CT600 elements)
# ---------------------------------------------------------------------------
UK_CT600_TAGS: dict[str, dict[str, str]] = {
    "turnover": {
        "tag": "uk-gaap:Turnover",
        "label": "Turnover / Revenue",
        "ct600_box": "145",
    },
    "trading_profits": {
        "tag": "uk-ct:TradingProfitsLossesAdjusted",
        "label": "Adjusted Trading Profits",
        "ct600_box": "155",
    },
    "total_profits": {
        "tag": "uk-ct:TotalProfits",
        "label": "Total Profits Before Deductions",
        "ct600_box": "315",
    },
    "corporation_tax_chargeable": {
        "tag": "uk-ct:CorporationTaxChargeable",
        "label": "Corporation Tax Chargeable",
        "ct600_box": "430",
    },
    "marginal_relief": {
        "tag": "uk-ct:MarginalRelief",
        "label": "Marginal Relief",
        "ct600_box": "440",
    },
    "tax_payable": {
        "tag": "uk-ct:NetCorporationTaxLiability",
        "label": "Net Corporation Tax Liability",
        "ct600_box": "510",
    },
    "rd_enhanced_expenditure": {
        "tag": "uk-ct:RDEnhancedExpenditure",
        "label": "R&D Enhanced Expenditure",
        "ct600_box": "660",
    },
    "group_relief_claimed": {
        "tag": "uk-ct:GroupReliefClaimed",
        "label": "Group Relief Claimed",
        "ct600_box": "370",
    },
}


class XBRLGenerator:
    """
    Generates XBRL instance documents for tax filings.

    Supports:
    - US GAAP XBRL (for SEC filings / Form 1120 e-file)
    - UK iXBRL (for CT600 submission to HMRC)
    """

    def generate_us_gaap_instance(
        self,
        *,
        entity_name: str,
        entity_cik: str,
        period_start: date,
        period_end: date,
        currency: str = "USD",
        line_items: dict[str, Decimal],
    ) -> str:
        """
        Generate a US GAAP XBRL instance document.

        Args:
            entity_name: Legal entity name.
            entity_cik: SEC Central Index Key.
            period_start: Start of fiscal period.
            period_end: End of fiscal period.
            currency: Reporting currency (ISO 4217).
            line_items: Map of line_item_key -> amount. Keys match US_GAAP_TAX_TAGS.
        """
        # Namespaces
        nsmap = {
            "xbrli": "http://www.xbrl.org/2003/instance",
            "xbrldi": "http://xbrl.org/2006/xbrldi",
            "link": "http://www.xbrl.org/2003/linkbase",
            "xlink": "http://www.w3.org/1999/xlink",
            "us-gaap": "http://fasb.org/us-gaap/2024",
            "dei": "http://xbrl.sec.gov/dei/2024",
            "iso4217": "http://www.xbrl.org/2003/iso4217",
        }

        root = Element("xbrli:xbrl")
        for prefix, uri in nsmap.items():
            root.set(f"xmlns:{prefix}", uri)

        # Schema references
        schema_ref = SubElement(root, "link:schemaRef")
        schema_ref.set("xlink:type", "simple")
        schema_ref.set("xlink:href", "https://xbrl.fasb.org/us-gaap/2024/us-gaap-2024.xsd")

        # Context — duration
        duration_ctx_id = "FY_Duration"
        ctx_duration = SubElement(root, "xbrli:context")
        ctx_duration.set("id", duration_ctx_id)
        entity_el = SubElement(ctx_duration, "xbrli:entity")
        identifier = SubElement(entity_el, "xbrli:identifier")
        identifier.set("scheme", "http://www.sec.gov/CIK")
        identifier.text = entity_cik
        period_el = SubElement(ctx_duration, "xbrli:period")
        start_el = SubElement(period_el, "xbrli:startDate")
        start_el.text = period_start.isoformat()
        end_el = SubElement(period_el, "xbrli:endDate")
        end_el.text = period_end.isoformat()

        # Context — instant (period end)
        instant_ctx_id = "FY_Instant"
        ctx_instant = SubElement(root, "xbrli:context")
        ctx_instant.set("id", instant_ctx_id)
        entity_el2 = SubElement(ctx_instant, "xbrli:entity")
        identifier2 = SubElement(entity_el2, "xbrli:identifier")
        identifier2.set("scheme", "http://www.sec.gov/CIK")
        identifier2.text = entity_cik
        period_el2 = SubElement(ctx_instant, "xbrli:period")
        instant_el = SubElement(period_el2, "xbrli:instant")
        instant_el.text = period_end.isoformat()

        # Unit
        unit_id = f"U_{currency}"
        unit_el = SubElement(root, "xbrli:unit")
        unit_el.set("id", unit_id)
        measure = SubElement(unit_el, "xbrli:measure")
        measure.text = f"iso4217:{currency}"

        # Percent unit
        pct_unit_id = "U_Pure"
        pct_unit = SubElement(root, "xbrli:unit")
        pct_unit.set("id", pct_unit_id)
        pct_measure = SubElement(pct_unit, "xbrli:measure")
        pct_measure.text = "xbrli:pure"

        # Entity info (DEI elements)
        entity_name_el = SubElement(root, "dei:EntityRegistrantName")
        entity_name_el.set("contextRef", duration_ctx_id)
        entity_name_el.text = entity_name

        cik_el = SubElement(root, "dei:EntityCentralIndexKey")
        cik_el.set("contextRef", duration_ctx_id)
        cik_el.text = entity_cik

        doc_period_el = SubElement(root, "dei:DocumentPeriodEndDate")
        doc_period_el.set("contextRef", duration_ctx_id)
        doc_period_el.text = period_end.isoformat()

        # Facts
        for key, amount in line_items.items():
            tag_info = US_GAAP_TAX_TAGS.get(key)
            if tag_info is None:
                continue

            tag = tag_info["tag"]
            fact = SubElement(root, tag)

            if tag_info["period"] == "duration":
                fact.set("contextRef", duration_ctx_id)
            else:
                fact.set("contextRef", instant_ctx_id)

            if "percentItemType" in tag_info.get("type", ""):
                fact.set("unitRef", pct_unit_id)
                fact.set("decimals", "4")
            else:
                fact.set("unitRef", unit_id)
                fact.set("decimals", "-3")  # rounded to thousands

            fact.text = str(amount)

        xml_str = tostring(root, encoding="unicode")
        pretty = parseString(xml_str).toprettyxml(indent="  ", encoding=None)
        # Remove extra XML declaration from minidom
        lines = pretty.split("\n")
        if lines and lines[0].startswith("<?xml"):
            lines[0] = '<?xml version="1.0" encoding="UTF-8"?>'
        return "\n".join(lines)

    def generate_uk_ixbrl(
        self,
        *,
        entity_name: str,
        company_number: str,
        utr: str,
        period_start: date,
        period_end: date,
        currency: str = "GBP",
        line_items: dict[str, Decimal],
    ) -> str:
        """
        Generate a UK iXBRL document for CT600 filing to HMRC.

        iXBRL embeds XBRL tags within an HTML document.

        Args:
            entity_name: Company name.
            company_number: Companies House number.
            utr: Unique Taxpayer Reference.
            period_start: Accounting period start.
            period_end: Accounting period end.
            currency: GBP.
            line_items: Map of line_item_key -> amount. Keys match UK_CT600_TAGS.
        """
        doc_id = str(uuid.uuid4())[:8]

        html_parts = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<!DOCTYPE html>',
            '<html xmlns="http://www.w3.org/1999/xhtml"',
            '      xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"',
            '      xmlns:xbrli="http://www.xbrl.org/2003/instance"',
            '      xmlns:link="http://www.xbrl.org/2003/linkbase"',
            '      xmlns:xlink="http://www.w3.org/1999/xlink"',
            '      xmlns:uk-gaap="http://xbrl.frc.org.uk/fr/2024"',
            '      xmlns:uk-ct="http://xbrl.hmrc.gov.uk/ct/2024"',
            '      xmlns:iso4217="http://www.xbrl.org/2003/iso4217">',
            '<head>',
            f'  <title>CT600 - {entity_name} - Period {period_start} to {period_end}</title>',
            '</head>',
            '<body>',
            '  <ix:header>',
            '    <ix:hidden>',
            '      <ix:references>',
            '        <link:schemaRef xlink:type="simple"',
            '          xlink:href="http://xbrl.hmrc.gov.uk/ct/2024/ct-2024.xsd"/>',
            '      </ix:references>',
            '      <ix:resources>',
            f'        <xbrli:context id="duration_{doc_id}">',
            '          <xbrli:entity>',
            f'            <xbrli:identifier scheme="http://www.hmrc.gov.uk">{utr}</xbrli:identifier>',
            '          </xbrli:entity>',
            '          <xbrli:period>',
            f'            <xbrli:startDate>{period_start.isoformat()}</xbrli:startDate>',
            f'            <xbrli:endDate>{period_end.isoformat()}</xbrli:endDate>',
            '          </xbrli:period>',
            '        </xbrli:context>',
            f'        <xbrli:context id="instant_{doc_id}">',
            '          <xbrli:entity>',
            f'            <xbrli:identifier scheme="http://www.hmrc.gov.uk">{utr}</xbrli:identifier>',
            '          </xbrli:entity>',
            '          <xbrli:period>',
            f'            <xbrli:instant>{period_end.isoformat()}</xbrli:instant>',
            '          </xbrli:period>',
            '        </xbrli:context>',
            f'        <xbrli:unit id="U_{currency}">',
            f'          <xbrli:measure>iso4217:{currency}</xbrli:measure>',
            '        </xbrli:unit>',
            '      </ix:resources>',
            '    </ix:hidden>',
            '  </ix:header>',
            '',
            f'  <h1>Corporation Tax Computation</h1>',
            f'  <h2>{entity_name}</h2>',
            f'  <p>Company Number: {company_number} | UTR: {utr}</p>',
            f'  <p>Period: {period_start.isoformat()} to {period_end.isoformat()}</p>',
            '',
            '  <table border="1" cellpadding="5">',
            '    <tr><th>Description</th><th>CT600 Box</th><th>Amount ({currency})</th></tr>',
        ]

        for key, amount in line_items.items():
            tag_info = UK_CT600_TAGS.get(key)
            if tag_info is None:
                continue

            tag = tag_info["tag"]
            label = tag_info["label"]
            box = tag_info.get("ct600_box", "")

            html_parts.append(
                f'    <tr>'
                f'<td>{label}</td>'
                f'<td>{box}</td>'
                f'<td><ix:nonFraction name="{tag}" contextRef="duration_{doc_id}" '
                f'unitRef="U_{currency}" decimals="0" format="ixt:num-dot-decimal">'
                f'{amount}</ix:nonFraction></td>'
                f'</tr>'
            )

        html_parts.extend([
            '  </table>',
            '',
            '  <p style="font-size:small; color:grey;">',
            '    Generated by Tax Compliance Agent. This document is for review purposes.',
            '    All figures require verification before submission to HMRC.',
            '  </p>',
            '</body>',
            '</html>',
        ])

        return "\n".join(html_parts)

    def map_line_items(
        self,
        taxonomy: str,
        raw_items: dict[str, Decimal],
    ) -> dict[str, Decimal]:
        """
        Map raw financial line items to XBRL taxonomy tags.

        Args:
            taxonomy: "us-gaap" or "uk-ct600".
            raw_items: Raw financial data with descriptive keys.
        """
        tag_map = US_GAAP_TAX_TAGS if taxonomy == "us-gaap" else UK_CT600_TAGS

        # Simple keyword-based mapping
        mapping_keywords: dict[str, list[str]] = {
            # US GAAP
            "income_tax_expense_benefit": ["total tax expense", "income tax expense", "tax provision"],
            "current_income_tax_expense_benefit": ["current tax", "current income tax"],
            "deferred_income_tax_expense_benefit": ["deferred tax", "deferred income tax"],
            "current_federal_tax_expense_benefit": ["federal current", "current federal"],
            "current_state_and_local_tax_expense_benefit": ["state tax", "state and local"],
            "current_foreign_tax_expense_benefit": ["foreign current", "current foreign"],
            "income_loss_before_income_taxes": ["pretax income", "income before tax", "ebt"],
            "deferred_tax_assets_net": ["dta", "deferred tax asset"],
            "deferred_tax_liabilities_net": ["dtl", "deferred tax liabilit"],
            "unrecognized_tax_benefits": ["utb", "uncertain tax", "fin 48", "asc 740"],
            # UK
            "turnover": ["turnover", "revenue", "sales"],
            "trading_profits": ["trading profit", "adjusted profit"],
            "total_profits": ["total profit", "chargeable profit"],
            "corporation_tax_chargeable": ["ct chargeable", "corporation tax due"],
            "tax_payable": ["tax payable", "net ct", "net tax"],
            "rd_enhanced_expenditure": ["r&d", "research", "enhanced expenditure"],
        }

        mapped: dict[str, Decimal] = {}
        for raw_key, amount in raw_items.items():
            raw_lower = raw_key.lower()
            # Most specific (longest) keyword wins, so "deferred tax liabilities" maps to the
            # liability tag rather than the generic "deferred tax" expense tag
            best_tag, best_len = None, 0
            for tag_key, keywords in mapping_keywords.items():
                if tag_key not in tag_map:
                    continue
                for kw in keywords:
                    if kw in raw_lower and len(kw) > best_len:
                        best_tag, best_len = tag_key, len(kw)
            if best_tag:
                mapped[best_tag] = amount
        return mapped

    def get_taxonomy_tags(self, taxonomy: str) -> dict[str, dict[str, str]]:
        """Return available taxonomy tags."""
        if taxonomy == "us-gaap":
            return US_GAAP_TAX_TAGS
        elif taxonomy == "uk-ct600":
            return UK_CT600_TAGS
        return {}
