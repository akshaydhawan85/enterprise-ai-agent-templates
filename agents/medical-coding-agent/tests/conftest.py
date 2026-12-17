"""Shared fixtures: async DB, mock Bedrock, sample clinical docs."""

import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# Sample clinical documents
# ---------------------------------------------------------------------------

CHEST_PAIN_NOTE = """
Chief Complaint: Chest pain

History of Present Illness:
65-year-old male presents with acute chest pain radiating to the left arm for the past 2 hours.
Patient has a history of hypertension and type 2 diabetes. He denies shortness of breath.
No nausea or vomiting. Pain is described as 8/10, pressure-like.

Review of Systems:
Positive for chest pain. Negative for fever, cough, or dyspnea.

Past Medical History:
Hypertension, Type 2 diabetes mellitus, Hyperlipidemia

Medications:
Metoprolol 50mg daily, Lisinopril 20mg daily, Metformin 1000mg bid, Atorvastatin 40mg daily

Assessment and Plan:
1. Acute chest pain - troponin and EKG ordered. Rule out acute coronary syndrome.
   Will obtain serial troponins and cardiology consult.
2. Hypertension - continue current medications
3. Type 2 diabetes - continue metformin, check HbA1c
"""

KNEE_REPLACEMENT_NOTE = """
Preoperative Diagnosis: Primary osteoarthritis, right knee

Postoperative Diagnosis: Primary osteoarthritis, right knee

Procedure Performed: Total knee arthroplasty, right

Operative Findings:
The patient is a 72-year-old female with severe right knee osteoarthritis
who has failed conservative management including physical therapy, NSAIDs,
and corticosteroid injections over the past 18 months.

The right knee was opened through a midline incision. Severe tricompartmental
osteoarthritis was confirmed with complete loss of cartilage in the medial
and patellofemoral compartments.

The femoral and tibial cuts were made and components were cemented in place.
Patella was resurfaced. Range of motion was 0-120 degrees.

Estimated blood loss: 250cc. No complications.

Assessment: Successful right total knee arthroplasty for primary osteoarthritis.

Medications: Aspirin 325mg daily, Enoxaparin 40mg subq daily
"""

APPENDECTOMY_NOTE = """
Discharge Summary:

Discharge Diagnosis: Acute appendicitis without perforation or gangrene

Procedure: Laparoscopic appendectomy

History of Present Illness:
34-year-old male presented to the ED with acute right lower quadrant pain,
nausea, and fever of 101.2F. CT abdomen showed acute appendicitis without
perforation. Patient was taken to the OR for laparoscopic appendectomy.

Operative Report:
The appendix was identified and found to be inflamed and edematous.
No evidence of perforation or gangrene. The mesoappendix was divided
using an energy device and the appendix was divided with an endoscopic stapler.
The specimen was placed in a bag and removed through the umbilical port.

Hospital Course:
Post-operative course was unremarkable. Patient tolerated regular diet and
was discharged on POD 1.

Discharge Medications: Acetaminophen 500mg q6h prn, Ibuprofen 400mg q8h prn
"""

PNEUMONIA_NOTE = """
Admission Diagnosis: Community acquired pneumonia

History of Present Illness:
78-year-old female admitted with 3-day history of productive cough,
fever to 102.4F, and shortness of breath. Chest x-ray showed right lower
lobe infiltrate. Blood cultures and sputum cultures obtained.

Hospital Course:
Started on ceftriaxone and azithromycin. Sputum culture returned positive
for Pseudomonas aeruginosa. Antibiotics changed to piperacillin.
Patient improved over 5 days.

Past Medical History: COPD, Hypertension, Chronic kidney disease stage 3

Assessment and Plan:
1. Pseudomonas pneumonia - completing IV antibiotics
2. COPD exacerbation - albuterol nebulizers
3. Hypertension - continue lisinopril
4. CKD stage 3 - monitor creatinine

Discharge Diagnosis: Pneumonia due to Pseudomonas
"""

DIABETES_NOTE = """
Office Visit - Established Patient

Chief Complaint: Diabetes follow-up

History of Present Illness:
55-year-old male with Type 2 diabetes mellitus presents for routine follow-up.
HbA1c is 9.2% (hyperglycemia). Patient reports blurred vision.
Retinal exam shows bilateral diabetic retinopathy without macular edema.
Urine microalbumin is elevated suggesting diabetic nephropathy.

Past Medical History:
Type 2 diabetes mellitus with hyperglycemia, diabetic retinopathy,
essential hypertension, morbid obesity (BMI 42)

Medications:
Metformin 1000mg bid, Insulin glargine 30 units daily, Lisinopril 40mg daily

Assessment and Plan:
1. Diabetes type 2 with hyperglycemia - increase insulin, recheck HbA1c in 3 months
2. Diabetic retinopathy - ophthalmology referral
3. Diabetes with nephropathy - ACE inhibitor dose optimization
4. Morbid obesity - weight management referral
5. Hypertension - well controlled on current regimen
"""

HEART_FAILURE_NOTE = """
Hospital Admission Note:

Chief Complaint: Shortness of breath

History of Present Illness:
68-year-old male presents with acute worsening of chronic systolic heart failure.
Patient has 3+ day history of progressive dyspnea, orthopnea, and bilateral
lower extremity edema. Weight gain of 8 lbs in the past week.
EF on prior echocardiogram was 25%. BNP elevated at 1850 pg/mL.

Assessment:
1. Acute on chronic systolic heart failure exacerbation
2. Atrial fibrillation - rate controlled
3. Chronic kidney disease stage 3
4. Essential hypertension

Plan:
1. IV furosemide for diuresis
2. Daily weights and strict I/O monitoring
3. Echocardiogram to reassess EF
4. Cardiology consult

Medications: Furosemide 40mg IV bid, Carvedilol 25mg bid, Warfarin 5mg daily
"""

COLONOSCOPY_NOTE = """
Procedure Report:

Procedure: Colonoscopy with polypectomy

Indication: Surveillance colonoscopy for history of colonic polyps

Findings:
1. Two sessile polyps (8mm and 12mm) found in the sigmoid colon
2. One pedunculated polyp (15mm) in the descending colon
3. All polyps removed by snare polypectomy
4. No evidence of colon cancer

Assessment: Colonoscopy with snare polypectomy x3, colonic polyps

Medications: Omeprazole 20mg daily
"""


@pytest.fixture
def chest_pain_note():
    return CHEST_PAIN_NOTE


@pytest.fixture
def knee_replacement_note():
    return KNEE_REPLACEMENT_NOTE


@pytest.fixture
def appendectomy_note():
    return APPENDECTOMY_NOTE


@pytest.fixture
def pneumonia_note():
    return PNEUMONIA_NOTE


@pytest.fixture
def diabetes_note():
    return DIABETES_NOTE


@pytest.fixture
def heart_failure_note():
    return HEART_FAILURE_NOTE


@pytest.fixture
def colonoscopy_note():
    return COLONOSCOPY_NOTE


@pytest.fixture
def mock_bedrock_client():
    """Mock AWS Bedrock client for testing."""
    mock = MagicMock()
    mock.converse.return_value = {
        "stopReason": "end_turn",
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": '{"diagnoses": [], "procedures": [], "overall_confidence": 0.9}'}],
            }
        },
    }
    return mock


@pytest.fixture
def sample_encounter_id():
    return uuid.uuid4()
