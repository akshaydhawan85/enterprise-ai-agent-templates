"""Tool: Evaluate jurisdictional advantages and disadvantages."""

from __future__ import annotations

from typing import Any, Optional

# Jurisdiction profiles: plaintiff-friendliness, jury tendencies, procedural quirks
JURISDICTION_PROFILES = {
    "CA": {
        "plaintiff_friendliness": 7.5,
        "jury_awards_tendency": "above_average",
        "average_jury_award_multiplier": 1.3,
        "notable_rules": [
            "Strong consumer protection statutes (UCL, CLRA)",
            "Broad discovery rules",
            "Punitive damages: no statutory cap",
            "PAGA (Private Attorneys General Act) for employment claims",
        ],
        "class_action_friendly": True,
        "punitive_cap": None,
        "fee_shifting_statutes": ["UCL", "CLRA", "FEHA"],
        "common_venues": ["Los Angeles", "San Francisco", "Oakland"],
    },
    "TX": {
        "plaintiff_friendliness": 5.5,
        "jury_awards_tendency": "average",
        "average_jury_award_multiplier": 1.0,
        "notable_rules": [
            "Tort reform caps on noneconomic damages",
            "Proportionate responsibility",
            "Punitive cap: 2x economic + $200K (or 2x economic + noneconomic up to $750K)",
            "Loser pays provision for frivolous suits",
        ],
        "class_action_friendly": False,
        "punitive_cap": "2x economic + $200K",
        "fee_shifting_statutes": ["DTPA"],
        "common_venues": ["Dallas", "Houston", "Marshall (E.D. Tex. for patent)"],
    },
    "NY": {
        "plaintiff_friendliness": 7.0,
        "jury_awards_tendency": "above_average",
        "average_jury_award_multiplier": 1.4,
        "notable_rules": [
            "No punitive damages cap",
            "Broad discovery under CPLR",
            "Labor Law sections 240/241 (scaffold law) for construction",
            "Commercial Division for complex business disputes",
        ],
        "class_action_friendly": True,
        "punitive_cap": None,
        "fee_shifting_statutes": ["NY Human Rights Law"],
        "common_venues": ["Manhattan", "Brooklyn", "S.D.N.Y."],
    },
    "FL": {
        "plaintiff_friendliness": 5.0,
        "jury_awards_tendency": "average",
        "average_jury_award_multiplier": 0.9,
        "notable_rules": [
            "2023 tort reform: punitive cap 3x compensatory (or 4x if intent)",
            "Comparative negligence now modified (>50% bars recovery)",
            "Shortened statute of limitations (2 years negligence)",
            "Offer of judgment statute creates fee shifting risk",
        ],
        "class_action_friendly": False,
        "punitive_cap": "3x compensatory",
        "fee_shifting_statutes": ["FCCPA"],
        "common_venues": ["Miami", "Tampa", "Jacksonville"],
    },
    "IL": {
        "plaintiff_friendliness": 6.5,
        "jury_awards_tendency": "above_average",
        "average_jury_award_multiplier": 1.2,
        "notable_rules": [
            "Cook County known for large verdicts",
            "Biometric Information Privacy Act (BIPA) per-violation damages",
            "Modified comparative fault (>50% bars recovery)",
            "Strong workers' compensation protections",
        ],
        "class_action_friendly": True,
        "punitive_cap": None,
        "fee_shifting_statutes": ["BIPA", "IL Human Rights Act"],
        "common_venues": ["Chicago (Cook County)", "Springfield"],
    },
    "DE": {
        "plaintiff_friendliness": 4.5,
        "jury_awards_tendency": "below_average",
        "average_jury_award_multiplier": 0.8,
        "notable_rules": [
            "Court of Chancery for corporate disputes (no jury)",
            "Business-friendly judiciary",
            "Sophisticated commercial law",
            "Strong business judgment rule protection",
        ],
        "class_action_friendly": False,
        "punitive_cap": None,
        "fee_shifting_statutes": [],
        "common_venues": ["Wilmington", "Dover"],
    },
    "NJ": {
        "plaintiff_friendliness": 7.0,
        "jury_awards_tendency": "above_average",
        "average_jury_award_multiplier": 1.3,
        "notable_rules": [
            "Punitive damages cap: 5x compensatory or $350K",
            "Strong consumer fraud act (treble damages)",
            "Product liability: risk-utility test",
            "Law Against Discrimination (broad employment protections)",
        ],
        "class_action_friendly": True,
        "punitive_cap": "5x compensatory or $350K",
        "fee_shifting_statutes": ["CFA", "LAD"],
        "common_venues": ["Newark", "Trenton"],
    },
    "PA": {
        "plaintiff_friendliness": 6.0,
        "jury_awards_tendency": "above_average",
        "average_jury_award_multiplier": 1.1,
        "notable_rules": [
            "Philadelphia known for large verdicts",
            "Comparative negligence (>50% bars recovery)",
            "Punitive damages: no statutory cap but constitutional limits apply",
            "Fair Share Act limits joint and several liability",
        ],
        "class_action_friendly": True,
        "punitive_cap": None,
        "fee_shifting_statutes": ["PHRA"],
        "common_venues": ["Philadelphia", "Pittsburgh"],
    },
}

