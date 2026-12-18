"""Clinical NLP: extract diagnoses, procedures, medications from free text.

Parses clinical notes into structured sections and extracts clinical entities
with context (negation, uncertainty, laterality, severity, acuity).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Acuity(str, Enum):
    ACUTE = "acute"
    CHRONIC = "chronic"
    ACUTE_ON_CHRONIC = "acute_on_chronic"
    UNSPECIFIED = "unspecified"


class Certainty(str, Enum):
    CONFIRMED = "confirmed"
    POSSIBLE = "possible"
    PROBABLE = "probable"
    RULE_OUT = "rule_out"
    NEGATED = "negated"


class Laterality(str, Enum):
    LEFT = "left"
    RIGHT = "right"
    BILATERAL = "bilateral"
    UNSPECIFIED = "unspecified"


class Severity(str, Enum):
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"
    UNSPECIFIED = "unspecified"


class Approach(str, Enum):
    OPEN = "open"
    LAPAROSCOPIC = "laparoscopic"
    PERCUTANEOUS = "percutaneous"
    ENDOSCOPIC = "endoscopic"
    ROBOTIC = "robotic"
    UNSPECIFIED = "unspecified"


@dataclass
class ExtractedDiagnosis:
    """A diagnosis extracted from clinical text."""
    term: str
    icd10_hint: Optional[str] = None
    certainty: Certainty = Certainty.CONFIRMED
    acuity: Acuity = Acuity.UNSPECIFIED
    laterality: Laterality = Laterality.UNSPECIFIED
    severity: Severity = Severity.UNSPECIFIED
    is_principal: bool = False
    supporting_text: str = ""
    section: str = ""


@dataclass
class ExtractedProcedure:
    """A procedure extracted from clinical text."""
    term: str
    cpt_hint: Optional[str] = None
    approach: Approach = Approach.UNSPECIFIED
    body_part: str = ""
    device: str = ""
    laterality: Laterality = Laterality.UNSPECIFIED
    supporting_text: str = ""
    section: str = ""


@dataclass
class ExtractedMedication:
    """A medication extracted from clinical text."""
    name: str
    dosage: str = ""
    route: str = ""
    frequency: str = ""


@dataclass
class ClinicalSection:
    """A named section of a clinical note."""
    name: str
    text: str
    start: int
    end: int


@dataclass
class ExtractionResult:
    """Complete extraction result from a clinical document."""
    diagnoses: list[ExtractedDiagnosis] = field(default_factory=list)
    procedures: list[ExtractedProcedure] = field(default_factory=list)
    medications: list[ExtractedMedication] = field(default_factory=list)
    sections: list[ClinicalSection] = field(default_factory=list)
    raw_text: str = ""


# ---------------------------------------------------------------------------
# Section header patterns
# ---------------------------------------------------------------------------

SECTION_PATTERNS = [
    (r"(?i)\b(chief\s+complaint|cc)\s*:", "chief_complaint"),
    (r"(?i)\b(history\s+of\s+present\s+illness|hpi)\s*:", "hpi"),
    (r"(?i)\b(review\s+of\s+systems|ros)\s*:", "ros"),
    (r"(?i)\b(past\s+medical\s+history|pmh)\s*:", "pmh"),
    (r"(?i)\b(past\s+surgical\s+history|psh)\s*:", "psh"),
    (r"(?i)\b(medications?|current\s+medications?)\s*:", "medications"),
    (r"(?i)\b(allergies)\s*:", "allergies"),
    (r"(?i)\b(family\s+history|fhx)\s*:", "family_history"),
    (r"(?i)\b(social\s+history|shx)\s*:", "social_history"),
    (r"(?i)\b(physical\s+exam|examination|pe)\s*:", "physical_exam"),
    (r"(?i)\b(vital\s+signs|vitals)\s*:", "vitals"),
    (r"(?i)\b(laboratory|labs?|lab\s+results)\s*:", "labs"),
    (r"(?i)\b(imaging|radiology|radiographic)\s*:", "imaging"),
    (r"(?i)\b(assessment(\s+and\s+plan)?|a/?p)\s*:", "assessment_plan"),
    (r"(?i)\b(assessment)\s*:", "assessment"),
    (r"(?i)\b(plan)\s*:", "plan"),
    (r"(?i)\b(impression)\s*:", "impression"),
    (r"(?i)\b(operative\s+findings?)\s*:", "operative_findings"),
    (r"(?i)\b(procedure(\s+performed)?)\s*:", "procedure"),
    (r"(?i)\b(preoperative\s+diagnosis|pre-op\s+dx)\s*:", "preop_diagnosis"),
    (r"(?i)\b(postoperative\s+diagnosis|post-op\s+dx)\s*:", "postop_diagnosis"),
    (r"(?i)\b(discharge\s+diagnos[ei]s)\s*:", "discharge_diagnosis"),
    (r"(?i)\b(discharge\s+instructions?)\s*:", "discharge_instructions"),
    (r"(?i)\b(discharge\s+summary)\s*:", "discharge_summary"),
]

# ---------------------------------------------------------------------------
# Negation / uncertainty cues
# ---------------------------------------------------------------------------

NEGATION_PATTERNS = [
    r"(?i)\bno\s+(?:evidence\s+of\s+)?",
    r"(?i)\bdenies\s+",
    r"(?i)\bwithout\s+",
    r"(?i)\bnegative\s+for\s+",
    r"(?i)\bnot\s+(?:seen|found|identified|present)\b",
    r"(?i)\brules?\s+out\b",
    r"(?i)\babsence\s+of\s+",
    r"(?i)\bno\s+signs?\s+of\s+",
    r"(?i)\bfree\s+of\s+",
    r"(?i)\bunremarkable\b",
]

UNCERTAINTY_PATTERNS = [
    (r"(?i)\bpossible\s+", Certainty.POSSIBLE),
    (r"(?i)\bprobable\s+", Certainty.PROBABLE),
    (r"(?i)\bsuspected?\s+", Certainty.POSSIBLE),
    (r"(?i)\blikely\s+", Certainty.PROBABLE),
    (r"(?i)\brule\s+out\s+", Certainty.RULE_OUT),
    (r"(?i)\br/o\s+", Certainty.RULE_OUT),
    (r"(?i)\bquestionable\s+", Certainty.POSSIBLE),
    (r"(?i)\bconcerning?\s+for\s+", Certainty.POSSIBLE),
    (r"(?i)\bconsistent\s+with\s+", Certainty.PROBABLE),
]

# ---------------------------------------------------------------------------
# Laterality / acuity / severity cues
# ---------------------------------------------------------------------------

LATERALITY_MAP = {
    r"(?i)\bleft\b": Laterality.LEFT,
    r"(?i)\bright\b": Laterality.RIGHT,
    r"(?i)\bbilateral\b": Laterality.BILATERAL,
}

ACUITY_MAP = {
    r"(?i)\bacute\s+on\s+chronic\b": Acuity.ACUTE_ON_CHRONIC,
    r"(?i)\bacute\b": Acuity.ACUTE,
    r"(?i)\bchronic\b": Acuity.CHRONIC,
}

SEVERITY_MAP = {
    r"(?i)\bmild\b": Severity.MILD,
    r"(?i)\bmoderate\b": Severity.MODERATE,
    r"(?i)\bsevere\b": Severity.SEVERE,
}

# ---------------------------------------------------------------------------
# Approach cues for procedures
# ---------------------------------------------------------------------------

APPROACH_MAP = {
    r"(?i)\blaparoscopic\b": Approach.LAPAROSCOPIC,
    r"(?i)\bopen\b": Approach.OPEN,
    r"(?i)\bpercutaneous\b": Approach.PERCUTANEOUS,
    r"(?i)\bendoscopic\b": Approach.ENDOSCOPIC,
    r"(?i)\brobotic(?:\s*-?\s*assisted)?\b": Approach.ROBOTIC,
}

# ---------------------------------------------------------------------------
# Common diagnosis patterns (term -> ICD-10 hint)
# ---------------------------------------------------------------------------

DIAGNOSIS_LEXICON: dict[str, str] = {
    "chest pain": "R07.9",
    "acute chest pain": "R07.9",
    "angina": "I20.9",
    "unstable angina": "I20.0",
    "myocardial infarction": "I21.9",
    "acute myocardial infarction": "I21.9",
    "stemi": "I21.3",
    "nstemi": "I21.4",
    "heart failure": "I50.9",
    "congestive heart failure": "I50.9",
    "chf": "I50.9",
    "acute systolic heart failure": "I50.21",
    "acute diastolic heart failure": "I50.31",
    "chronic systolic heart failure": "I50.22",
    "chronic diastolic heart failure": "I50.32",
    "atrial fibrillation": "I48.91",
    "hypertension": "I10",
    "essential hypertension": "I10",
    "pneumonia": "J18.9",
    "community acquired pneumonia": "J18.9",
    "streptococcal pneumonia": "J15.4",
    "staphylococcal pneumonia": "J15.20",
    "pseudomonas pneumonia": "J15.1",
    "copd": "J44.1",
    "copd exacerbation": "J44.1",
    "asthma": "J45.909",
    "appendicitis": "K35.80",
    "acute appendicitis": "K35.80",
    "perforated appendicitis": "K35.20",
    "diabetes mellitus type 2": "E11.9",
    "type 2 diabetes": "E11.9",
    "diabetes with hyperglycemia": "E11.65",
    "diabetes mellitus with hyperglycemia": "E11.65",
    "diabetes type 2 with retinopathy": "E11.319",
    "diabetic retinopathy": "E11.311",
    "diabetes with neuropathy": "E11.40",
    "diabetes with nephropathy": "E11.21",
    "diabetes mellitus type 1": "E10.9",
    "osteoarthritis": "M17.9",
    "osteoarthritis of knee": "M17.9",
    "primary osteoarthritis right knee": "M17.11",
    "primary osteoarthritis left knee": "M17.12",
    "sepsis": "A41.9",
    "severe sepsis": "R65.20",
    "septic shock": "R65.21",
    "urinary tract infection": "N39.0",
    "uti": "N39.0",
    "dvt": "I82.409",
    "deep vein thrombosis": "I82.409",
    "pulmonary embolism": "I26.99",
    "stroke": "I63.9",
    "cerebrovascular accident": "I63.9",
    "cva": "I63.9",
    "fracture": "S72.009A",
    "hip fracture": "S72.009A",
    "femur fracture": "S72.009A",
    "colon polyp": "K63.5",
    "colonic polyp": "K63.5",
    "obesity": "E66.9",
    "morbid obesity": "E66.01",
    "anemia": "D64.9",
    "iron deficiency anemia": "D50.9",
    "chronic kidney disease": "N18.9",
    "ckd stage 3": "N18.3",
    "ckd stage 4": "N18.4",
    "ckd stage 5": "N18.5",
    "esrd": "N18.6",
    "acute kidney injury": "N17.9",
    "aki": "N17.9",
    "cellulitis": "L03.90",
    "breast cancer": "C50.919",
    "lung cancer": "C34.90",
    "colon cancer": "C18.9",
}

# ---------------------------------------------------------------------------
# Common procedure patterns (term -> CPT hint)
# ---------------------------------------------------------------------------

PROCEDURE_LEXICON: dict[str, str] = {
    "appendectomy": "44970",
    "laparoscopic appendectomy": "44970",
    "open appendectomy": "44960",
    "cholecystectomy": "47563",
    "laparoscopic cholecystectomy": "47563",
    "total knee replacement": "27447",
    "total knee arthroplasty": "27447",
    "tka": "27447",
    "total hip replacement": "27130",
    "total hip arthroplasty": "27130",
    "tha": "27130",
    "colonoscopy": "45378",
    "colonoscopy with biopsy": "45380",
    "colonoscopy with polypectomy": "45385",
    "colonoscopy with snare": "45385",
    "egd": "43239",
    "upper endoscopy": "43239",
    "esophagogastroduodenoscopy": "43239",
    "coronary artery bypass graft": "33533",
    "cabg": "33533",
    "cardiac catheterization": "93458",
    "left heart catheterization": "93458",
    "right heart catheterization": "93451",
    "chest x-ray": "71046",
    "ct abdomen": "74177",
    "ct chest": "71260",
    "mri brain": "70553",
    "echocardiogram": "93306",
    "ekg": "93000",
    "electrocardiogram": "93000",
    "ventilator management": "94002",
    "central line placement": "36556",
    "lumbar puncture": "62270",
    "thoracentesis": "32554",
    "paracentesis": "49083",
    "intubation": "31500",
    "bronchoscopy": "31622",
    "tracheostomy": "31600",
    "hernia repair": "49507",
    "inguinal hernia repair": "49507",
    "laparoscopic hernia repair": "49650",
    "mastectomy": "19303",
    "lumpectomy": "19301",
    "thyroidectomy": "60500",
    "carotid endarterectomy": "35301",
    "spinal fusion": "22612",
    "laminectomy": "63047",
}

BODY_PART_PATTERNS = [
    (r"(?i)\b(knee)\b", "knee"),
    (r"(?i)\b(hip)\b", "hip"),
    (r"(?i)\b(shoulder)\b", "shoulder"),
    (r"(?i)\b(ankle)\b", "ankle"),
    (r"(?i)\b(wrist)\b", "wrist"),
    (r"(?i)\b(spine|lumbar|cervical|thoracic)\b", "spine"),
    (r"(?i)\b(abdomen|abdominal)\b", "abdomen"),
    (r"(?i)\b(chest|thorax)\b", "chest"),
    (r"(?i)\b(brain|cranial|intracranial)\b", "brain"),
    (r"(?i)\b(heart|cardiac|coronary)\b", "heart"),
    (r"(?i)\b(lung|pulmonary)\b", "lung"),
    (r"(?i)\b(colon|colonic|colorectal)\b", "colon"),
    (r"(?i)\b(appendix)\b", "appendix"),
    (r"(?i)\b(gallbladder)\b", "gallbladder"),
    (r"(?i)\b(thyroid)\b", "thyroid"),
    (r"(?i)\b(breast)\b", "breast"),
    (r"(?i)\b(femur|femoral)\b", "femur"),
    (r"(?i)\b(tibia|tibial)\b", "tibia"),
    (r"(?i)\b(carotid)\b", "carotid_artery"),
]


class NLPExtractor:
    """Clinical NLP engine for extracting structured data from free text."""

    def __init__(self) -> None:
        self._negation_re = [re.compile(p) for p in NEGATION_PATTERNS]
        self._uncertainty_re = [(re.compile(p), c) for p, c in UNCERTAINTY_PATTERNS]
        self._section_re = [(re.compile(p), n) for p, n in SECTION_PATTERNS]

    # ----- public API --------------------------------------------------------

    def extract(self, clinical_text: str) -> ExtractionResult:
        """Run full extraction pipeline on clinical text."""
        result = ExtractionResult(raw_text=clinical_text)
        result.sections = self.parse_sections(clinical_text)
        result.diagnoses = self.extract_diagnoses(clinical_text)
        result.procedures = self.extract_procedures(clinical_text)
        result.medications = self.extract_medications(clinical_text)
        if result.diagnoses:
            result.diagnoses[0].is_principal = True
        return result

    # ----- section parsing ---------------------------------------------------

    def parse_sections(self, text: str) -> list[ClinicalSection]:
        """Split clinical text into labelled sections."""
        hits: list[tuple[int, int, str]] = []
        for pattern, name in self._section_re:
            for match in pattern.finditer(text):
                hits.append((match.start(), match.end(), name))
        if not hits:
            return [ClinicalSection(name="full_text", text=text.strip(), start=0, end=len(text))]
        hits.sort(key=lambda h: h[0])
        sections: list[ClinicalSection] = []
        for i, (_, header_end, name) in enumerate(hits):
            next_start = hits[i + 1][0] if i + 1 < len(hits) else len(text)
            body = text[header_end:next_start].strip()
            sections.append(ClinicalSection(name=name, text=body, start=header_end, end=next_start))
        return sections

    # ----- diagnosis extraction -----------------------------------------------

    def extract_diagnoses(self, text: str) -> list[ExtractedDiagnosis]:
        """Extract diagnoses from clinical text."""
        text_lower = text.lower()
        found: list[ExtractedDiagnosis] = []
        seen_codes: set[str] = set()

        for term, icd_code in DIAGNOSIS_LEXICON.items():
            pattern = re.compile(r"(?i)\b" + re.escape(term) + r"\b")
            match = pattern.search(text)
            if match and icd_code not in seen_codes:
                context_start = max(0, match.start() - 100)
                context_end = min(len(text), match.end() + 100)
                context = text[context_start:context_end]

                certainty = self._detect_certainty(context, match.start() - context_start)
                if certainty == Certainty.NEGATED:
                    continue

                acuity = self._detect_acuity(context)
                laterality = self._detect_laterality(context)
                severity = self._detect_severity(context)
                section = self._find_section(text, match.start())

                seen_codes.add(icd_code)
                found.append(ExtractedDiagnosis(
                    term=term,
                    icd10_hint=icd_code,
                    certainty=certainty,
                    acuity=acuity,
                    laterality=laterality,
                    severity=severity,
                    supporting_text=context.strip(),
                    section=section,
                ))

        # Don't also report an unspecified code (E11.9) when a specific one in the same category
        # (E11.65) was found, per ICD-10-CM: code to the highest specificity documented
        specific_categories = {d.icd10_hint[:3] for d in found if d.icd10_hint and not d.icd10_hint.endswith(".9")}
        found = [d for d in found if not (d.icd10_hint and d.icd10_hint.endswith(".9") and d.icd10_hint[:3] in specific_categories)]

        found.sort(key=lambda d: (
            0 if d.section in ("assessment_plan", "assessment", "impression", "discharge_diagnosis", "postop_diagnosis") else 1,
            0 if d.certainty == Certainty.CONFIRMED else 1,
        ))
        return found

    # ----- procedure extraction -----------------------------------------------

    def extract_procedures(self, text: str) -> list[ExtractedProcedure]:
        """Extract procedures from clinical text."""
        found: list[ExtractedProcedure] = []
        seen_codes: set[str] = set()

        for term, cpt_code in PROCEDURE_LEXICON.items():
            pattern = re.compile(r"(?i)\b" + re.escape(term) + r"\b")
            match = pattern.search(text)
            if match and cpt_code not in seen_codes:
                context_start = max(0, match.start() - 120)
                context_end = min(len(text), match.end() + 120)
                context = text[context_start:context_end]

                approach = self._detect_approach(context)
                laterality = self._detect_laterality(context)
                body_part = self._detect_body_part(context)
                section = self._find_section(text, match.start())

                seen_codes.add(cpt_code)
                found.append(ExtractedProcedure(
                    term=term,
                    cpt_hint=cpt_code,
                    approach=approach,
                    body_part=body_part,
                    laterality=laterality,
                    supporting_text=context.strip(),
                    section=section,
                ))

        return found

    # ----- medication extraction -----------------------------------------------

    def extract_medications(self, text: str) -> list[ExtractedMedication]:
        """Extract medications from clinical text using common drug pattern."""
        meds: list[ExtractedMedication] = []
        med_pattern = re.compile(
            r"(?i)\b(aspirin|metformin|lisinopril|metoprolol|atorvastatin|omeprazole|amlodipine|"
            r"warfarin|heparin|enoxaparin|insulin|prednisone|albuterol|amoxicillin|"
            r"ciprofloxacin|vancomycin|piperacillin|ceftriaxone|azithromycin|"
            r"furosemide|hydrochlorothiazide|losartan|carvedilol|gabapentin|"
            r"acetaminophen|ibuprofen|morphine|hydromorphone|fentanyl|"
            r"pantoprazole|ondansetron|dexamethasone|methylprednisolone)\b"
            r"(?:\s+(\d+\s*(?:mg|mcg|units?|ml|g)(?:/\s*(?:ml|hr|day|dose))?))?",
        )
        for match in med_pattern.finditer(text):
            name = match.group(1)
            dosage = match.group(2) or ""
            route_match = re.search(r"(?i)\b(oral|iv|im|subq|subcutaneous|inhaled|topical|po|pr)\b",
                                    text[match.end():match.end() + 40])
            route = route_match.group(1) if route_match else ""
            freq_match = re.search(
                r"(?i)\b(daily|bid|tid|qid|q\d+h|prn|once|twice|every\s+\d+\s+hours?|at\s+bedtime|qhs)\b",
                text[match.end():match.end() + 60],
            )
            frequency = freq_match.group(1) if freq_match else ""
            if not any(m.name.lower() == name.lower() for m in meds):
                meds.append(ExtractedMedication(name=name, dosage=dosage.strip(), route=route, frequency=frequency))
        return meds

    # ----- detection helpers --------------------------------------------------

    def _detect_certainty(self, context: str, term_offset: int) -> Certainty:
        """Check for negation / uncertainty cues in the surrounding context."""
        pre_text = context[:term_offset][-60:]
        # Cues don't carry past a sentence or clause end: "No signs of appendicitis. Assessment: UTI"
        # must not negate the UTI
        pre_text = re.split(r"[.;\n]", pre_text)[-1]
        for pat in self._negation_re:
            if pat.search(pre_text):
                return Certainty.NEGATED
        for pat, certainty in self._uncertainty_re:
            if pat.search(pre_text):
                return certainty
        return Certainty.CONFIRMED

    def _detect_acuity(self, context: str) -> Acuity:
        for pattern_str, acuity in ACUITY_MAP.items():
            if re.search(pattern_str, context):
                return acuity
        return Acuity.UNSPECIFIED

    def _detect_laterality(self, context: str) -> Laterality:
        for pattern_str, lat in LATERALITY_MAP.items():
            if re.search(pattern_str, context):
                return lat
        return Laterality.UNSPECIFIED

    def _detect_severity(self, context: str) -> Severity:
        for pattern_str, sev in SEVERITY_MAP.items():
            if re.search(pattern_str, context):
                return sev
        return Severity.UNSPECIFIED

    def _detect_approach(self, context: str) -> Approach:
        for pattern_str, approach in APPROACH_MAP.items():
            if re.search(pattern_str, context):
                return approach
        return Approach.UNSPECIFIED

    def _detect_body_part(self, context: str) -> str:
        for pattern_str, part in BODY_PART_PATTERNS:
            if re.search(pattern_str, context):
                return part
        return ""

    def _find_section(self, full_text: str, pos: int) -> str:
        """Determine which clinical section contains the given position."""
        best_section = "unknown"
        best_start = -1
        for pattern, name in self._section_re:
            for match in pattern.finditer(full_text):
                if match.end() <= pos and match.end() > best_start:
                    best_start = match.end()
                    best_section = name
        return best_section


# Module-level singleton
_extractor: NLPExtractor | None = None


def get_extractor() -> NLPExtractor:
    """Return the NLP extractor singleton."""
    global _extractor
    if _extractor is None:
        _extractor = NLPExtractor()
    return _extractor
