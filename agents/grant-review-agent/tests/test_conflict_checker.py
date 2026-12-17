"""Tests for the conflict of interest checker (20+ tests)."""

from __future__ import annotations

import pytest

from backend.app.models import ConflictMitigation, ConflictType
from backend.app.services.conflict_checker import ConflictChecker


@pytest.fixture
def checker():
    return ConflictChecker()


# ---------- Financial COI ----------

class TestFinancialConflict:
    def test_no_financial_interest(self, checker, reviewer_data, application_data):
        result = checker.check_financial_interest(reviewer_data, application_data)
        assert result is None

    def test_matching_org_name(self, checker, reviewer_data, application_data):
        reviewer_data["financial_interests"] = [{"organization": "Community Health Partners", "type": "investment", "amount": "$50,000"}]
        result = checker.check_financial_interest(reviewer_data, application_data)
        assert result is not None
        assert result.conflict_type == ConflictType.FINANCIAL
        assert result.is_disqualifying is True

    def test_matching_ein(self, checker, reviewer_data, application_data):
        reviewer_data["financial_interests"] = [{"organization": "Different Name", "ein": "12-3456789", "type": "stock"}]
        result = checker.check_financial_interest(reviewer_data, application_data)
        assert result is not None
        assert result.severity == "high"

    def test_consulting_relationship(self, checker, reviewer_data, application_data):
        reviewer_data["consulting_relationships"] = [{"organization": "Community Health Partners"}]
        result = checker.check_financial_interest(reviewer_data, application_data)
        assert result is not None
        assert result.mitigation == ConflictMitigation.RECUSAL

    def test_unrelated_financial_interest(self, checker, reviewer_data, application_data):
        reviewer_data["financial_interests"] = [{"organization": "Totally Different Org", "type": "stock"}]
        result = checker.check_financial_interest(reviewer_data, application_data)
        assert result is None


# ---------- Personal COI ----------

class TestPersonalConflict:
    def test_no_relationships(self, checker, reviewer_data, application_data):
        result = checker.check_personal_relationships(reviewer_data, application_data)
        assert result is None

    def test_family_relationship(self, checker, reviewer_data, application_data):
        reviewer_data["personal_relationships"] = [{"name": "Dr. Jane Smith", "relationship": "spouse"}]
        result = checker.check_personal_relationships(reviewer_data, application_data)
        assert result is not None
        assert result.severity == "high"
        assert result.is_disqualifying is True

    def test_former_colleague(self, checker, reviewer_data, application_data):
        reviewer_data["personal_relationships"] = [{"name": "Dr. Jane Smith", "relationship": "former_colleague"}]
        result = checker.check_personal_relationships(reviewer_data, application_data)
        assert result is not None
        assert result.severity == "medium"
        assert result.mitigation == ConflictMitigation.DISCLOSURE

    def test_mentor_relationship(self, checker, reviewer_data, application_data):
        reviewer_data["personal_relationships"] = [{"name": "Dr. Robert Johnson", "relationship": "mentor"}]
        result = checker.check_personal_relationships(reviewer_data, application_data)
        assert result is not None
        assert result.severity == "medium"

    def test_unrelated_person(self, checker, reviewer_data, application_data):
        reviewer_data["personal_relationships"] = [{"name": "Dr. Unknown Person", "relationship": "friend"}]
        result = checker.check_personal_relationships(reviewer_data, application_data)
        assert result is None


# ---------- Organizational COI ----------

class TestOrganizationalConflict:
    def test_no_org_conflict(self, checker, reviewer_data, application_data):
        result = checker.check_organizational_conflict(reviewer_data, application_data)
        assert result is None

    def test_same_organization(self, checker, reviewer_data, application_data):
        reviewer_data["organization"] = "Community Health Partners"
        result = checker.check_organizational_conflict(reviewer_data, application_data)
        assert result is not None
        assert result.conflict_type == ConflictType.ORGANIZATIONAL
        assert result.is_disqualifying is True

    def test_partner_organization(self, checker, reviewer_data, application_data):
        application_data["partner_organizations"] = [{"name": "State University", "role": "evaluation partner"}]
        result = checker.check_organizational_conflict(reviewer_data, application_data)
        assert result is not None
        assert result.severity == "high"

    def test_competitor_organization(self, checker, reviewer_data, application_data):
        reviewer_data["competing_organizations"] = [{"name": "Community Health Partners"}]
        result = checker.check_organizational_conflict(reviewer_data, application_data)
        assert result is not None
        assert result.severity == "medium"
        assert result.mitigation == ConflictMitigation.DISCLOSURE


# ---------- Bias Indicators ----------

class TestBiasIndicators:
    def test_no_bias(self, checker, reviewer_data, application_data):
        result = checker.check_bias_indicators(reviewer_data, application_data)
        assert result is None

    def test_recent_coauthorship(self, checker, reviewer_data, application_data):
        reviewer_data["publications"] = [{"title": "Study 1", "coauthors": ["Dr. Jane Smith"], "years_ago": 2}]
        result = checker.check_bias_indicators(reviewer_data, application_data)
        assert result is not None
        assert result.conflict_type == ConflictType.BIAS
        assert result.severity == "medium"

    def test_old_coauthorship(self, checker, reviewer_data, application_data):
        reviewer_data["publications"] = [{"title": "Study 1", "coauthors": ["Dr. Jane Smith"], "years_ago": 5}]
        result = checker.check_bias_indicators(reviewer_data, application_data)
        assert result is not None
        assert result.severity == "low"

    def test_prior_funding(self, checker, reviewer_data, application_data):
        reviewer_data["prior_funding_from"] = [{"organization": "Community Health Partners", "details": "Research grant"}]
        result = checker.check_bias_indicators(reviewer_data, application_data)
        assert result is not None
        assert result.conflict_type == ConflictType.BIAS


# ---------- Full Conflict Check ----------

class TestFullConflictCheck:
    def test_no_conflicts_can_review(self, checker, reviewer_data, application_data):
        report = checker.check_all_conflicts(reviewer_data, application_data)
        assert report.has_conflict is False
        assert report.can_review is True

    def test_disqualifying_conflict_cannot_review(self, checker, reviewer_data, application_data):
        reviewer_data["organization"] = "Community Health Partners"
        report = checker.check_all_conflicts(reviewer_data, application_data)
        assert report.has_conflict is True
        assert report.can_review is False
        assert "recuse" in report.recommended_action.lower()

    def test_medium_conflict_can_review(self, checker, reviewer_data, application_data):
        reviewer_data["publications"] = [{"title": "Study", "coauthors": ["Dr. Jane Smith"], "years_ago": 2}]
        report = checker.check_all_conflicts(reviewer_data, application_data)
        assert report.has_conflict is True
        assert report.can_review is True

    def test_multiple_conflicts_reported(self, checker, reviewer_data, application_data):
        reviewer_data["financial_interests"] = [{"organization": "Community Health Partners", "type": "investment"}]
        reviewer_data["personal_relationships"] = [{"name": "Dr. Jane Smith", "relationship": "friend"}]
        report = checker.check_all_conflicts(reviewer_data, application_data)
        assert len(report.conflicts) >= 1
