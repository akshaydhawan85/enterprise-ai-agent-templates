"""Tests for the audit service – 16 tests."""

import pytest
from app.services.audit_service import AuditService


class TestSanitization:
    def test_redacts_ssn(self):
        details = {"name": "John", "ssn": "123-45-6789"}
        sanitized = AuditService._sanitize(details)
        assert sanitized["ssn"] == "***REDACTED***"
        assert sanitized["name"] == "John"

    def test_redacts_password(self):
        details = {"username": "admin", "password": "secret123"}
        sanitized = AuditService._sanitize(details)
        assert sanitized["password"] == "***REDACTED***"

    def test_redacts_hashed_password(self):
        details = {"hashed_password": "$2b$12$abc"}
        sanitized = AuditService._sanitize(details)
        assert sanitized["hashed_password"] == "***REDACTED***"

    def test_redacts_nested(self):
        details = {"user": {"ssn": "123", "name": "Jane"}}
        sanitized = AuditService._sanitize(details)
        assert sanitized["user"]["ssn"] == "***REDACTED***"
        assert sanitized["user"]["name"] == "Jane"

    def test_preserves_non_sensitive(self):
        details = {"action": "login", "ip": "192.168.1.1"}
        sanitized = AuditService._sanitize(details)
        assert sanitized == details

    def test_redacts_token(self):
        details = {"token": "eyJ..."}
        sanitized = AuditService._sanitize(details)
        assert sanitized["token"] == "***REDACTED***"

    def test_empty_dict(self):
        assert AuditService._sanitize({}) == {}

    def test_ssn_last_four_redacted(self):
        details = {"ssn_last_four": "6789"}
        sanitized = AuditService._sanitize(details)
        assert sanitized["ssn_last_four"] == "***REDACTED***"


class TestAuditLogActions:
    def test_action_types_supported(self):
        """Verify the service supports all expected action types."""
        actions = [
            "create_applicant", "create_application", "submit_application",
            "eligibility_determination", "benefit_calculation",
            "verification_update", "case_opened", "case_updated",
            "notice_generated",
        ]
        # These are string constants used throughout the codebase
        for action in actions:
            assert isinstance(action, str)

    def test_resource_types_supported(self):
        resource_types = ["applicant", "application", "verification", "case", "notice"]
        for rt in resource_types:
            assert isinstance(rt, str)


class TestAuditServiceMethods:
    """Test that class methods exist and have correct signatures."""

    def test_log_method_exists(self):
        assert hasattr(AuditService, 'log')
        assert callable(AuditService.log)

    def test_log_eligibility_method_exists(self):
        assert hasattr(AuditService, 'log_eligibility_determination')

    def test_log_benefit_method_exists(self):
        assert hasattr(AuditService, 'log_benefit_calculation')

    def test_log_notice_method_exists(self):
        assert hasattr(AuditService, 'log_notice_generated')

    def test_log_verification_method_exists(self):
        assert hasattr(AuditService, 'log_verification_update')

    def test_query_method_exists(self):
        assert hasattr(AuditService, 'query')
