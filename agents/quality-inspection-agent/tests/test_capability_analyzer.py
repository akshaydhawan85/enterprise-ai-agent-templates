"""Tests for process capability analyzer (25+ tests)."""

import math
import pytest
from app.services.capability_analyzer import (
    calculate_capability, compare_capability,
    sigma_level_to_dpmo, dpmo_to_sigma_level,
    shapiro_wilk_test, _calculate_dpmo, _classify_capability,
)


@pytest.fixture
def capable_data():
    import random
    random.seed(42)
    return [round(50.0 + random.gauss(0, 0.5), 4) for _ in range(100)]


@pytest.fixture
def incapable_data():
    import random
    random.seed(42)
    return [round(50.0 + random.gauss(0, 2.5), 4) for _ in range(100)]


@pytest.fixture
def off_center_data():
    import random
    random.seed(42)
    return [round(52.0 + random.gauss(0, 0.5), 4) for _ in range(100)]


class TestCalculateCapability:
    def test_basic_capability(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        assert r.cp > 0
        assert r.cpk > 0
        assert r.pp > 0
        assert r.ppk > 0

    def test_cp_greater_than_cpk(self, off_center_data):
        r = calculate_capability(off_center_data, usl=55.0, lsl=45.0)
        # Cp >= Cpk always (Cp ignores centering)
        assert r.cp >= r.cpk - 0.01  # small tolerance for floating point

    def test_capable_process_cpk(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        assert r.cpk > 1.33

    def test_incapable_process_cpk(self, incapable_data):
        r = calculate_capability(incapable_data, usl=55.0, lsl=45.0)
        assert r.cpk < 1.33

    def test_sigma_level_correlates_cpk(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        expected_sigma = 3 * r.cpk
        assert abs(r.sigma_level - expected_sigma) < 0.01

    def test_dpmo_inversely_related_to_cpk(self, capable_data):
        r1 = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        r2 = calculate_capability(capable_data, usl=52.0, lsl=48.0)  # tighter spec
        # Tighter spec means lower Cpk and higher DPMO
        assert r2.dpmo >= r1.dpmo

    def test_sample_size_correct(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        assert r.sample_size == len(capable_data)

    def test_mean_near_center(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        assert abs(r.mean - 50.0) < 1.0

    def test_target_defaults_to_midpoint(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        assert r.target == 50.0

    def test_custom_target(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0, target=51.0)
        assert r.target == 51.0

    def test_usl_equals_lsl_raises(self):
        with pytest.raises(ValueError):
            calculate_capability([1, 2, 3], usl=10.0, lsl=10.0)

    def test_usl_less_than_lsl_raises(self):
        with pytest.raises(ValueError):
            calculate_capability([1, 2, 3], usl=5.0, lsl=10.0)

    def test_too_few_measurements_raises(self):
        with pytest.raises(ValueError):
            calculate_capability([1], usl=10.0, lsl=0.0)

    def test_normality_test_runs(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        assert isinstance(r.is_normal, bool)
        assert 0.0 <= r.normality_p_value <= 1.0

    def test_benchmark_classification(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        assert r.benchmark != ""
        assert "capable" in r.benchmark.lower() or "excellent" in r.benchmark.lower() or "world" in r.benchmark.lower()

    def test_histogram_data_present(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        assert len(r.histogram_data) > 0
        assert "count" in r.histogram_data[0]

    def test_percent_out_of_spec(self, incapable_data):
        r = calculate_capability(incapable_data, usl=55.0, lsl=45.0)
        assert r.percent_out_of_spec >= 0

    def test_cpu_cpl_calculation(self, capable_data):
        r = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        # Cpk = min(Cpu, Cpl)
        assert r.cpk == pytest.approx(min(r.cpu, r.cpl), abs=0.01)

    def test_subgroup_size_parameter(self, capable_data):
        r1 = calculate_capability(capable_data, usl=55.0, lsl=45.0, subgroup_size=5)
        r2 = calculate_capability(capable_data, usl=55.0, lsl=45.0, subgroup_size=1)
        # Different subgroup sizes give different within-sigma estimates
        assert r1.std_dev_within != r2.std_dev_within or len(capable_data) < 10


class TestSigmaConversions:
    def test_six_sigma_dpmo(self):
        dpmo = sigma_level_to_dpmo(6.0)
        assert dpmo < 5  # 6 sigma = 3.4 DPMO

    def test_three_sigma_dpmo(self):
        dpmo = sigma_level_to_dpmo(3.0)
        assert 60000 < dpmo < 70000  # ~66,807

    def test_dpmo_to_sigma_roundtrip(self):
        for sigma in [2.0, 3.0, 4.0, 5.0, 6.0]:
            dpmo = sigma_level_to_dpmo(sigma)
            back = dpmo_to_sigma_level(dpmo)
            assert abs(back - sigma) < 0.2

    def test_zero_dpmo(self):
        sigma = dpmo_to_sigma_level(0)
        assert sigma == 6.0

    def test_million_dpmo(self):
        sigma = dpmo_to_sigma_level(1_000_000)
        assert sigma == 0.0


class TestShapiroWilk:
    def test_normal_data(self):
        import random
        random.seed(42)
        data = [random.gauss(0, 1) for _ in range(100)]
        w, p = shapiro_wilk_test(data)
        assert p > 0.05  # Should pass normality

    def test_too_few_values(self):
        w, p = shapiro_wilk_test([1, 2])
        assert p == 1.0

    def test_constant_values(self):
        w, p = shapiro_wilk_test([5.0] * 20)
        assert w == 1.0


class TestCapabilityBenchmarks:
    def test_incapable(self):
        assert "incapable" in _classify_capability(0.5)

    def test_marginal(self):
        assert "marginal" in _classify_capability(1.1)

    def test_capable(self):
        assert "capable" in _classify_capability(1.5)

    def test_excellent(self):
        assert "excellent" in _classify_capability(1.8)

    def test_world_class(self):
        assert "world-class" in _classify_capability(2.1)

    def test_negative_cpk(self):
        assert "incapable" in _classify_capability(-0.5)


class TestCompareCapability:
    def test_improvement_detected(self, capable_data, incapable_data):
        before = calculate_capability(incapable_data, usl=55.0, lsl=45.0)
        after = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        comp = compare_capability(before, after)
        assert comp["improved"] is True
        assert comp["cpk_change"] > 0

    def test_degradation_detected(self, capable_data, incapable_data):
        before = calculate_capability(capable_data, usl=55.0, lsl=45.0)
        after = calculate_capability(incapable_data, usl=55.0, lsl=45.0)
        comp = compare_capability(before, after)
        assert comp["improved"] is False
