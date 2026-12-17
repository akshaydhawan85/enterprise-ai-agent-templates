# Regulatory Change Impact Agent

![Python 3.13](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-Proprietary-red)

## Overview

AI-powered agent for **Financial Services** firms that monitors regulatory changes from global authorities (SEC, FCA, MAS, APRA), assesses impact on products and operations, routes compliance actions with auditable citation chains, and enforces maker-checker (four-eyes) approval workflows.

**Consulting firm archetype**: Big-4 Risk & Compliance advisory practice helping banks and asset managers respond to regulatory change across multiple jurisdictions.

---

## Architecture Diagram

```
 +--------------+       +-----------------+       +------------------+
 |  React UI    | ----> |  FastAPI (Py)   | ----> |  Amazon Bedrock  |
 |  :3000       |       |  :8000          |       |  Claude Converse |
 +--------------+       +--------+--------+       +--------+---------+
                                 |                          |
                    +------------+------------+    +--------v---------+
                    |            |            |    |  Agent Loop      |
               +----v---+  +----v---+  +-----v-+  |  6 tools,        |
               |Postgres|  | Redis  |  |  S3   |  |  up to 6 rounds  |
               |  Audit |  | Cache  |  | Docs  |  +------------------+
               +--------+  +--------+  +-------+
                                 |
                    +------------v------------+
                    |  MCP Server (TS) :3001  |
                    |  Streamable HTTP        |
                    |  Express 5              |
                    +-------------------------+
                                 |
                    +------------v------------+
                    |  Claude Desktop / IDE   |
                    |  MCP Clients            |
                    +-------------------------+
```

---

## AI Concepts Used

| Concept | Where in Code | Description |
|---------|---------------|-------------|
| Tool-calling agent loop | `agent/orchestrator.py` | Bedrock Converse API with up to 6 rounds of tool use and streaming |
| Structured tool definitions | `agent/tools.py` | 6 tools in `toolSpec` JSON Schema format for Bedrock |
| System prompt engineering | `agent/system_prompt.py` | Multi-jurisdiction regulatory analyst persona with citation discipline |
| Hash-chained audit trail | `auth/audit_trail.py` | SHA-256 chain where each entry hashes the previous, enabling tamper detection |
| Four-eyes approval | `auth/four_eyes.py` | Maker-checker state machine preventing self-approval of high-impact assessments |
| Background async analysis | `main.py` | `asyncio.create_task` for non-blocking agent runs with Redis status tracking |
| Model Context Protocol | `mcp-server/src/server.ts` | Streamable HTTP MCP server exposing agent tools to Claude Desktop |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.13, FastAPI, SQLAlchemy (async), Pydantic v2, uvicorn |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| LLM | Amazon Bedrock Converse API (Claude Sonnet) |
| MCP Server | TypeScript, Express 5, `@modelcontextprotocol/sdk` |
| Database | PostgreSQL (async via `asyncpg`) |
| Cache | Redis (via `redis.asyncio`) |
| Object Storage | AWS S3 (encrypted, versioned) |
| Infrastructure | Terraform (VPC, ECS Fargate, RDS, ElastiCache, S3, ALB) |

---

## Project Structure

```
regulatory-change-agent/
  main.py                          # FastAPI application, endpoints, lifespan, background analysis
  config.py                        # Pydantic-settings configuration from environment
  requirements.txt                 # Python dependencies
  requirements-test.txt            # Test dependencies (pytest, httpx, etc.)
  pyproject.toml                   # Project metadata and tool config
  Dockerfile                       # Multi-stage Python container build
  docker-compose.yml               # Full local dev stack (API, Postgres, Redis, MCP)
  init.sql                         # Database schema initialization
  .env.example                     # Environment variable template
  agent/
    orchestrator.py                # Bedrock Converse streaming loop (up to 6 rounds)
    tools.py                       # 6 tools in Bedrock toolSpec format + execution handlers
    system_prompt.py               # Multi-jurisdiction regulatory analyst persona
    __init__.py
  auth/
    audit_trail.py                 # SHA-256 hash-chained audit log with tamper detection
    four_eyes.py                   # Maker-checker approval workflow
    __init__.py
  integrations/
    regulatory_feed.py             # SEC EDGAR EFTS + FCA register API clients
    compliance_db.py               # SQLAlchemy async ORM models + CRUD operations
    __init__.py
  models/
    schemas.py                     # Pydantic request/response models
  mcp-server/
    package.json                   # Node.js dependencies
    tsconfig.json                  # TypeScript configuration
    src/
      server.ts                    # Streamable HTTP MCP server (Express 5)
      auth.ts                      # Bearer token authentication
      tools/index.ts               # Tool definitions (Zod schemas)
      __tests__/server.test.ts     # MCP server tests
  ui/
    package.json                   # React app dependencies
    vite.config.ts                 # Vite bundler configuration
    tsconfig.json                  # TypeScript configuration
    tailwind.config.js             # Tailwind CSS configuration
    src/
      components/
        Dashboard.tsx              # Main dashboard with KPI cards
        AnalyzeForm.tsx            # Submit regulation for analysis
        AssessmentList.tsx         # Paginated assessment list
        AssessmentDetail.tsx       # Single assessment with reasoning chain
        ReviewQueue.tsx            # Four-eyes pending review queue
        RegulationSearch.tsx       # Multi-filter regulation search
        AuditTrail.tsx             # Hash-chain audit log viewer
        StatusBadge.tsx            # Status indicator component
        Layout.tsx                 # App layout with navigation
  terraform/
    main.tf                        # AWS VPC, ECS Fargate, RDS, ElastiCache, S3, ALB, IAM
    variables.tf                   # Terraform input variables
    outputs.tf                     # Terraform outputs
  tests/
    conftest.py                    # Shared fixtures (async DB, mock Bedrock, etc.)
    test_api_routes.py             # Endpoint integration tests
    test_tools.py                  # Agent tool unit tests
    test_orchestrator.py           # Agent loop tests
    test_audit_trail.py            # Hash-chain integrity tests
    test_four_eyes.py              # Approval workflow tests
    test_regulatory_feed.py        # External API client tests
    test_schemas.py                # Pydantic model validation tests
    test_integration.py            # End-to-end integration tests
```

