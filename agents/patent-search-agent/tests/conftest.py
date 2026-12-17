"""Shared pytest fixtures for Patent Search Agent tests."""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta
from typing import AsyncGenerator, Dict, List
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

# Ensure backend is on the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.services.claim_analyzer import ClaimAnalyzer, ParsedClaim, ClaimLimitation, TransitionalPhraseType
from app.services.prior_art_searcher import PriorArtSearcher, PriorArtResult, SearchQuery, CPCCode
from app.services.patentability_engine import PatentabilityEngine, SecondaryConsiderations
from app.services.fto_analyzer import FTOAnalyzer, ProductFeature, ClaimChart, RiskLevel
from app.services.landscape_mapper import LandscapeMapper, PatentEntry
from app.services.similarity_scorer import SimilarityScorer, PatentDocument


@pytest.fixture
def claim_analyzer():
    return ClaimAnalyzer()


@pytest.fixture
def patentability_engine():
    return PatentabilityEngine()


@pytest.fixture
def fto_analyzer():
    return FTOAnalyzer()


@pytest.fixture
def landscape_mapper():
    return LandscapeMapper()


@pytest.fixture
def similarity_scorer():
    return SimilarityScorer()


@pytest.fixture
def prior_art_searcher():
    return PriorArtSearcher()


@pytest.fixture
def mock_bedrock_client():
    client = MagicMock()
    client.invoke_model = MagicMock()
    client.converse = MagicMock()
    client.converse_stream = MagicMock()
    return client


@pytest.fixture
def sample_claims_text():
    return """1. A method for securing data transmission over a wireless network, comprising:
    encrypting input data using a first cryptographic key to produce encrypted data;
    transmitting the encrypted data to a remote server via a wireless communication protocol;
    receiving an acknowledgment signal from the remote server; and
    decrypting a response from the remote server using a second cryptographic key.

2. The method of claim 1, wherein the first cryptographic key is an AES-256 key.

3. The method of claim 1, wherein the wireless communication protocol is IEEE 802.11ax.

4. The method of claim 3, wherein the wireless network uses WPA3 encryption for the communication protocol.

5. The method of claim 1, further comprising:
    generating the first cryptographic key using a hardware random number generator;
    storing the first cryptographic key in a secure enclave.

6. A system for securing data transmission, comprising:
    a processor;
    a memory coupled to the processor, the memory storing instructions that when executed by the processor cause the system to perform the method of claim 1;
    a wireless transceiver coupled to the processor; and
    a hardware security module for key management.

7. The system of claim 6, wherein the hardware security module is a TPM 2.0 compliant module.

8. A computer-readable medium storing instructions that, when executed, cause a processor to perform the method of claim 1.

9. A method for processing sensor data comprising:
    receiving signals from a sensor array;
    means for filtering noise from the received signals;
    applying a machine learning model to classify the filtered signals;
    outputting a control signal based on the classification result.

10. The method of claim 9, wherein the machine learning model is a convolutional neural network."""


@pytest.fixture
def sample_prior_art_text():
    return """This invention relates to methods for encrypting data for transmission over wireless
    networks. The system employs a cryptographic key to encrypt input data before transmission.
    The encrypted data is sent via a wireless protocol to a remote server. Upon receipt,
    the server sends an acknowledgment signal. A separate key is used for decrypting responses.
    The system may use AES encryption with various key lengths. The wireless protocol may
    be any standard such as WiFi or Bluetooth. Hardware security modules may be used for
    key storage and management."""


@pytest.fixture
def sample_product_features():
    return [
        ProductFeature(id="1", name="Data Encryption", description="Encrypts data using AES-256 cryptographic key", technical_details="AES-256-GCM encryption with hardware acceleration", category="security"),
        ProductFeature(id="2", name="Wireless Transmission", description="Transmits data over WiFi 6E wireless network", technical_details="IEEE 802.11ax protocol with WPA3", category="communication"),
        ProductFeature(id="3", name="Server Communication", description="Receives acknowledgment from cloud server", technical_details="RESTful API with TLS 1.3", category="communication"),
        ProductFeature(id="4", name="Response Decryption", description="Decrypts server response using separate decryption key", technical_details="RSA-2048 asymmetric decryption", category="security"),
        ProductFeature(id="5", name="Key Management", description="Manages cryptographic keys using TPM module", technical_details="TPM 2.0 with secure key generation", category="security"),
    ]


