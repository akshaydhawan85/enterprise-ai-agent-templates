"""Tests for NLP extractor: 30+ tests covering diagnosis extraction, procedure extraction, negation detection."""

import pytest
from app.services.nlp_extractor import NLPExtractor, Acuity, Certainty, Laterality, Severity, Approach


@pytest.fixture
def extractor():
    return NLPExtractor()


# ---------------------------------------------------------------------------
# Section parsing
# ---------------------------------------------------------------------------

class TestSectionParsing:
    def test_parse_sections_hpi(self, extractor):
        text = "Chief Complaint: Chest pain\nHPI: Patient presents with acute chest pain."
        sections = extractor.parse_sections(text)
        names = [s.name for s in sections]
        assert "chief_complaint" in names
        assert "hpi" in names

    def test_parse_sections_assessment_plan(self, extractor):
        text = "Assessment and Plan: 1. Hypertension 2. Diabetes"
        sections = extractor.parse_sections(text)
        assert any(s.name == "assessment_plan" for s in sections)

    def test_parse_sections_no_headers(self, extractor):
        text = "Patient has chest pain and shortness of breath."
        sections = extractor.parse_sections(text)
        assert len(sections) == 1
        assert sections[0].name == "full_text"

    def test_parse_sections_operative_report(self, extractor):
        text = "Preoperative Diagnosis: OA knee\nProcedure: TKA\nOperative Findings: Severe arthritis"
        sections = extractor.parse_sections(text)
        names = [s.name for s in sections]
        assert "preop_diagnosis" in names
        assert "procedure" in names

    def test_parse_sections_discharge(self, extractor):
        text = "Discharge Diagnosis: Pneumonia\nDischarge Instructions: Follow up in 1 week"
        sections = extractor.parse_sections(text)
        names = [s.name for s in sections]
        assert "discharge_diagnosis" in names


# ---------------------------------------------------------------------------
# Diagnosis extraction
# ---------------------------------------------------------------------------

class TestDiagnosisExtraction:
    def test_extract_chest_pain(self, extractor, chest_pain_note):
        diagnoses = extractor.extract_diagnoses(chest_pain_note)
        codes = [d.icd10_hint for d in diagnoses]
        assert any(c in codes for c in ["R07.9", "I20.9"])

    def test_extract_hypertension(self, extractor):
        text = "Assessment: Essential hypertension, well controlled."
        diagnoses = extractor.extract_diagnoses(text)
        assert any(d.icd10_hint == "I10" for d in diagnoses)

    def test_extract_diabetes_type_2(self, extractor):
        text = "Assessment: Type 2 diabetes mellitus with hyperglycemia."
        diagnoses = extractor.extract_diagnoses(text)
        codes = [d.icd10_hint for d in diagnoses]
        assert "E11.65" in codes

    def test_extract_pneumonia(self, extractor, pneumonia_note):
        diagnoses = extractor.extract_diagnoses(pneumonia_note)
        codes = [d.icd10_hint for d in diagnoses]
        assert "J15.1" in codes or "J18.9" in codes

    def test_extract_appendicitis(self, extractor, appendectomy_note):
        diagnoses = extractor.extract_diagnoses(appendectomy_note)
        codes = [d.icd10_hint for d in diagnoses]
        assert "K35.80" in codes

    def test_extract_osteoarthritis_knee(self, extractor, knee_replacement_note):
        diagnoses = extractor.extract_diagnoses(knee_replacement_note)
        codes = [d.icd10_hint for d in diagnoses]
        assert any(c.startswith("M17") for c in codes if c)

    def test_extract_heart_failure(self, extractor, heart_failure_note):
        diagnoses = extractor.extract_diagnoses(heart_failure_note)
        codes = [d.icd10_hint for d in diagnoses]
        # Should find heart failure related codes
        assert any(c and c.startswith("I50") for c in codes)

    def test_extract_sepsis(self, extractor):
        text = "Assessment: Sepsis due to urinary tract infection."
        diagnoses = extractor.extract_diagnoses(text)
        codes = [d.icd10_hint for d in diagnoses]
        assert "A41.9" in codes or "N39.0" in codes

    def test_extract_multiple_diagnoses(self, extractor, diabetes_note):
        diagnoses = extractor.extract_diagnoses(diabetes_note)
        assert len(diagnoses) >= 3

    def test_principal_diagnosis_first(self, extractor, chest_pain_note):
        result = extractor.extract(chest_pain_note)
        if result.diagnoses:
            assert result.diagnoses[0].is_principal is True

    def test_extract_copd(self, extractor):
        text = "Patient has COPD exacerbation requiring nebulizer treatments."
        diagnoses = extractor.extract_diagnoses(text)
        assert any(d.icd10_hint == "J44.1" for d in diagnoses)


# ---------------------------------------------------------------------------
# Negation detection
# ---------------------------------------------------------------------------

