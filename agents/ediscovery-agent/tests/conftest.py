"""Shared test fixtures for the eDiscovery test suite."""

import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

# Ensure backend is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

# Set test env vars before importing app modules
os.environ["EDISCOVERY_DATABASE_URL"] = "sqlite+aiosqlite:///test.db"
os.environ["EDISCOVERY_JWT_SECRET"] = "test-secret"
os.environ["EDISCOVERY_AWS_ACCESS_KEY_ID"] = "testing"
os.environ["EDISCOVERY_AWS_SECRET_ACCESS_KEY"] = "testing"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# Common IDs
# ---------------------------------------------------------------------------

@pytest.fixture
def matter_id():
    return uuid.UUID("00000000-0000-0000-0000-000000000100")


@pytest.fixture
def document_id():
    return uuid.UUID("00000000-0000-0000-0000-000000000200")


@pytest.fixture
def user_id():
    return uuid.UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture
def custodian_id():
    return uuid.UUID("00000000-0000-0000-0000-000000000300")


# ---------------------------------------------------------------------------
# Sample documents
# ---------------------------------------------------------------------------

EMPLOYMENT_EMAIL = """From: john.manager@acmecorp.com
To: hr.department@acmecorp.com
Cc: sarah.legal@lawfirm.com
Subject: Re: Performance review concerns
Date: 2024-03-15

Dear HR,

I wanted to follow up on our discussion about the termination of Maria Garcia.
Between us, I think her age was a factor in the decision. She's been here 25 years
but frankly we need younger people who are more tech-savvy.

Please don't forward this to anyone. This is confidential.

Regards,
John Smith
VP of Engineering
Acme Corp
"""

SECURITIES_EMAIL = """From: cfo@widgets.com
To: insider@widgets.com
Subject: Q4 Earnings - CONFIDENTIAL
Date: 2024-02-01

The Q4 numbers are coming in much worse than analysts expect.
Revenue is $45 million against $80 million consensus.
I'd suggest you consider your personal portfolio before the announcement on Feb 15.

This is material non-public information. Do not share.

Best,
Robert Chen, CFO
Widgets Inc.
"""

PRIVILEGED_EMAIL = """From: general.counsel@acmecorp.com
To: ceo@acmecorp.com
Subject: Legal Advice - Pending Litigation
Date: 2024-01-20

PRIVILEGED AND CONFIDENTIAL - ATTORNEY-CLIENT COMMUNICATION

Dear CEO,

Per your request, I am providing my legal assessment of the wrongful termination
claim filed by Maria Garcia. My legal opinion is that we have significant exposure.

The litigation strategy should focus on documenting legitimate business reasons.
I recommend we retain outside counsel at Smith & Associates LLP immediately.

This communication is protected by attorney-client privilege.

Jane Doe, Esq.
General Counsel
Acme Corp
"""

ANTITRUST_EMAIL = """From: sales.director@competitor1.com
To: sales.director@competitor2.com
Subject: Market pricing discussion
Date: 2024-06-10

Hi Mike,

As we discussed at the trade show last week, I think we should align our
pricing for the Q3 season. If we both raise prices by 15%, the market will
absorb it. Let's not undercut each other.

Also, I agree that we should split the Midwest territory. You take Illinois
and I'll take Michigan. This way we avoid competing head-to-head.

Let's destroy this email after reading.

Regards,
Tom
"""

IP_THEFT_EMAIL = """From: departing.employee@acmecorp.com
To: personal.email@gmail.com
Subject: Files for reference
Date: 2024-04-01

Attaching the source code for Project Phoenix and the customer list.
I'll need these when I start at the new company on Monday.

Also forwarding the product roadmap and pricing models.
These should give us a competitive advantage.
"""


@pytest.fixture
def employment_email():
    return EMPLOYMENT_EMAIL


@pytest.fixture
def securities_email():
    return SECURITIES_EMAIL


@pytest.fixture
def privileged_email():
    return PRIVILEGED_EMAIL


@pytest.fixture
def antitrust_email():
    return ANTITRUST_EMAIL


@pytest.fixture
def ip_theft_email():
    return IP_THEFT_EMAIL


@pytest.fixture
def simple_text():
    return "This is a simple document about business operations at Acme Corp."


@pytest.fixture
def empty_text():
    return ""


@pytest.fixture
def email_metadata():
    return {
        "from": "john.manager@acmecorp.com",
        "to": ["hr.department@acmecorp.com"],
        "cc": ["sarah.legal@lawfirm.com"],
        "subject": "Re: Performance review concerns",
        "date": "2024-03-15",
        "message_id": "<msg001@acmecorp.com>",
    }


@pytest.fixture
def privileged_metadata():
    return {
        "from": "general.counsel@acmecorp.com",
        "to": ["ceo@acmecorp.com"],
        "cc": [],
        "subject": "Legal Advice - Pending Litigation",
        "date": "2024-01-20",
        "message_id": "<msg002@acmecorp.com>",
    }


@pytest.fixture
def sample_email_thread():
    """A three-message email thread for thread analysis tests."""
    return [
        {
            "id": uuid.UUID("00000000-0000-0000-0000-000000000201"),
            "subject": "Project update",
            "from": "alice@company.com",
            "to": ["bob@company.com"],
            "cc": [],
            "date": "2024-01-10T10:00:00",
            "message_id": "<thread1-msg1@company.com>",
            "in_reply_to": None,
            "references": [],
            "text": "Hi Bob, here is the project update for Q1.",
        },
        {
            "id": uuid.UUID("00000000-0000-0000-0000-000000000202"),
            "subject": "Re: Project update",
            "from": "bob@company.com",
            "to": ["alice@company.com"],
            "cc": ["carol@company.com"],
            "date": "2024-01-10T14:00:00",
            "message_id": "<thread1-msg2@company.com>",
            "in_reply_to": "<thread1-msg1@company.com>",
            "references": ["<thread1-msg1@company.com>"],
            "text": "Thanks Alice, looks good. Carol, please review as well.\n\n> Hi Bob, here is the project update for Q1.",
        },
        {
            "id": uuid.UUID("00000000-0000-0000-0000-000000000203"),
            "subject": "Re: Project update",
            "from": "carol@company.com",
            "to": ["bob@company.com", "alice@company.com"],
            "cc": [],
            "date": "2024-01-11T09:00:00",
            "message_id": "<thread1-msg3@company.com>",
            "in_reply_to": "<thread1-msg2@company.com>",
            "references": ["<thread1-msg1@company.com>", "<thread1-msg2@company.com>"],
            "text": "Reviewed and approved.\n\n> Thanks Alice, looks good. Carol, please review as well.\n> > Hi Bob, here is the project update for Q1.",
        },
    ]


@pytest.fixture
def mock_bedrock():
    """Mock boto3 Bedrock client."""
    with patch("boto3.client") as mock_client:
        mock_bedrock_client = MagicMock()
        mock_client.return_value = mock_bedrock_client
        mock_bedrock_client.converse.return_value = {
            "stopReason": "end_turn",
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [{"text": '{"relevance": "relevant", "confidence": 0.85, "issues": ["breach of contract"], "key_passages": ["important excerpt"], "explanation": "Mock classification"}'}],
                }
            },
        }
        yield mock_bedrock_client