@pytest.fixture
def sample_patent_entries():
    base_date = datetime(2020, 1, 1)
    return [
        PatentEntry(patent_number="US10,000,001", title="Wireless Encryption Method", assignee="COMPANY A",
                     filing_date=base_date, cpc_codes=["H04L9/32", "H04L9/08"], jurisdiction="US",
                     citations_forward=["US10,000,010", "US10,000,011"], citations_backward=["US9,999,999"]),
        PatentEntry(patent_number="US10,000,002", title="Secure Data Protocol", assignee="COMPANY A",
                     filing_date=base_date + timedelta(days=90), cpc_codes=["H04L9/32"], jurisdiction="US",
                     citations_forward=["US10,000,012"], citations_backward=["US10,000,001"]),
        PatentEntry(patent_number="US10,000,003", title="Network Security System", assignee="COMPANY B",
                     filing_date=base_date + timedelta(days=180), cpc_codes=["H04L63/04", "H04L9/32"], jurisdiction="US",
                     citations_forward=[], citations_backward=["US10,000,001", "US10,000,002"]),
        PatentEntry(patent_number="EP3,000,001", title="Encryption Apparatus", assignee="COMPANY B",
                     filing_date=base_date + timedelta(days=200), cpc_codes=["H04L9/08"], jurisdiction="EP",
                     citations_forward=["EP3,000,002"], citations_backward=[]),
        PatentEntry(patent_number="US10,000,004", title="IoT Security Protocol", assignee="COMPANY C",
                     filing_date=base_date + timedelta(days=365), cpc_codes=["H04L67/12", "H04L9/32"], jurisdiction="US",
                     citations_forward=["US10,000,020"], citations_backward=["US10,000,001"]),
        PatentEntry(patent_number="US10,000,005", title="Quantum Key Distribution", assignee="COMPANY D",
                     filing_date=base_date + timedelta(days=500), cpc_codes=["H04L9/0852"], jurisdiction="US",
                     citations_forward=[], citations_backward=[]),
        PatentEntry(patent_number="CN112,000,001", title="Mobile Encryption System", assignee="COMPANY E",
                     filing_date=base_date + timedelta(days=600), cpc_codes=["H04L9/32", "H04W12/03"], jurisdiction="CN",
                     citations_forward=[], citations_backward=["US10,000,001"]),
        PatentEntry(patent_number="US10,000,006", title="Blockchain Key Management", assignee="COMPANY C",
                     filing_date=base_date + timedelta(days=700), cpc_codes=["H04L9/32", "G06F21/64"], jurisdiction="US",
                     citations_forward=[], citations_backward=[]),
        PatentEntry(patent_number="US10,000,007", title="Post-Quantum Encryption", assignee="COMPANY A",
                     filing_date=base_date + timedelta(days=800), cpc_codes=["H04L9/30"], jurisdiction="US",
                     citations_forward=[], citations_backward=["US10,000,005"]),
        PatentEntry(patent_number="JP2021,000,001", title="Secure Communication System", assignee="COMPANY F",
                     filing_date=base_date + timedelta(days=900), cpc_codes=["H04L9/32"], jurisdiction="JP",
                     citations_forward=[], citations_backward=[]),
    ]


@pytest.fixture
def sample_patent_documents():
    return [
        PatentDocument(
            patent_number="US10,000,001",
            title="Wireless Encryption Method",
            abstract="A method for encrypting data for wireless transmission using dual-key cryptography",
            claims_text="1. A method comprising: encrypting data; transmitting encrypted data; receiving acknowledgment",
            cpc_codes=["H04L9/32", "H04L9/08"],
            citations_forward=["US10,000,010"],
            citations_backward=["US9,999,999"],
            claim_elements=["encrypting data", "transmitting encrypted data", "receiving acknowledgment"],
        ),
        PatentDocument(
            patent_number="US10,000,002",
            title="Secure Data Protocol",
            abstract="A protocol for secure data exchange using certificate-based authentication",
            claims_text="1. A protocol comprising: authenticating with certificates; encrypting channel; exchanging data",
            cpc_codes=["H04L9/32", "H04L63/0823"],
            citations_forward=["US10,000,012"],
            citations_backward=["US10,000,001"],
            claim_elements=["authenticating with certificates", "encrypting channel", "exchanging data"],
        ),
        PatentDocument(
            patent_number="US10,000,003",
            title="Image Recognition System",
            abstract="A system for real-time image recognition using deep neural networks",
            claims_text="1. A system comprising: capturing images; processing with CNN; outputting classification",
            cpc_codes=["G06V10/82", "G06N3/08"],
            citations_forward=[],
            citations_backward=[],
            claim_elements=["capturing images", "processing with CNN", "outputting classification"],
        ),
    ]
