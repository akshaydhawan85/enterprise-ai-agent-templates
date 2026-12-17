"""WHO-UMC and Naranjo algorithm causality assessment."""

from __future__ import annotations

from typing import Any, Optional


# ── Naranjo Algorithm ─────────────────────────────────────────────────────
# 10-question weighted scoring system
# Score ranges: >=9 Definite, 5-8 Probable, 1-4 Possible, <=0 Doubtful

NARANJO_QUESTIONS = [
    {
        "id": "previous_reports",
        "question": "Are there previous conclusive reports on this reaction?",
        "yes": 1, "no": 0, "unknown": 0,
    },
    {
        "id": "ae_after_drug",
        "question": "Did the adverse event appear after the suspected drug was administered?",
        "yes": 2, "no": -1, "unknown": 0,
    },
    {
        "id": "improved_on_withdrawal",
        "question": "Did the adverse reaction improve when the drug was discontinued or a specific antagonist was administered?",
        "yes": 1, "no": 0, "unknown": 0,
    },
    {
        "id": "reappeared_on_rechallenge",
        "question": "Did the adverse reaction reappear when the drug was re-administered?",
        "yes": 2, "no": -1, "unknown": 0,
    },
    {
        "id": "alternative_causes",
        "question": "Are there alternative causes (other than the drug) that could on their own have caused the reaction?",
        "yes": -1, "no": 2, "unknown": 0,
    },
    {
        "id": "placebo_reaction",
        "question": "Did the reaction reappear when a placebo was given?",
        "yes": -1, "no": 1, "unknown": 0,
    },
    {
        "id": "toxic_concentration",
        "question": "Was the drug detected in the blood (or other fluids) in concentrations known to be toxic?",
        "yes": 1, "no": 0, "unknown": 0,
    },
    {
        "id": "dose_response",
        "question": "Was the reaction more severe when the dose was increased or less severe when the dose was decreased?",
        "yes": 1, "no": 0, "unknown": 0,
    },
    {
        "id": "previous_similar_reaction",
        "question": "Did the patient have a similar reaction to the same or similar drugs in any previous exposure?",
        "yes": 1, "no": 0, "unknown": 0,
    },
    {
        "id": "objective_evidence",
        "question": "Was the adverse event confirmed by any objective evidence?",
        "yes": 1, "no": 0, "unknown": 0,
    },
]


def calculate_naranjo_score(answers: dict[str, Optional[int]]) -> dict[str, Any]:
    """Calculate the Naranjo score from provided answers.

    Each answer should be the numeric score for that question:
        - Use the 'yes' score for affirmative
        - Use the 'no' score for negative
        - Use 0 for unknown/not available

    Args:
        answers: Dict mapping question_id -> score value

    Returns:
        Dict with total score, category, and per-question breakdown
    """
    total_score = 0
    breakdown = []

    for q in NARANJO_QUESTIONS:
        qid = q["id"]
        answer_value = answers.get(qid, 0) or 0
        total_score += answer_value
        breakdown.append({
            "question_id": qid,
            "question": q["question"],
            "answer_value": answer_value,
            "max_yes": q["yes"],
            "max_no": q.get("no", 0) if q.get("no", 0) < 0 else 0,
        })

    # Determine category
    if total_score >= 9:
        category = "definite"
    elif total_score >= 5:
        category = "probable"
    elif total_score >= 1:
        category = "possible"
    else:
        category = "doubtful"

    return {
        "naranjo_score": total_score,
        "naranjo_category": category,
        "breakdown": breakdown,
        "max_possible_score": 13,
        "min_possible_score": -4,
    }


# ── WHO-UMC Causality Assessment ─────────────────────────────────────────
# Categories: Certain, Probable/Likely, Possible, Unlikely,
#             Conditional/Unclassified, Unassessable/Unclassifiable

