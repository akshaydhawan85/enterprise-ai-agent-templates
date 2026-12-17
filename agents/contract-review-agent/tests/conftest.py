"""Shared test fixtures for the Contract Review Agent test suite."""

from __future__ import annotations

import asyncio
import hashlib
import os
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Use SQLite for testing (in-memory)
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    """Create a session-scoped event loop."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def db_engine():
    """Create a test database engine."""
    engine = create_async_engine(TEST_DB_URL, echo=False)

    # Import models to register them with Base
    from app.models import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db(db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional database session for tests."""
    session_factory = async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest.fixture
def user_id() -> uuid.UUID:
    """Return a fixed user UUID for tests."""
    return uuid.UUID("12345678-1234-5678-1234-567812345678")


@pytest.fixture
def contract_id() -> uuid.UUID:
    """Return a fixed contract UUID for tests."""
    return uuid.UUID("abcdef01-2345-6789-abcd-ef0123456789")


@pytest.fixture
def sample_nda_text() -> str:
    """Return sample NDA contract text."""
    return """
1. Confidential Information

"Confidential Information" means all information, whether written, oral, or in any other form,
disclosed by either party to the other party in connection with this Agreement. Confidential
Information includes, without limitation, all information relating to a party's business plans,
customers, technology, products, finances, and strategies.

2. Exclusions

Confidential Information shall not include information that: (a) is or becomes publicly available
through no breach of this Agreement; (b) was known to the receiving party prior to disclosure;
(c) is independently developed without use of the disclosing party's Confidential Information;
or (d) is rightfully received from a third party without restriction on disclosure.

3. Term

This Agreement shall have an initial term of two (2) years from the Effective Date and shall
automatically renew for successive one (1) year periods unless either party provides written
notice of non-renewal at least thirty (30) days prior to the expiration of the then-current term.

4. Return or Destruction

Upon termination of this Agreement, each party shall promptly return or destroy all
Confidential Information of the other party and certify such destruction in writing.

5. Governing Law

This Agreement shall be governed by and construed in accordance with the laws of the
State of Delaware, without giving effect to any choice of law principles.

6. Dispute Resolution

Any dispute arising out of or relating to this Agreement shall be resolved by binding
arbitration administered by the American Arbitration Association.

7. Non-Solicitation

During the term and for twelve (12) months following termination, neither party shall
directly or indirectly solicit any employee of the other party.

8. Notices

All notices under this Agreement shall be in writing and delivered by certified mail,
overnight courier, or email to the addresses specified herein.

9. Entire Agreement

This Agreement constitutes the entire agreement between the parties and supersedes all
prior agreements and understandings relating to the subject matter hereof.

10. Severability

If any provision of this Agreement is found to be invalid or unenforceable, the remaining
provisions shall continue in full force and effect.
"""


@pytest.fixture
def sample_saas_text() -> str:
    """Return sample SaaS agreement text with risky clauses."""
    return """
1. License Grant

Provider grants Customer a non-exclusive, non-transferable license to access and use the
SaaS Service during the Subscription Term, subject to the terms of this Agreement.

2. Fees and Payment

Customer shall pay all fees as set forth in the applicable Order Form. All fees are due
Net-30 from invoice date. Late payments shall accrue interest at 1.5% per month. Annual
fees are subject to a price increase of up to 10% upon renewal.

3. Term and Renewal

This Agreement has an initial term of three (3) years. The Agreement will automatically
renew for successive one (1) year periods unless either party provides notice at least
15 days prior to the end of the then-current term.

4. Limitation of Liability

PROVIDER'S TOTAL AGGREGATE LIABILITY UNDER THIS AGREEMENT SHALL BE UNLIMITED.
NEITHER PARTY SHALL BE LIABLE FOR ANY CONSEQUENTIAL, INDIRECT, SPECIAL, OR
INCIDENTAL DAMAGES. Provider has no limitation and accepts all damages without cap.

5. Indemnification

Customer shall indemnify, defend, and hold harmless Provider from and against any and
all claims, damages, losses, and expenses arising from Customer's use of the Service.
Customer solely indemnifies Provider for all third-party claims.

6. Data Protection

Provider shall use commercially reasonable efforts to protect Customer data. Provider
maintains reasonable security measures consistent with industry practices.

7. Intellectual Property

All intellectual property rights in the Service, including all custom developments,
modifications, and work product created during the engagement, shall belong exclusively
to Provider. Customer assigns all rights, title, and interest.

8. Termination

Provider may terminate this Agreement at any time in its sole discretion upon thirty
(30) days written notice. Customer may terminate only for material breach with 90 days
cure period.

9. Warranty Disclaimer

THE SERVICE IS PROVIDED "AS IS" WITHOUT WARRANTY OF ANY KIND. PROVIDER DISCLAIMS
ALL WARRANTIES, EXPRESS OR IMPLIED, INCLUDING WARRANTIES OF MERCHANTABILITY AND
FITNESS FOR A PARTICULAR PURPOSE.

10. Service Level

Provider shall use best efforts to maintain 95% uptime availability. Response time
of within 24 hours for critical issues. Service credit of 5% for each 1% below SLA.
"""


