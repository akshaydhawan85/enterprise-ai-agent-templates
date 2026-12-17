"""
Tests for integrations/credit_bureau.py — Credit bureau client and mock data.
"""

import pytest
from integrations.credit_bureau import CreditBureauClient, _seed_score, _KNOWN_BUSINESSES
from models.schemas import CreditReport


class TestSeedScore:

    def test_deterministic(self):
        assert _seed_score("Acme") == _seed_score("Acme")

    def test_case_insensitive(self):
        assert _seed_score("acme") == _seed_score("ACME")

    def test_bounded_0_100(self):
        for name in ["a", "test", "xyz", "long company name with spaces"]:
            score = _seed_score(name)
            assert 0 <= score < 100


class TestCreditBureauKnownBusinesses:

    @pytest.mark.asyncio
    async def test_acme_report(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("Acme Manufacturing")
        assert isinstance(report, CreditReport)
        assert report.credit_score == 78
        assert report.bureau == "experian"

    @pytest.mark.asyncio
    async def test_cornerstone_distressed(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("Cornerstone Builders")
        assert report.credit_score == 42
        assert report.delinquencies_30 == 5
        assert report.liens == 2
        assert report.judgments == 1
        assert len(report.risk_indicators) > 0

    @pytest.mark.asyncio
    async def test_sunrise_strong(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("Sunrise Technologies")
        assert report.credit_score == 88
        assert report.delinquencies_30 == 0

    @pytest.mark.asyncio
    async def test_case_insensitive_lookup(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("ACME MANUFACTURING")
        assert report.credit_score == 78


class TestBureauVariation:

    @pytest.mark.asyncio
    async def test_equifax_offset(self):
        client = CreditBureauClient(bureau="equifax")
        report = await client.get_report("Acme Manufacturing")
        assert report.credit_score == 76  # 78 - 2

    @pytest.mark.asyncio
    async def test_transunion_offset(self):
        client = CreditBureauClient(bureau="transunion")
        report = await client.get_report("Acme Manufacturing")
        assert report.credit_score == 79  # 78 + 1

    @pytest.mark.asyncio
    async def test_different_bureaus_different_scores(self):
        reports = []
        for bureau in ["experian", "equifax", "transunion"]:
            client = CreditBureauClient(bureau=bureau)
            r = await client.get_report("Acme Manufacturing")
            reports.append(r)
        scores = [r.credit_score for r in reports]
        # Should have variation
        assert len(set(scores)) >= 2


class TestMultiBureau:

    @pytest.mark.asyncio
    async def test_returns_three_reports(self):
        client = CreditBureauClient()
        reports = await client.get_multi_bureau("Acme Manufacturing")
        assert len(reports) == 3

    @pytest.mark.asyncio
    async def test_all_bureaus_represented(self):
        client = CreditBureauClient()
        reports = await client.get_multi_bureau("Acme Manufacturing")
        bureaus = {r.bureau for r in reports}
        assert bureaus == {"experian", "equifax", "transunion"}

    @pytest.mark.asyncio
    async def test_all_reports_valid(self):
        client = CreditBureauClient()
        reports = await client.get_multi_bureau("Acme Manufacturing")
        for r in reports:
            assert isinstance(r, CreditReport)
            assert 0 <= r.credit_score <= 100
            assert r.business_name == "Acme Manufacturing"


class TestUnknownBusiness:

    @pytest.mark.asyncio
    async def test_unknown_generates_deterministic(self):
        client = CreditBureauClient(bureau="experian")
        r1 = await client.get_report("Random Corp XYZ")
        r2 = await client.get_report("Random Corp XYZ")
        assert r1.credit_score == r2.credit_score
        assert r1.payment_index == r2.payment_index

    @pytest.mark.asyncio
    async def test_unknown_score_range(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("Totally Unknown LLC")
        assert 40 <= report.credit_score <= 89

    @pytest.mark.asyncio
    async def test_unknown_generates_duns(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("Unknown Business")
        assert report.duns_number is not None
        assert report.duns_number.startswith("DUN-")

    @pytest.mark.asyncio
    async def test_unknown_risk_indicators_conditional(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("Very Risky Company Extreme")
        # Risk indicators are conditionally added based on score and delinquencies
        if report.credit_score < 50:
            assert any("credit score" in ri.lower() for ri in report.risk_indicators)


class TestPaymentSummary:

    @pytest.mark.asyncio
    async def test_acme_good_summary(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("Acme Manufacturing")
        assert "Good" in report.payment_history_summary or "minor" in report.payment_history_summary

    @pytest.mark.asyncio
    async def test_cornerstone_poor_summary(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("Cornerstone Builders")
        assert "Poor" in report.payment_history_summary or "late" in report.payment_history_summary.lower()

    @pytest.mark.asyncio
    async def test_sunrise_excellent_summary(self):
        client = CreditBureauClient(bureau="experian")
        report = await client.get_report("Sunrise Technologies")
        assert "Excellent" in report.payment_history_summary