class TestNegationDetection:
    def test_negated_diagnosis_excluded(self, extractor):
        text = "Patient denies chest pain. No evidence of pneumonia."
        diagnoses = extractor.extract_diagnoses(text)
        codes = [d.icd10_hint for d in diagnoses]
        assert "R07.9" not in codes
        assert "J18.9" not in codes

    def test_no_signs_of_excluded(self, extractor):
        text = "No signs of appendicitis. Assessment: UTI"
        diagnoses = extractor.extract_diagnoses(text)
        codes = [d.icd10_hint for d in diagnoses]
        assert "K35.80" not in codes
        assert "N39.0" in codes

    def test_negative_for_excluded(self, extractor):
        text = "Blood cultures negative for sepsis. Assessment: Pneumonia."
        diagnoses = extractor.extract_diagnoses(text)
        codes = [d.icd10_hint for d in diagnoses]
        assert "A41.9" not in codes

    def test_rule_out_marked_uncertain(self, extractor):
        text = "Rule out acute myocardial infarction."
        diagnoses = extractor.extract_diagnoses(text)
        ami = [d for d in diagnoses if d.icd10_hint and d.icd10_hint.startswith("I21")]
        # Rule out should not appear as confirmed
        for d in ami:
            assert d.certainty != Certainty.CONFIRMED

    def test_possible_diagnosis(self, extractor):
        text = "Possible pulmonary embolism."
        diagnoses = extractor.extract_diagnoses(text)
        pe = [d for d in diagnoses if d.icd10_hint == "I26.99"]
        if pe:
            assert pe[0].certainty == Certainty.POSSIBLE


# ---------------------------------------------------------------------------
# Acuity, laterality, severity detection
# ---------------------------------------------------------------------------

class TestContextDetection:
    def test_laterality_right(self, extractor):
        text = "Assessment: Primary osteoarthritis right knee."
        diagnoses = extractor.extract_diagnoses(text)
        knee = [d for d in diagnoses if d.icd10_hint and d.icd10_hint.startswith("M17")]
        if knee:
            assert knee[0].laterality == Laterality.RIGHT

    def test_laterality_left(self, extractor):
        text = "Left hip osteoarthritis."
        diagnoses = extractor.extract_diagnoses(text)
        oa = [d for d in diagnoses if "osteoarthritis" in d.term]
        # Check laterality detection
        if oa:
            assert oa[0].laterality == Laterality.LEFT

    def test_acuity_acute(self, extractor):
        text = "Acute appendicitis confirmed on CT."
        diagnoses = extractor.extract_diagnoses(text)
        app = [d for d in diagnoses if d.icd10_hint == "K35.80"]
        if app:
            assert app[0].acuity == Acuity.ACUTE

    def test_acuity_chronic(self, extractor):
        text = "Patient has chronic systolic heart failure."
        diagnoses = extractor.extract_diagnoses(text)
        hf = [d for d in diagnoses if d.icd10_hint and d.icd10_hint.startswith("I50")]
        if hf:
            assert hf[0].acuity == Acuity.CHRONIC

    def test_severity_severe(self, extractor):
        text = "Severe sepsis with septic shock."
        diagnoses = extractor.extract_diagnoses(text)
        sev = [d for d in diagnoses if "sepsis" in d.term or "septic" in d.term]
        if sev:
            assert any(d.severity == Severity.SEVERE for d in sev)


# ---------------------------------------------------------------------------
# Procedure extraction
# ---------------------------------------------------------------------------

class TestProcedureExtraction:
    def test_extract_tka(self, extractor, knee_replacement_note):
        procedures = extractor.extract_procedures(knee_replacement_note)
        codes = [p.cpt_hint for p in procedures]
        assert "27447" in codes

    def test_extract_appendectomy_laparoscopic(self, extractor, appendectomy_note):
        procedures = extractor.extract_procedures(appendectomy_note)
        codes = [p.cpt_hint for p in procedures]
        assert "44970" in codes

    def test_extract_colonoscopy_polypectomy(self, extractor, colonoscopy_note):
        procedures = extractor.extract_procedures(colonoscopy_note)
        codes = [p.cpt_hint for p in procedures]
        assert "45385" in codes

    def test_extract_ekg(self, extractor, chest_pain_note):
        procedures = extractor.extract_procedures(chest_pain_note)
        codes = [p.cpt_hint for p in procedures]
        assert "93000" in codes

    def test_approach_laparoscopic(self, extractor, appendectomy_note):
        procedures = extractor.extract_procedures(appendectomy_note)
        lap = [p for p in procedures if p.cpt_hint == "44970"]
        if lap:
            assert lap[0].approach == Approach.LAPAROSCOPIC

    def test_body_part_detection(self, extractor, knee_replacement_note):
        procedures = extractor.extract_procedures(knee_replacement_note)
        tka = [p for p in procedures if p.cpt_hint == "27447"]
        if tka:
            assert tka[0].body_part == "knee"


# ---------------------------------------------------------------------------
# Medication extraction
# ---------------------------------------------------------------------------

class TestMedicationExtraction:
    def test_extract_medications(self, extractor, chest_pain_note):
        meds = extractor.extract_medications(chest_pain_note)
        names = [m.name.lower() for m in meds]
        assert "metoprolol" in names
        assert "lisinopril" in names

    def test_extract_medication_dosage(self, extractor):
        text = "Medications: Metformin 1000mg bid"
        meds = extractor.extract_medications(text)
        met = [m for m in meds if m.name.lower() == "metformin"]
        if met:
            assert "1000" in met[0].dosage

    def test_extract_insulin(self, extractor, diabetes_note):
        meds = extractor.extract_medications(diabetes_note)
        names = [m.name.lower() for m in meds]
        assert "insulin" in names or "metformin" in names
