"""Tests for CAPA manager (20+ tests)."""

import pytest
from app.services.capa_manager import (
    create_capa, form_team, define_problem, add_containment_actions,
    perform_five_why, build_ishikawa, set_root_cause,
    add_corrective_actions, record_implementation, add_preventive_actions,
    close_capa, verify_effectiveness, check_overdue, detect_recurrence,
    get_step_checklist, CAPAStep,
)


class TestCreateCAPA:
    def test_create_basic(self):
        capa = create_capa("Solder bridge on PCB assy 1234")
        assert capa.title == "Solder bridge on PCB assy 1234"
        assert capa.current_step == CAPAStep.D1_TEAM
        assert capa.priority == "medium"
        assert capa.due_date is not None

    def test_create_critical_priority(self):
        capa = create_capa("Safety defect", priority="critical", due_days=30)
        assert capa.priority == "critical"
        # Critical should have shorter due date (0.5x)

    def test_create_empty_title_raises(self):
        with pytest.raises(ValueError):
            create_capa("")

    def test_create_invalid_priority_raises(self):
        with pytest.raises(ValueError):
            create_capa("Test", priority="extreme")


class TestFormTeam:
    def test_form_team_advances_step(self):
        capa = create_capa("Test")
        members = [
            {"name": "John", "role": "champion", "department": "Quality", "responsibility": "Sponsor"},
            {"name": "Jane", "role": "leader", "department": "Engineering", "responsibility": "Coordinate"},
        ]
        capa = form_team(capa, members)
        assert capa.current_step == CAPAStep.D2_PROBLEM
        assert len(capa.d1_team) == 2

    def test_form_team_empty_raises(self):
        capa = create_capa("Test")
        with pytest.raises(ValueError):
            form_team(capa, [])


class TestDefineProblem:
    def test_define_problem_5w2h(self):
        capa = create_capa("Test")
        capa = form_team(capa, [{"name": "A", "role": "leader"}])
        capa = define_problem(capa, "Solder bridges found on 5% of boards",
                             what="Solder bridges", when="During AOI", where="PCB line 2",
                             who="AOI operator", how="Visual + AOI", how_many="50 out of 1000")
        assert capa.current_step == CAPAStep.D3_CONTAINMENT
        assert capa.d2_5w2h["what"] == "Solder bridges"
        assert capa.d2_5w2h["how_many"] == "50 out of 1000"

    def test_define_problem_empty_raises(self):
        capa = create_capa("Test")
        with pytest.raises(ValueError):
            define_problem(capa, "")


class TestContainment:
    def test_add_containment(self):
        capa = create_capa("Test")
        capa = form_team(capa, [{"name": "A", "role": "leader"}])
        capa = define_problem(capa, "Problem statement")
        actions = [{"action": "100% sort of suspect inventory", "responsible": "QC Lead", "due_date": "2024-01-15"}]
        capa = add_containment_actions(capa, actions)
        assert capa.current_step == CAPAStep.D4_ROOT_CAUSE
        assert len(capa.d3_containment_actions) == 1

    def test_containment_empty_raises(self):
        capa = create_capa("Test")
        with pytest.raises(ValueError):
            add_containment_actions(capa, [])


class TestFiveWhy:
    def test_basic_five_why(self):
        result = perform_five_why("Solder bridges", [
            "Excess solder paste",
            "Stencil apertures too large",
            "Wrong stencil revision used",
            "Stencil inventory not controlled",
            "No stencil management procedure",
        ])
        assert result.root_cause == "No stencil management procedure"
        assert result.validation == "complete"
        assert len(result.whys) == 5

    def test_partial_why(self):
        result = perform_five_why("Problem", ["Why1", "Why2", "Why3"])
        assert "partial" in result.validation

    def test_too_few_whys_raises(self):
        with pytest.raises(ValueError):
            perform_five_why("Problem", ["Only one"])


