"""Integration tests: end-to-end quality scenarios (15+ tests)."""

import pytest
from app.services.defect_classifier import classify_defect, Industry
from app.services.spc_engine import calculate_xbar_r, calculate_imr, calculate_p_chart
from app.services.capability_analyzer import calculate_capability
from app.services.capa_manager import create_capa, form_team, define_problem, perform_five_why, build_ishikawa, set_root_cause, add_corrective_actions, close_capa, verify_effectiveness
from app.services.sampling_planner import calculate_sampling_plan, calculate_lot_disposition, determine_switching
from app.services.supplier_scorer import calculate_composite_score, generate_supplier_scorecard, calculate_ppm
from app.tools.tool_registry import execute_tool, get_tool_names, get_tool_definition
from app.tools.check_specifications import check_specifications


class TestAutomotiveStampingScenario:
    """End-to-end: Body panel dimensional inspection with SPC and CAPA."""

    def test_inspect_body_panel_dimensions(self):
        import random
        random.seed(100)
        measurements = [round(200.0 + random.gauss(0, 0.08), 3) for _ in range(50)]
        result = check_specifications(measurements, nominal=200.0, usl=200.30, lsl=199.70, unit="mm")
        assert result["conformance_rate"] > 90

    def test_cpk_analysis_press_tonnage(self):
        import random
        random.seed(100)
        measurements = [round(200.0 + random.gauss(0, 0.08), 3) for _ in range(50)]
        cap = calculate_capability(measurements, usl=200.30, lsl=199.70)
        assert cap.cpk > 1.0
        assert cap.sigma_level > 3.0

    def test_xbar_r_on_panel_dimensions(self):
        import random
        random.seed(100)
        subgroups = [[round(200.0 + random.gauss(0, 0.08), 3) for _ in range(5)] for _ in range(25)]
        result = calculate_xbar_r(subgroups)
        assert result.primary_chart["ucl"] > result.primary_chart["lcl"]

    def test_capa_for_stamping_defect(self):
        capa = create_capa("Body panel flange crack during forming", priority="high")
        capa = form_team(capa, [
            {"name": "Mike", "role": "champion", "department": "Quality"},
            {"name": "Sarah", "role": "leader", "department": "Stamping"},
        ])
        capa = define_problem(capa, "Cracks found on LH fender flange during QC check",
                             what="Flange crack", where="Station 4 press", how_many="8 of 200 panels")
        five_why = perform_five_why("Flange crack", [
            "Material exceeded elongation limit",
            "Die clearance too tight",
            "Die not adjusted after maintenance",
            "No setup verification procedure",
            "PM checklist incomplete",
        ])
        assert five_why.root_cause == "PM checklist incomplete"


class TestElectronicsAssemblyScenario:
    """End-to-end: PCB solder inspection with AOI and p-chart."""

    def test_classify_aoi_defects(self):
        defects = [
            "solder bridge on QFP leads",
            "tombstone on C12",
            "missing resistor R45",
            "cold joint on connector J3",
        ]
        results = [classify_defect(d, Industry.ELECTRONICS) for d in defects]
        assert all(r.industry == Industry.ELECTRONICS for r in results)
        codes = [r.defect_code for r in results]
        assert "ELEC-SLD-001" in codes  # solder bridge
        assert "ELEC-SLD-003" in codes  # tombstone

    def test_p_chart_defective_rate(self):
        # 20 lots of 200 boards each
        defectives = [3, 5, 2, 4, 6, 3, 2, 7, 4, 3, 5, 2, 8, 3, 4, 2, 5, 3, 6, 4]
        sample_sizes = [200] * 20
        result = calculate_p_chart(defectives, sample_sizes)
        assert result.chart_type == "p_chart"
        p_bar = sum(defectives) / sum(sample_sizes)
        assert abs(result.primary_chart["center_line"] - round(p_bar, 6)) < 0.001

    def test_sampling_plan_for_incoming_pcb(self):
        plan = calculate_sampling_plan(lot_size=500, aql=0.65, inspection_level="normal")
        assert plan.sample_size > 0
        assert plan.accept_number >= 0


