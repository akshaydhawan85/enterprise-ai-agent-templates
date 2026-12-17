"""Tool: Search PubMed/safety databases for related cases."""

from __future__ import annotations

from typing import Any

from app.services.literature_monitor import (
    aggregate_literature_evidence,
    build_pubmed_query,
    deduplicate_results,
    screen_literature_results,
)

# Simulated literature database for demonstration
# In production, this would call the PubMed E-utilities API
SIMULATED_LITERATURE: list[dict[str, Any]] = [
    {
        "pmid": "34567890",
        "title": "Sertraline-induced SIADH and hyponatremia in elderly patients: a case series",
        "authors": ["Smith J", "Jones A", "Brown K"],
        "journal": "J Clin Pharmacol",
        "publication_date": "2024-03-15",
        "abstract": (
            "We report a case series of 12 elderly patients who developed syndrome of "
            "inappropriate antidiuretic hormone secretion (SIADH) and subsequent hyponatremia "
            "while receiving sertraline. Mean age was 74 years. Mean serum sodium at "
            "presentation was 121 mEq/L. All patients recovered after drug discontinuation. "
            "SSRI-induced hyponatremia is a recognized adverse effect requiring monitoring."
        ),
        "drug_names": ["sertraline"],
        "event_terms": ["hyponatremia", "SIADH"],
    },
    {
        "pmid": "34567891",
        "title": "Statin-macrolide interaction leading to rhabdomyolysis: systematic review",
        "authors": ["Chen L", "Wang M", "Liu H"],
        "journal": "Drug Safety",
        "publication_date": "2024-06-01",
        "abstract": (
            "This systematic review examined 45 published cases of rhabdomyolysis associated "
            "with concomitant use of statins and macrolide antibiotics. Atorvastatin with "
            "clarithromycin was the most frequent combination (n=18). CK elevations ranged "
            "from 5,000 to 100,000 U/L. Two fatal cases were identified. Drug interaction "
            "through CYP3A4 inhibition is the proposed mechanism."
        ),
        "drug_names": ["atorvastatin", "clarithromycin"],
        "event_terms": ["rhabdomyolysis", "CK elevation"],
    },
    {
        "pmid": "34567892",
        "title": "Anaphylaxis following mRNA COVID-19 vaccination: a meta-analysis",
        "authors": ["Park S", "Kim J", "Lee D"],
        "journal": "Allergy",
        "publication_date": "2024-01-20",
        "abstract": (
            "Meta-analysis of 15 studies reporting anaphylaxis following mRNA COVID-19 "
            "vaccination. Pooled incidence rate was 5.0 per million doses (95% CI: 3.1-7.2). "
            "Median time to onset was 15 minutes. PEG (polyethylene glycol) was identified "
            "as the likely causative component. All cases received epinephrine treatment."
        ),
        "drug_names": ["covid-19 vaccine", "mRNA vaccine", "BNT162b2", "mRNA-1273"],
        "event_terms": ["anaphylaxis", "anaphylactic reaction"],
    },
    {
        "pmid": "34567893",
        "title": "ACE inhibitor-associated angioedema: incidence, risk factors, and management",
        "authors": ["Williams R", "Taylor M"],
        "journal": "Ann Allergy Asthma Immunol",
        "publication_date": "2023-09-10",
        "abstract": (
            "Cohort study of 50,000 patients initiated on ACE inhibitors. Angioedema "
            "occurred in 0.7% of patients, with lisinopril having the highest incidence. "
            "Risk factors included African American race, female sex, and age >65. "
            "This is a labeled adverse event in all ACE inhibitor product information."
        ),
        "drug_names": ["lisinopril", "enalapril", "ramipril"],
        "event_terms": ["angioedema"],
    },
    {
        "pmid": "34567894",
        "title": "Immune-mediated hepatitis with checkpoint inhibitors: a pharmacovigilance study",
        "authors": ["Garcia M", "Lopez A", "Martinez C"],
        "journal": "Hepatology",
        "publication_date": "2024-04-05",
        "abstract": (
            "Analysis of FAERS data identified 1,247 cases of immune-mediated hepatitis "
            "associated with checkpoint inhibitors. Nivolumab was implicated in 423 cases. "
            "Grade 3-4 hepatitis occurred in 62% of cases. Median time to onset was 8 weeks. "
            "Signal detection showed PRR of 8.2 (95% CI: 7.1-9.5) for nivolumab-hepatitis."
        ),
        "drug_names": ["nivolumab", "pembrolizumab", "ipilimumab"],
        "event_terms": ["hepatitis", "hepatotoxicity", "liver injury"],
    },
    {
        "pmid": "34567895",
        "title": "Metformin-associated lactic acidosis: risk factors and mortality",
        "authors": ["Thompson B", "Anderson K", "Moore J"],
        "journal": "Diabetes Care",
        "publication_date": "2024-02-28",
        "abstract": (
            "Retrospective analysis of 500 cases of metformin-associated lactic acidosis (MALA). "
            "Mortality rate was 25%. Key risk factors included renal impairment (eGFR <30), "
            "sepsis, and hepatic dysfunction. Blood lactate >10 mmol/L was associated with "
            "fatal outcome. Metformin dose and accumulation correlated with severity."
        ),
        "drug_names": ["metformin"],
        "event_terms": ["lactic acidosis", "metabolic acidosis"],
    },
    {
        "pmid": "34567896",
        "title": "Drug-induced QT prolongation with ondansetron: a case report and review",
        "authors": ["Davis P", "Wilson E"],
        "journal": "Pharmacotherapy",
        "publication_date": "2023-11-15",
        "abstract": (
            "We report a case of QT prolongation and torsade de pointes in a 62-year-old "
            "patient receiving intravenous ondansetron for chemotherapy-induced nausea. "
            "QTc prolonged from 420ms to 580ms. The patient developed torsade de pointes "
            "requiring cardioversion. Review of literature identified 35 similar cases."
        ),
        "drug_names": ["ondansetron"],
        "event_terms": ["QT prolongation", "torsade de pointes"],
    },
    {
        "pmid": "34567897",
        "title": "SSRI-associated hyponatremia: a randomized controlled trial analysis",
        "authors": ["Johnson M", "Harris B"],
        "journal": "Br J Clin Pharmacol",
        "publication_date": "2024-05-20",
        "abstract": (
            "Pooled analysis of 6 randomized controlled trials of SSRIs (n=4,200) examining "
            "sodium levels. Hyponatremia (<135 mEq/L) occurred in 7.8% of SSRI-treated "
            "patients vs 1.2% in placebo. Elderly patients (>65) had 3-fold higher risk. "
            "Sertraline and fluoxetine showed highest incidence."
        ),
        "drug_names": ["sertraline", "fluoxetine", "paroxetine", "citalopram"],
        "event_terms": ["hyponatremia", "hyponatraemia"],
    },
    {
        "pmid": "34567898",
        "title": "Nivolumab hepatotoxicity: predictive biomarkers and management guidelines",
        "authors": ["Nakamura T", "Sato K"],
        "journal": "J Immunother Cancer",
        "publication_date": "2024-07-10",
        "abstract": (
            "Prospective study of 200 patients receiving nivolumab for advanced melanoma. "
            "Immune-mediated hepatitis developed in 15% of patients. Baseline AST/ALT ratio "
            ">1.5 was predictive (OR 3.2). Corticosteroid treatment led to resolution in "
            "85% of Grade 2-3 cases. Grade 4 cases required mycophenolate."
        ),
        "drug_names": ["nivolumab"],
        "event_terms": ["hepatitis", "hepatotoxicity", "immune-mediated hepatitis"],
    },
    {
        "pmid": "34567899",
        "title": "Safety signal detection for statins: FAERS disproportionality analysis",
        "authors": ["Lee S", "Park Y"],
        "journal": "Pharmacoepidemiol Drug Saf",
        "publication_date": "2024-08-01",
        "abstract": (
            "Disproportionality analysis of FDA FAERS database for statin-associated adverse "
            "events. Rhabdomyolysis showed significant signals for all statins with strongest "
            "for atorvastatin (PRR=4.2, ROR=4.5, IC025=1.8). Drug interactions with CYP3A4 "
            "inhibitors amplified the signal. 340 cases of serious rhabdomyolysis identified."
        ),
        "drug_names": ["atorvastatin", "simvastatin", "rosuvastatin"],
        "event_terms": ["rhabdomyolysis", "myopathy", "CK elevation"],
    },
]