---

## Quick Start

### Prerequisites

- Docker and Docker Compose
- AWS credentials configured (for Bedrock access)
- Node.js 20+ (for MCP server local dev)

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env with your AWS credentials and SEC EDGAR user-agent
```

### 2. Start all services

```bash
docker-compose up --build
```

### 3. Access the application

| Service | URL |
|---------|-----|
| React UI | http://localhost:3000 |
| API (FastAPI) | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |
| MCP Server | http://localhost:3001 |

### 4. Local development (without Docker)

```bash
# Python API
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py

# MCP Server (separate terminal)
cd mcp-server && npm install && npm run dev

# React UI (separate terminal)
cd ui && npm install && npm run dev
```

---

## API Reference

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/analyze` | Submit a regulation for automated impact analysis | API Key |
| `GET` | `/assessments` | List all impact assessments (paginated) | API Key |
| `GET` | `/assessments/{id}` | Get a single assessment by ID | API Key |
| `POST` | `/assessments/{id}/approve` | Approve an assessment (four-eyes) | API Key |
| `GET` | `/regulations/search` | Search regulations by jurisdiction/authority/topic/date | API Key |
| `GET` | `/health` | Health check (database + Redis status) | Public |
| `GET` | `/audit/{entity_type}/{entity_id}` | Get audit trail for an entity | API Key |
| `POST` | `/audit/verify` | Verify audit hash chain integrity | API Key |
| `GET` | `/reviews/pending` | List assessments pending four-eyes review | API Key |

### Example: Submit analysis

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "title": "SEC Climate Disclosure Rule S7-10-22",
    "jurisdiction": "US",
    "authority": "SEC",
    "regulation_url": "https://www.sec.gov/rules/final/2024/33-11275.pdf",
    "focus_areas": ["Asset Management", "Commercial Lending"],
    "user": "analyst.jones"
  }'