WHO_UMC_CRITERIA = {
    "certain": {
        "description": "Event or laboratory test abnormality with plausible time relationship to drug intake",
        "requirements": [
            "Plausible time relationship to drug administration",
            "Cannot be explained by disease or other drugs",
            "Response to withdrawal (dechallenge) is clinically plausible",
            "Event is definitive pharmacologically or phenomenologically (rechallenge positive)",
        ],
    },
    "probable_likely": {
        "description": "Event or laboratory test abnormality with reasonable time relationship to drug intake",
        "requirements": [
            "Reasonable time relationship to drug administration",
            "Unlikely to be attributed to disease or other drugs",
            "Response to withdrawal (dechallenge) is clinically reasonable",
            "Rechallenge information not required",
        ],
    },
    "possible": {
        "description": "Event or laboratory test abnormality with reasonable time relationship to drug intake",
        "requirements": [
            "Reasonable time relationship to drug administration",
            "Could also be explained by disease or other drugs",
            "Information on drug withdrawal may be lacking or unclear",
        ],
    },
    "unlikely": {
        "description": "Event or laboratory test abnormality with temporal relationship that makes a causal relationship improbable",
        "requirements": [
            "Temporal relationship to drug administration makes causal connection improbable",
            "Disease or other drugs provide plausible explanations",
        ],
    },
    "conditional_unclassified": {
        "description": "Event assessed as requiring more data for proper classification",
        "requirements": [
            "Event or laboratory test abnormality reported",
            "More data needed for proper assessment",
            "Additional data under examination",
        ],
    },
    "unassessable": {
        "description": "Report suggesting an adverse reaction that cannot be judged",
        "requirements": [
            "Information insufficient or contradictory",
            "Data cannot be supplemented or verified",
        ],
    },
}


def assess_who_umc(
    temporal_relationship: bool,
    dechallenge_positive: Optional[bool],
    rechallenge_positive: Optional[bool],
    alternative_causes_excluded: bool,
    known_pharmacology: bool,
    sufficient_information: bool = True,
) -> dict[str, Any]:
    """Assess causality using the WHO-UMC system.

    Args:
        temporal_relationship: Is there a plausible temporal relationship?
        dechallenge_positive: Did the AE improve on drug withdrawal? (None if not done)
        rechallenge_positive: Did the AE recur on re-exposure? (None if not done)
        alternative_causes_excluded: Were alternative causes reasonably excluded?
        known_pharmacology: Is the reaction known to be pharmacologically plausible?
        sufficient_information: Is there sufficient information to assess?

    Returns:
        Dict with WHO-UMC category, rationale, and criteria evaluation
    """
    if not sufficient_information:
        return {
            "who_umc_category": "unassessable",
            "rationale": "Insufficient information for proper causality assessment.",
            "criteria_met": WHO_UMC_CRITERIA["unassessable"]["requirements"],
            "confidence": 0.2,
        }

    criteria_evaluation = {
        "temporal_relationship": temporal_relationship,
        "dechallenge_positive": dechallenge_positive,
        "rechallenge_positive": rechallenge_positive,
        "alternative_causes_excluded": alternative_causes_excluded,
        "known_pharmacology": known_pharmacology,
    }

    # Certain: temporal + dechallenge + rechallenge + no alternatives
    if (temporal_relationship
            and dechallenge_positive is True
            and rechallenge_positive is True
            and alternative_causes_excluded):
        category = "certain"
        rationale = (
            "Plausible temporal relationship, positive dechallenge and rechallenge, "
            "and alternative causes have been excluded. This meets WHO-UMC 'Certain' criteria."
        )
        confidence = 0.95

    # Probable: temporal + dechallenge + no alternatives (rechallenge not required)
    elif (temporal_relationship
          and dechallenge_positive is True
          and alternative_causes_excluded):
        category = "probable_likely"
        rationale = (
            "Reasonable temporal relationship with positive dechallenge. "
            "Alternative causes are unlikely. Meets WHO-UMC 'Probable/Likely' criteria."
        )
        confidence = 0.80

    # Also Probable if temporal + known pharmacology + dechallenge (even without excluding alternatives completely)
    elif (temporal_relationship
          and dechallenge_positive is True
          and known_pharmacology):
        category = "probable_likely"
        rationale = (
            "Reasonable temporal relationship with positive dechallenge and known "
            "pharmacological plausibility. Meets WHO-UMC 'Probable/Likely' criteria."
        )
        confidence = 0.75

    # Possible: temporal but alternatives exist or dechallenge unclear
    elif temporal_relationship and (not alternative_causes_excluded or dechallenge_positive is None):
        category = "possible"
        rationale = (
            "Reasonable temporal relationship to drug, but could also be explained "
            "by disease or other drugs. Dechallenge information may be lacking."
        )
        confidence = 0.55

    # Unlikely: temporal relationship improbable or strong alternative explanation
    elif not temporal_relationship or (not known_pharmacology and not alternative_causes_excluded):
        category = "unlikely"
        rationale = (
            "Temporal relationship makes causal connection improbable, "
            "or disease/other drugs provide plausible explanations."
        )
        confidence = 0.40

    # Conditional: need more data
    else:
        category = "conditional_unclassified"
        rationale = (
            "More data is needed for proper assessment. "
            "Event requires additional information for classification."
        )
        confidence = 0.30

    return {
        "who_umc_category": category,
        "rationale": rationale,
        "criteria_evaluated": criteria_evaluation,
        "criteria_definition": WHO_UMC_CRITERIA[category],
        "confidence": confidence,
    }


