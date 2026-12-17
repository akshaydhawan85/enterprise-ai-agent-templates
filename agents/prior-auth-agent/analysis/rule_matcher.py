"""
Prior Authorization Agent — Rule Matcher
Matches patient data against payer rules: step therapy compliance,
formulary check, quantity limits, age/gender criteria.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from models.schemas import (
    AuthRequest,
    Medication,
    PayerRule,
    RuleMatchResult,
    ServiceType,
    StepTherapyResult,
)
from integrations.payer_rules import payer_rules_engine


class RuleMatcher:
    """Matches patient data against payer-specific prior auth rules."""

    def _check_step_therapy(
        self,
        rule: PayerRule,
        patient_medications: list[Medication],
    ) -> StepTherapyResult:
        """Check step therapy compliance against required medication trials."""
        if not rule.step_therapy_required:
            return StepTherapyResult(
                compliant=True,
                required_drugs=[],
                tried_drugs=[],
                failed_drugs=[],
                missing_drugs=[],
                notes="Step therapy not required for this service.",
            )

        required = rule.step_therapy_drugs
        med_names_lower = {m.name.lower() for m in patient_medications}
        all_med_text = " ".join(m.name.lower() for m in patient_medications)

        tried: list[str] = []
        failed: list[str] = []
        missing: list[str] = []

        for req_drug in required:
            req_lower = req_drug.lower()
            # Check if any patient medication matches (fuzzy)
            found = False
            for med in patient_medications:
                med_lower = med.name.lower()
                # Direct match or partial match
                if req_lower in med_lower or med_lower in req_lower:
                    found = True
                    tried.append(req_drug)
                    if med.status in ("stopped", "completed"):
                        failed.append(req_drug)
                    break

                # Handle category-level requirements like "NSAIDs"
                nsaid_names = ["ibuprofen", "naproxen", "meloxicam", "celecoxib", "diclofenac"]
                if "nsaid" in req_lower and any(n in med_lower for n in nsaid_names):
                    found = True
                    tried.append(req_drug)
                    if med.status in ("stopped", "completed"):
                        failed.append(req_drug)
                    break

                # Injection matching
                if "injection" in req_lower and "injection" in med_lower:
                    found = True
                    tried.append(req_drug)
                    if med.status in ("stopped", "completed"):
                        failed.append(req_drug)
                    break

                # Physical therapy matching
                if "physical therapy" in req_lower and ("therapy" in med_lower or "pt" in med_lower):
                    found = True
                    tried.append(req_drug)
                    break

                # Sulfonylurea matching
                sulfonylureas = ["glipizide", "glimepiride", "glyburide"]
                if "sulfonylurea" in req_lower and any(s in med_lower for s in sulfonylureas):
                    found = True
                    tried.append(req_drug)
                    if med.status in ("stopped", "completed"):
                        failed.append(req_drug)
                    break

                # SGLT2 inhibitor matching
                sglt2s = ["empagliflozin", "dapagliflozin", "canagliflozin"]
                if "sglt2" in req_lower and any(s in med_lower for s in sglt2s):
                    found = True
                    tried.append(req_drug)
                    if med.status in ("stopped", "completed"):
                        failed.append(req_drug)
                    break

                # CPAP matching
                if "cpap" in req_lower and "cpap" in med_lower:
                    found = True
                    tried.append(req_drug)
                    break

            if not found:
                missing.append(req_drug)

        # Compliant if all required drugs have been tried (or failed)
        compliant = len(missing) == 0

        notes_parts = []
        if compliant:
            notes_parts.append(f"Step therapy requirements met. {len(tried)}/{len(required)} required therapies documented.")
        else:
            notes_parts.append(f"Step therapy incomplete. Missing: {', '.join(missing)}.")
        if failed:
            notes_parts.append(f"Documented therapy failures: {', '.join(failed)}.")

        return StepTherapyResult(
            compliant=compliant,
            required_drugs=required,
            tried_drugs=tried,
            failed_drugs=failed,
            missing_drugs=missing,
            notes=" ".join(notes_parts),
        )

    def _check_quantity_limits(
        self,
        rule: PayerRule,
        auth_request: AuthRequest,
    ) -> dict[str, Any]:
        """Check quantity limits against the request."""
        if rule.quantity_limit is None:
            return {"check": "quantity_limit", "passed": True, "notes": "No quantity limit for this service."}

        total_quantity = sum(p.quantity for p in auth_request.procedures)
        if not total_quantity and auth_request.medications:
            total_quantity = 1  # Default for medication requests

        passed = total_quantity <= rule.quantity_limit

        return {
            "check": "quantity_limit",
            "passed": passed,
            "requested_quantity": total_quantity,
            "limit": rule.quantity_limit,
            "period_days": rule.quantity_period_days,
            "notes": (
                f"Quantity within limit ({total_quantity}/{rule.quantity_limit})."
                if passed
                else f"Quantity exceeds limit ({total_quantity}/{rule.quantity_limit} per {rule.quantity_period_days} days)."
            ),
        }

    def _check_age_gender(
        self,
        rule: PayerRule,
        auth_request: AuthRequest,
    ) -> dict[str, Any]:
        """Check age and gender restrictions."""
        patient = auth_request.patient
        today = date.today()
        age = (today - patient.date_of_birth).days // 365

        issues = []
        passed = True

        if rule.age_min is not None and age < rule.age_min:
            passed = False
            issues.append(f"Patient age ({age}) below minimum ({rule.age_min})")

        if rule.age_max is not None and age > rule.age_max:
            passed = False
            issues.append(f"Patient age ({age}) exceeds maximum ({rule.age_max})")

        if rule.gender_restriction and patient.gender:
            if patient.gender.lower() != rule.gender_restriction.lower():
                passed = False
                issues.append(f"Gender restriction ({rule.gender_restriction}) not met (patient: {patient.gender})")

        return {
            "check": "age_gender",
            "passed": passed,
            "patient_age": age,
            "patient_gender": patient.gender,
            "age_min": rule.age_min,
            "age_max": rule.age_max,
            "gender_restriction": rule.gender_restriction,
            "issues": issues,
            "notes": "Age/gender criteria met." if passed else f"Age/gender criteria not met: {'; '.join(issues)}",
        }

    async def match(
        self,
        auth_request: AuthRequest,
    ) -> RuleMatchResult:
        """Match an auth request against the appropriate payer rules."""
        payer_id = auth_request.coverage.payer_id
        payer_name = auth_request.coverage.payer_name

        # Find matching rules
        cpt_codes = [p.cpt_code for p in auth_request.procedures]
        icd10_codes = [d.icd10_code for d in auth_request.diagnoses]

        matching_rules = payer_rules_engine.find_matching_rules(
            payer_id=payer_id,
            cpt_codes=cpt_codes,
            icd10_codes=icd10_codes,
            service_type=auth_request.service_type.value,
        )

        if not matching_rules:
            return RuleMatchResult(
                requires_prior_auth=False,
                payer_id=payer_id,
                payer_name=payer_name,
                overall_pass=True,
                recommended_action="No prior authorization required for this service/payer combination.",
            )

        # Use the best matching rule (first match)
        rule = matching_rules[0]

        # Run all checks
        step_therapy_result = self._check_step_therapy(rule, auth_request.medications)
        quantity_check = self._check_quantity_limits(rule, auth_request)
        age_gender_check = self._check_age_gender(rule, auth_request)

        criteria_results = []
        for criterion in rule.medical_necessity_criteria:
            criteria_results.append({
                "criterion": criterion,
                "documentation_required": rule.documentation_required,
            })

        # Overall pass determination
        all_passed = (
            step_therapy_result.compliant
            and quantity_check["passed"]
            and age_gender_check["passed"]
        )

        # Build recommendation
        if all_passed:
            recommended_action = (
                "All payer rule checks passed. Proceed with medical necessity assessment and submission."
            )
        else:
            issues = []
            if not step_therapy_result.compliant:
                issues.append(f"Step therapy incomplete (missing: {', '.join(step_therapy_result.missing_drugs)})")
            if not quantity_check["passed"]:
                issues.append(quantity_check["notes"])
            if not age_gender_check["passed"]:
                issues.append(age_gender_check["notes"])
            recommended_action = f"Rule checks failed: {'; '.join(issues)}. Address before submission."

        return RuleMatchResult(
            requires_prior_auth=rule.requires_prior_auth,
            matched_rule_id=rule.id,
            payer_id=payer_id,
            payer_name=payer_name,
            criteria_results=criteria_results,
            step_therapy=step_therapy_result,
            quantity_check=quantity_check,
            age_gender_check=age_gender_check,
            overall_pass=all_passed,
            recommended_action=recommended_action,
        )


# Singleton instance
rule_matcher = RuleMatcher()
