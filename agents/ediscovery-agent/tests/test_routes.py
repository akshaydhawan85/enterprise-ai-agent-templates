"""Tests for API routes -- 27 tests."""

import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.auth import create_token, decode_token, authenticate_user, RequireRole, ROLE_HIERARCHY
from app.models import UserRole


class TestAuth:
    def test_create_token(self):
        token, expires_in = create_token("user-1", "admin", "admin")
        assert isinstance(token, str)
        assert expires_in > 0

    def test_decode_token_valid(self):
        token, _ = create_token("user-1", "admin", "admin")
        payload = decode_token(token)
        assert payload["sub"] == "user-1"
        assert payload["role"] == "admin"

    def test_decode_token_invalid(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            decode_token("invalid-token")

    def test_authenticate_valid(self):
        user = authenticate_user("admin", "admin")
        assert user is not None
        assert user["role"] == "admin"

    def test_authenticate_invalid_password(self):
        user = authenticate_user("admin", "wrong")
        assert user is None

    def test_authenticate_unknown_user(self):
        user = authenticate_user("nobody", "pass")
        assert user is None

    def test_role_hierarchy(self):
        assert ROLE_HIERARCHY[UserRole.ADMIN] > ROLE_HIERARCHY[UserRole.REVIEWER]
        assert ROLE_HIERARCHY[UserRole.PARTNER] > ROLE_HIERARCHY[UserRole.ASSOCIATE]

    def test_authenticate_all_demo_users(self):
        users = [("admin", "admin"), ("partner1", "partner1"), ("associate1", "associate1"), ("paralegal1", "paralegal1"), ("reviewer1", "reviewer1")]
        for username, password in users:
            user = authenticate_user(username, password)
            assert user is not None, f"Failed to authenticate {username}"


class TestMatterRoutes:
    """Route tests using schema validation (no live DB)."""

    def test_matter_create_schema(self):
        from app.schemas import MatterCreate
        m = MatterCreate(name="Test Matter", matter_number="MAT-001", matter_type="litigation")
        assert m.name == "Test Matter"

    def test_matter_create_with_issues(self):
        from app.schemas import MatterCreate
        m = MatterCreate(name="Test", matter_number="MAT-002", matter_type="regulatory", issues=["fraud", "breach"])
        assert len(m.issues) == 2

    def test_matter_update_schema(self):
        from app.schemas import MatterUpdate
        u = MatterUpdate(status="closed")
        assert u.status == "closed"

    def test_matter_response_schema(self):
        from app.schemas import MatterResponse
        from datetime import datetime
        r = MatterResponse(
            id=uuid.uuid4(), name="Test", matter_number="MAT-001", matter_type="litigation",
            status="active", description=None, client_name=None, opposing_party=None,
            court=None, case_number=None, issues=[], key_date_ranges={}, created_at=datetime.utcnow()
        )
        assert r.status == "active"


class TestDocumentRoutes:
    def test_document_search_schema(self):
        from app.schemas import DocumentSearchRequest
        s = DocumentSearchRequest(query="breach", page=2, page_size=25)
        assert s.query == "breach"
        assert s.page == 2

    def test_document_search_defaults(self):
        from app.schemas import DocumentSearchRequest
        s = DocumentSearchRequest()
        assert s.page == 1
        assert s.page_size == 50
        assert s.sort_by == "ingested_at"

    def test_batch_coding_schema(self):
        from app.schemas import BatchCodingRequest
        b = BatchCodingRequest(document_ids=[uuid.uuid4()], decision_type="relevance", code="relevant", issues=["breach"])
        assert b.decision_type == "relevance"


class TestReviewRoutes:
    def test_review_decision_schema(self):
        from app.schemas import ReviewDecisionCreate
        d = ReviewDecisionCreate(decision_type="relevance", code="relevant", issues=["fraud"])
        assert d.code == "relevant"

    def test_qc_request_schema(self):
        from app.schemas import QCRequest
        q = QCRequest(sample_size=100, target_error_rate=0.03)
        assert q.sample_size == 100

    def test_tar_init_schema(self):
        from app.schemas import TARInitRequest
        t = TARInitRequest(recall_target=0.85, method="sal")
        assert t.method == "sal"

    def test_elusion_test_schema(self):
        from app.schemas import ElusionTestRequest
        e = ElusionTestRequest(sample_size=75)
        assert e.sample_size == 75


class TestProductionRoutes:
    def test_production_create_schema(self):
        from app.schemas import ProductionCreate
        p = ProductionCreate(name="Production 1", bates_prefix="ABC")
        assert p.bates_prefix == "ABC"

    def test_production_add_docs_schema(self):
        from app.schemas import ProductionAddDocuments
        a = ProductionAddDocuments(document_ids=[uuid.uuid4(), uuid.uuid4()])
        assert len(a.document_ids) == 2

    def test_redaction_schema(self):
        from app.schemas import RedactionRequest
        r = RedactionRequest(document_id=uuid.uuid4(), redaction_type="pii", page=1, x=10.0, y=20.0, width=100.0, height=15.0, reason="SSN")
        assert r.redaction_type == "pii"

    def test_privilege_log_entry_schema(self):
        from app.schemas import PrivilegeLogEntryCreate
        p = PrivilegeLogEntryCreate(privilege_basis=["attorney_client"], description="AC privilege")
        assert "attorney_client" in p.privilege_basis


class TestAuditRoutes:
    def test_defensibility_report_schema(self):
        from app.schemas import DefensibilityReport
        from datetime import datetime
        d = DefensibilityReport(
            matter_id=uuid.uuid4(), matter_name="Test", generated_at=datetime.utcnow(),
            total_documents=1000, total_reviewed=800, review_methodology="CAL",
            tar_metrics=None, privilege_log_count=50, productions=[],
            audit_chain_valid=True, audit_entry_count=5000, key_dates={},
            methodology_summary="Test summary"
        )
        assert d.audit_chain_valid is True


class TestAgentRoutes:
    def test_agent_request_schema(self):
        from app.schemas import AgentRequest
        r = AgentRequest(message="Classify this document", matter_id=uuid.uuid4())
        assert r.conversation_id is None

    def test_agent_response_schema(self):
        from app.schemas import AgentResponse
        r = AgentResponse(message="Done", conversation_id=uuid.uuid4())
        assert r.tool_calls == []
        assert r.suggestions == []
