"""Adverse event extraction from narratives with MedDRA coding."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Optional

# ── MedDRA Reference Dictionary (subset for demonstration) ────────────────
# In production, this would come from a licensed MedDRA database.
# Structure: PT -> {llt, hlt, hlgt, soc, code}

MEDDRA_DICTIONARY: dict[str, dict[str, Any]] = {
    "Hyponatraemia": {
        "pt_code": "10021036",
        "llts": ["Hyponatremia", "Low sodium", "Low blood sodium", "Serum sodium decreased"],
        "llt_codes": ["10021038", "10024899", "10024900", "10040107"],
        "hlt": "Sodium imbalance",
        "hlgt": "Electrolyte and fluid balance conditions",
        "soc": "Metabolism and nutrition disorders",
    },
    "Rhabdomyolysis": {
        "pt_code": "10039020",
        "llts": ["Rhabdomyolysis", "Muscle breakdown"],
        "llt_codes": ["10039020", "10028331"],
        "hlt": "Myopathies",
        "hlgt": "Muscle disorders",
        "soc": "Musculoskeletal and connective tissue disorders",
    },
    "Anaphylactic reaction": {
        "pt_code": "10002198",
        "llts": ["Anaphylaxis", "Anaphylactic shock", "Anaphylactic reaction", "Anaphylactoid reaction"],
        "llt_codes": ["10002218", "10002199", "10002198", "10002216"],
        "hlt": "Anaphylactic reactions",
        "hlgt": "Allergic conditions",
        "soc": "Immune system disorders",
    },
    "Angioedema": {
        "pt_code": "10002424",
        "llts": ["Angioedema", "Angioneurotic edema", "Swelling face", "Lip swelling"],
        "llt_codes": ["10002424", "10002425", "10042682", "10024570"],
        "hlt": "Angioedemas",
        "hlgt": "Allergic conditions",
        "soc": "Immune system disorders",
    },
    "Hepatitis": {
        "pt_code": "10019717",
        "llts": ["Hepatitis", "Liver inflammation", "Drug-induced hepatitis", "Immune-mediated hepatitis"],
        "llt_codes": ["10019717", "10024677", "10013751", "10065740"],
        "hlt": "Hepatitis and liver function abnormalities",
        "hlgt": "Hepatobiliary disorders",
        "soc": "Hepatobiliary disorders",
    },
    "Lactic acidosis": {
        "pt_code": "10023676",
        "llts": ["Lactic acidosis", "Metabolic acidosis lactic", "Blood lactate increased"],
        "llt_codes": ["10023676", "10027417", "10005367"],
        "hlt": "Acid base disorders",
        "hlgt": "Electrolyte and fluid balance conditions",
        "soc": "Metabolism and nutrition disorders",
    },
    "QT prolongation": {
        "pt_code": "10014387",
        "llts": ["QT prolongation", "Electrocardiogram QT prolonged", "Long QT syndrome"],
        "llt_codes": ["10014387", "10014387", "10024803"],
        "hlt": "Cardiac conduction disorders",
        "hlgt": "Cardiac arrhythmias",
        "soc": "Cardiac disorders",
    },
    "Torsade de pointes": {
        "pt_code": "10044066",
        "llts": ["Torsade de pointes", "Torsades de pointes"],
        "llt_codes": ["10044066", "10044066"],
        "hlt": "Ventricular arrhythmias and cardiac arrest",
        "hlgt": "Cardiac arrhythmias",
        "soc": "Cardiac disorders",
    },
    "SIADH": {
        "pt_code": "10040524",
        "llts": ["SIADH", "Syndrome of inappropriate antidiuretic hormone secretion",
                 "Inappropriate ADH syndrome"],
        "llt_codes": ["10040524", "10042769", "10021534"],
        "hlt": "Pituitary disorders",
        "hlgt": "Pituitary gland disorders",
        "soc": "Endocrine disorders",
    },
    "Creatine kinase increased": {
        "pt_code": "10011336",
        "llts": ["CK elevation", "Creatine kinase increased", "CPK increased", "Blood CK increased"],
        "llt_codes": ["10011336", "10011336", "10011349", "10005470"],
        "hlt": "Musculoskeletal and connective tissue investigations",
        "hlgt": "Musculoskeletal and connective tissue investigations",
        "soc": "Investigations",
    },
    "Nausea": {
        "pt_code": "10028813",
        "llts": ["Nausea", "Feeling nauseous", "Nauseous"],
        "llt_codes": ["10028813", "10016256", "10028814"],
        "hlt": "Nausea and vomiting symptoms",
        "hlgt": "Gastrointestinal signs and symptoms",
        "soc": "Gastrointestinal disorders",
    },
    "Headache": {
        "pt_code": "10019211",
        "llts": ["Headache", "Head pain", "Cephalalgia"],
        "llt_codes": ["10019211", "10019231", "10007839"],
        "hlt": "Headaches",
        "hlgt": "Headaches",
        "soc": "Nervous system disorders",
    },
    "Diarrhoea": {
        "pt_code": "10012735",
        "llts": ["Diarrhea", "Diarrhoea", "Loose stools", "Frequent bowel movements"],
        "llt_codes": ["10012727", "10012735", "10024833", "10017050"],
        "hlt": "Diarrhoea (excl infective)",
        "hlgt": "Gastrointestinal motility and defaecation conditions",
        "soc": "Gastrointestinal disorders",
    },
    "Renal impairment": {
        "pt_code": "10062237",
        "llts": ["Renal impairment", "Kidney impairment", "Renal failure", "Kidney failure"],
        "llt_codes": ["10062237", "10023424", "10038435", "10023418"],
        "hlt": "Renal disorders",
        "hlgt": "Renal disorders (excl nephropathies)",
        "soc": "Renal and urinary disorders",
    },
    "Myalgia": {
        "pt_code": "10028411",
        "llts": ["Myalgia", "Muscle pain", "Muscular pain"],
        "llt_codes": ["10028411", "10028320", "10028321"],
        "hlt": "Pain and discomfort musculoskeletal",
        "hlgt": "Musculoskeletal and connective tissue disorders NEC",
        "soc": "Musculoskeletal and connective tissue disorders",
    },
}

# Synonym / variant mapping to canonical MedDRA PT
TERM_SYNONYMS: dict[str, str] = {
    "hyponatremia": "Hyponatraemia",
    "low sodium": "Hyponatraemia",
    "low blood sodium": "Hyponatraemia",
    "rhabdomyolysis": "Rhabdomyolysis",
    "muscle breakdown": "Rhabdomyolysis",
    "anaphylaxis": "Anaphylactic reaction",
    "anaphylactic shock": "Anaphylactic reaction",
    "angioedema": "Angioedema",
    "angioneurotic edema": "Angioedema",
    "lip swelling": "Angioedema",
    "face swelling": "Angioedema",
    "hepatitis": "Hepatitis",
    "liver inflammation": "Hepatitis",
    "drug-induced hepatitis": "Hepatitis",
    "immune-mediated hepatitis": "Hepatitis",
    "lactic acidosis": "Lactic acidosis",
    "metabolic acidosis": "Lactic acidosis",
    "qt prolongation": "QT prolongation",
    "long qt": "QT prolongation",
    "qt interval prolonged": "QT prolongation",
    "torsade de pointes": "Torsade de pointes",
    "torsades de pointes": "Torsade de pointes",
    "tdp": "Torsade de pointes",
    "siadh": "SIADH",
    "inappropriate adh": "SIADH",
    "ck elevation": "Creatine kinase increased",
    "ck increased": "Creatine kinase increased",
    "cpk increased": "Creatine kinase increased",
    "creatine kinase increased": "Creatine kinase increased",
    "nausea": "Nausea",
    "headache": "Headache",
    "diarrhea": "Diarrhoea",
    "diarrhoea": "Diarrhoea",
    "renal impairment": "Renal impairment",
    "kidney failure": "Renal impairment",
    "renal failure": "Renal impairment",
    "myalgia": "Myalgia",
    "muscle pain": "Myalgia",
}

# Negation patterns: if these precede a medical term, the AE should not be extracted
NEGATION_PATTERNS = [
    r"(?:no|not|without|denies|denied|absence of|negative for|ruled out|"
    r"no evidence of|no signs of|no history of|did not have|does not have|"
    r"no symptoms of)\s+",
]

# Outcome extraction patterns
OUTCOME_PATTERNS: dict[str, list[str]] = {
    "recovered": [
        "recovered", "resolved", "improved", "subsided", "cleared",
        "returned to baseline", "normalized", "remission",
    ],
    "recovering": [
        "recovering", "resolving", "improving", "decreasing", "partial recovery",
    ],
    "not_recovered": [
        "not recovered", "ongoing", "persistent", "continues", "unresolved",
        "chronic", "permanent",
    ],
    "fatal": [
        "fatal", "death", "died", "deceased", "expired", "mortality",
    ],
}

# Drug action patterns
ACTION_PATTERNS: dict[str, list[str]] = {
    "withdrawn": [
        "discontinued", "stopped", "withdrawn", "ceased", "terminated",
        "drug withdrawn", "treatment stopped",
    ],
    "dose_reduced": [
        "dose reduced", "dose decreased", "dose lowered", "reduced dose",
        "dose was reduced", "dose was decreased", "dose was lowered",
    ],
    "dose_increased": [
        "dose increased", "dose escalated", "dose raised",
        "dose was increased", "dose was escalated", "dose was raised",
    ],
    "unchanged": [
        "dose unchanged", "continued", "maintained", "dose not changed",
    ],
}


def code_to_meddra(term: str) -> Optional[dict[str, Any]]:
    """Map a free-text term to MedDRA hierarchy.

    Returns None if no match found.
    """
    normalized = term.strip().lower()

    # Direct synonym lookup
    if normalized in TERM_SYNONYMS:
        pt = TERM_SYNONYMS[normalized]
        if pt in MEDDRA_DICTIONARY:
            entry = MEDDRA_DICTIONARY[pt]
            return {
                "meddra_pt": pt,
                "meddra_pt_code": entry["pt_code"],
                "meddra_llt": term,
                "meddra_llt_code": entry["llt_codes"][0] if entry["llt_codes"] else None,
                "meddra_hlt": entry["hlt"],
                "meddra_hlgt": entry["hlgt"],
                "meddra_soc": entry["soc"],
            }

    # Check all PT names directly
    for pt, entry in MEDDRA_DICTIONARY.items():
        if normalized == pt.lower():
            return {
                "meddra_pt": pt,
                "meddra_pt_code": entry["pt_code"],
                "meddra_llt": pt,
                "meddra_llt_code": entry["llt_codes"][0] if entry["llt_codes"] else None,
                "meddra_hlt": entry["hlt"],
                "meddra_hlgt": entry["hlgt"],
                "meddra_soc": entry["soc"],
            }

    # Check all LLTs
    for pt, entry in MEDDRA_DICTIONARY.items():
        for i, llt in enumerate(entry["llts"]):
            if normalized == llt.lower():
                return {
                    "meddra_pt": pt,
                    "meddra_pt_code": entry["pt_code"],
                    "meddra_llt": llt,
                    "meddra_llt_code": entry["llt_codes"][i] if i < len(entry["llt_codes"]) else None,
                    "meddra_hlt": entry["hlt"],
                    "meddra_hlgt": entry["hlgt"],
                    "meddra_soc": entry["soc"],
                }

    # Partial match on PT and LLT names
    for pt, entry in MEDDRA_DICTIONARY.items():
        if normalized in pt.lower() or pt.lower() in normalized:
            return {
                "meddra_pt": pt,
                "meddra_pt_code": entry["pt_code"],
                "meddra_llt": term,
                "meddra_llt_code": None,
                "meddra_hlt": entry["hlt"],
                "meddra_hlgt": entry["hlgt"],
                "meddra_soc": entry["soc"],
            }
        for llt in entry["llts"]:
            if normalized in llt.lower() or llt.lower() in normalized:
                return {
                    "meddra_pt": pt,
                    "meddra_pt_code": entry["pt_code"],
                    "meddra_llt": llt,
                    "meddra_llt_code": None,
                    "meddra_hlt": entry["hlt"],
                    "meddra_hlgt": entry["hlgt"],
                    "meddra_soc": entry["soc"],
                }

    return None


def is_negated(text: str, term_position: int) -> bool:
    """Check if a medical term at the given position is negated in context.

    Looks for negation cues in the 60 characters preceding the term.
    """
    window_start = max(0, term_position - 60)
    preceding_text = text[window_start:term_position].lower()

    for pattern in NEGATION_PATTERNS:
        if re.search(pattern + r"$", preceding_text):
            return True

    return False


def extract_temporal_info(
    narrative: str,
    drug_start: Optional[datetime] = None,
) -> dict[str, Any]:
    """Extract temporal information from narrative.

    Extracts:
        - Onset date or relative timing
        - Duration
        - Time-to-onset from drug start
    """
    result: dict[str, Any] = {
        "onset_date": None,
        "duration_days": None,
        "time_to_onset_days": None,
        "temporal_description": None,
    }

    text = narrative.lower()

    # Relative timing patterns: "X days after", "X weeks after starting"
    time_patterns = [
        (r"(\d+)\s*(?:day|days)\s+(?:after|following|post|later)", 1),
        (r"(\d+)\s*(?:week|weeks)\s+(?:after|following|post|later)", 7),
        (r"(\d+)\s*(?:month|months)\s+(?:after|following|post|later)", 30),
        (r"(\d+)\s*(?:hour|hours)\s+(?:after|following|post|later)", 1 / 24),
        (r"(?:within|after)\s+(\d+)\s*(?:minute|minutes)", 1 / 1440),
    ]

    for pattern, multiplier in time_patterns:
        match = re.search(pattern, text)
        if match:
            value = int(match.group(1))
            days = value * multiplier
            result["time_to_onset_days"] = round(days, 2)
            result["temporal_description"] = match.group(0)
            if drug_start:
                result["onset_date"] = drug_start + timedelta(days=days)
            break

    # Duration patterns
    duration_patterns = [
        (r"(?:lasted|duration(?:\s+of)?|for)\s+(\d+)\s*(?:day|days)", 1),
        (r"(?:lasted|duration(?:\s+of)?|for)\s+(\d+)\s*(?:week|weeks)", 7),
        (r"(?:lasted|duration(?:\s+of)?|for)\s+(\d+)\s*(?:hour|hours)", 1 / 24),
    ]

    for pattern, multiplier in duration_patterns:
        match = re.search(pattern, text)
        if match:
            value = int(match.group(1))
            result["duration_days"] = round(value * multiplier, 2)
            break

    # Absolute date patterns (ISO, US, EU formats)
    date_patterns = [
        r"(\d{4}-\d{2}-\d{2})",  # ISO
        r"(\d{1,2}/\d{1,2}/\d{4})",  # US
        r"(\d{1,2}-\w{3}-\d{4})",  # EU abbreviated month
    ]

    for pattern in date_patterns:
        match = re.search(pattern, narrative)
        if match and not result["onset_date"]:
            try:
                date_str = match.group(1)
                for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y"]:
                    try:
                        result["onset_date"] = datetime.strptime(date_str, fmt)
                        break
                    except ValueError:
                        continue
            except (ValueError, TypeError):
                pass

    return result


def extract_outcome(narrative: str) -> str:
    """Extract the outcome of adverse events from narrative text."""
    text = narrative.lower()

    # Check patterns in order of severity, so "not recovered" is not read as "recovered"
    severity_order = ["fatal", "not_recovered", "recovering", "recovered"]
    ordered = sorted(OUTCOME_PATTERNS.items(), key=lambda kv: severity_order.index(kv[0]) if kv[0] in severity_order else -1)
    for outcome, patterns in ordered:
        for pattern in patterns:
            if pattern in text:
                return outcome

    return "unknown"


def extract_drug_action(narrative: str, drug_name: str) -> str:
    """Extract the action taken with the suspect drug from the narrative."""
    text = narrative.lower()
    drug_lower = drug_name.lower()

    # Look for drug name near action keywords
    for action, patterns in ACTION_PATTERNS.items():
        for pattern in patterns:
            # Check if pattern appears near drug name
            drug_pos = text.find(drug_lower)
            pattern_pos = text.find(pattern)
            if drug_pos >= 0 and pattern_pos >= 0:
                if abs(drug_pos - pattern_pos) < 150:
                    return action
            elif pattern in text:
                return action

    return "unknown"


def extract_concomitant_medications(narrative: str, suspect_drugs: list[str]) -> list[dict[str, str]]:
    """Extract concomitant (non-suspect) medications from narrative.

    Looks for medication names that are not in the suspect drug list.
    """
    # Common medication patterns
    med_patterns = [
        r"(?:also taking|concomitant(?:ly)?|other medications?|concurrent|co-administered)\s*:?\s*([^.]+)",
        r"(?:prescribed|receiving|on)\s+(\w+(?:\s+\w+)?)\s+(?:\d+\s*mg)",
    ]

    medications = []
    suspect_lower = {d.lower() for d in suspect_drugs}

    for pattern in med_patterns:
        matches = re.finditer(pattern, narrative, re.IGNORECASE)
        for match in matches:
            med_text = match.group(1)
            # Split by common delimiters
            med_list = re.split(r"[,;]|\band\b", med_text)
            for med in med_list:
                med_clean = med.strip()
                if med_clean and med_clean.lower() not in suspect_lower and len(med_clean) > 2:
                    medications.append({
                        "drug_name": med_clean,
                        "is_suspect": False,
                    })

    return medications


def extract_rechallenge_dechallenge(narrative: str) -> dict[str, Optional[str]]:
    """Extract rechallenge and dechallenge information from narrative.

    Dechallenge: Did the AE improve when the drug was stopped/reduced?
        positive = AE improved, negative = AE did not improve, not_done = drug not stopped
    Rechallenge: Did the AE recur when the drug was restarted?
        positive = AE recurred, negative = AE did not recur, not_done = drug not restarted
    """
    text = narrative.lower()

    result: dict[str, Optional[str]] = {
        "dechallenge_result": None,
        "rechallenge_result": None,
    }

    # Dechallenge patterns
    positive_dechallenge = [
        "improved after discontinuation", "resolved after stopping",
        "improved on withdrawal", "symptoms subsided after drug was stopped",
        "positive dechallenge", "event resolved after drug withdrawal",
        "improved after drug was withdrawn", "resolved after discontinuation",
    ]
    negative_dechallenge = [
        "did not improve after stopping", "persisted despite discontinuation",
        "negative dechallenge", "did not resolve after withdrawal",
        "symptoms continued after drug was stopped",
    ]

    for pattern in positive_dechallenge:
        if pattern in text:
            result["dechallenge_result"] = "positive"
            break

    if not result["dechallenge_result"]:
        for pattern in negative_dechallenge:
            if pattern in text:
                result["dechallenge_result"] = "negative"
                break

    # Rechallenge patterns
    positive_rechallenge = [
        "recurred on rechallenge", "reappeared when restarted",
        "positive rechallenge", "symptoms returned when drug was resumed",
        "reoccurred after reintroduction", "recurred upon re-exposure",
    ]
    negative_rechallenge = [
        "did not recur on rechallenge", "negative rechallenge",
        "no recurrence on reintroduction", "tolerated on rechallenge",
    ]

    for pattern in positive_rechallenge:
        if pattern in text:
            result["rechallenge_result"] = "positive"
            break

    if not result["rechallenge_result"]:
        for pattern in negative_rechallenge:
            if pattern in text:
                result["rechallenge_result"] = "negative"
                break

    return result


def extract_adverse_events(
    narrative: str,
    drug_names: Optional[list[str]] = None,
    drug_start_dates: Optional[dict[str, datetime]] = None,
) -> list[dict[str, Any]]:
    """Extract adverse events from a case narrative with MedDRA coding.

    This is the main entry point for AE extraction. It:
    1. Scans for known medical terms in the narrative
    2. Filters out negated terms
    3. Codes each to MedDRA hierarchy
    4. Extracts temporal information, outcome, and drug action
    5. Returns structured AE records

    Args:
        narrative: The case narrative text
        drug_names: List of suspect drug names for context
        drug_start_dates: Map of drug name to start date for time-to-onset

    Returns:
        List of extracted adverse event dictionaries
    """
    if not narrative:
        return []

    events: list[dict[str, Any]] = []
    seen_pts: set[str] = set()
    text_lower = narrative.lower()

    # Build search terms from synonyms and dictionary
    all_search_terms: dict[str, str] = {}
    for synonym, pt in TERM_SYNONYMS.items():
        all_search_terms[synonym] = pt
    for pt in MEDDRA_DICTIONARY:
        all_search_terms[pt.lower()] = pt

    # Search for each term
    for term, pt in all_search_terms.items():
        if pt in seen_pts:
            continue

        # Find term in text
        pos = text_lower.find(term)
        if pos < 0:
            continue

        # Check negation
        if is_negated(narrative, pos):
            continue

        # Code to MedDRA
        coding = code_to_meddra(term)
        if not coding:
            continue

        seen_pts.add(pt)

        # Extract temporal info
        drug_start = None
        if drug_start_dates and drug_names:
            for dn in drug_names:
                if dn in drug_start_dates:
                    drug_start = drug_start_dates[dn]
                    break

        temporal = extract_temporal_info(narrative, drug_start)
        outcome = extract_outcome(narrative)

        # Extract drug action if drugs provided
        drug_action = "unknown"
        if drug_names:
            for dn in drug_names:
                action = extract_drug_action(narrative, dn)
                if action != "unknown":
                    drug_action = action
                    break

        # Rechallenge/dechallenge
        rechallenge_info = extract_rechallenge_dechallenge(narrative)

        event = {
            "description": f"{pt} extracted from narrative",
            **coding,
            "onset_date": temporal["onset_date"],
            "duration_days": temporal["duration_days"],
            "time_to_onset_days": temporal["time_to_onset_days"],
            "outcome": outcome,
            "drug_action": drug_action,
            "dechallenge_result": rechallenge_info["dechallenge_result"],
            "rechallenge_result": rechallenge_info["rechallenge_result"],
        }

        events.append(event)

    return events


def get_meddra_hierarchy(pt_name: str) -> Optional[dict[str, Any]]:
    """Get the full MedDRA hierarchy for a Preferred Term.

    Returns the complete hierarchy: SOC -> HLGT -> HLT -> PT -> LLTs
    """
    if pt_name in MEDDRA_DICTIONARY:
        entry = MEDDRA_DICTIONARY[pt_name]
        return {
            "pt": pt_name,
            "pt_code": entry["pt_code"],
            "llts": [
                {"name": llt, "code": code}
                for llt, code in zip(entry["llts"], entry["llt_codes"])
            ],
            "hlt": entry["hlt"],
            "hlgt": entry["hlgt"],
            "soc": entry["soc"],
        }
    return None


def search_meddra(query: str, max_results: int = 20) -> list[dict[str, Any]]:
    """Search MedDRA dictionary for terms matching a query string."""
    query_lower = query.strip().lower()
    results = []

    for pt, entry in MEDDRA_DICTIONARY.items():
        score = 0.0
        if query_lower == pt.lower():
            score = 1.0
        elif query_lower in pt.lower():
            score = 0.8
        else:
            for llt in entry["llts"]:
                if query_lower == llt.lower():
                    score = 0.9
                    break
                elif query_lower in llt.lower():
                    score = 0.6
                    break

        if score > 0:
            results.append({
                "pt": pt,
                "pt_code": entry["pt_code"],
                "soc": entry["soc"],
                "score": score,
            })

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:max_results]