async def handle_search_literature(tool_input: dict[str, Any]) -> dict[str, Any]:
    """Handle the search_literature tool call.

    Searches for published literature related to a drug-event combination,
    scores relevance, and provides an evidence summary.
    """
    drug_name = tool_input.get("drug_name", "")
    event_term = tool_input.get("event_term", "")
    max_results = tool_input.get("max_results", 50)

    if not drug_name or not event_term:
        return {
            "error": "Both drug_name and event_term are required",
            "results": [],
        }

    # Build the PubMed query
    query = build_pubmed_query(drug_name, event_term)

    # In production, this would call the PubMed API. Here we use simulated data.
    raw_results = _search_simulated_database(drug_name, event_term, max_results)

    # Deduplicate
    unique_results = deduplicate_results(raw_results)

    # Screen and score
    screened = screen_literature_results(unique_results, drug_name, event_term)

    # Aggregate evidence
    evidence = aggregate_literature_evidence(screened, drug_name, event_term)

    return {
        "query": query,
        "results": screened[:max_results],
        "evidence_summary": evidence,
        "total_found": len(screened),
        "relevant_count": evidence["relevant_count"],
        "summary": evidence["summary"],
    }


def _search_simulated_database(
    drug_name: str,
    event_term: str,
    max_results: int,
) -> list[dict[str, Any]]:
    """Search the simulated literature database.

    Matches records where the drug or event terms appear in the record's
    drug_names or event_terms lists.
    """
    drug_lower = drug_name.lower()
    event_lower = event_term.lower()
    matches = []

    for record in SIMULATED_LITERATURE:
        drug_match = any(
            drug_lower in d.lower() or d.lower() in drug_lower
            for d in record.get("drug_names", [])
        )
        event_match = any(
            event_lower in e.lower() or e.lower() in event_lower
            for e in record.get("event_terms", [])
        )

        if drug_match or event_match:
            matches.append(record)

    return matches[:max_results]
