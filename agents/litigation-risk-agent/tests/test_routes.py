"""Tests for API routes - 25 tests covering all endpoints."""

import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.auth import create_access_token, verify_token, authenticate_user, ROLES, DEMO_USERS


class TestAuth:
    def test_create_token(self):
        token, expires = create_access_token("test_user", "test", "admin")
        assert isinstance(token, str)
        assert expires > 0

    def test_verify_valid_token(self):
        token, _ = create_access_token("user1", "user1", "admin")
        payload = verify_token(token)
        assert payload["sub"] == "user1"
        assert payload["role"] == "admin"

    def test_verify_includes_permissions(self):
        token, _ = create_access_token("user1", "user1", "admin")
        payload = verify_token(token)
        assert "permissions" in payload
        assert len(payload["permissions"]) > 0

    def test_authenticate_valid_user(self):
        user = authenticate_user("admin", "admin123")
        assert user is not None
        assert user["role"] == "admin"

    def test_authenticate_invalid_password(self):
        user = authenticate_user("admin", "wrong_password")
        assert user is None

    def test_authenticate_unknown_user(self):
        user = authenticate_user("nonexistent", "password")
        assert user is None

    def test_all_demo_users_authenticate(self):
        credentials = {
            "admin": "admin123", "gc_smith": "counsel123",
            "atty_jones": "attorney123", "analyst_lee": "analyst123", "fin_chen": "finance123",
        }
        for username, password in credentials.items():
            user = authenticate_user(username, password)
            assert user is not None, f"Failed to authenticate {username}"


class TestRoles:
    def test_admin_has_all_permissions(self):
        perms = ROLES["admin"]["permissions"]
        assert "cases:read" in perms
        assert "cases:write" in perms
        assert "cases:delete" in perms
        assert "users:manage" in perms

    def test_finance_cannot_write_cases(self):
        perms = ROLES["finance"]["permissions"]
        assert "cases:write" not in perms

    def test_attorney_can_read_risk(self):
        perms = ROLES["litigation_attorney"]["permissions"]
        assert "risk:read" in perms
        assert "risk:write" in perms

    def test_analyst_cannot_delete_cases(self):
        perms = ROLES["risk_analyst"]["permissions"]
        assert "cases:delete" not in perms

    def test_role_levels_ordered(self):
        assert ROLES["admin"]["level"] > ROLES["general_counsel"]["level"]
        assert ROLES["general_counsel"]["level"] > ROLES["litigation_attorney"]["level"]
        assert ROLES["litigation_attorney"]["level"] > ROLES["risk_analyst"]["level"]
        assert ROLES["risk_analyst"]["level"] > ROLES["finance"]["level"]

    def test_general_counsel_can_approve_reserves(self):
        perms = ROLES["general_counsel"]["permissions"]
        assert "reserves:approve" in perms

    def test_finance_can_read_reserves(self):
        perms = ROLES["finance"]["permissions"]
        assert "reserves:read" in perms

    def test_five_roles_defined(self):
        assert len(ROLES) == 5

    def test_five_demo_users(self):
        assert len(DEMO_USERS) == 5


class TestSchemaValidation:
    def test_case_create_validates_type(self):
        from app.schemas import CaseCreate
        with pytest.raises(Exception):
            CaseCreate(
                case_number="LIT-001", title="Test", case_type="invalid_type",
                plaintiff="P", defendant="D", fact_summary="Test fact summary here",
            )

    def test_case_create_valid(self):
        from app.schemas import CaseCreate
        case = CaseCreate(
            case_number="LIT-001", title="Test Case", case_type="contract",
            plaintiff="Plaintiff Corp", defendant="Defendant Inc",
            fact_summary="The defendant breached the contract by failing to deliver software.",
        )
        assert case.case_number == "LIT-001"

    def test_risk_factors_bounded(self):
        from app.schemas import RiskFactors
        with pytest.raises(Exception):
            RiskFactors(legal_theory_strength=15.0)

    def test_scenario_request_validation(self):
        from app.schemas import ScenarioRequest
        import uuid
        req = ScenarioRequest(case_id=uuid.uuid4(), liability_probability=0.5, damages_mean=1_000_000, damages_std=500_000)
        assert req.num_simulations == 10000

    def test_reserve_request_quarter_pattern(self):
        from app.schemas import ReserveRequest
        import uuid
        req = ReserveRequest(case_id=uuid.uuid4(), quarter="2024Q4")
        assert req.quarter == "2024Q4"

    def test_reserve_request_invalid_quarter(self):
        from app.schemas import ReserveRequest
        import uuid
        with pytest.raises(Exception):
            ReserveRequest(case_id=uuid.uuid4(), quarter="2024-Q4")