# Federal circuit tendencies
CIRCUIT_PROFILES = {
    "1st": {"plaintiff_friendliness": 5.5, "notable": "Boston-based, moderate"},
    "2nd": {"plaintiff_friendliness": 6.5, "notable": "NYC, favorable to securities plaintiffs"},
    "3rd": {"plaintiff_friendliness": 6.0, "notable": "Philadelphia, moderate-to-plaintiff"},
    "4th": {"plaintiff_friendliness": 4.5, "notable": "Richmond, conservative, defense-friendly"},
    "5th": {"plaintiff_friendliness": 4.0, "notable": "New Orleans, most defense-friendly circuit"},
    "6th": {"plaintiff_friendliness": 5.0, "notable": "Cincinnati, moderate"},
    "7th": {"plaintiff_friendliness": 5.5, "notable": "Chicago, pragmatic approach"},
    "8th": {"plaintiff_friendliness": 4.5, "notable": "St. Louis, conservative"},
    "9th": {"plaintiff_friendliness": 7.0, "notable": "San Francisco, most plaintiff-friendly circuit"},
    "10th": {"plaintiff_friendliness": 5.0, "notable": "Denver, moderate"},
    "11th": {"plaintiff_friendliness": 4.5, "notable": "Atlanta, conservative"},
    "DC": {"plaintiff_friendliness": 6.0, "notable": "Washington DC, regulatory expertise"},
    "Federal": {"plaintiff_friendliness": 5.0, "notable": "Patent and trade cases"},
}


