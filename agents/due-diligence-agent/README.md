# M&A Due Diligence Agent

![Python 3.13](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-Proprietary-red)

## Overview

AI-powered due diligence document analysis platform for **Legal/M&A** transactions. Ingests virtual data room documents, extracts legal clauses, detects red flags across 12 risk categories using RAG with hybrid search (pgvector + OpenSearch), cross-references findings across document types, and produces structured reports with auditable citation chains traceable to exact page and quote.

**Consulting firm archetype**: Big-4 Transaction Advisory / Corporate M&A practice running buy-side due diligence across asset purchases, stock purchases, mergers, carve-outs, LBOs, and joint ventures.

---

## Architecture Diagram

```
 +------------------+       +-------------------+       +--------------------+
 |  React UI        | ----> |  FastAPI (Python)  | ----> |  Amazon Bedrock    |
 |  :3000           |       |  Deal Isolation    |       |  Claude Converse   |
 +------------------+       +--------+----------+       |  Titan Embed v2    |
                                     |                  +--------------------+
                        +------------+------------+
                        |            |            |
                   +----v---+  +----v-------+  +-v---------+
                   |Postgres|  | OpenSearch  |  |    S3     |
                   |pgvector|  | BM25 Legal  |  | Per-deal  |
                   | HNSW   |  | Analyzer    |  | KMS keys  |
                   +--------+  +-------------+  +----------+
                        |
                   +----v---------+      +-------------------+
                   | Redis Cache  |      | MCP Server (TS)   |
                   +--------------+      | :3001 (7 tools)   |
                                         +-------------------+
```

**Ingestion Pipeline**:
```
Virtual Data Room (Datasite/Intralinks)
        |
   PDF/DOCX parsing -> Semantic + fixed chunking -> Titan Embed v2
        |
   pgvector (cosine similarity, HNSW) + OpenSearch (BM25, legal analyzer)
        |
   Clause Extraction -> Red Flag Detection -> Cross-Reference Checks
        |
   Attorney Review (draft -> in_review -> approved -> final)
        |
   Report Generator (executive summary, risk dashboard, financial impact)
```

---

## AI Concepts Used

| Concept | Where in Code | Description |
|---------|---------------|-------------|
| RAG (Retrieval-Augmented Generation) | `pipeline/embeddings.py` | Hybrid vector + keyword search feeds context to Claude for analysis |
| Hybrid search with RRF | `pipeline/embeddings.py` | Reciprocal Rank Fusion combining pgvector cosine (60%) + OpenSearch BM25 (40%) |
| Semantic chunking | `pipeline/ingestion.py` | PDF/DOCX parsed into semantic + fixed-size chunks for embedding |
| Vector embeddings | `pipeline/embeddings.py` | Amazon Titan Embed v2 (1024-dim) with HNSW index in pgvector |
| Legal clause extraction | `pipeline/extraction.py` | LLM-powered structured extraction of clause types, parties, obligations, dates |
| Red flag detection | `analysis/red_flags.py` | 12-category risk scanning with severity classification and citation chains |
| Cross-document correlation | `analysis/cross_reference.py` | 5 standard checks: contract vs. financial, litigation vs. reserves, IP schedule vs. assignments, etc. |
| Attorney review workflow | `review/workflow.py` | State machine: draft -> in_review -> approved -> final (with revision/rejection branches) |
| Deal-type specialization | `agent/system_prompt.py` | Tailored prompts for 6 deal types: asset purchase, stock purchase, merger, carve-out, LBO, JV |
| Per-deal data isolation | `auth/deal_isolation.py` | Each deal gets its own KMS key, S3 prefix, pgvector namespace, and OpenSearch index |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.13, FastAPI, SQLAlchemy (async), Pydantic v2, structlog |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| LLM | Amazon Bedrock Converse API (Claude Sonnet) |
| Embeddings | Amazon Bedrock Titan Embed v2 (1024-dim) |
| Vector DB | PostgreSQL + pgvector (HNSW index, cosine similarity) |
| Search Engine | OpenSearch (BM25 with legal synonym expansion) |
| MCP Server | TypeScript, Express 5, `@modelcontextprotocol/sdk` |
| Object Storage | AWS S3 (per-deal KMS encryption) |
| Cache | Redis |
| Infrastructure | Terraform (VPC, ECS Fargate, RDS, OpenSearch Service, S3, SQS, KMS) |

---

## Project Structure

