"""
Tests for integrations/industry_data.py — Industry benchmarks and comparisons.
"""

import pytest
from integrations.industry_data import IndustryDataClient, _BENCHMARKS, _DEFAULT_BENCHMARK
from models.schemas import BenchmarkComparison, IndustryBenchmark


class TestBenchmarkLookup:

    def test_known_sic_code(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="3500")
        assert bm.industry_name == "Industrial Machinery & Equipment"
        assert bm.sic_code == "3500"

    def test_known_naics_code(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(naics_code="333")
        assert bm.sic_code == "3500"

    def test_prefix_match(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="3501")
        assert bm.sic_code == "3500"  # Prefix match on "35"

    def test_unknown_returns_default(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="9999")
        assert bm.sic_code == "9999"
        assert bm.industry_name == "All Industries (Composite)"

    def test_no_code_returns_default(self):
        client = IndustryDataClient()
        bm = client.get_benchmark()
        assert bm == _DEFAULT_BENCHMARK

    def test_all_benchmarks_have_positive_medians(self):
        for code, bm in _BENCHMARKS.items():
            assert bm.median_current_ratio > 0
            assert bm.median_dscr > 0
            assert bm.sample_size > 0

    def test_benchmark_count(self):
        assert len(_BENCHMARKS) == 12  # 12 industries defined


class TestIndustryComparison:

    def test_comparison_returns_list(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="3500")
        ratios = {
            "current_ratio": 2.5,
            "quick_ratio": 1.5,
            "debt_to_equity": 0.7,
            "interest_coverage": 6.5,
            "dscr": 2.2,
            "gross_margin": 0.38,
            "operating_margin": 0.12,
            "net_margin": 0.07,
            "roe": 0.15,
            "roa": 0.08,
            "dso": 40.0,
            "asset_turnover": 1.1,
        }
        comparisons = client.compare_to_industry(ratios, bm)
        assert len(comparisons) == 12

    def test_comparison_has_correct_fields(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="3500")
        ratios = {"current_ratio": 2.5, "dscr": 2.0}
        comparisons = client.compare_to_industry(ratios, bm)
        for c in comparisons:
            assert isinstance(c, BenchmarkComparison)
            assert c.ratio_name
            assert 0 <= c.percentile_estimate <= 100
            assert c.assessment in (
                "above_median", "at_median", "below_median", "significantly_below"
            )

    def test_above_median_classification(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="3500")
        # Significantly above median
        ratios = {
            "current_ratio": 10.0,  # Way above 2.3 median
            "dscr": 10.0,
        }
        comparisons = client.compare_to_industry(ratios, bm)
        cr_comp = next(c for c in comparisons if c.ratio_name == "current_ratio")
        assert cr_comp.assessment == "above_median"
        assert cr_comp.percentile_estimate >= 70

    def test_below_median_classification(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="3500")
        ratios = {
            "current_ratio": 0.5,  # Way below 2.3 median
            "dscr": 0.5,
        }
        comparisons = client.compare_to_industry(ratios, bm)
        cr_comp = next(c for c in comparisons if c.ratio_name == "current_ratio")
        assert cr_comp.assessment in ("below_median", "significantly_below")

    def test_lower_is_better_for_debt_equity(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="3500")
        # Low D/E is good (below median is above_median assessment for lower-is-better)
        ratios = {"debt_to_equity": 0.2}  # Much lower than 0.8 median
        comparisons = client.compare_to_industry(ratios, bm)
        dte_comp = next(c for c in comparisons if c.ratio_name == "debt_to_equity")
        assert dte_comp.assessment == "above_median"

    def test_lower_is_better_for_dso(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="3500")
        ratios = {"dso": 10.0}  # Much lower than 45 median
        comparisons = client.compare_to_industry(ratios, bm)
        dso_comp = next(c for c in comparisons if c.ratio_name == "dso")
        assert dso_comp.assessment == "above_median"

    def test_missing_ratios_default_to_zero(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="3500")
        ratios = {}  # Empty
        comparisons = client.compare_to_industry(ratios, bm)
        assert len(comparisons) == 12
        for c in comparisons:
            assert c.borrower_value == 0.0


class TestSpecificIndustries:

    def test_software_high_margins(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="7372")
        assert bm.median_gross_margin >= 0.50
        assert bm.median_operating_margin >= 0.10

    def test_construction_high_default_rate(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="1500")
        assert bm.default_rate_pct >= 3.0

    def test_healthcare_moderate(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="8000")
        assert bm.median_dscr >= 1.5

    def test_real_estate_high_leverage(self):
        client = IndustryDataClient()
        bm = client.get_benchmark(sic_code="6500")
        assert bm.median_debt_to_equity >= 2.0
