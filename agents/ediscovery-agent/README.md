# eDiscovery AI Agent

An enterprise AI agent that automates document review, privilege detection, relevance classification, and production management for litigation and regulatory investigations. Built on AWS Bedrock Claude for NLP analysis of emails, documents, chat logs, and other Electronically Stored Information (ESI).

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Key Capabilities](#key-capabilities)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [Services Deep Dive](#services-deep-dive)
- [Agent Tools](#agent-tools)
- [MCP Server](#mcp-server)
- [Testing](#testing)
- [Deployment](#deployment)
- [Security and Compliance](#security-and-compliance)
- [Domain Concepts](#domain-concepts)

## Overview

Modern litigation involves reviewing millions of documents under tight deadlines and strict defensibility requirements. This agent combines Technology Assisted Review (TAR), privilege detection, entity extraction, and production management into a single AI-powered platform.

The system is designed around the EDRM (Electronic Discovery Reference Model) workflow:

1. **Identification** -- Custodian management and data source tracking
2. **Collection** -- Document ingestion from email (PST/MBOX/EML), office documents, chat logs
3. **Processing** -- Text extraction, metadata parsing, deduplication (exact + near-duplicate)
4. **Review** -- AI-assisted relevance classification with continuous active learning (CAL)
5. **Analysis** -- Entity extraction, relationship mapping, timeline construction, thread analysis
6. **Production** -- Bates numbering, redaction, load file generation (Concordance DAT, EDRM XML)
7. **Presentation** -- Defensibility reports, privilege logs, audit trail verification

## Architecture

```
                    +------------------+
                    |   React UI       |
                    |  (Vite + TS)     |
                    +--------+---------+
                             |
                    +--------v---------+
                    |   FastAPI        |
                    |   Backend        |
                    +--------+---------+
                             |
              +--------------+--------------+
              |              |              |
     +--------v---+  +------v------+  +----v--------+
     | PostgreSQL  |  |  Bedrock    |  |   Redis     |
     | (asyncpg)   |  |  Claude     |  |   Cache     |
     +-------------+  +-------------+  +-------------+
              |
     +--------v---------+
     |   MCP Server     |
     |  (stdio transport)|
     +------------------+
```

### Backend Services

| Service | Purpose |
|---------|---------|
| `document_processor.py` | ESI ingestion, text extraction, hash dedup, near-dedup (MinHash/LSH) |
| `relevance_classifier.py` | Issue-based multi-label relevance classification with confidence scoring |
| `privilege_detector.py` | Attorney-client privilege detection, work product doctrine, waiver analysis |
| `entity_extractor.py` | NER for persons, orgs, dates, monetary amounts; relationship mapping |
| `thread_analyzer.py` | Email thread reconstruction, inclusive email detection, conversation clustering |
| `tar_engine.py` | Continuous Active Learning (CAL), Simple Active Learning (SAL), recall estimation |
| `audit_service.py` | Hash-chained audit trail for defensibility and tamper detection |
| `agent.py` | Multi-turn Bedrock Converse agent loop with tool calling |

## Key Capabilities

### Document Processing
- Ingestion from PST, MBOX, EML, PDF, DOCX, XLSX, PPTX, MSG, TXT, CSV, HTML, JSON
- Text extraction with format-specific parsers
- Metadata extraction (author, date, recipients, subject, file properties)
- MD5/SHA-256 exact deduplication
- Near-duplicate detection using MinHash signatures (Jaccard similarity threshold 0.85)
- Document family grouping (email + attachments as a family unit)

### Relevance Classification
- Issue-based coding maps documents to case issues (breach of contract, fraud, IP theft, etc.)
- Multi-label classification: documents can be relevant to multiple issues
- Confidence-based routing: high confidence auto-codes, low confidence routes to manual review
- Hot document identification: detects "smoking gun" language (destroy, cover up, off the record)
- Key passage extraction highlights the most relevant sections
- Concept clustering groups similar documents for efficient batch review

### Privilege Detection
- Attorney-client privilege indicators: attorney involvement, legal advice, confidentiality
- Work product doctrine: litigation preparation, mental impressions, legal conclusions
- Privilege waiver detection: third-party disclosure, public filing, crime-fraud exception
- Clawback eligibility assessment under FRE 502(b) for inadvertent disclosures
- Automated privilege log entry generation with all required fields

### Technology Assisted Review (TAR)
- **Continuous Active Learning (CAL)**: iterative prioritization based on classifier confidence
  - Train on seed set, rank remaining, reviewer codes top-ranked, retrain, repeat
  - Stopping criteria: target recall reached (default 80%) or diminishing returns
- **Simple Active Learning (SAL)**: uncertainty sampling near the decision boundary
- Control set: independent random sample for unbiased recall estimation
- Elusion testing: sample from predicted non-relevant to validate actual recall
- Wilson score confidence intervals for statistical rigor
- Full defensibility reporting: methodology, validation, statistical confidence

### Entity Extraction
- Named entity recognition: persons, organizations, locations, dates, monetary amounts
- Email address and communication participant extraction
- Key term extraction using TF-based scoring
- Relationship mapping: who communicated with whom, about what, when
- Timeline construction from extracted dates and events
- Communication network analysis: top senders, strongest connections

### Thread Analysis
- Email thread reconstruction from In-Reply-To and References headers
- Subject-based grouping with Re:/Fw: prefix normalization
- Inclusive email identification (email containing all prior thread content)
- Thread completeness assessment for missing messages
- Conversation clustering by topic similarity and participant overlap

### Production Management
- Production set creation with inclusion/exclusion criteria
- Bates number assignment (configurable prefix + zero-padded sequential numbering)
- Redaction tracking with type, position, and reason
- Load file generation: Concordance DAT and EDRM XML formats
- Production delivery tracking and volume analysis

### Audit Trail
- Hash-chained audit entries (SHA-256) for tamper detection
- Every action recorded: ingestion, review, coding, privilege assertion, production, clawback
- Chain integrity verification endpoint
- Comprehensive defensibility report generation

## Tech Stack

| Layer | Technology |
|-------|-----------|
| AI/NLP | AWS Bedrock Claude (Converse API) |
| Backend | Python 3.12, FastAPI, SQLAlchemy async, Pydantic v2 |
| Database | PostgreSQL 16 (asyncpg) |
| Cache | Redis 7 |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts |
| Auth | JWT + RBAC (partner, associate, paralegal, reviewer, admin) |
| MCP | Model Context Protocol server (stdio transport) |
| Infrastructure | Docker Compose, Terraform (AWS ECS, RDS, ElastiCache, S3, ECR) |
| Testing | pytest, pytest-asyncio (273 tests) |

## Project Structure

```
ediscovery-agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app with CORS, lifespan, error handlers
│   │   ├── config.py            # pydantic-settings configuration
│   │   ├── models.py            # SQLAlchemy async models (10 tables)
│   │   ├── schemas.py           # Pydantic request/response schemas
│   │   ├── database.py          # AsyncEngine + session management
│   │   ├── auth.py              # JWT + RBAC with role hierarchy
│   │   ├── routes/              # API endpoints
│   │   │   ├── matters.py       # Matter CRUD, custodian management
│   │   │   ├── documents.py     # Ingestion, search, batch coding
│   │   │   ├── review.py        # Review queue, decisions, QC, TAR
│   │   │   ├── production.py    # Production sets, Bates, redaction, privilege log
│   │   │   └── audit.py         # Audit trail, chain verification, defensibility
│   │   ├── services/            # Business logic
│   │   │   ├── agent.py         # Bedrock Converse multi-turn agent
│   │   │   ├── document_processor.py
│   │   │   ├── relevance_classifier.py
│   │   │   ├── privilege_detector.py
│   │   │   ├── entity_extractor.py
│   │   │   ├── thread_analyzer.py
│   │   │   ├── tar_engine.py
│   │   │   └── audit_service.py
│   │   └── tools/               # Agent tools (8 tools)
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/                  # MCP protocol server
│   ├── server.py
│   ├── handlers.py
│   └── requirements.txt
├── ui/                          # React frontend
│   ├── src/
│   │   ├── App.tsx
│   │   ├── api.ts
│   │   ├── types.ts
│   │   ├── components/          # 9 page components
│   │   └── hooks/               # 3 React Query hooks
│   ├── package.json
│   └── vite.config.ts
├── tests/                       # 273 test functions
│   ├── conftest.py              # Shared fixtures + sample documents
│   ├── test_document_processor.py    # 31 tests
│   ├── test_relevance_classifier.py  # 32 tests
│   ├── test_privilege_detector.py    # 30 tests
│   ├── test_entity_extractor.py      # 22 tests
│   ├── test_thread_analyzer.py       # 22 tests
│   ├── test_tar_engine.py            # 23 tests
│   ├── test_agent.py                 # 22 tests
│   ├── test_routes.py                # 26 tests
│   ├── test_audit.py                 # 15 tests
│   ├── test_production.py            # 17 tests
│   ├── test_mcp_server.py            # 15 tests
│   └── test_integration.py           # 18 tests
├── terraform/                   # AWS infrastructure
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- Docker and Docker Compose
- AWS account with Bedrock access (for Claude models)

### Local Development

```bash
# 1. Start infrastructure
docker compose up -d postgres redis

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install pytest pytest-asyncio aiosqlite   # for tests

# Set environment variables
export EDISCOVERY_DATABASE_URL=postgresql+asyncpg://ediscovery:ediscovery@localhost:5432/ediscovery
export EDISCOVERY_AWS_REGION=us-east-1
export EDISCOVERY_JWT_SECRET=dev-secret-change-in-production

uvicorn app.main:app --reload --port 8000

# 3. Frontend
cd ui
npm install
npm run dev

# 4. MCP Server
cd mcp_server
pip install -r requirements.txt
python server.py
```

### Docker Compose (full stack)

```bash
docker compose up --build
# Backend:  http://localhost:8000
# Frontend: http://localhost:5173
# API docs: http://localhost:8000/docs
```

## API Reference

### Authentication

```
POST /api/auth/token
Body: {"username": "admin", "password": "admin"}
Response: {"access_token": "...", "role": "admin", "expires_in": 28800}
```

Demo users: `admin/admin`, `partner1/partner1`, `associate1/associate1`, `paralegal1/paralegal1`, `reviewer1/reviewer1`

### Matters

| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| POST | `/api/matters` | Partner+ | Create matter |
| GET | `/api/matters` | Reviewer+ | List matters |
| GET | `/api/matters/{id}` | Reviewer+ | Get matter with counts |
| PATCH | `/api/matters/{id}` | Associate+ | Update matter |
| POST | `/api/matters/{id}/custodians` | Associate+ | Add custodian |
| GET | `/api/matters/{id}/custodians` | Reviewer+ | List custodians |

### Documents

| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| POST | `/api/matters/{id}/documents` | Paralegal+ | Ingest document |
| POST | `/api/matters/{id}/documents/batch` | Paralegal+ | Batch ingest |
| POST | `/api/matters/{id}/documents/search` | Reviewer+ | Search with filters |
| GET | `/api/matters/{id}/documents/{docId}` | Reviewer+ | Get document |
| GET | `/api/matters/{id}/documents/{docId}/text` | Reviewer+ | Get extracted text |
| GET | `/api/matters/{id}/documents/{docId}/family` | Reviewer+ | Get family group |
| POST | `/api/matters/{id}/documents/batch-code` | Paralegal+ | Batch coding |

### Review & TAR

| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| GET | `/api/matters/{id}/review/queue` | Reviewer+ | Get review queue |
| POST | `/api/matters/{id}/review/{docId}/decisions` | Reviewer+ | Record decision |
| POST | `/api/matters/{id}/review/qc` | Associate+ | Run QC |
| POST | `/api/matters/{id}/review/tar/init` | Associate+ | Initialize TAR |
| POST | `/api/matters/{id}/review/tar/next-batch` | Reviewer+ | Get next TAR batch |
| GET | `/api/matters/{id}/review/tar/metrics` | Reviewer+ | TAR metrics |
| POST | `/api/matters/{id}/review/tar/elusion-test` | Associate+ | Run elusion test |

### Productions

| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| POST | `/api/matters/{id}/productions` | Associate+ | Create production |
| POST | `/api/matters/{id}/productions/{pid}/documents` | Paralegal+ | Add docs + Bates numbers |
| POST | `/api/matters/{id}/productions/{pid}/finalize` | Associate+ | Finalize production |
| GET | `/api/matters/{id}/productions/{pid}/load-file` | Reviewer+ | Generate load file |
| GET | `/api/matters/{id}/productions/privilege-log` | Reviewer+ | Get privilege log |
| POST | `/api/matters/{id}/productions/privilege-log/{docId}` | Associate+ | Create priv log entry |

### Audit

| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| GET | `/api/matters/{id}/audit` | Reviewer+ | Get audit trail |
| GET | `/api/matters/{id}/audit/verify-chain` | Associate+ | Verify hash chain |
| GET | `/api/matters/{id}/audit/defensibility-report` | Associate+ | Generate report |

## Services Deep Dive

### Document Processor

The `DocumentProcessor` handles the full ingestion pipeline:

1. **Text Extraction**: Format-specific extractors for TXT, HTML, EML, JSON, with stubs for PDF (pdfplumber), DOCX (python-docx), MSG (extract-msg)
2. **Metadata Extraction**: Parses email headers (From, To, Cc, Subject, Message-ID, In-Reply-To, References) and document properties
3. **Hash Deduplication**: MD5 and SHA-256 hashes for exact duplicate detection
4. **Near-Duplicate Detection**: MinHash signatures with configurable number of permutations. Jaccard similarity estimated from signature overlap. Threshold default: 0.85
5. **Family Grouping**: Links emails with their attachments under a shared family_id

### Relevance Classifier

Uses a hybrid approach:

- **Rule-based hot document detection**: Keyword matching for "smoking gun" language
- **AI classification**: Sends document text + case issues to Bedrock Claude for multi-label relevance scoring
- **Confidence routing**: High confidence (>0.85) auto-codes, low confidence (<0.50) requires manual review
- **Concept clustering**: Groups documents by keyword similarity for efficient batch review

### Privilege Detector

Multi-layered privilege analysis:

1. **Structural analysis**: Checks if attorneys are involved (by domain, name, or firm)
2. **Keyword analysis**: Scans for privilege-related language
3. **Work product analysis**: Identifies litigation preparation materials
4. **Waiver risk assessment**: Detects third-party recipients and disclosure indicators
5. **AI analysis**: Falls back to Bedrock for nuanced determination
6. **Clawback eligibility**: Evaluates FRE 502(b) factors for inadvertent disclosures

### TAR Engine

Implements both TAR methodologies recognized by courts:

- **CAL (Continuous Active Learning)**: Ranks all documents by predicted relevance, prioritizes highest-ranked for review, retrains after each batch
- **SAL (Simple Active Learning)**: Selects documents closest to the decision boundary (uncertainty sampling)
- **Control Set**: Random sample coded independently for unbiased recall estimation
- **Stopping Criteria**: Target recall reached, marginal precision below threshold, or all documents reviewed
- **Elusion Testing**: Samples from predicted non-relevant to validate recall claims

### Audit Service

Implements a blockchain-inspired hash chain:

- Each audit entry includes a SHA-256 hash computed from: previous hash + matter_id + user_id + action + entity + details + timestamp
- Chain verification walks the entire sequence and recomputes each hash
- Any tampering breaks the chain and is immediately detectable
- Supports defensibility reporting for court challenges

## Agent Tools

Eight tools available to the Bedrock Converse agent:

| Tool | Description |
|------|-------------|
| `classify_relevance` | Classify document relevance to case issues |
| `detect_privilege` | Detect attorney-client privilege and work product |
| `extract_entities` | Extract named entities and relationships |
| `analyze_thread` | Reconstruct and analyze email threads |
| `find_similar` | Find near-duplicate documents using MinHash |
| `generate_privilege_log` | Generate privilege log entries |
| `assess_confidentiality` | Identify PII, trade secrets, confidential info |
| `calculate_tar_metrics` | Calculate TAR validation metrics |

## MCP Server

The MCP server exposes all agent tools via the Model Context Protocol for integration with Claude Desktop and other MCP clients.

```json
{
  "mcpServers": {
    "ediscovery": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "env": {
        "BACKEND_URL": "http://localhost:8000"
      }
    }
  }
}
```

## Testing

The test suite contains 273 test functions covering all services, tools, routes, and integration scenarios.

```bash
cd backend
pip install pytest pytest-asyncio aiosqlite
pytest ../tests/ -v

# Run specific test modules
pytest ../tests/test_document_processor.py -v    # 31 tests
pytest ../tests/test_relevance_classifier.py -v  # 32 tests
pytest ../tests/test_privilege_detector.py -v    # 30 tests
pytest ../tests/test_integration.py -v           # 18 tests (end-to-end scenarios)
```

### Test Scenarios

The test suite includes realistic scenarios based on common eDiscovery case types:

- **Employment litigation**: Discriminatory manager emails, HR-legal privileged communications
- **Securities fraud**: Insider trading emails with material non-public information
- **Antitrust**: Price-fixing discussions, market allocation, evidence destruction
- **IP theft**: Source code exfiltration, customer list theft, departing employee emails
- **Regulatory investigation**: Compliance reports, audit findings, board communications

## Deployment

### Terraform (AWS)

```bash
cd terraform
terraform init
terraform plan -var="db_password=secure-password"
terraform apply -var="db_password=secure-password"
```

Provisions: ECS cluster, RDS PostgreSQL 16, ElastiCache Redis 7, ECR repositories, S3 bucket (encrypted, versioned), IAM roles for Bedrock access.

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `EDISCOVERY_DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://...` |
| `EDISCOVERY_REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `EDISCOVERY_AWS_REGION` | AWS region for Bedrock | `us-east-1` |
| `EDISCOVERY_BEDROCK_MODEL_ID` | Claude model ID | `anthropic.claude-sonnet-4-20250514` |
| `EDISCOVERY_JWT_SECRET` | JWT signing secret | (must change in production) |
| `EDISCOVERY_NEAR_DEDUP_THRESHOLD` | MinHash similarity threshold | `0.85` |
| `EDISCOVERY_TAR_DEFAULT_RECALL_TARGET` | Default TAR recall target | `0.80` |

## Security and Compliance

- **Authentication**: JWT tokens with configurable expiry (default 8 hours)
- **Authorization**: Role-based access control with 5 roles: admin > partner > associate > paralegal > reviewer
- **Audit trail**: Hash-chained audit entries for every action; tamper-evident
- **Encryption**: S3 server-side encryption with KMS; RDS storage encryption
- **PII detection**: Automated scanning for SSN, phone, email, credit card, medical records
- **Redaction tracking**: Every redaction recorded with type, position, reason, and user

## Domain Concepts

### EDRM (Electronic Discovery Reference Model)

The industry-standard framework for managing ESI in litigation. This agent covers the full lifecycle from identification through production.

### Technology Assisted Review (TAR)

Court-accepted methodology for using machine learning to prioritize document review. Key defensibility requirements:
- Transparent methodology documentation
- Quality control with measurable error rates
- Statistical validation (recall estimation, elusion testing)
- Complete audit trail

### Privilege

Attorney-client privilege protects confidential communications between attorneys and clients for the purpose of obtaining legal advice. Work product doctrine protects materials prepared in anticipation of litigation. Both can be waived by disclosure to third parties.

### Bates Numbering

Sequential numbering system (e.g., PROD0000001) used to uniquely identify each page in a document production. Essential for referencing documents in depositions, motions, and trial.

### Load Files

Structured metadata files delivered alongside document images in a production:
- **Concordance DAT**: Delimited text format (thorn character separator)
- **EDRM XML**: XML format following the EDRM standard schema
- **Relativity LDAC**: Format specific to the Relativity review platform

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
