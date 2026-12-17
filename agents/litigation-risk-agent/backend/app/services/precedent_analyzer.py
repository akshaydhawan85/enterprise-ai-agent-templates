"""Case law analysis and outcome prediction based on precedents.

Provides case similarity scoring, outcome statistics, damages benchmarking,
and trend analysis from a structured precedent database.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class Precedent:
    """Structured case precedent record."""
    name: str
    citation: str
    court: str
    year: int
    jurisdiction: str
    case_type: str
    claim_types: list[str]
    outcome: str  # plaintiff_win, defendant_win, settled, mixed, dismissed
    damages_awarded: float = 0.0
    key_holding: str = ""
    fact_tags: list[str] = field(default_factory=list)
    judge: str = ""
    num_plaintiffs: int = 1
    is_class_action: bool = False
    duration_months: int = 0


# Built-in precedent database for common litigation types
PRECEDENT_DATABASE: list[Precedent] = [
    # Employment discrimination
    Precedent("EEOC v. Abercrombie & Fitch", "575 U.S. 768", "Supreme Court", 2015, "federal",
              "employment", ["Title_VII", "religious_discrimination"], "plaintiff_win", 71_000,
              "Employer must accommodate religious practices even without explicit request",
              ["religious_accommodation", "hiring_discrimination", "dress_code"], num_plaintiffs=1),
    Precedent("Wal-Mart v. Dukes", "564 U.S. 338", "Supreme Court", 2011, "federal",
              "employment", ["Title_VII", "class_action", "gender_discrimination"], "defendant_win", 0,
              "Class certification denied: no common policy of discrimination proven",
              ["class_certification", "commonality", "discretionary_decisions"], num_plaintiffs=1500000, is_class_action=True),
    Precedent("Staub v. Proctor Hospital", "562 U.S. 411", "Supreme Court", 2011, "federal",
              "employment", ["USERRA", "cat_paw_liability"], "plaintiff_win", 57_640,
              "Cat's paw theory: supervisor bias can be imputed to employer",
              ["supervisor_bias", "cat_paw", "military_discrimination"], num_plaintiffs=1),
    Precedent("Burlington Northern v. White", "548 U.S. 53", "Supreme Court", 2006, "federal",
              "employment", ["Title_VII", "retaliation"], "plaintiff_win", 43_500,
              "Retaliation standard: action that would dissuade reasonable worker",
              ["retaliation", "adverse_action", "broad_standard"], num_plaintiffs=1),
    Precedent("Green v. TechCorp Industries", "2023 WL 1234567", "S.D.N.Y.", 2023, "NY",
              "employment", ["Title_VII", "hostile_work_environment"], "plaintiff_win", 2_500_000,
              "Hostile work environment: pervasive pattern of racial harassment proven",
              ["hostile_work_environment", "racial_harassment", "pattern_evidence"], num_plaintiffs=1),
    Precedent("Williams v. MegaRetail Inc.", "2022 WL 9876543", "N.D. Cal.", 2022, "CA",
              "employment", ["Title_VII", "disparate_impact", "class_action"], "settled", 15_000_000,
              "Statistical evidence of disparate impact in promotion decisions",
              ["disparate_impact", "promotion_discrimination", "statistical_evidence"], num_plaintiffs=500, is_class_action=True),
    Precedent("Davis v. FinanceGroup LLC", "2021 WL 5551234", "D. Del.", 2021, "DE",
              "employment", ["ADEA", "age_discrimination"], "plaintiff_win", 850_000,
              "Pretext shown through inconsistent reasons for termination",
              ["age_discrimination", "pretext", "inconsistent_reasons"], num_plaintiffs=1),

    # Patent infringement
    Precedent("Apple v. Samsung", "786 F.3d 983", "Federal Circuit", 2015, "federal",
              "patent", ["design_patent", "utility_patent"], "mixed", 539_000_000,
              "Design patent damages based on article of manufacture, not entire product",
              ["design_patent", "entire_market_value", "article_of_manufacture"], num_plaintiffs=1),
    Precedent("Halo v. Pulse", "579 U.S. 93", "Supreme Court", 2016, "federal",
              "patent", ["willful_infringement", "enhanced_damages"], "plaintiff_win", 1_500_000,
              "Willful infringement standard: egregious conduct, district court discretion",
              ["willful_infringement", "enhanced_damages", "discretionary_standard"], num_plaintiffs=1),
    Precedent("TC Heartland v. Kraft", "581 U.S. 258", "Supreme Court", 2017, "federal",
              "patent", ["venue", "patent_infringement"], "defendant_win", 0,
              "Patent venue limited to state of incorporation or where infringement occurred",
              ["venue", "incorporation_state", "venue_restriction"], num_plaintiffs=1),
    Precedent("InnovateTech v. GlobalChip Corp", "2023 WL 4445678", "E.D. Tex.", 2023, "TX",
              "patent", ["utility_patent", "willful_infringement"], "plaintiff_win", 75_000_000,
              "Willful infringement proven: treble damages awarded on $25M base",
              ["willful_infringement", "treble_damages", "semiconductor"], num_plaintiffs=1),

    # Securities fraud
    Precedent("Halliburton v. Erica P. John Fund", "573 U.S. 258", "Supreme Court", 2014, "federal",
              "securities", ["10b-5", "fraud_on_the_market"], "mixed", 0,
              "Fraud-on-the-market presumption rebuttable at class certification stage",
              ["fraud_on_the_market", "class_certification", "price_impact"], is_class_action=True),
    Precedent("Dura Pharmaceuticals v. Broudo", "544 U.S. 336", "Supreme Court", 2005, "federal",
              "securities", ["10b-5", "loss_causation"], "defendant_win", 0,
              "Loss causation requires proof that misrepresentation caused economic loss",
              ["loss_causation", "economic_loss", "inflated_price"], is_class_action=True),
    Precedent("In re WorldCom Securities Litigation", "2005 WL 638268", "S.D.N.Y.", 2005, "NY",
              "securities", ["10b-5", "accounting_fraud"], "settled", 6_100_000_000,
              "Largest securities fraud settlement at time; accounting restatement fraud",
              ["accounting_fraud", "restatement", "mega_settlement"], is_class_action=True, num_plaintiffs=10000),
    Precedent("In re Valeant Securities Litigation", "2020 WL 6789012", "D.N.J.", 2020, "NJ",
              "securities", ["10b-5", "channel_stuffing"], "settled", 1_210_000_000,
              "Channel stuffing and undisclosed related-party transactions",
              ["channel_stuffing", "related_party", "scienter"], is_class_action=True, num_plaintiffs=5000),

    # Product liability
    Precedent("BMW v. Gore", "517 U.S. 559", "Supreme Court", 1996, "federal",
              "product_liability", ["fraud", "punitive_damages"], "plaintiff_win", 4_000,
              "Due process limits on punitive damages: three guideposts test",
              ["punitive_caps", "due_process", "reprehensibility"], num_plaintiffs=1),
    Precedent("Philip Morris v. Williams", "549 U.S. 346", "Supreme Court", 2007, "federal",
              "product_liability", ["punitive_damages", "product_defect"], "mixed", 79_500_000,
              "Punitive damages cannot punish for harm to nonparties",
              ["punitive_caps", "nonparty_harm", "tobacco"], num_plaintiffs=1),
    Precedent("Johnson v. MedDevice Corp", "2023 WL 7778901", "E.D. Pa.", 2023, "PA",
              "product_liability", ["design_defect", "failure_to_warn", "MDL"], "plaintiff_win", 12_000_000,
              "Medical device design defect: inadequate testing and failure to warn",
              ["design_defect", "failure_to_warn", "medical_device", "MDL"], num_plaintiffs=200, is_class_action=True),

    # Contract breach
    Precedent("Hadley v. Baxendale", "9 Exch. 341", "Court of Exchequer", 1854, "UK",
              "contract", ["consequential_damages", "foreseeability"], "plaintiff_win", 25,
              "Consequential damages limited to those foreseeable at time of contracting",
              ["consequential_damages", "foreseeability", "special_circumstances"], num_plaintiffs=1),
    Precedent("SAP v. Waste Management", "2010 WL 5094248", "S.D. Tex.", 2010, "TX",
              "contract", ["software_implementation", "breach"], "defendant_win", 0,
              "Software implementation failure: contributory fault by both parties",
              ["software_implementation", "contributory_fault", "ERP_failure"], num_plaintiffs=1),
    Precedent("DataStream v. CloudBase Inc.", "2022 WL 3334567", "N.D. Ill.", 2022, "IL",
              "contract", ["breach", "limitation_of_liability"], "mixed", 8_500_000,
              "Limitation of liability clause enforced but gross negligence exception applied",
              ["limitation_of_liability", "gross_negligence", "software_failure"], num_plaintiffs=1),

    # Antitrust
    Precedent("Ohio v. American Express", "585 U.S. 529", "Supreme Court", 2018, "federal",
              "antitrust", ["Sherman_Act", "two_sided_market"], "defendant_win", 0,
              "Two-sided market: must consider both sides of platform for antitrust analysis",
              ["two_sided_market", "platform", "vertical_restraint"], num_plaintiffs=1),
    Precedent("Apple v. Pepper", "587 U.S. 186", "Supreme Court", 2019, "federal",
              "antitrust", ["Sherman_Act", "direct_purchaser"], "plaintiff_win", 0,
              "App Store purchasers are direct purchasers with standing to sue",
              ["direct_purchaser", "standing", "app_store", "monopoly"], is_class_action=True),
    Precedent("US v. PriceFixers Corp", "2023 WL 8889012", "N.D. Ga.", 2023, "GA",
              "antitrust", ["Sherman_Act", "price_fixing", "DOJ_parallel"], "plaintiff_win", 450_000_000,
              "Criminal price-fixing conviction followed by treble damages civil action",
              ["price_fixing", "criminal_conviction", "DOJ_investigation", "treble_damages"], num_plaintiffs=1),
]


def calculate_similarity(
    target_claim_types: list[str],
    target_fact_tags: list[str],
    target_case_type: str,
    target_jurisdiction: Optional[str],
    precedent: Precedent,
) -> float:
    """Calculate similarity score between target case and a precedent.

    Similarity is computed across three dimensions:
    1. Claim type overlap (40% weight)
    2. Fact pattern similarity (35% weight)
    3. Jurisdiction/court match (25% weight)

    Returns:
        Similarity score 0.0 to 1.0.
    """
    # Claim type overlap (Jaccard similarity)
    target_claims = set(ct.lower() for ct in target_claim_types)
    prec_claims = set(ct.lower() for ct in precedent.claim_types)
    claim_union = target_claims | prec_claims
    claim_intersection = target_claims & prec_claims
    claim_sim = len(claim_intersection) / len(claim_union) if claim_union else 0.0

    # Case type match bonus
    if target_case_type.lower() == precedent.case_type.lower():
        claim_sim = min(1.0, claim_sim + 0.3)

    # Fact pattern similarity (Jaccard on fact tags)
    target_facts = set(ft.lower() for ft in target_fact_tags)
    prec_facts = set(ft.lower() for ft in precedent.fact_tags)
    fact_union = target_facts | prec_facts
    fact_intersection = target_facts & prec_facts
    fact_sim = len(fact_intersection) / len(fact_union) if fact_union else 0.0

    # Jurisdiction match
    jurisdiction_sim = 0.0
    if target_jurisdiction:
        if target_jurisdiction.lower() == precedent.jurisdiction.lower():
            jurisdiction_sim = 1.0
        elif precedent.jurisdiction.lower() == "federal":
            jurisdiction_sim = 0.5  # Federal precedent applies broadly
        elif precedent.court.lower() == "supreme court":
            jurisdiction_sim = 0.8  # Supreme Court applies everywhere

    # Weighted combination
    similarity = (claim_sim * 0.40) + (fact_sim * 0.35) + (jurisdiction_sim * 0.25)
    return round(min(1.0, similarity), 3)


def search_precedents(
    case_type: str,
    claim_types: list[str],
    fact_tags: list[str] = None,
    jurisdiction: Optional[str] = None,
    max_results: int = 10,
    min_similarity: float = 0.1,
    database: Optional[list[Precedent]] = None,
) -> list[dict[str, Any]]:
    """Search precedent database for relevant cases.

    Args:
        case_type: Type of case (employment, patent, etc.).
        claim_types: Legal claims being asserted.
        fact_tags: Key fact pattern tags.
        jurisdiction: Target jurisdiction.
        max_results: Maximum precedents to return.
        min_similarity: Minimum similarity threshold.
        database: Custom precedent list (uses built-in if None).

    Returns:
        List of precedent dicts sorted by similarity descending.
    """
    if database is None:
        database = PRECEDENT_DATABASE
    if fact_tags is None:
        fact_tags = []

    results = []
    for prec in database:
        sim = calculate_similarity(
            target_claim_types=claim_types,
            target_fact_tags=fact_tags,
            target_case_type=case_type,
            target_jurisdiction=jurisdiction,
            precedent=prec,
        )
        if sim >= min_similarity:
            matching = list(set(ct.lower() for ct in claim_types) & set(ct.lower() for ct in prec.claim_types))
            distinguishing = list(set(ct.lower() for ct in prec.claim_types) - set(ct.lower() for ct in claim_types))
            results.append({
                "precedent_name": prec.name,
                "citation": prec.citation,
                "court": prec.court,
                "year": prec.year,
                "jurisdiction": prec.jurisdiction,
                "outcome": prec.outcome,
                "damages_awarded": prec.damages_awarded,
                "key_holding": prec.key_holding,
                "similarity_score": sim,
                "matching_factors": matching,
                "distinguishing_factors": distinguishing,
                "is_class_action": prec.is_class_action,
            })

    results.sort(key=lambda x: x["similarity_score"], reverse=True)
    return results[:max_results]


def compute_outcome_statistics(
    case_type: str,
    claim_types: list[str],
    jurisdiction: Optional[str] = None,
    database: Optional[list[Precedent]] = None,
) -> dict[str, Any]:
    """Compute outcome statistics for similar cases.

    Returns win rates, average damages, and outcome distribution.
    """
    if database is None:
        database = PRECEDENT_DATABASE

    relevant = [
        p for p in database
        if p.case_type.lower() == case_type.lower()
        or any(ct.lower() in [pc.lower() for pc in p.claim_types] for ct in claim_types)
    ]

    if not relevant:
        return {
            "total_cases": 0,
            "outcome_distribution": {},
            "plaintiff_win_rate": 0.0,
            "defendant_win_rate": 0.0,
            "settlement_rate": 0.0,
            "average_damages_awarded": 0.0,
            "median_damages_awarded": 0.0,
            "max_damages_awarded": 0.0,
        }

    total = len(relevant)
    outcomes = {}
    for p in relevant:
        outcomes[p.outcome] = outcomes.get(p.outcome, 0) + 1

    plaintiff_wins = outcomes.get("plaintiff_win", 0)
    defendant_wins = outcomes.get("defendant_win", 0)
    settlements = outcomes.get("settled", 0)

    # Damages statistics (including settlements, excluding $0 awards)
    damages_values = [p.damages_awarded for p in relevant if p.damages_awarded > 0]
    avg_damages = sum(damages_values) / len(damages_values) if damages_values else 0.0
    sorted_damages = sorted(damages_values)
    median_damages = (
        sorted_damages[len(sorted_damages) // 2] if sorted_damages else 0.0
    )
    max_damages = max(damages_values) if damages_values else 0.0

    return {
        "total_cases": total,
        "outcome_distribution": {k: v for k, v in sorted(outcomes.items())},
        "plaintiff_win_rate": round(plaintiff_wins / total, 3) if total else 0.0,
        "defendant_win_rate": round(defendant_wins / total, 3) if total else 0.0,
        "settlement_rate": round(settlements / total, 3) if total else 0.0,
        "average_damages_awarded": round(avg_damages, 2),
        "median_damages_awarded": round(median_damages, 2),
        "max_damages_awarded": round(max_damages, 2),
    }


def analyze_trends(
    case_type: str,
    claim_types: list[str],
    database: Optional[list[Precedent]] = None,
) -> dict[str, Any]:
    """Analyze trends in case outcomes over time.

    Groups cases by year ranges and identifies directional trends.
    """
    if database is None:
        database = PRECEDENT_DATABASE

    relevant = [
        p for p in database
        if p.case_type.lower() == case_type.lower()
        or any(ct.lower() in [pc.lower() for pc in p.claim_types] for ct in claim_types)
    ]

    if len(relevant) < 2:
        return {
            "trend_direction": "insufficient_data",
            "trend_strength": 0.0,
            "periods": [],
            "summary": "Insufficient data for trend analysis.",
        }

    # Group by era
    eras = {"pre_2010": [], "2010_2019": [], "2020_plus": []}
    for p in relevant:
        if p.year < 2010:
            eras["pre_2010"].append(p)
        elif p.year < 2020:
            eras["2010_2019"].append(p)
        else:
            eras["2020_plus"].append(p)

    periods = []
    for era_name, cases in eras.items():
        if not cases:
            continue
        pw = sum(1 for c in cases if c.outcome == "plaintiff_win")
        total = len(cases)
        rate = pw / total if total else 0
        avg_dmg = sum(c.damages_awarded for c in cases if c.damages_awarded > 0)
        count_dmg = sum(1 for c in cases if c.damages_awarded > 0)
        avg_dmg = avg_dmg / count_dmg if count_dmg else 0
        periods.append({
            "era": era_name,
            "total_cases": total,
            "plaintiff_win_rate": round(rate, 3),
            "average_damages": round(avg_dmg, 2),
        })

    # Determine trend direction
    if len(periods) >= 2:
        first_rate = periods[0]["plaintiff_win_rate"]
        last_rate = periods[-1]["plaintiff_win_rate"]
        if last_rate > first_rate + 0.1:
            direction = "plaintiff_favorable"
            strength = min(1.0, (last_rate - first_rate) * 2)
            summary = "Trend shows increasing plaintiff success rates over time."
        elif last_rate < first_rate - 0.1:
            direction = "defendant_favorable"
            strength = min(1.0, (first_rate - last_rate) * 2)
            summary = "Trend shows decreasing plaintiff success rates over time."
        else:
            direction = "stable"
            strength = 0.2
            summary = "Outcome rates remain relatively stable across periods."
    else:
        direction = "insufficient_data"
        strength = 0.0
        summary = "Only one time period available; trend analysis inconclusive."

    return {
        "trend_direction": direction,
        "trend_strength": round(strength, 2),
        "periods": periods,
        "summary": summary,
    }


def find_distinguishing_factors(
    target_fact_tags: list[str],
    target_claim_types: list[str],
    precedent: Precedent,
) -> dict[str, Any]:
    """Identify what makes the target case different from a specific precedent.

    Returns factors present in one but not the other, with analysis.
    """
    target_facts = set(ft.lower() for ft in target_fact_tags)
    prec_facts = set(ft.lower() for ft in precedent.fact_tags)
    target_claims = set(ct.lower() for ct in target_claim_types)
    prec_claims = set(ct.lower() for ct in precedent.claim_types)

    unique_to_target = list(target_facts - prec_facts)
    unique_to_precedent = list(prec_facts - target_facts)
    shared_facts = list(target_facts & prec_facts)

    claim_overlap = list(target_claims & prec_claims)
    claim_unique_target = list(target_claims - prec_claims)
    claim_unique_precedent = list(prec_claims - target_claims)

    strength = "strong" if len(unique_to_target) + len(unique_to_precedent) <= 2 else "moderate"
    if len(unique_to_target) + len(unique_to_precedent) > 4:
        strength = "weak"

    return {
        "precedent_name": precedent.name,
        "analogy_strength": strength,
        "shared_facts": shared_facts,
        "unique_to_current_case": unique_to_target,
        "unique_to_precedent": unique_to_precedent,
        "claim_overlap": claim_overlap,
        "claim_unique_to_current": claim_unique_target,
        "claim_unique_to_precedent": claim_unique_precedent,
        "analysis": (
            f"Precedent {precedent.name} shares {len(shared_facts)} fact patterns "
            f"and {len(claim_overlap)} legal claims with current case. "
            f"Current case has {len(unique_to_target)} unique fact(s) not present in precedent. "
            f"Analogy strength: {strength}."
        ),
    }