```
due-diligence-agent/
  main.py                          # FastAPI app with all endpoints
  config.py                        # Pydantic-settings configuration
  requirements.txt                 # Python dependencies
  requirements-test.txt            # Test dependencies
  pyproject.toml                   # Project metadata
  .env.example                     # Environment variable template
  models/
    schemas.py                     # SQLAlchemy ORM + Pydantic schemas
  auth/
    deal_isolation.py              # Per-deal isolation, JWT auth, time-bound access
  pipeline/
    ingestion.py                   # PDF/DOCX parsing, semantic + fixed chunking
    embeddings.py                  # Titan Embed v2 + HNSW index + hybrid search (RRF)
    extraction.py                  # LLM-powered legal clause extraction
  analysis/
    red_flags.py                   # 12-category red flag detection engine
    cross_reference.py             # Cross-document consistency checks
  review/
    workflow.py                    # Attorney review state machine
    versioning.py                  # Finding version history and diffs
  reports/
    generator.py                   # Report generation (JSON + markdown)
  agent/
    system_prompt.py               # Deal-type-specific agent persona
    tools.py                       # 7 Bedrock Converse tool definitions
    orchestrator.py                # Pipeline orchestrator + agent conversation
  mcp-server/
    package.json
    tsconfig.json
    src/
      server.ts                    # MCP server with 7 deal-scoped tools
      auth.ts                      # JWT validation + deal access verification
      tools/index.ts               # Tool schema definitions
  deploy/
    Dockerfile                     # Multi-stage Python build
    docker-compose.yml             # Local dev stack (Postgres, OpenSearch, MinIO, Redis)
    init-db.sql                    # pgvector extension setup
    terraform/
      main.tf                      # AWS infra (VPC, ECS, RDS, OpenSearch, S3, SQS, KMS)
      variables.tf
      outputs.tf
  ui/
    package.json
    vite.config.ts
    src/
      components/
        Dashboard.tsx              # Deal room overview with risk heatmap
        DocumentUpload.tsx         # Upload documents to deal room
        DocumentSearch.tsx         # Hybrid vector + keyword search interface
        FindingsList.tsx           # Filterable findings list by category/severity
        FindingDetail.tsx          # Single finding with citations, version history
        RedFlagSummary.tsx         # Red flag dashboard by category
        CrossReference.tsx         # Cross-document consistency check results
        ReviewWorkflow.tsx         # Attorney review state machine UI
        StatusBadge.tsx            # Reusable status indicator
        Layout.tsx                 # App layout with navigation
  tests/
    conftest.py                    # Shared fixtures
    test_api_routes.py             # All 13 API endpoints
    test_tools.py                  # 7 agent tool definitions
    test_orchestrator.py           # Pipeline + agent conversation tests
    test_red_flags.py              # Red flag detection (12 categories)
    test_cross_reference.py        # Cross-document correlation tests
    test_deal_isolation.py         # Per-deal isolation + access control
    test_embeddings.py             # Hybrid search + RRF scoring
    test_ingestion.py              # Document parsing + chunking
    test_schemas.py                # ORM + Pydantic model validation
    test_integration.py            # End-to-end deal analysis workflow
```

---

## Quick Start

### Prerequisites

- Python 3.13+
- Node.js 20+
- Docker and Docker Compose
- AWS credentials (for Bedrock access)

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env with your AWS credentials, OpenSearch, and JWT secret
```

### 2. Start infrastructure services

```bash
cd deploy
docker-compose up -d
```

### 3. Install Python dependencies and run API

```bash
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 4. (Optional) Start the MCP server

```bash
cd mcp-server
npm install
npm run build
MCP_AUTH_TOKEN=<token> MCP_DEAL_ROOM_ID=<id> npm start
```

### 5. Access the application

| Service | URL |
|---------|-----|
| React UI | http://localhost:3000 |
| API (FastAPI) | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |
| MCP Server | http://localhost:3001 |
| OpenSearch Dashboard | http://localhost:5601 |
| MinIO Console (local S3) | http://localhost:9001 |

---