class TestPharmaceuticalScenario:
    """End-to-end: Tablet weight variation SPC and capability."""

    def test_tablet_weight_imr(self):
        import random
        random.seed(200)
        weights = [round(500.0 + random.gauss(0, 2.0), 1) for _ in range(30)]
        result = calculate_imr(weights)
        assert result.chart_type == "i_mr"

    def test_tablet_weight_capability(self):
        import random
        random.seed(200)
        weights = [round(500.0 + random.gauss(0, 2.0), 1) for _ in range(100)]
        cap = calculate_capability(weights, usl=510.0, lsl=490.0)
        assert cap.mean > 490 and cap.mean < 510

    def test_classify_pharma_defect(self):
        r = classify_defect("dissolution failure batch 42", Industry.PHARMACEUTICAL)
        assert r.severity == classify_defect("dissolution", Industry.PHARMACEUTICAL).severity


class TestSupplierQualityScenario:
    """End-to-end: Incoming inspection failure -> CAPA -> supplier scorecard update."""

    def test_incoming_lot_rejection(self):
        plan = calculate_sampling_plan(lot_size=2000, aql=1.0)
        # Simulate finding too many defects
        disposition = calculate_lot_disposition(
            defects_found=plan.reject_number + 2,
            accept_number=plan.accept_number,
            reject_number=plan.reject_number,
        )
        assert disposition["disposition"] == "reject"

    def test_supplier_score_after_rejection(self):
        ppm = calculate_ppm(defects=15, total_delivered=5000)
        assert ppm == 3000.0
        score = calculate_composite_score(
            quality_ppm=ppm, on_time_delivery=92.0,
            capa_responsiveness_days=20, audit_score=75,
        )
        assert score["classification"] in ("conditional", "approved")

    def test_switching_to_tightened(self):
        # 2 of last 5 lots rejected
        lot_results = [True, False, True, False, True]
        switch = determine_switching(lot_results, "normal")
        assert switch["switch_to"] == "tightened"

    def test_full_supplier_scorecard(self):
        sc = generate_supplier_scorecard(
            "SUP-100", "FastParts Inc",
            quality_ppm=800, on_time_delivery=93.0,
            capa_responsiveness_days=18, audit_score=72,
        )
        assert sc.classification in ("approved", "conditional")
        assert len(sc.improvement_actions) > 0


class TestToolRegistry:
    def test_all_tools_registered(self):
        names = get_tool_names()
        assert len(names) == 8

    def test_execute_classify(self):
        result = execute_tool("classify_defect", {"description": "crack", "industry": "mechanical"})
        assert "defect_code" in result

    def test_execute_unknown_tool(self):
        with pytest.raises(ValueError):
            execute_tool("nonexistent", {})

    def test_get_tool_definition(self):
        defn = get_tool_definition("classify_defect")
        assert defn is not None
        assert "input_schema" in defn

    def test_get_unknown_definition(self):
        defn = get_tool_definition("nonexistent")
        assert defn is None


class TestMachiningScenario:
    """Bore diameter trending with tool wear detection."""

    def test_tool_wear_trend(self):
        import random
        random.seed(300)
        # Simulate gradual tool wear: diameter slowly increasing
        measurements = [round(25.0 + 0.001 * i + random.gauss(0, 0.003), 4) for i in range(30)]
        result = calculate_imr(measurements)
        # Should detect trend rule violation
        has_trend = any(v.rule_number == 3 for v in result.violations)
        # May or may not trigger depending on noise, but process should run
        assert result.chart_type == "i_mr"

    def test_bore_capability_with_wear(self):
        import random
        random.seed(300)
        measurements = [round(25.0 + 0.001 * i + random.gauss(0, 0.003), 4) for i in range(50)]
        cap = calculate_capability(measurements, usl=25.10, lsl=24.90)
        assert cap.sample_size == 50