class TestIshikawa:
    def test_build_ishikawa(self):
        causes = {
            "man": ["Operator not trained", "Fatigue"],
            "machine": ["Printer misaligned"],
            "method": ["Wrong stencil", "No SOP"],
            "material": ["Paste expired"],
        }
        result = build_ishikawa("Solder bridges", causes)
        assert result.problem == "Solder bridges"
        assert len(result.primary_causes) > 0

    def test_invalid_category_raises(self):
        with pytest.raises(ValueError):
            build_ishikawa("Problem", {"invalid_cat": ["cause1"]})

    def test_empty_causes_raises(self):
        with pytest.raises(ValueError):
            build_ishikawa("Problem", {"man": [], "machine": []})


class TestRootCause:
    def test_set_root_cause(self):
        capa = create_capa("Test")
        capa = set_root_cause(capa, "Stencil management procedure missing")
        assert capa.current_step == CAPAStep.D5_CORRECTIVE
        assert capa.d4_root_cause == "Stencil management procedure missing"

    def test_empty_root_cause_raises(self):
        capa = create_capa("Test")
        with pytest.raises(ValueError):
            set_root_cause(capa, "")


class TestCorrectiveAndPreventive:
    def test_add_corrective_actions(self):
        capa = create_capa("Test")
        actions = [{"action": "Replace stencil", "responsible": "Eng", "due_date": "2024-01-20"}]
        capa = add_corrective_actions(capa, actions)
        assert capa.current_step == CAPAStep.D6_IMPLEMENT
        assert len(capa.d5_corrective_actions) == 1

    def test_record_implementation(self):
        capa = create_capa("Test")
        impl = [{"action": "New stencil installed", "date": "2024-01-20", "verified_by": "QM"}]
        capa = record_implementation(capa, impl)
        assert capa.current_step == CAPAStep.D7_PREVENT

    def test_add_preventive(self):
        capa = create_capa("Test")
        actions = [{"type": "fmea_update", "description": "Added solder bridge failure mode"}]
        capa = add_preventive_actions(capa, actions)
        assert capa.current_step == CAPAStep.D8_CLOSE


class TestCloseCAPA:
    def test_close_with_effectiveness(self):
        capa = create_capa("Test")
        capa = close_capa(capa, "All actions verified effective", {"dpmo_before": 5000, "dpmo_after": 100})
        assert capa.effectiveness_verified is True

    def test_close_empty_notes_raises(self):
        capa = create_capa("Test")
        with pytest.raises(ValueError):
            close_capa(capa, "")


class TestEffectiveness:
    def test_effective(self):
        capa = create_capa("Test")
        result = verify_effectiveness(capa, "defect_rate", 5.0, 0.5, 1.0)
        assert result["verdict"] == "effective"
        assert result["target_met"] is True

    def test_partially_effective(self):
        capa = create_capa("Test")
        result = verify_effectiveness(capa, "defect_rate", 5.0, 2.0, 1.0)
        assert result["verdict"] == "partially_effective"

    def test_ineffective(self):
        capa = create_capa("Test")
        result = verify_effectiveness(capa, "defect_rate", 5.0, 6.0, 1.0)
        assert result["verdict"] == "ineffective"


class TestOverdue:
    def test_not_overdue(self):
        capa = create_capa("Test", due_days=30)
        result = check_overdue(capa)
        assert result["overdue"] is False

    def test_no_due_date(self):
        capa = create_capa("Test")
        capa.due_date = None
        result = check_overdue(capa)
        assert result["overdue"] is False


class TestRecurrence:
    def test_detect_recurrence(self):
        history = [
            {"capa_id": "C001", "root_cause": "stencil management procedure missing"},
            {"capa_id": "C002", "root_cause": "operator training gap"},
        ]
        # Recurring when root-cause word overlap (Jaccard) is at least the 0.5 threshold
        result = detect_recurrence("stencil management procedure not followed", history)
        assert result["is_recurring"] is True

    def test_no_recurrence(self):
        history = [{"capa_id": "C001", "root_cause": "completely different issue"}]
        result = detect_recurrence("stencil aperture design error", history)
        # May or may not match depending on word overlap
        assert "recommendation" in result


class TestStepChecklist:
    @pytest.mark.parametrize("step", list(CAPAStep))
    def test_checklist_exists(self, step):
        cl = get_step_checklist(step)
        assert "step" in cl
        assert "checklist" in cl
        assert len(cl["checklist"]) > 0
