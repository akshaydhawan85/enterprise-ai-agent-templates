"""
Document parsing — extract text, classify document type, extract key fields
from PDFs, images, and other claim documents.
"""

from __future__ import annotations

import io
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from models.schemas import DocumentType


# ── Document Classification ───────────────────────────────────

CLASSIFICATION_KEYWORDS: dict[DocumentType, list[str]] = {
    DocumentType.POLICE_REPORT: [
        "police", "officer", "badge", "incident report", "traffic collision",
        "citation", "arrest", "witness", "responding officer", "dispatch",
    ],
    DocumentType.ACCIDENT_REPORT: [
        "accident", "collision", "impact", "vehicle damage", "driver",
        "intersection", "speed", "lane", "rear-end", "head-on",
    ],
    DocumentType.MEDICAL_RECORD: [
        "diagnosis", "patient", "physician", "treatment", "ICD",
        "prognosis", "examination", "symptoms", "medical history",
    ],
    DocumentType.MEDICAL_BILL: [
        "bill", "invoice", "charges", "CPT", "amount due", "insurance",
        "co-pay", "deductible", "total charges", "date of service",
    ],
    DocumentType.REPAIR_ESTIMATE: [
        "repair", "estimate", "labor", "parts", "body shop",
        "paint", "replacement", "total loss", "supplement", "OEM",
    ],
    DocumentType.WITNESS_STATEMENT: [
        "witness", "statement", "observed", "saw", "testify",
        "declaration", "sworn", "affidavit",
    ],
    DocumentType.LEGAL_DOCUMENT: [
        "attorney", "counsel", "lawsuit", "complaint", "defendant",
        "plaintiff", "court", "jurisdiction", "summons", "subpoena",
    ],
}

# ── Field extraction patterns ─────────────────────────────────

PATTERNS = {
    "date_of_loss": [
        r"(?:date of (?:loss|accident|incident))[:\s]+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        r"(?:occurred on|happened on)[:\s]+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    ],
    "policy_number": [
        r"(?:policy\s*(?:number|no|#))[:\s]+([A-Z0-9-]+)",
        r"(?:pol)[:\s]+([A-Z0-9-]+)",
    ],
    "claim_amount": [
        r"(?:total\s*(?:amount|charges|damages|estimate))[:\s]+\$?([\d,]+\.?\d*)",
        r"(?:amount\s*(?:due|claimed|requested))[:\s]+\$?([\d,]+\.?\d*)",
    ],
    "claimant_name": [
        r"(?:claimant|insured|patient|injured party)[:\s]+([A-Z][a-z]+ [A-Z][a-z]+)",
        r"(?:name)[:\s]+([A-Z][a-z]+ [A-Z][a-z]+)",
    ],
    "vehicle_year_make_model": [
        r"(\d{4})\s+([\w]+)\s+([\w]+)",
    ],
    "icd_codes": [
        r"([A-TV-Z]\d{2}\.?\d{0,4}[A-Z]?)",
    ],
    "cpt_codes": [
        r"\b(\d{5})\b",
    ],
    "phone_number": [
        r"(?:phone|tel|contact)[:\s]+(\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4})",
    ],
    "dollar_amounts": [
        r"\$\s?([\d,]+\.?\d{0,2})",
    ],
}


def classify_document(text: str) -> tuple[DocumentType, float]:
    """
    Classify a document based on keyword matching in its text content.
    Returns (document_type, confidence_score).
    """
    if not text:
        return DocumentType.OTHER, 0.0

    text_lower = text.lower()
    scores: dict[DocumentType, int] = {}

    for doc_type, keywords in CLASSIFICATION_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text_lower)
        if score > 0:
            scores[doc_type] = score

    if not scores:
        return DocumentType.OTHER, 0.0

    best_type = max(scores, key=scores.get)
    max_possible = len(CLASSIFICATION_KEYWORDS[best_type])
    confidence = min(scores[best_type] / max_possible, 1.0)

    return best_type, round(confidence, 4)


def extract_fields(text: str) -> dict[str, Any]:
    """
    Extract structured fields from document text using regex patterns.
    """
    extracted: dict[str, Any] = {}

    if not text:
        return extracted

    for field_name, patterns in PATTERNS.items():
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                if field_name == "dollar_amounts":
                    extracted[field_name] = [
                        float(m.replace(",", "")) for m in matches
                    ]
                elif field_name in ("icd_codes", "cpt_codes"):
                    extracted[field_name] = list(set(matches))
                elif field_name == "claim_amount":
                    extracted[field_name] = float(matches[0].replace(",", ""))
                else:
                    extracted[field_name] = matches[0] if len(matches) == 1 else matches
                break

    return extracted


