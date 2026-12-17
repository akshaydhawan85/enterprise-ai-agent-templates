"""Reviewer conflict of interest detection and management.

Checks for financial, personal, organizational, and bias-related conflicts
between reviewers and applicant organizations. Manages COI declarations,
severity assessment, and mitigation actions.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..models import ConflictMitigation, ConflictType

logger = logging.getLogger(__name__)


@dataclass
class ConflictResult:
    """Result of a single conflict check."""
    conflict_type: ConflictType
    description: str
    severity: str  # low, medium, high
    mitigation: ConflictMitigation
    details: str
    is_disqualifying: bool = False


@dataclass
class ConflictReport:
    """Complete COI report for a reviewer-application pair."""
    reviewer_id: str
    application_id: str
    has_conflict: bool
    conflicts: List[ConflictResult] = field(default_factory=list)
    recommended_action: str = ""
    can_review: bool = True


class ConflictChecker:
    """Detects and assesses conflicts of interest for grant reviewers."""

    def check_financial_interest(
        self,
        reviewer_data: Dict[str, Any],
        applicant_data: Dict[str, Any],
    ) -> Optional[ConflictResult]:
        """Check if reviewer has financial interest in applicant organization."""
        reviewer_financial = reviewer_data.get("financial_interests", [])
        applicant_org = applicant_data.get("applicant_name", "").lower()
        applicant_ein = applicant_data.get("applicant_ein", "")

        for interest in reviewer_financial:
            org_name = interest.get("organization", "").lower()
            ein = interest.get("ein", "")
            if org_name and org_name == applicant_org:
                return ConflictResult(
                    conflict_type=ConflictType.FINANCIAL,
                    description=f"Reviewer has financial interest in {interest.get('organization', '')}",
                    severity="high",
                    mitigation=ConflictMitigation.RECUSAL,
                    details=f"Financial relationship: {interest.get('type', 'unspecified')}. Amount: {interest.get('amount', 'unknown')}.",
                    is_disqualifying=True,
                )
            if ein and ein == applicant_ein:
                return ConflictResult(
                    conflict_type=ConflictType.FINANCIAL,
                    description=f"Reviewer has financial interest matching applicant EIN {ein}",
                    severity="high",
                    mitigation=ConflictMitigation.RECUSAL,
                    details=f"EIN match detected. Financial relationship type: {interest.get('type', 'unspecified')}.",
                    is_disqualifying=True,
                )

        # Check consulting/advisory relationships
        consulting = reviewer_data.get("consulting_relationships", [])
        for client in consulting:
            if client.get("organization", "").lower() == applicant_org:
                return ConflictResult(
                    conflict_type=ConflictType.FINANCIAL,
                    description=f"Reviewer has consulting relationship with applicant",
                    severity="high",
                    mitigation=ConflictMitigation.RECUSAL,
                    details=f"Active consulting engagement with {applicant_data.get('applicant_name', '')}.",
                    is_disqualifying=True,
                )

        return None

    def check_personal_relationships(
        self,
        reviewer_data: Dict[str, Any],
        applicant_data: Dict[str, Any],
    ) -> Optional[ConflictResult]:
        """Check for personal relationships between reviewer and key personnel."""
        key_personnel = applicant_data.get("key_personnel", [])
        reviewer_relationships = reviewer_data.get("personal_relationships", [])
        reviewer_name = reviewer_data.get("full_name", "").lower()

        for person in key_personnel:
            person_name = person.get("name", "").lower()
            if not person_name:
                continue
            # Direct name match in known relationships
            for rel in reviewer_relationships:
                if rel.get("name", "").lower() == person_name:
                    rel_type = rel.get("relationship", "known associate")
                    if rel_type in ("spouse", "partner", "parent", "child", "sibling"):
                        return ConflictResult(
                            conflict_type=ConflictType.PERSONAL,
                            description=f"Reviewer is {rel_type} of key personnel {person.get('name', '')}",
                            severity="high",
                            mitigation=ConflictMitigation.RECUSAL,
                            details=f"Family relationship with {person.get('name', '')} ({person.get('role', '')}).",
                            is_disqualifying=True,
                        )
                    elif rel_type in ("former_colleague", "mentor", "mentee", "friend"):
                        return ConflictResult(
                            conflict_type=ConflictType.PERSONAL,
                            description=f"Reviewer has {rel_type} relationship with {person.get('name', '')}",
                            severity="medium",
                            mitigation=ConflictMitigation.DISCLOSURE,
                            details=f"Professional/personal relationship: {rel_type} with {person.get('name', '')}.",
                        )

        return None

    def check_organizational_conflict(
        self,
        reviewer_data: Dict[str, Any],
        applicant_data: Dict[str, Any],
    ) -> Optional[ConflictResult]:
        """Check if reviewer's institution is applicant, partner, or competitor."""
        reviewer_org = reviewer_data.get("organization", "").lower()
        applicant_org = applicant_data.get("applicant_name", "").lower()

        if reviewer_org and reviewer_org == applicant_org:
            return ConflictResult(
                conflict_type=ConflictType.ORGANIZATIONAL,
                description="Reviewer is affiliated with applicant organization",
                severity="high",
                mitigation=ConflictMitigation.RECUSAL,
                details=f"Reviewer's organization ({reviewer_data.get('organization', '')}) is the applicant.",
                is_disqualifying=True,
            )

        # Check partner organizations
        partners = applicant_data.get("partner_organizations", [])
        for partner in partners:
            if partner.get("name", "").lower() == reviewer_org:
                return ConflictResult(
                    conflict_type=ConflictType.ORGANIZATIONAL,
                    description="Reviewer's organization is a partner on this application",
                    severity="high",
                    mitigation=ConflictMitigation.RECUSAL,
                    details=f"Reviewer's org is listed as partner: {partner.get('role', 'unspecified role')}.",
                    is_disqualifying=True,
                )

        # Check competitor organizations
        competitors = reviewer_data.get("competing_organizations", [])
        for competitor in competitors:
            if competitor.get("name", "").lower() == applicant_org:
                return ConflictResult(
                    conflict_type=ConflictType.ORGANIZATIONAL,
                    description="Reviewer's organization competes with applicant",
                    severity="medium",
                    mitigation=ConflictMitigation.DISCLOSURE,
                    details="Reviewer's organization is a direct competitor of the applicant.",
                )

        return None

    def check_bias_indicators(
        self,
        reviewer_data: Dict[str, Any],
        applicant_data: Dict[str, Any],
    ) -> Optional[ConflictResult]:
        """Check for bias indicators (prior funding, co-authorship, etc.)."""
        # Check co-authorship
        reviewer_publications = reviewer_data.get("publications", [])
        key_personnel = applicant_data.get("key_personnel", [])
        personnel_names = {p.get("name", "").lower() for p in key_personnel if p.get("name")}

        for pub in reviewer_publications:
            coauthors = {a.lower() for a in pub.get("coauthors", [])}
            overlap = coauthors & personnel_names
            if overlap:
                years_ago = pub.get("years_ago", 0)
                if years_ago <= 3:
                    return ConflictResult(
                        conflict_type=ConflictType.BIAS,
                        description=f"Recent co-authorship with key personnel",
                        severity="medium",
                        mitigation=ConflictMitigation.LIMITED_PARTICIPATION,
                        details=f"Co-authored publication within {years_ago} year(s) with: {', '.join(overlap)}.",
                    )
                else:
                    return ConflictResult(
                        conflict_type=ConflictType.BIAS,
                        description=f"Historical co-authorship with key personnel",
                        severity="low",
                        mitigation=ConflictMitigation.DISCLOSURE,
                        details=f"Co-authored publication {years_ago} years ago with: {', '.join(overlap)}.",
                    )

        # Check prior funding relationships
        reviewer_funding = reviewer_data.get("prior_funding_from", [])
        for funder in reviewer_funding:
            if funder.get("organization", "").lower() == applicant_data.get("applicant_name", "").lower():
                return ConflictResult(
                    conflict_type=ConflictType.BIAS,
                    description="Reviewer previously received funding from applicant",
                    severity="medium",
                    mitigation=ConflictMitigation.LIMITED_PARTICIPATION,
                    details=f"Received funding from applicant: {funder.get('details', '')}.",
                )

        return None

    def check_all_conflicts(
        self,
        reviewer_data: Dict[str, Any],
        applicant_data: Dict[str, Any],
    ) -> ConflictReport:
        """Run all conflict checks for a reviewer-application pair."""
        reviewer_id = reviewer_data.get("reviewer_id", "")
        application_id = applicant_data.get("application_id", "")
        conflicts: List[ConflictResult] = []

        financial = self.check_financial_interest(reviewer_data, applicant_data)
        if financial:
            conflicts.append(financial)

        personal = self.check_personal_relationships(reviewer_data, applicant_data)
        if personal:
            conflicts.append(personal)

        organizational = self.check_organizational_conflict(reviewer_data, applicant_data)
        if organizational:
            conflicts.append(organizational)

        bias = self.check_bias_indicators(reviewer_data, applicant_data)
        if bias:
            conflicts.append(bias)

        has_conflict = len(conflicts) > 0
        has_disqualifying = any(c.is_disqualifying for c in conflicts)
        has_high = any(c.severity == "high" for c in conflicts)
        has_medium = any(c.severity == "medium" for c in conflicts)

        if has_disqualifying:
            recommended_action = "Reviewer must recuse from this application."
            can_review = False
        elif has_high:
            recommended_action = "Reviewer should recuse due to significant conflict."
            can_review = False
        elif has_medium:
            recommended_action = "Reviewer may participate with disclosed conflict and limited role."
            can_review = True
        elif has_conflict:
            recommended_action = "Minor conflict detected. Disclosure sufficient."
            can_review = True
        else:
            recommended_action = "No conflicts detected. Reviewer may proceed."
            can_review = True

        return ConflictReport(
            reviewer_id=reviewer_id,
            application_id=application_id,
            has_conflict=has_conflict,
            conflicts=conflicts,
            recommended_action=recommended_action,
            can_review=can_review,
        )