@pytest.fixture
def sample_employment_text() -> str:
    """Return sample employment agreement text."""
    return """
1. Position and Duties

Employee shall serve as Senior Software Engineer and shall perform such duties as
reasonably assigned by the Company.

2. Compensation

Employee shall receive a base salary of $150,000 per year, payable in accordance
with the Company's standard payroll practices. Employee shall be eligible for an
annual bonus of up to 20% of base salary.

3. Non-Compete

During the term of employment and for a period of five (5) years following termination
for any reason, Employee shall not directly or indirectly engage in any Competing Business
anywhere in the world. This non-compete restriction is global in scope and covers all
industries worldwide where the Company operates or plans to operate.

4. Non-Solicitation

During the term and for twenty-four (24) months following termination, Employee shall not
directly or indirectly solicit any customer or employee of the Company.

5. Intellectual Property

All inventions, discoveries, and work product created by Employee during the term of
employment shall be the sole and exclusive property of the Company. Employee hereby
assigns all rights, title, and interest in such work product to the Company, including
all background IP and pre-existing intellectual property.

6. Confidentiality

Employee agrees to hold in confidence all information relating to the Company's business,
without limitation, including any and all information, trade secrets, customer lists, and
proprietary data. This obligation shall survive perpetually.

7. Termination

Employment is at-will and may be terminated by either party at any time without notice
or compensation. No severance shall be paid upon termination.

8. Governing Law

This Agreement shall be governed by the laws of the State of California.

9. Dispute Resolution

Any dispute shall be resolved by binding arbitration in San Francisco, California.

10. Entire Agreement

This Agreement constitutes the entire agreement between the parties.
"""


@pytest.fixture
def sample_msa_text() -> str:
    """Return sample MSA text with missing clauses."""
    return """
1. Scope of Services

Provider shall provide consulting services as described in applicable Statements of Work.
Deliverables shall be completed as needed and to be determined mutually.

2. Payment Terms

Client shall pay Provider within 60 days of invoice receipt. All invoices must be
submitted monthly. Payment of $50,000 per month.

3. Term

This Agreement shall commence on the Effective Date and continue for a period of
two (2) years, with automatic renewal for 1 year periods.

4. Limitation of Liability

Provider's total aggregate liability shall not exceed three (3) times the total fees
paid during the twelve month period immediately preceding the claim.

5. Indemnification

Each party shall indemnify, defend, and hold harmless the other party from third-party
claims arising from breach of this Agreement or negligence. This is mutual indemnification.

6. Confidential Information

All information shared between the parties shall be considered Confidential Information
without limitation. No exclusions apply to the definition of confidential information.

7. Intellectual Property

Client owns all deliverables. Provider retains background IP with a license to Client.
Pre-existing intellectual property remains with its original owner.

8. Governing Law and Jurisdiction

This Agreement shall be governed by the laws of the State of New York.
All disputes shall be subject to the exclusive jurisdiction of the courts of New York.

9. Notices

All notices shall be provided within 30 days written notice to the other party.

10. Entire Agreement

This Agreement, together with all SOWs, constitutes the entire agreement.
"""


@pytest.fixture
def sample_procurement_text() -> str:
    """Return sample procurement contract with one-sided terms."""
    return """
1. Supply of Goods

Supplier shall deliver the Products as specified in each Purchase Order. The buyer
shall have volume commitment of 10,000 units per quarter.

2. Pricing and Payment

Unit price: $25.00. Payment terms: Net-30 from date of invoice receipt.
Annual price increase shall not exceed CPI adjustment plus 2%.

3. Term and Termination

This Agreement has an initial term of three (3) years. Buyer may terminate at any time
for convenience upon 30 days notice. Supplier may terminate only for material breach
with 60 days cure period. Buyer has sole discretion to terminate without cause.

4. Warranty

Supplier warrants that Products shall conform to specifications for twelve (12) months
from delivery. Supplier shall repair or replace defective Products at no charge.

5. Limitation of Liability

Supplier's total aggregate liability shall not exceed the total purchase order value.
Supplier shall be liable for unlimited penalties for late delivery and non-conformance.
Damages without limitation apply for quality failures. Liquidated damages of $10,000
per day for delayed shipments, penalty without cap.

6. Indemnification

Supplier shall indemnify Buyer against all claims arising from the Products. Supplier
shall defend and hold harmless Buyer from any third-party claims. This is one-way
indemnification only.

7. Insurance

Supplier shall maintain commercial general liability insurance with minimum coverage
of $5,000,000 per occurrence and provide certificates of insurance annually.

8. Governing Law

This Agreement shall be governed by the laws of the State of Illinois.

9. Audit Rights

Buyer shall have the right to inspect Supplier's books, records, and facilities upon
reasonable notice to verify compliance with this Agreement.

10. Notices

All notices shall be delivered by certified mail or overnight courier to the specified addresses.
"""