def extract_text_from_pdf(content: bytes) -> str:
    """
    Extract text from a PDF file using PyPDF2.
    Falls back gracefully if PyPDF2 is unavailable.
    """
    try:
        from PyPDF2 import PdfReader

        reader = PdfReader(io.BytesIO(content))
        pages_text = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                pages_text.append(page_text)
        return "\n\n".join(pages_text)
    except ImportError:
        return "[PDF parsing unavailable — PyPDF2 not installed]"
    except Exception as e:
        return f"[PDF parsing error: {str(e)}]"


def extract_text_from_image(content: bytes) -> str:
    """
    Extract text from an image. In production this would use OCR (Textract, Tesseract).
    For now, returns a placeholder indicating OCR would be performed.
    """
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(content))
        width, height = img.size
        format_name = img.format or "unknown"
        return (
            f"[Image: {format_name}, {width}x{height}px — "
            f"OCR extraction would be performed in production via AWS Textract]"
        )
    except ImportError:
        return "[Image parsing unavailable — Pillow not installed]"
    except Exception as e:
        return f"[Image parsing error: {str(e)}]"


async def parse_document(
    file_name: str,
    content: bytes,
    mime_type: Optional[str] = None,
) -> dict[str, Any]:
    """
    Parse a document: extract text, classify type, and extract fields.

    Returns:
        {
            "extracted_text": str,
            "document_type": str,
            "classification_confidence": float,
            "extracted_data": dict,
            "file_info": dict,
        }
    """
    # Determine file type
    lower_name = file_name.lower()
    is_pdf = lower_name.endswith(".pdf") or mime_type == "application/pdf"
    is_image = (
        lower_name.endswith((".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff"))
        or (mime_type and mime_type.startswith("image/"))
    )

    # Extract text
    if is_pdf:
        extracted_text = extract_text_from_pdf(content)
    elif is_image:
        extracted_text = extract_text_from_image(content)
    else:
        try:
            extracted_text = content.decode("utf-8", errors="replace")
        except Exception:
            extracted_text = "[Unable to extract text from this file type]"

    # Classify
    doc_type, confidence = classify_document(extracted_text)

    # Extract structured fields
    extracted_data = extract_fields(extracted_text)

    return {
        "extracted_text": extracted_text,
        "document_type": doc_type.value,
        "classification_confidence": confidence,
        "extracted_data": extracted_data,
        "file_info": {
            "file_name": file_name,
            "file_size": len(content),
            "mime_type": mime_type or "application/octet-stream",
        },
    }


def summarize_document(extracted_text: str, document_type: DocumentType) -> str:
    """
    Generate a brief summary of the document for the claims adjuster.
    """
    if not extracted_text or extracted_text.startswith("["):
        return "Document content could not be parsed for summary."

    # Truncate very long texts for summary
    text = extracted_text[:3000]

    summaries = {
        DocumentType.POLICE_REPORT: "Police/incident report documenting the event circumstances, parties involved, and officer observations.",
        DocumentType.ACCIDENT_REPORT: "Accident report with details about the collision, vehicles involved, and damage descriptions.",
        DocumentType.MEDICAL_RECORD: "Medical records with diagnosis, treatment details, and clinical findings.",
        DocumentType.MEDICAL_BILL: "Medical billing statement with procedure codes, charges, and payment information.",
        DocumentType.REPAIR_ESTIMATE: "Vehicle/property repair estimate with itemized parts, labor, and total cost.",
        DocumentType.WITNESS_STATEMENT: "Witness statement providing a third-party account of the incident.",
        DocumentType.LEGAL_DOCUMENT: "Legal document related to the claim proceedings.",
    }

    base_summary = summaries.get(document_type, "Supplemental claim document.")

    # Add extracted amounts if available
    fields = extract_fields(text)
    if "claim_amount" in fields:
        base_summary += f" Total amount referenced: ${fields['claim_amount']:,.2f}."
    if "icd_codes" in fields:
        base_summary += f" ICD codes found: {', '.join(fields['icd_codes'][:5])}."

    return base_summary
