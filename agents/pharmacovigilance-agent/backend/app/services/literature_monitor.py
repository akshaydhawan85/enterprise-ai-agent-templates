"""PubMed/literature screening for drug safety signals."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime
from typing import Any, Optional

from app.config import get_settings

settings = get_settings()


# ── Study Type Classification ─────────────────────────────────────────────

STUDY_TYPE_HIERARCHY = {
    "meta_analysis": {"label": "Meta-Analysis", "evidence_grade": "A", "weight": 1.0},
    "systematic_review": {"label": "Systematic Review", "evidence_grade": "A", "weight": 0.95},
    "rct": {"label": "Randomized Controlled Trial", "evidence_grade": "B", "weight": 0.85},
    "cohort": {"label": "Cohort Study", "evidence_grade": "B", "weight": 0.75},
    "case_control": {"label": "Case-Control Study", "evidence_grade": "C", "weight": 0.65},
    "case_series": {"label": "Case Series", "evidence_grade": "C", "weight": 0.55},
    "case_report": {"label": "Case Report", "evidence_grade": "D", "weight": 0.40},
    "review": {"label": "Review Article", "evidence_grade": "D", "weight": 0.35},
    "letter": {"label": "Letter/Commentary", "evidence_grade": "E", "weight": 0.20},
    "unknown": {"label": "Unknown", "evidence_grade": "E", "weight": 0.10},
}


def build_pubmed_query(
    drug_name: str,
    event_term: str,
    additional_terms: Optional[list[str]] = None,
    date_range_years: int = 5,
) -> str:
    """Build a PubMed search query for drug-event combinations.

    Constructs a boolean query using MeSH terms and free-text search.

    Args:
        drug_name: The drug name to search for
        event_term: The adverse event term to search for
        additional_terms: Extra search terms to include
        date_range_years: Limit to publications within this many years

    Returns:
        PubMed-compatible search query string
    """
    # Drug search component (use both generic and brand variants)
    drug_variants = _get_drug_name_variants(drug_name)
    drug_clause = " OR ".join(f'"{v}"' for v in drug_variants)
    drug_query = f"({drug_clause})"

    # Event search component
    event_variants = _get_event_term_variants(event_term)
    event_clause = " OR ".join(f'"{v}"' for v in event_variants)
    event_query = f"({event_clause})"

    # Safety/pharmacovigilance filter
    safety_filter = (
        '("adverse effects"[Subheading] OR "drug-related side effects and adverse reactions"[MeSH] '
        'OR "adverse event" OR "adverse reaction" OR "side effect" OR "drug safety" '
        'OR "pharmacovigilance" OR "toxicity")'
    )

    # Combine components
    query_parts = [drug_query, event_query, safety_filter]

    if additional_terms:
        for term in additional_terms:
            query_parts.append(f'"{term}"')

    # Date filter
    current_year = datetime.utcnow().year
    start_year = current_year - date_range_years
    date_filter = f"{start_year}:{current_year}[pdat]"

    full_query = " AND ".join(query_parts) + f" AND {date_filter}"
    return full_query


def _get_drug_name_variants(drug_name: str) -> list[str]:
    """Generate variant forms of a drug name for search expansion."""
    variants = [drug_name]

    # Common brand-generic mappings (subset for demonstration)
    brand_generic_map = {
        "sertraline": ["Zoloft"],
        "atorvastatin": ["Lipitor"],
        "lisinopril": ["Prinivil", "Zestril"],
        "nivolumab": ["Opdivo"],
        "metformin": ["Glucophage"],
        "ondansetron": ["Zofran"],
        "clarithromycin": ["Biaxin"],
    }

    name_lower = drug_name.lower()
    if name_lower in brand_generic_map:
        variants.extend(brand_generic_map[name_lower])

    # Check reverse mapping (brand to generic)
    for generic, brands in brand_generic_map.items():
        if name_lower in [b.lower() for b in brands]:
            variants.append(generic.capitalize())

    return list(set(variants))


def _get_event_term_variants(event_term: str) -> list[str]:
    """Generate variant forms of an adverse event term."""
    variants = [event_term]

    # Common AE term variants
    term_variants = {
        "hyponatremia": ["hyponatraemia", "low sodium", "SIADH"],
        "rhabdomyolysis": ["myopathy", "CK elevation", "muscle breakdown"],
        "anaphylaxis": ["anaphylactic reaction", "anaphylactic shock"],
        "angioedema": ["angioneurotic edema", "swelling"],
        "hepatitis": ["hepatotoxicity", "liver injury", "drug-induced liver injury", "DILI"],
        "lactic acidosis": ["metabolic acidosis", "hyperlactatemia"],
        "qt prolongation": ["long QT", "QTc prolongation", "torsade de pointes"],
    }

    term_lower = event_term.lower()
    for key, alts in term_variants.items():
        if key in term_lower or term_lower in key:
            variants.extend(alts)
            break

    return list(set(variants))


def classify_study_type(title: str, abstract: str) -> str:
    """Classify a publication's study type from its title and abstract.

    Returns a study_type key from STUDY_TYPE_HIERARCHY.
    """
    text = (title + " " + abstract).lower()

    # Classification rules (ordered by specificity)
    if any(term in text for term in ["meta-analysis", "meta analysis", "pooled analysis"]):
        return "meta_analysis"
    if any(term in text for term in ["systematic review", "systematic literature review"]):
        return "systematic_review"
    if any(term in text for term in [
        "randomized", "randomised", "double-blind", "placebo-controlled",
        "rct", "clinical trial", "phase ii", "phase iii", "phase iv",
    ]):
        return "rct"
    if any(term in text for term in ["cohort study", "prospective study", "retrospective cohort"]):
        return "cohort"
    if any(term in text for term in ["case-control", "case control"]):
        return "case_control"
    if any(term in text for term in ["case series", "series of cases", "consecutive cases"]):
        return "case_series"
    if any(term in text for term in ["case report", "a case of", "we report a case"]):
        return "case_report"
    if any(term in text for term in ["review", "overview", "narrative review"]):
        return "review"
    if any(term in text for term in ["letter", "correspondence", "commentary", "editorial"]):
        return "letter"

    return "unknown"


def calculate_relevance_score(
    title: str,
    abstract: str,
    drug_name: str,
    event_term: str,
) -> dict[str, Any]:
    """Calculate a relevance score (0.0-1.0) for a literature hit.

    Scoring factors:
        - Drug name match (exact vs partial): 30%
        - Event term match (exact vs partial): 30%
        - Study type (higher evidence = higher score): 20%
        - Recency bonus: 10%
        - Safety-specific language: 10%
    """
    text = (title + " " + abstract).lower()
    drug_lower = drug_name.lower()
    event_lower = event_term.lower()

    scores = {}

    # Drug match (30%)
    drug_variants = [v.lower() for v in _get_drug_name_variants(drug_name)]
    if drug_lower in text:
        scores["drug_match"] = 1.0
    elif any(v in text for v in drug_variants):
        scores["drug_match"] = 0.8
    elif any(part in text for part in drug_lower.split() if len(part) > 3):
        scores["drug_match"] = 0.4
    else:
        scores["drug_match"] = 0.0

    # Event match (30%)
    event_variants = [v.lower() for v in _get_event_term_variants(event_term)]
    if event_lower in text:
        scores["event_match"] = 1.0
    elif any(v in text for v in event_variants):
        scores["event_match"] = 0.8
    elif any(part in text for part in event_lower.split() if len(part) > 3):
        scores["event_match"] = 0.4
    else:
        scores["event_match"] = 0.0

    # Study type (20%)
    study_type = classify_study_type(title, abstract)
    scores["study_type"] = STUDY_TYPE_HIERARCHY[study_type]["weight"]

    # Safety language (10%)
    safety_terms = [
        "adverse event", "adverse reaction", "side effect", "drug safety",
        "pharmacovigilance", "toxicity", "drug-induced", "causality",
        "signal detection", "post-marketing",
    ]
    safety_count = sum(1 for term in safety_terms if term in text)
    scores["safety_language"] = min(safety_count / 3.0, 1.0)

    # Recency bonus (10%) - just check for recent year mentions
    current_year = datetime.utcnow().year
    recency_score = 0.0
    for year in range(current_year, current_year - 3, -1):
        if str(year) in text:
            recency_score = 1.0
            break
    for year in range(current_year - 3, current_year - 6, -1):
        if str(year) in text:
            recency_score = 0.5
            break
    scores["recency"] = recency_score

    # Weighted total
    weights = {
        "drug_match": 0.30,
        "event_match": 0.30,
        "study_type": 0.20,
        "safety_language": 0.10,
        "recency": 0.10,
    }
    total = sum(scores[k] * weights[k] for k in weights)

    return {
        "relevance_score": round(total, 3),
        "component_scores": {k: round(v, 3) for k, v in scores.items()},
        "study_type": study_type,
        "evidence_grade": STUDY_TYPE_HIERARCHY[study_type]["evidence_grade"],
    }


def classify_relevance(relevance_score: float) -> str:
    """Classify a literature hit as relevant, possibly relevant, or not relevant."""
    if relevance_score >= 0.6:
        return "relevant"
    elif relevance_score >= 0.3:
        return "possibly_relevant"
    else:
        return "not_relevant"


def screen_literature_results(
    results: list[dict[str, Any]],
    drug_name: str,
    event_term: str,
) -> list[dict[str, Any]]:
    """Screen a list of literature search results for relevance.

    Args:
        results: List of dicts with at least 'title' and 'abstract' keys
        drug_name: The target drug name
        event_term: The target adverse event term

    Returns:
        Screened results with relevance scores, sorted by relevance
    """
    screened = []

    for result in results:
        title = result.get("title", "")
        abstract = result.get("abstract", "")

        scoring = calculate_relevance_score(title, abstract, drug_name, event_term)

        screened_result = {
            **result,
            "relevance_score": scoring["relevance_score"],
            "classification": classify_relevance(scoring["relevance_score"]),
            "study_type": scoring["study_type"],
            "evidence_grade": scoring["evidence_grade"],
            "scoring_details": scoring["component_scores"],
        }
        screened.append(screened_result)

    # Sort by relevance score descending
    screened.sort(key=lambda x: x["relevance_score"], reverse=True)
    return screened


def deduplicate_results(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate literature results based on PMID, DOI, or title hash."""
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []

    for result in results:
        # Generate dedup key
        pmid = result.get("pmid")
        doi = result.get("doi")
        title = result.get("title", "")

        if pmid:
            key = f"pmid:{pmid}"
        elif doi:
            key = f"doi:{doi}"
        else:
            key = f"title:{hashlib.md5(title.lower().encode()).hexdigest()}"

        if key not in seen:
            seen.add(key)
            unique.append(result)

    return unique