@pytest_asyncio.fixture
async def sample_user(db: AsyncSession, user_id: uuid.UUID):
    """Create a sample user in the database."""
    from app.models import User, UserRole
    from app.auth import hash_password

    user = User(
        id=user_id,
        email="test@example.com",
        hashed_password=hash_password("testpassword123"),
        full_name="Test Attorney",
        role=UserRole.ATTORNEY,
    )
    db.add(user)
    await db.flush()
    return user


@pytest_asyncio.fixture
async def sample_contract(db: AsyncSession, contract_id: uuid.UUID, user_id: uuid.UUID, sample_nda_text: str):
    """Create a sample NDA contract in the database."""
    from app.models import Contract, ContractStatus, ContractType

    contract = Contract(
        id=contract_id,
        filename="test_nda.pdf",
        original_text=sample_nda_text,
        contract_type=ContractType.NDA,
        status=ContractStatus.UPLOADED,
        company_position="buyer",
        counterparty="Acme Corp",
        file_hash=hashlib.sha256(sample_nda_text.encode()).hexdigest(),
        file_path="/tmp/test_nda.pdf",
        uploaded_by=user_id,
    )
    db.add(contract)
    await db.flush()
    return contract


@pytest_asyncio.fixture
async def saas_contract(db: AsyncSession, user_id: uuid.UUID, sample_saas_text: str):
    """Create a sample SaaS contract in the database."""
    from app.models import Contract, ContractStatus, ContractType

    cid = uuid.uuid4()
    contract = Contract(
        id=cid,
        filename="test_saas.pdf",
        original_text=sample_saas_text,
        contract_type=ContractType.SAAS,
        status=ContractStatus.UPLOADED,
        company_position="buyer",
        counterparty="CloudVendor Inc",
        file_hash=hashlib.sha256(sample_saas_text.encode()).hexdigest(),
        file_path="/tmp/test_saas.pdf",
        uploaded_by=user_id,
    )
    db.add(contract)
    await db.flush()
    return contract


@pytest_asyncio.fixture
async def employment_contract(db: AsyncSession, user_id: uuid.UUID, sample_employment_text: str):
    """Create a sample employment contract in the database."""
    from app.models import Contract, ContractStatus, ContractType

    cid = uuid.uuid4()
    contract = Contract(
        id=cid,
        filename="test_employment.pdf",
        original_text=sample_employment_text,
        contract_type=ContractType.EMPLOYMENT,
        status=ContractStatus.UPLOADED,
        company_position="buyer",
        counterparty="John Doe",
        file_hash=hashlib.sha256(sample_employment_text.encode()).hexdigest(),
        file_path="/tmp/test_employment.pdf",
        uploaded_by=user_id,
    )
    db.add(contract)
    await db.flush()
    return contract


@pytest_asyncio.fixture
async def msa_contract(db: AsyncSession, user_id: uuid.UUID, sample_msa_text: str):
    """Create a sample MSA contract in the database."""
    from app.models import Contract, ContractStatus, ContractType

    cid = uuid.uuid4()
    contract = Contract(
        id=cid,
        filename="test_msa.pdf",
        original_text=sample_msa_text,
        contract_type=ContractType.MSA,
        status=ContractStatus.UPLOADED,
        company_position="buyer",
        counterparty="ConsultCo",
        file_hash=hashlib.sha256(sample_msa_text.encode()).hexdigest(),
        file_path="/tmp/test_msa.pdf",
        uploaded_by=user_id,
    )
    db.add(contract)
    await db.flush()
    return contract


@pytest_asyncio.fixture
async def procurement_contract(db: AsyncSession, user_id: uuid.UUID, sample_procurement_text: str):
    """Create a sample procurement contract in the database."""
    from app.models import Contract, ContractStatus, ContractType

    cid = uuid.uuid4()
    contract = Contract(
        id=cid,
        filename="test_procurement.pdf",
        original_text=sample_procurement_text,
        contract_type=ContractType.PROCUREMENT,
        status=ContractStatus.UPLOADED,
        company_position="buyer",
        counterparty="SupplierCo",
        file_hash=hashlib.sha256(sample_procurement_text.encode()).hexdigest(),
        file_path="/tmp/test_procurement.pdf",
        uploaded_by=user_id,
    )
    db.add(contract)
    await db.flush()
    return contract