async def analyze_jurisdiction_tool(
    jurisdiction_state: str,
    case_type: str,
    is_federal: bool = False,
    claim_types: Optional[list[str]] = None,
    circuit: Optional[str] = None,
) -> dict[str, Any]:
    """Evaluate jurisdictional advantages and disadvantages.

    Assesses the jurisdiction's plaintiff-friendliness, jury tendencies,
    procedural rules, and case-type-specific factors.

    Returns:
        Comprehensive jurisdiction analysis.
    """
    state_profile = JURISDICTION_PROFILES.get(
        jurisdiction_state.upper(),
        {
            "plaintiff_friendliness": 5.0,
            "jury_awards_tendency": "average",
            "average_jury_award_multiplier": 1.0,
            "notable_rules": [],
            "class_action_friendly": False,
            "punitive_cap": None,
            "fee_shifting_statutes": [],
            "common_venues": [],
        },
    )

    circuit_profile = None
    if is_federal and circuit:
        circuit_profile = CIRCUIT_PROFILES.get(circuit)

    # Defendant favorability = inverse of plaintiff friendliness
    plaintiff_score = state_profile["plaintiff_friendliness"]
    defendant_favorability = 10.0 - plaintiff_score

    # Case-type-specific adjustments
    case_type_adjustments = []
    if case_type == "patent" and jurisdiction_state.upper() == "TX":
        case_type_adjustments.append({
            "factor": "E.D. Texas historically patent plaintiff-friendly",
            "adjustment": +1.5,
            "note": "Post-TC Heartland, venue restrictions limit some plaintiffs",
        })
    elif case_type == "securities" and is_federal:
        case_type_adjustments.append({
            "factor": "PSLRA heightened pleading standard in federal court",
            "adjustment": -1.0,
            "note": "Federal courts more defense-friendly for securities due to PSLRA",
        })
    elif case_type == "employment" and jurisdiction_state.upper() == "CA":
        case_type_adjustments.append({
            "factor": "PAGA and strong FEHA protections",
            "adjustment": +2.0,
            "note": "California is among the most employee-friendly jurisdictions",
        })

    # Venue transfer analysis
    venue_transfer_options = []
    if plaintiff_score >= 7.0:
        venue_transfer_options.append({
            "option": "Motion to transfer venue",
            "likelihood": "moderate",
            "target": "More defense-friendly jurisdiction if proper basis exists",
        })
    if is_federal:
        venue_transfer_options.append({
            "option": "28 U.S.C. 1404(a) transfer",
            "likelihood": "moderate",
            "target": "District with stronger connection to events",
        })
    if not is_federal and state_profile.get("class_action_friendly"):
        venue_transfer_options.append({
            "option": "CAFA removal to federal court",
            "likelihood": "high" if claim_types and "class_action" in claim_types else "low",
            "target": "Federal court (often more defense-friendly for class actions)",
        })

    # Advantages and disadvantages from defendant's perspective
    advantages = []
    disadvantages = []

    if defendant_favorability >= 6.0:
        advantages.append("Generally defense-friendly jurisdiction")
    elif defendant_favorability <= 4.0:
        disadvantages.append("Plaintiff-friendly jurisdiction increases settlement pressure")

    if state_profile.get("punitive_cap"):
        advantages.append(f"Punitive damages cap: {state_profile['punitive_cap']}")
    else:
        disadvantages.append("No statutory punitive damages cap (constitutional limits apply)")

    if not state_profile.get("class_action_friendly"):
        advantages.append("Not historically favorable to class certification")
    else:
        disadvantages.append("Jurisdiction tends to grant class certification")

    multiplier = state_profile.get("average_jury_award_multiplier", 1.0)
    if multiplier > 1.1:
        disadvantages.append(f"Jury awards tend to be {(multiplier - 1) * 100:.0f}% above national average")
    elif multiplier < 0.9:
        advantages.append(f"Jury awards tend to be {(1 - multiplier) * 100:.0f}% below national average")

    # Overall jurisdiction score (from defendant's perspective, 1-10)
    jurisdiction_score = defendant_favorability
    for adj in case_type_adjustments:
        jurisdiction_score -= adj["adjustment"]  # Higher plaintiff adjustment = worse for defendant
    jurisdiction_score = max(1.0, min(10.0, jurisdiction_score))

    return {
        "jurisdiction_state": jurisdiction_state.upper(),
        "is_federal": is_federal,
        "plaintiff_friendliness": plaintiff_score,
        "defendant_favorability": round(defendant_favorability, 1),
        "jurisdiction_score_for_defendant": round(jurisdiction_score, 1),
        "jury_awards_tendency": state_profile["jury_awards_tendency"],
        "award_multiplier": multiplier,
        "notable_rules": state_profile["notable_rules"],
        "class_action_friendly": state_profile.get("class_action_friendly", False),
        "punitive_cap": state_profile.get("punitive_cap"),
        "fee_shifting_statutes": state_profile.get("fee_shifting_statutes", []),
        "case_type_adjustments": case_type_adjustments,
        "venue_transfer_options": venue_transfer_options,
        "advantages": advantages,
        "disadvantages": disadvantages,
        "circuit": circuit_profile if circuit_profile else None,
    }