## API Reference

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/api/v1/deals` | Create a new deal room with isolated resources | JWT |
| `GET` | `/api/v1/deals/{id}` | Get deal room details (doc count, finding count) | JWT |
| `POST` | `/api/v1/deals/{id}/documents` | Upload a document to a deal room | JWT |
| `GET` | `/api/v1/deals/{id}/documents` | List documents (filter by type, status) | JWT |
| `POST` | `/api/v1/deals/{id}/analyze` | Run full analysis pipeline (extract, red flags, cross-ref) | JWT |
| `POST` | `/api/v1/deals/{id}/chat` | Interactive chat with the diligence agent | JWT |
| `GET` | `/api/v1/deals/{id}/findings` | List findings (filter by category, severity, status) | JWT |
| `POST` | `/api/v1/deals/{id}/findings` | Create a finding manually | JWT |
| `PUT` | `/api/v1/deals/{id}/findings/{fid}` | Update a finding (creates version snapshot) | JWT |
| `POST` | `/api/v1/deals/{id}/findings/{fid}/review` | Submit review action (approve, revise, reject, finalize) | JWT |
| `GET` | `/api/v1/deals/{id}/findings/{fid}/history` | Version and review history | JWT |
| `GET` | `/api/v1/deals/{id}/report` | Generate report (JSON or markdown format) | JWT |
| `GET` | `/health` | Health check | Public |

---

## Agent Tools

The agent has 7 tools available during analysis:

| Tool | Description | Key Parameters |
|------|-------------|----------------|
| `search_documents` | Hybrid vector + keyword search across deal documents | `query` (required), `doc_type`, `document_ids`, `top_k` |
| `extract_clauses` | Extract structured legal clause data with citations | `query` (required), `clause_types`, `document_ids` |
| `detect_red_flags` | Scan for red flags across 12 risk categories | `categories`, `document_ids` |
| `cross_reference_findings` | Cross-document consistency checks (5 standard checks) | `check_names` |
| `get_deal_summary` | Deal room statistics: doc counts, finding counts, status | (none) |
| `create_finding` | Create a new draft finding with citations | `title`, `description`, `category`, `severity`, `citations` |
| `update_finding_status` | Update finding content or submit for attorney review | `finding_id`, `change_reason`, `submit_for_review` |

### 12 Red Flag Categories

| # | Category | What It Detects |
|---|----------|-----------------|
| 1 | `change_of_control` | Provisions triggered by ownership changes |
| 2 | `mac_clause` | Material adverse change clauses and carve-outs |
| 3 | `ip_assignment_gap` | Intellectual property not properly assigned |
| 4 | `consent_requirement` | Third-party consents needed for the transaction |
| 5 | `litigation_contingency` | Pending or threatened litigation |
| 6 | `environmental_liability` | Environmental remediation obligations |
| 7 | `tax_exposure` | Tax positions, audits, or contingencies |
| 8 | `employment_obligation` | Change-of-control severance, retention agreements |
| 9 | `data_privacy` | GDPR/CCPA compliance gaps, data processing agreements |
| 10 | `anti_corruption` | FCPA/UK Bribery Act exposure |
| 11 | `insurance_gap` | Inadequate or expiring insurance coverage |
| 12 | `guarantee_indemnity` | Guarantees, indemnities, and their caps/baskets |

---

## MCP Server

The TypeScript MCP server exposes 7 deal-scoped tools. All tool calls are authenticated via JWT and scoped to a specific deal room.

### Connect from Claude Desktop

```json
{
  "mcpServers": {
    "due-diligence": {
      "command": "node",
      "args": ["mcp-server/dist/server.js"],
      "env": {
        "API_BASE_URL": "http://localhost:8000",
        "MCP_AUTH_TOKEN": "your-jwt-token",
        "MCP_DEAL_ROOM_ID": "deal-room-uuid"
      }
    }
  }
}
```

---

## React UI

| Component | Description |
|-----------|-------------|
| `Dashboard.tsx` | Deal room overview with risk heatmap and document processing status |
| `DocumentUpload.tsx` | Upload documents to the deal room with progress tracking |
| `DocumentSearch.tsx` | Hybrid vector + keyword search with result highlighting |
| `FindingsList.tsx` | Filterable findings list by category, severity, and review status |
| `FindingDetail.tsx` | Single finding with citations (page + exact quote), version history, and review actions |
| `RedFlagSummary.tsx` | Red flag dashboard showing counts by category with severity distribution |
| `CrossReference.tsx` | Cross-document consistency check results (5 check types) |
| `ReviewWorkflow.tsx` | Attorney review state machine UI (submit, approve, revise, reject, finalize) |
| `StatusBadge.tsx` | Reusable status indicator component |
| `Layout.tsx` | App layout with deal room navigation |

---

## Testing

```bash
# Install test dependencies
pip install -r requirements-test.txt

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=. --cov-report=term-missing
```

| Test File | Coverage |
|-----------|----------|
| `test_api_routes.py` | All 13 API endpoints with deal isolation |
| `test_tools.py` | 7 agent tool definitions |
| `test_orchestrator.py` | Pipeline + agent conversation tests |
| `test_red_flags.py` | Red flag detection across 12 categories |
| `test_cross_reference.py` | Cross-document correlation (5 check types) |
| `test_deal_isolation.py` | Per-deal isolation, JWT auth, access control, time-bound access |
| `test_embeddings.py` | Hybrid search, RRF scoring, HNSW index |
| `test_ingestion.py` | PDF/DOCX parsing, semantic + fixed chunking |
| `test_schemas.py` | ORM + Pydantic model validation |
| `test_integration.py` | End-to-end deal analysis workflow |

**Total**: 10 test files. Bedrock, OpenSearch, and S3 are mocked.

---

## Environment Variables

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `ENVIRONMENT` | `development` | No | Runtime environment |
| `DEBUG` | `true` | No | Enable debug mode |
| `LOG_LEVEL` | `INFO` | No | Logging level |
| `DATABASE_URL` | `postgresql+asyncpg://diligence:diligence@localhost:5432/diligence` | Yes | PostgreSQL + pgvector connection |
| `AWS_REGION` | `us-east-1` | Yes | AWS region |
| `AWS_ACCESS_KEY_ID` | -- | Yes | AWS access key |
| `AWS_SECRET_ACCESS_KEY` | -- | Yes | AWS secret key |
| `BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514-v1:0` | Yes | Bedrock analysis model |
| `BEDROCK_EMBEDDING_MODEL_ID` | `amazon.titan-embed-text-v2:0` | Yes | Bedrock embedding model |
| `S3_BUCKET` | `mna-diligence-docs` | Yes | S3 bucket for documents |
| `S3_ENDPOINT_URL` | `http://localhost:9000` | No | MinIO endpoint for local dev |
| `OPENSEARCH_HOST` | `localhost` | Yes | OpenSearch host |
| `OPENSEARCH_PORT` | `9200` | Yes | OpenSearch port |
| `OPENSEARCH_USE_SSL` | `false` | No | Enable SSL for OpenSearch |
| `REDIS_URL` | `redis://localhost:6379/0` | Yes | Redis connection |
| `JWT_SECRET` | `deal-platform-jwt-secret-replace-in-production` | Yes | JWT signing secret |
| `JWT_ALGORITHM` | `HS256` | No | JWT algorithm |
| `MCP_AUTH_TOKEN` | -- | Yes | MCP server auth token |
| `MCP_DEAL_ROOM_ID` | -- | Yes (MCP) | Deal room ID for MCP scope |
| `API_BASE_URL` | `http://localhost:8000` | No | Backend URL for MCP server |