```

---

## Agent Tools

The agent has 6 tools available during the Bedrock Converse analysis loop:

| Tool | Description | Key Parameters |
|------|-------------|----------------|
| `search_regulations` | Search regulatory databases by jurisdiction, topic, date range, authority | `query` (required), `jurisdiction`, `authority`, `date_from`, `date_to` |
| `assess_impact` | Score impact (1-5) on a business area with structured reasoning chain | `regulation_id`, `business_area`, `impact_score`, `reasoning_chain`, `analyst` |
| `get_product_exposure` | Find affected products/business lines for a regulatory topic | `topic` (required), `jurisdiction` |
| `create_action_item` | Create compliance task with owner, deadline, and priority | `assessment_id`, `description`, `owner`, `deadline`, `priority` |
| `get_compliance_status` | Dashboard of pending compliance actions grouped by jurisdiction | (no parameters) |
| `get_regulatory_timeline` | Upcoming effective dates and compliance deadlines | `days_ahead` (default 180) |

---

## MCP Server

The TypeScript MCP server exposes the same 6 tools via Streamable HTTP (port 3001) for use by Claude Desktop or any MCP-compatible client.

### Connect from Claude Desktop

Add to your Claude Desktop MCP configuration:

```json
{
  "mcpServers": {
    "regulatory-change": {
      "command": "node",
      "args": ["mcp-server/dist/server.js"],
      "env": {
        "BACKEND_URL": "http://localhost:8000",
        "BACKEND_API_TOKEN": "your-api-token",
        "MCP_BEARER_TOKEN": "your-mcp-token"
      }
    }
  }
}
```

---

## React UI

| Component | Description |
|-----------|-------------|
| `Dashboard.tsx` | Main view with KPI cards (open assessments, critical items, overdue actions) |
| `AnalyzeForm.tsx` | Form to submit a new regulation for AI-powered impact analysis |
| `AssessmentList.tsx` | Paginated list of all assessments with status filters |
| `AssessmentDetail.tsx` | Single assessment view with reasoning chain, citations, and action items |
| `ReviewQueue.tsx` | Four-eyes approval queue showing pending reviews |
| `RegulationSearch.tsx` | Multi-filter regulation search (jurisdiction, authority, topic, date) |
| `AuditTrail.tsx` | Hash-chain audit log viewer with tamper verification |
| `StatusBadge.tsx` | Reusable status indicator component |
| `Layout.tsx` | Application layout with sidebar navigation |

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
| `test_api_routes.py` | All 9 API endpoints |
| `test_tools.py` | All 6 agent tool handlers |
| `test_orchestrator.py` | Bedrock Converse loop (mocked Bedrock client) |
| `test_audit_trail.py` | Hash-chain creation, verification, tamper detection |
| `test_four_eyes.py` | Maker-checker state transitions, self-approval prevention |
| `test_regulatory_feed.py` | SEC EDGAR + FCA register API clients (mocked HTTP) |
| `test_schemas.py` | Pydantic model validation |
| `test_integration.py` | End-to-end workflow tests |

**Total**: 8 test files. Bedrock and external APIs are mocked.

---

## Environment Variables

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `AWS_REGION` | `us-east-1` | Yes | AWS region for Bedrock and S3 |
| `BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514` | Yes | Bedrock model identifier |
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/regchange` | Yes | Async PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379/0` | Yes | Redis connection URL |
| `S3_BUCKET` | `regulatory-change-agent-docs` | Yes | S3 bucket for document storage |
| `SEC_EDGAR_USER_AGENT` | -- | Yes | SEC EDGAR requires `"CompanyName email@company.com"` |
| `API_SECRET_KEY` | -- | Yes | Secret for API token signing |
| `MCP_BEARER_TOKEN` | -- | Yes | Bearer token for MCP server auth |
| `HOST` | `0.0.0.0` | No | Server bind host |
| `PORT` | `8000` | No | Server bind port |
| `LOG_LEVEL` | `INFO` | No | Logging level |
| `MCP_PORT` | `3001` | No | MCP server port |
| `BACKEND_URL` | `http://localhost:8000` | No | Backend URL for MCP server |
| `BACKEND_API_TOKEN` | -- | Yes | API token for MCP-to-backend auth |

---

## Deployment

### AWS (Terraform)

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your values

terraform init
terraform plan
terraform apply
```

**Infrastructure created**:
- VPC with 2 AZs, public + private subnets
- ECS Fargate cluster (API + MCP containers)
- RDS PostgreSQL (Multi-AZ)
- ElastiCache Redis cluster
- S3 bucket (SSE-S3 encryption, versioning enabled)
- Application Load Balancer with HTTPS
- CloudWatch log group
- IAM roles with Bedrock `InvokeModel` access

### Production checklist

- [ ] Replace all default secrets in `.env`
- [ ] Enable RDS Multi-AZ and automated backups
- [ ] Configure ALB with ACM certificate for HTTPS
- [ ] Restrict CORS origins to your domain
- [ ] Enable CloudTrail for API auditing
- [ ] Set up CloudWatch alarms for error rates and latency
- [ ] Configure S3 lifecycle policies for regulatory document retention

---

## Enterprise Patterns

| Pattern | Implementation |
|---------|---------------|
| **Hash-chained audit trail** | Every action produces a SHA-256 hash incorporating the previous entry. Tamper detection via `POST /audit/verify` validates the entire chain. |
| **Four-eyes approval** | Maker-checker workflow: creators cannot approve their own assessments. High-impact (score >= 4) requires senior reviewer. |
| **Citation discipline** | Agent system prompt enforces citing specific regulation sections and flagging uncertainty explicitly. |
| **Background processing** | Long-running agent analyses run as `asyncio.Task` with Redis status tracking, preventing request timeouts. |
| **Graceful degradation** | Redis unavailability falls back to no-cache mode. External API failures return cached or partial results. |
| **Structured reasoning** | Impact assessments include ordered reasoning chains with per-step evidence and confidence scores. |
| **Multi-jurisdiction** | Supports US, UK, EU, SG, AU, HK jurisdictions with authority-specific regulatory feeds (SEC EDGAR, FCA Register). |
| **Encrypted storage** | S3 bucket uses server-side encryption and versioning for all regulatory documents. |

## Model provider

This agent talks to the model through [`model_gateway.py`](model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