def aggregate_literature_evidence(
    screened_results: list[dict[str, Any]],
    drug_name: str,
    event_term: str,
) -> dict[str, Any]:
    """Aggregate screened literature into an evidence summary.

    Returns:
        Summary with counts by study type, overall evidence grade,
        and signal support assessment
    """
    relevant = [r for r in screened_results if r.get("classification") == "relevant"]
    possibly_relevant = [r for r in screened_results if r.get("classification") == "possibly_relevant"]

    # Count by study type
    type_counts: dict[str, int] = {}
    for r in relevant:
        st = r.get("study_type", "unknown")
        type_counts[st] = type_counts.get(st, 0) + 1

    # Determine overall evidence strength
    has_rct = type_counts.get("rct", 0) > 0
    has_cohort = type_counts.get("cohort", 0) > 0 or type_counts.get("case_control", 0) > 0
    has_case_series = type_counts.get("case_series", 0) > 0
    has_case_reports = type_counts.get("case_report", 0) > 0
    has_meta = type_counts.get("meta_analysis", 0) > 0 or type_counts.get("systematic_review", 0) > 0

    if has_meta:
        overall_evidence = "strong"
        evidence_grade = "A"
    elif has_rct:
        overall_evidence = "moderate_to_strong"
        evidence_grade = "B"
    elif has_cohort:
        overall_evidence = "moderate"
        evidence_grade = "B"
    elif has_case_series or type_counts.get("case_report", 0) >= 3:
        overall_evidence = "limited"
        evidence_grade = "C"
    elif has_case_reports:
        overall_evidence = "weak"
        evidence_grade = "D"
    else:
        overall_evidence = "insufficient"
        evidence_grade = "E"

    # Signal support assessment
    total_relevant = len(relevant)
    signal_support = "none"
    if total_relevant >= 10 or has_meta:
        signal_support = "strong"
    elif total_relevant >= 5 or has_rct:
        signal_support = "moderate"
    elif total_relevant >= 2:
        signal_support = "weak"
    elif total_relevant >= 1:
        signal_support = "minimal"

    return {
        "drug_name": drug_name,
        "event_term": event_term,
        "total_results_screened": len(screened_results),
        "relevant_count": len(relevant),
        "possibly_relevant_count": len(possibly_relevant),
        "not_relevant_count": len(screened_results) - len(relevant) - len(possibly_relevant),
        "study_type_breakdown": type_counts,
        "overall_evidence_strength": overall_evidence,
        "evidence_grade": evidence_grade,
        "signal_support": signal_support,
        "top_relevant": relevant[:5],
        "summary": _generate_evidence_summary(
            drug_name, event_term, total_relevant, type_counts, overall_evidence,
        ),
    }


def _generate_evidence_summary(
    drug_name: str,
    event_term: str,
    relevant_count: int,
    type_counts: dict[str, int],
    evidence_strength: str,
) -> str:
    """Generate a narrative summary of the literature evidence."""
    if relevant_count == 0:
        return (
            f"No relevant literature was identified linking {drug_name} to {event_term}. "
            "This may represent a novel signal or insufficient published data."
        )

    type_descriptions = []
    for study_type, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        label = STUDY_TYPE_HIERARCHY.get(study_type, {}).get("label", study_type)
        type_descriptions.append(f"{count} {label}{'s' if count > 1 else ''}")

    type_str = ", ".join(type_descriptions)

    return (
        f"Literature screening identified {relevant_count} relevant publication(s) "
        f"linking {drug_name} to {event_term}: {type_str}. "
        f"Overall evidence strength: {evidence_strength}."
    )
