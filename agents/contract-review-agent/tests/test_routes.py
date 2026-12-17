"""Tests for API routes (25+ tests)."""

import pytest
import uuid
from unittest.mock import patch, AsyncMock

from app.auth import create_access_token, hash_password, verify_password
from app.models import UserRole


# --- Auth tests ---

def test_hash_password():
    hashed = hash_password("testpassword")
    assert hashed != "testpassword"
    assert len(hashed) > 30


def test_verify_password_correct():
    hashed = hash_password("mypassword")
    assert verify_password("mypassword", hashed) is True


def test_verify_password_incorrect():
    hashed = hash_password("mypassword")
    assert verify_password("wrongpassword", hashed) is False


def test_create_access_token():
    uid = uuid.uuid4()
    token = create_access_token(uid, UserRole.ATTORNEY)
    assert isinstance(token, str)
    assert len(token) > 20


def test_decode_access_token():
    from app.auth import decode_access_token
    uid = uuid.uuid4()
    token = create_access_token(uid, UserRole.ADMIN)
    payload = decode_access_token(token)
    assert payload["sub"] == str(uid)
    assert payload["role"] == "admin"


def test_decode_invalid_token():
    from app.auth import decode_access_token
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        decode_access_token("invalid.token.here")


def test_role_checker_initialization():
    from app.auth import RoleChecker
    checker = RoleChecker([UserRole.ADMIN, UserRole.ATTORNEY])
    assert UserRole.ADMIN in checker.allowed_roles
    assert UserRole.ATTORNEY in checker.allowed_roles
    assert UserRole.BUSINESS_USER not in checker.allowed_roles


# --- Contract route helpers ---

def test_extract_text_txt(tmp_path):
    from app.routes.contracts import _extract_text
    txt_file = tmp_path / "test.txt"
    txt_file.write_text("This is a test contract.")
    text = _extract_text(str(txt_file), "test.txt")
    assert text == "This is a test contract."


def test_extract_text_unknown_extension(tmp_path):
    from app.routes.contracts import _extract_text
    txt_file = tmp_path / "test.xyz"
    txt_file.write_text("Fallback text extraction.")
    text = _extract_text(str(txt_file), "test.xyz")
    assert "Fallback" in text


# --- Schema validation tests ---

def test_token_request_schema():
    from app.schemas import TokenRequest
    req = TokenRequest(email="test@example.com", password="password123")
    assert req.email == "test@example.com"


def test_contract_upload_schema():
    from app.schemas import ContractUpload
    from app.models import ContractType
    upload = ContractUpload(contract_type=ContractType.NDA, company_position="buyer")
    assert upload.contract_type == ContractType.NDA


def test_analysis_request_schema():
    from app.schemas import AnalysisRequest
    req = AnalysisRequest(contract_id=uuid.uuid4())
    assert req.run_clause_extraction is True
    assert req.run_risk_analysis is True


def test_playbook_rule_create_schema():
    from app.schemas import PlaybookRuleCreate
    from app.models import ClauseCategory
    rule = PlaybookRuleCreate(
        clause_type="limitation_of_liability",
        category=ClauseCategory.LIABILITY,
        preferred_position="Cap at 1x",
    )
    assert rule.priority == 50


def test_redline_accept_schema():
    from app.schemas import RedlineAccept
    accept = RedlineAccept(redline_id=uuid.uuid4(), is_accepted=True)
    assert accept.is_accepted is True


def test_user_create_password_min_length():
    from app.schemas import UserCreate
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        UserCreate(email="test@example.com", password="short", full_name="Test")


def test_executive_summary_schema():
    from app.schemas import ExecutiveSummary
    from app.models import ContractType, RiskLevel
    summary = ExecutiveSummary(
        contract_id=uuid.uuid4(),
        contract_type=ContractType.SAAS,
        counterparty="Test",
        key_terms={"term": "1 year"},
        overall_risk=RiskLevel.HIGH,
        critical_issues=["Unlimited liability"],
        recommended_actions=["Cap liability"],
        missing_clauses=["force_majeure"],
        negotiation_priorities=["Liability cap"],
    )
    assert summary.overall_risk == RiskLevel.HIGH


def test_comparison_result_schema():
    from app.schemas import ComparisonResult
    result = ComparisonResult(
        clause_type="liability",
        contract_value="unlimited",
        market_standard="capped",
        deviation_pct=-75.0,
        assessment="significantly_below_market",
    )
    assert result.deviation_pct == -75.0


def test_risk_summary_schema():
    from app.schemas import RiskSummary
    from app.models import RiskLevel
    summary = RiskSummary(
        overall_score=0.75,
        overall_level=RiskLevel.HIGH,
        critical_count=2,
        high_count=3,
        medium_count=1,
        low_count=0,
        acceptable_count=4,
        top_risks=[],
        section_breakdown={"liability": 0.8},
    )
    assert summary.critical_count == 2


def test_obligation_calendar_schema():
    from app.schemas import ObligationCalendar
    cal = ObligationCalendar(
        upcoming=[], overdue=[], completed=[],
        renewal_dates=[], notice_deadlines=[],
    )
    assert isinstance(cal.upcoming, list)


def test_contract_list_response_schema():
    from app.schemas import ContractListResponse
    resp = ContractListResponse(items=[], total=0, page=1, page_size=20)
    assert resp.total == 0


def test_audit_log_response_schema():
    from app.schemas import AuditLogResponse
    resp = AuditLogResponse(entries=[], total=0, chain_valid=True)
    assert resp.chain_valid is True


# --- Config tests ---

def test_settings_defaults():
    from app.config import Settings
    s = Settings()
    assert s.app_name == "Contract Review Agent"
    assert s.jwt_algorithm == "HS256"
    assert s.bedrock_temperature == 0.1


def test_settings_model_id():
    from app.config import Settings
    s = Settings()
    assert "anthropic" in s.bedrock_model_id


def test_settings_upload_limit():
    from app.config import Settings
    s = Settings()
    assert s.max_upload_mb == 50


def test_settings_market_deviation_thresholds():
    from app.config import Settings
    s = Settings()
    assert s.market_deviation_warning_pct == 20.0
    assert s.market_deviation_critical_pct == 50.0


def test_contract_type_enum_values():
    from app.models import ContractType
    assert ContractType.NDA.value == "nda"
    assert ContractType.SAAS.value == "saas"
    assert ContractType.MSA.value == "msa"
    assert ContractType.EMPLOYMENT.value == "employment"
    assert ContractType.PROCUREMENT.value == "procurement"


def test_risk_level_enum_values():
    from app.models import RiskLevel
    assert RiskLevel.CRITICAL.value == "critical"
    assert RiskLevel.ACCEPTABLE.value == "acceptable"