def assess_causality_combined(
    temporal_relationship: bool,
    dechallenge_positive: Optional[bool],
    rechallenge_positive: Optional[bool],
    alternative_causes_excluded: bool,
    known_pharmacology: bool,
    sufficient_information: bool,
    naranjo_answers: dict[str, Optional[int]],
) -> dict[str, Any]:
    """Run both WHO-UMC and Naranjo assessments and provide a combined result.

    Combines both methodologies with a confidence-weighted approach:
    - If both agree on category, confidence is high
    - If they disagree by one level, take the more conservative one
    - Final confidence is the average of both method confidences
    """
    who_result = assess_who_umc(
        temporal_relationship=temporal_relationship,
        dechallenge_positive=dechallenge_positive,
        rechallenge_positive=rechallenge_positive,
        alternative_causes_excluded=alternative_causes_excluded,
        known_pharmacology=known_pharmacology,
        sufficient_information=sufficient_information,
    )

    naranjo_result = calculate_naranjo_score(naranjo_answers)

    # Map categories to a common scale for comparison
    category_rank = {
        "certain": 5, "definite": 5,
        "probable_likely": 4, "probable": 4,
        "possible": 3,
        "unlikely": 2, "doubtful": 2,
        "conditional_unclassified": 1,
        "unassessable": 0,
    }

    who_rank = category_rank.get(who_result["who_umc_category"], 0)
    naranjo_rank = category_rank.get(naranjo_result["naranjo_category"], 0)

    # Combined assessment: use the more conservative (lower) rank
    combined_rank = min(who_rank, naranjo_rank)

    # But if both methods agree, boost confidence
    rank_to_combined = {
        5: "certain/definite",
        4: "probable",
        3: "possible",
        2: "unlikely/doubtful",
        1: "conditional",
        0: "unassessable",
    }
    combined_assessment = rank_to_combined.get(combined_rank, "unassessable")

    # Calculate confidence
    agreement_bonus = 0.1 if abs(who_rank - naranjo_rank) <= 1 else -0.1
    base_confidence = who_result["confidence"]
    naranjo_confidence_map = {"definite": 0.95, "probable": 0.75, "possible": 0.50, "doubtful": 0.30}
    naranjo_confidence = naranjo_confidence_map.get(naranjo_result["naranjo_category"], 0.3)

    combined_confidence = min(1.0, max(0.0, (base_confidence + naranjo_confidence) / 2 + agreement_bonus))

    return {
        "who_umc": who_result,
        "naranjo": naranjo_result,
        "combined_assessment": combined_assessment,
        "combined_confidence": round(combined_confidence, 3),
        "methods_agree": abs(who_rank - naranjo_rank) <= 1,
        "recommendation": _get_recommendation(combined_assessment, combined_confidence),
    }


