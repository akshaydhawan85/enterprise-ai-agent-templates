"""Tests for the verification engine – 22 tests."""

import pytest
from datetime import date, timedelta

from app.models import ProgramType, VerificationMethod, VerificationStatus, VerificationType
from app.services.verification_engine import VerificationEngine


class TestDocumentLists:
    def test_identity_docs_exist(self, verification_engine):
        docs = verification_engine.get_accepted_documents(VerificationType.IDENTITY)
        assert len(docs) > 0
        assert any("license" in d.lower() for d in docs)

    def test_income_docs_exist(self, verification_engine):
        docs = verification_engine.get_accepted_documents(VerificationType.INCOME)
        assert any("pay stub" in d.lower() for d in docs)

    def test_citizenship_docs(self, verification_engine):
        docs = verification_engine.get_accepted_documents(VerificationType.CITIZENSHIP)
        assert any("passport" in d.lower() for d in docs)

    def test_resource_docs(self, verification_engine):
        docs = verification_engine.get_accepted_documents(VerificationType.RESOURCES)
        assert any("bank" in d.lower() for d in docs)

    def test_immigration_docs(self, verification_engine):
        docs = verification_engine.get_accepted_documents(VerificationType.IMMIGRATION)
        assert any("green card" in d.lower() or "I-551" in d for d in docs)


class TestElectronicSources:
    def test_income_electronic_sources(self, verification_engine):
        sources = verification_engine.get_electronic_sources(VerificationType.INCOME)
        assert "The Work Number" in sources

    def test_citizenship_save(self, verification_engine):
        sources = verification_engine.get_electronic_sources(VerificationType.CITIZENSHIP)
        assert any("SAVE" in s for s in sources)

    def test_ssn_ssa(self, verification_engine):
        sources = verification_engine.get_electronic_sources(VerificationType.SSN)
        assert any("SSA" in s for s in sources)

    def test_no_electronic_for_shelter(self, verification_engine):
        sources = verification_engine.get_electronic_sources(VerificationType.SHELTER_COSTS)
        assert len(sources) == 0


class TestPlanGeneration:
    def test_basic_plan_has_identity(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP])
        types = [r.verification_type for r in plan.requirements]
        assert VerificationType.IDENTITY in types

    def test_basic_plan_has_ssn(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP])
        types = [r.verification_type for r in plan.requirements]
        assert VerificationType.SSN in types

    def test_income_requirement_added(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP], has_earned_income=True)
        types = [r.verification_type for r in plan.requirements]
        assert VerificationType.INCOME in types

    def test_immigration_for_non_citizen(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP], is_non_citizen=True)
        types = [r.verification_type for r in plan.requirements]
        assert VerificationType.IMMIGRATION in types

    def test_shelter_optional(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP], has_shelter_costs=True)
        shelter_req = [r for r in plan.requirements if r.verification_type == VerificationType.SHELTER_COSTS]
        assert len(shelter_req) == 1
        assert not shelter_req[0].is_mandatory

    def test_expedited_7_day_deadline(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP], is_expedited=True)
        assert plan.is_expedited
        assert plan.processing_deadline == date.today() + timedelta(days=7)
        assert plan.can_approve_partial

    def test_standard_30_day_deadline(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP])
        assert plan.processing_deadline == date.today() + timedelta(days=30)

    def test_medical_for_elderly_disabled(self, verification_engine):
        plan = verification_engine.generate_requirements(
            [ProgramType.SNAP], has_medical_costs=True, has_elderly_disabled=True
        )
        types = [r.verification_type for r in plan.requirements]
        assert VerificationType.MEDICAL in types

    def test_resource_for_snap(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP], has_resources=True)
        types = [r.verification_type for r in plan.requirements]
        assert VerificationType.RESOURCES in types


class TestStatusUpdate:
    def test_update_status(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP])
        updated = verification_engine.update_verification_status(
            plan, VerificationType.IDENTITY, VerificationStatus.VERIFIED, VerificationMethod.PAPER
        )
        assert updated.total_verified == 1

    def test_check_complete_not_done(self, verification_engine):
        plan = verification_engine.generate_requirements([ProgramType.SNAP])
        complete, pending = verification_engine.check_verification_complete(plan)
        assert not complete
        assert len(pending) > 0


class TestVerificationHierarchy:
    def test_recommend_methods_order(self, verification_engine):
        methods = verification_engine.recommend_verification_method(VerificationType.INCOME)
        assert methods[0]["method"] == "electronic"
        assert methods[-1]["method"] == "self_declaration"

    def test_four_methods_returned(self, verification_engine):
        methods = verification_engine.recommend_verification_method(VerificationType.IDENTITY)
        assert len(methods) == 4