---

## Deployment

### AWS (Terraform)

```bash
cd deploy/terraform
terraform init
terraform plan -var="certificate_arn=arn:aws:acm:..."
terraform apply
```

**Infrastructure created**:
- VPC with public + private subnets
- ECS Fargate cluster (API + MCP containers)
- RDS PostgreSQL with pgvector extension
- Amazon OpenSearch Service (BM25 with legal analyzer)
- S3 bucket with per-deal KMS key encryption
- SQS queue for document processing pipeline
- KMS keys (per-deal customer-managed)
- Application Load Balancer with HTTPS
- IAM roles with Bedrock and KMS access

### Production checklist

- [ ] Replace all default secrets (`JWT_SECRET`, API tokens)
- [ ] Configure per-deal KMS keys for S3 encryption
- [ ] Enable OpenSearch fine-grained access control
- [ ] Set up RDS automated backups
- [ ] Configure S3 lifecycle policies for deal document retention
- [ ] Enable CloudTrail for document access auditing
- [ ] Restrict CORS origins to your deal platform domain
- [ ] Configure SQS dead-letter queue for failed document processing
- [ ] Set up time-bound deal room access with automatic revocation

---

## Enterprise Patterns

| Pattern | Implementation |
|---------|---------------|
| **Per-deal data isolation** | Every deal room gets its own KMS key, S3 prefix, pgvector namespace (via `deal_room_id` filter), and OpenSearch index. Access is time-bound and revoked when the deal closes. |
| **Hybrid search (RAG)** | Combines pgvector cosine similarity (semantic, 60%) with OpenSearch BM25 (keyword, 40%) using Reciprocal Rank Fusion. Legal synonym expansion in OpenSearch. |
| **Citation chain** | Every finding traces: `finding -> document -> page -> paragraph -> exact_quote -> chunk_id`. Attorneys verify every claim against the original document. |
| **Attorney review workflow** | State machine: `draft -> in_review -> approved -> final` with `needs_revision` and `rejected` branches. Every transition creates a version snapshot. |
| **Version history** | Every finding update creates a version snapshot with diff tracking. Full audit trail of who changed what and why. |
| **Cross-document correlation** | 5 standard checks: contract vs. financial, litigation vs. reserves, IP schedule vs. assignments, insurance vs. risks, employment vs. disclosures. |
| **Deal-type specialization** | Tailored agent prompts for 6 deal types: asset purchase, stock purchase, merger, carve-out, leveraged buyout, joint venture. |
| **Encrypted document storage** | S3 with per-deal customer-managed KMS keys. Documents encrypted at rest and in transit. |

## Model provider

This agent talks to the model through [`model_gateway.py`](model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply. Embeddings still use Amazon Titan on Bedrock, so document search needs AWS credentials even when chat runs elsewhere. Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