def _get_recommendation(assessment: str, confidence: float) -> str:
    """Generate a clinical recommendation based on the causality assessment."""
    if assessment in ("certain/definite", "probable"):
        return (
            "Strong causal relationship identified. Recommend immediate drug withdrawal "
            "if not already done. Regulatory reporting should be expedited. Consider updating "
            "product labeling if this is a new signal."
        )
    elif assessment == "possible":
        return (
            "Possible causal relationship. Continue monitoring. Gather additional information "
            "including rechallenge data if safe. Report according to standard timelines."
        )
    elif assessment in ("unlikely/doubtful",):
        return (
            "Causal relationship unlikely based on available evidence. Document assessment "
            "and continue routine surveillance. No urgent regulatory action needed."
        )
    else:
        return (
            "Insufficient data for definitive assessment. Request follow-up information "
            "from reporter to enable proper causality evaluation."
        )


def auto_assess_from_case_data(
    drug_data: dict[str, Any],
    event_data: dict[str, Any],
    narrative: str = "",
) -> dict[str, Any]:
    """Automatically assess causality from structured case data.

    Infers Naranjo answers and WHO-UMC criteria from the available data.
    """
    # Infer temporal relationship
    temporal = True  # Default to true if onset is after drug start
    drug_start = drug_data.get("start_date")
    event_onset = event_data.get("onset_date")
    if drug_start and event_onset:
        temporal = event_onset >= drug_start

    # Dechallenge
    dechallenge = None
    dech_result = drug_data.get("dechallenge_result")
    if dech_result == "positive":
        dechallenge = True
    elif dech_result == "negative":
        dechallenge = False

    # Rechallenge
    rechallenge = None
    rech_result = drug_data.get("rechallenge_result")
    if rech_result == "positive":
        rechallenge = True
    elif rech_result == "negative":
        rechallenge = False

    # Known pharmacology (from event's is_expected flag or labeling)
    known_pharm = event_data.get("is_expected", False) or False

    # Alternative causes (conservative: assume not excluded unless stated)
    alt_excluded = False

    # Build Naranjo answers from case data
    naranjo_answers = {
        "previous_reports": 1 if known_pharm else 0,
        "ae_after_drug": 2 if temporal else -1,
        "improved_on_withdrawal": 1 if dechallenge is True else (0 if dechallenge is None else 0),
        "reappeared_on_rechallenge": 2 if rechallenge is True else (-1 if rechallenge is False else 0),
        "alternative_causes": -1 if not alt_excluded else 2,
        "placebo_reaction": 0,  # Usually unknown
        "toxic_concentration": 0,  # Usually unknown
        "dose_response": 0,  # Usually unknown
        "previous_similar_reaction": 0,  # Usually unknown
        "objective_evidence": 1 if event_data.get("severity_grade") else 0,
    }

    # Check narrative for additional clues
    text = narrative.lower()
    if "dose-dependent" in text or "dose related" in text:
        naranjo_answers["dose_response"] = 1
    if "toxic" in text or "supratherapeutic" in text:
        naranjo_answers["toxic_concentration"] = 1
    if "lab confirmed" in text or "objective evidence" in text or "biopsy" in text:
        naranjo_answers["objective_evidence"] = 1
    if "previous reaction" in text or "history of similar" in text:
        naranjo_answers["previous_similar_reaction"] = 1

    return assess_causality_combined(
        temporal_relationship=temporal,
        dechallenge_positive=dechallenge,
        rechallenge_positive=rechallenge,
        alternative_causes_excluded=alt_excluded,
        known_pharmacology=known_pharm,
        sufficient_information=True,
        naranjo_answers=naranjo_answers,
    )
