"""
Tests for the document parser — classification, field extraction, text extraction.
"""

import pytest

from integrations.document_parser import (
    classify_document,
    extract_fields,
    summarize_document,
    parse_document,
)
from models.schemas import DocumentType


class TestDocumentClassification:
    def test_police_report(self):
        text = "Police incident report. Officer Badge #1234 responded to a traffic collision at the intersection."
        doc_type, confidence = classify_document(text)
        assert doc_type == DocumentType.POLICE_REPORT
        assert confidence > 0

    def test_medical_record(self):
        text = "Patient: John Smith. Diagnosis: Cervical sprain. Treatment plan includes physical therapy. ICD-10: S13.4XXA"
        doc_type, confidence = classify_document(text)
        assert doc_type == DocumentType.MEDICAL_RECORD
        assert confidence > 0

    def test_medical_bill(self):
        text = "Invoice for services. Total charges: $5,200. CPT code: 99283. Date of service: 06/15/2024. Amount due: $1,200"
        doc_type, confidence = classify_document(text)
        assert doc_type == DocumentType.MEDICAL_BILL

    def test_repair_estimate(self):
        text = "Body shop repair estimate. Parts: bumper assembly $800. Labor: 6 hours at $65/hr. Paint: $450. Total estimate: $1,640"
        doc_type, confidence = classify_document(text)
        assert doc_type == DocumentType.REPAIR_ESTIMATE

    def test_witness_statement(self):
        text = "I, Jane Doe, witnessed the accident on June 15. I saw the red car run the light. Declaration under oath."
        doc_type, confidence = classify_document(text)
        assert doc_type == DocumentType.WITNESS_STATEMENT

    def test_legal_document(self):
        text = "To the defendant: You are hereby served with a complaint filed in Superior Court. Attorney John Counsel, Esq."
        doc_type, confidence = classify_document(text)
        assert doc_type == DocumentType.LEGAL_DOCUMENT

    def test_empty_text(self):
        doc_type, confidence = classify_document("")
        assert doc_type == DocumentType.OTHER
        assert confidence == 0.0

    def test_unclassifiable(self):
        doc_type, confidence = classify_document("Random text about cooking recipes and gardening tips.")
        assert doc_type == DocumentType.OTHER


class TestFieldExtraction:
    def test_extract_date_of_loss(self):
        text = "Date of loss: 06/15/2024. The accident occurred at approximately 3pm."
        fields = extract_fields(text)
        assert "date_of_loss" in fields

    def test_extract_policy_number(self):
        text = "Policy Number: POL-2024-001234. Coverage type: Full."
        fields = extract_fields(text)
        assert "policy_number" in fields
        assert "POL-2024-001234" in str(fields["policy_number"])

    def test_extract_claim_amount(self):
        text = "Total amount due: $15,250.00 for services rendered."
        fields = extract_fields(text)
        assert "claim_amount" in fields
        assert fields["claim_amount"] == 15250.0

    def test_extract_dollar_amounts(self):
        text = "Charges: $500.00 for exam, $1,200.00 for MRI, $3,500.00 for treatment."
        fields = extract_fields(text)
        assert "dollar_amounts" in fields
        assert len(fields["dollar_amounts"]) >= 3

    def test_extract_icd_codes(self):
        text = "Diagnosis: S13.4XXA (whiplash), M54.2 (cervicalgia), S06.0X0A (concussion)"
        fields = extract_fields(text)
        assert "icd_codes" in fields
        assert len(fields["icd_codes"]) >= 2

    def test_extract_phone(self):
        text = "Contact phone: (555) 123-4567 for further information."
        fields = extract_fields(text)
        assert "phone_number" in fields

    def test_empty_text(self):
        fields = extract_fields("")
        assert fields == {}

    def test_no_matching_patterns(self):
        fields = extract_fields("Hello world this is a test.")
        assert len(fields) == 0


class TestDocumentSummary:
    def test_police_report_summary(self):
        summary = summarize_document(
            "Police incident report. Officer responded to traffic collision.",
            DocumentType.POLICE_REPORT,
        )
        assert "Police" in summary or "incident" in summary

    def test_medical_record_summary(self):
        summary = summarize_document(
            "Patient diagnosis: S13.4XXA cervical sprain. Treatment: PT.",
            DocumentType.MEDICAL_RECORD,
        )
        assert "Medical" in summary or "ICD" in summary

    def test_empty_text_summary(self):
        summary = summarize_document("", DocumentType.OTHER)
        assert "could not be parsed" in summary

    def test_summary_with_amount(self):
        summary = summarize_document(
            "Total amount: $25,000.00 for all charges including ER visit.",
            DocumentType.MEDICAL_BILL,
        )
        assert "$" in summary or "amount" in summary.lower()


class TestParseDocument:
    @pytest.mark.asyncio
    async def test_parse_text_file(self):
        content = b"Police report: Officer Badge #123 responded to accident at Main St."
        result = await parse_document("report.txt", content, "text/plain")
        assert result["extracted_text"]
        assert result["document_type"]
        assert result["file_info"]["file_name"] == "report.txt"

    @pytest.mark.asyncio
    async def test_parse_returns_all_fields(self):
        content = b"Policy Number: POL-001. Total amount: $5,000. Date of loss: 01/15/2024."
        result = await parse_document("claim.txt", content)
        assert "extracted_text" in result
        assert "document_type" in result
        assert "classification_confidence" in result
        assert "extracted_data" in result
        assert "file_info" in result

    @pytest.mark.asyncio
    async def test_parse_pdf_without_library(self):
        # Pass fake PDF bytes — should handle gracefully
        content = b"%PDF-1.4 fake pdf content"
        result = await parse_document("test.pdf", content, "application/pdf")
        assert "extracted_text" in result

    @pytest.mark.asyncio
    async def test_parse_image(self):
        # Minimal PNG header
        content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        result = await parse_document("photo.png", content, "image/png")
        assert "extracted_text" in result
