# Tax Compliance & Filing Agent

![Python 3.13](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-Proprietary-red)

## Overview

AI-powered tax compliance research, document gathering, return preparation support, and multi-jurisdiction filing coordination agent for **Accounting** firms. Features 8 agent tools, a multi-jurisdiction rules engine, OECD transfer pricing analysis, a tax treaty network (11 bilateral treaties), XBRL/iXBRL generation, four-eyes approval workflows, and cryptographic evidence chains.

**Consulting firm archetype**: Big-4 Tax practice helping multinational corporations manage corporate tax compliance, transfer pricing documentation, and multi-jurisdiction filing obligations.

---

## Architecture Diagram

```
 +---------------+       +-------------------+       +--------------------+
 |  React UI     | ----> |  FastAPI (Python)  | ----> |  Amazon Bedrock    |
 |  :3000        |       |  :8000            |       |  Claude Converse   |
 +---------------+       +--------+----------+       +--------+-----------+
                                  |                           |
                     +------------+------------+     +--------v-----------+
                     |            |            |     |  Agent Loop         |
                +----v---+  +----v---+  +-----v-+   |  8 tools            |
                |Postgres|  | Redis  |  |  S3   |   +--------------------+
                | Audit  |  | Cache  |  | Evid. |
                +--------+  +--------+  +-------+
                     |
          +----------+----------+-----------+
          |          |          |           |
     +----v----+ +--v------+ +-v--------+ +v--------+
     |  Rules  | |Transfer | |  Treaty  | |  XBRL   |
     |  Engine | |Pricing  | | Network  | | Gen     |
     +---------+ +---------+ +----------+ +---------+

 +-------------------+
 | MCP Server (TS)   |
 | :3001             |
 | Engagement-scoped |
 +-------------------+
```

---

## AI Concepts Used

| Concept | Where in Code | Description |
|---------|---------------|-------------|
| Tool-calling agent loop | `agent/orchestrator.py` | Bedrock Converse API with 8 tax-specific tools |
| Rules engine | `rules/engine.py` | Multi-jurisdiction tax rates, filing requirements, and calculation engine |
| Transfer pricing | `rules/transfer_pricing.py` | OECD methods (CUP, cost-plus, TNMM, profit split, RPM) with benchmarking |
| Treaty network | `rules/treaty_network.py` | 11 bilateral treaties with WHT rates, PE definitions, tiebreaker rules |
| XBRL generation | `xbrl/` | US GAAP XBRL and UK iXBRL (CT600) output |
| Four-eyes approval | `approval/four_eyes.py` | State machine with materiality-based reviewer routing |
| Evidence chain | `evidence/chain.py` | Cryptographic integrity verification of evidence documents |
| Filing calendar | `filing_calendar/deadlines.py` | Deadline tracking with extension options and alert status |
| Workpaper generation | `evidence/workpaper.py` | Structured workpapers (Purpose, Facts, Analysis, Conclusion, Citations) |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.13, FastAPI, SQLAlchemy (async), Pydantic v2, uvicorn |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| LLM | Amazon Bedrock Converse API (Claude Sonnet) |
| MCP Server | TypeScript, Express 5, `@modelcontextprotocol/sdk` |
| Database | PostgreSQL (async via `asyncpg`) |
| Cache | Redis |
| Object Storage | AWS S3 (evidence document storage) |
| Tax Rules | Custom rules engine (multi-jurisdiction) |
| XBRL | US GAAP XBRL + UK iXBRL (CT600) |
| Infrastructure | Terraform (multi-region: us-east-1 + eu-west-1) |

---

## Project Structure

```
tax-compliance-agent/
  main.py                          # FastAPI app with all endpoints
  config.py                        # Pydantic-settings configuration
  requirements.txt                 # Python dependencies
  requirements-test.txt            # Test dependencies
  pyproject.toml                   # Project metadata
  Dockerfile                       # Python container build
  Dockerfile.mcp                   # MCP server container build
  docker-compose.yml               # Full local dev stack
  .env.example                     # Environment variable template
  agent/
    orchestrator.py                # Bedrock Converse agent loop
    system_prompt.py               # Tax specialist persona
    tools.py                       # 8 tools in Bedrock toolSpec format + ToolExecutor
  rules/
    engine.py                      # Multi-jurisdiction tax rules (US Fed, 5 states, UK, DE, SG)
    transfer_pricing.py            # OECD transfer pricing methods + benchmarking
    treaty_network.py              # 11 bilateral tax treaties (WHT, PE, tiebreaker)
  approval/
    four_eyes.py                   # Maker-checker state machine with materiality routing
  evidence/
    chain.py                       # Cryptographic evidence chain verification
    workpaper.py                   # Structured workpaper generator
  filing_calendar/
    deadlines.py                   # Filing deadline tracker with extension options
  integrations/
    document_store.py              # S3-backed evidence document storage
    erp_client.py                  # ERP integration for trial balances and GL data
  xbrl/
    generator.py                   # US GAAP XBRL output
    ixbrl_uk.py                    # UK iXBRL CT600 output
  models/
    schemas.py                     # SQLAlchemy ORM + Pydantic schemas
  mcp-server/
    package.json
    tsconfig.json
    src/
      server.ts                    # MCP server (engagement-scoped tools)
      auth.ts                      # JWT validation + engagement access
      tools/index.ts               # Tool definitions
  ui/
    package.json
    vite.config.ts
    src/
      components/
        Dashboard.tsx              # Tax compliance overview with filing status
        TaxResearch.tsx            # AI-powered tax research query form
        PositionList.tsx           # Tax position list with status filters
        PositionDetail.tsx         # Single position with evidence chain
        ApprovalQueue.tsx          # Four-eyes approval queue
        FilingCalendar.tsx         # Upcoming deadlines with extension status
        EvidenceChain.tsx          # Cryptographic evidence chain viewer
        TransferPricing.tsx        # Transfer pricing analysis interface
        TreatyNetwork.tsx          # Tax treaty lookup with WHT rates
        StatusBadge.tsx            # Reusable status indicator
        Layout.tsx                 # App layout with navigation
  terraform/
    main.tf                        # Multi-region AWS infrastructure
    variables.tf
    outputs.tf
  tests/
    conftest.py                    # Shared fixtures
    test_api_routes.py             # All 11 API endpoints
    test_tools.py                  # 8 agent tool handlers
    test_orchestrator.py           # Agent loop tests
    test_tax_engine.py             # Rules engine (multi-jurisdiction calculations)
    test_transfer_pricing.py       # OECD methods + arm's length analysis
    test_treaty_network.py         # 11 treaty lookups
    test_four_eyes.py              # Approval state machine + materiality routing
    test_evidence_chain.py         # Cryptographic chain integrity
    test_deadlines.py              # Filing calendar + extension logic
    test_xbrl.py                   # XBRL/iXBRL output generation
    test_schemas.py                # Model validation
    test_integration.py            # End-to-end tax research workflow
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
# Edit .env with your AWS credentials, database URL, and API keys
```

### 2. Start all services

```bash
docker compose up -d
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
| `GET` | `/health` | Health check (DB, Redis, Bedrock status) | Public |
| `POST` | `/research` | Submit tax research query to AI agent | API Key |
| `GET` | `/jurisdictions` | List all supported tax jurisdictions | API Key |
| `GET` | `/jurisdictions/{code}/requirements` | Filing requirements for a jurisdiction | API Key |
| `POST` | `/workpapers` | Create a new tax workpaper | API Key |
| `GET` | `/workpapers/{id}` | Get workpaper by ID | API Key |
| `POST` | `/workpapers/{id}/review` | Submit workpaper for four-eyes review | API Key |
| `POST` | `/workpapers/{id}/approve` | Approve or return workpaper (four-eyes decision) | API Key |
| `GET` | `/filing-calendar` | Upcoming filing deadlines | API Key |
| `POST` | `/evidence` | Upload evidence document (link to tax position) | API Key |
| `GET` | `/positions/{id}/evidence-chain` | Full evidence chain for a tax position | API Key |

### Example: Submit tax research

```bash
curl -X POST http://localhost:8000/research \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the GILTI implications for our Irish subsidiary?",
    "jurisdiction_codes": ["US-FED", "UK"],
    "engagement_id": "ENG-2026-001"
  }'
```

---

## Agent Tools

The agent has 8 tax-specific tools available during the Bedrock Converse loop:

| Tool | Description | Key Parameters |
|------|-------------|----------------|
| `research_tax_rule` | Search tax rules by jurisdiction, topic, and authority type | `jurisdiction_code`, `topic` (required), `authority_type` |
| `get_jurisdiction_requirements` | Get filing requirements, tax rates, and compliance rules | `jurisdiction_code` (required), `tax_type` |
| `gather_evidence` | Collect supporting documents from ERP or document store | `engagement_id`, `document_type` (required) |
| `calculate_tax_position` | Compute tax liability with full workpaper trail | `jurisdiction_code`, `tax_type`, `taxable_income` (required) |
| `check_transfer_pricing` | Analyze intercompany transaction for arm's length compliance (OECD) | `transaction_type`, `related_party_country`, `tested_party_country`, `transaction_amount` |
| `lookup_tax_treaty` | Look up treaty provisions (WHT rates, PE, tiebreaker, LOB) | `country_a`, `country_b` (required), `provision_type` |
| `create_workpaper` | Create structured workpaper (Purpose, Facts, Analysis, Conclusion, Citations) | `title`, `purpose`, `facts`, `analysis`, `conclusion`, `citations` |
| `get_filing_deadlines` | Get upcoming filing deadlines with extension options | `jurisdiction_code`, `engagement_id`, `days_ahead` |

---

## MCP Server

The TypeScript MCP server exposes all 8 tools, scoped to specific engagements via JWT authentication.

### Connect from Claude Desktop

```json
{
  "mcpServers": {
    "tax-compliance": {
      "command": "node",
      "args": ["mcp-server/dist/server.js"],
      "env": {
        "API_BASE_URL": "http://localhost:8000",
        "MCP_AUTH_TOKEN": "your-jwt-token"
      }
    }
  }
}
```

---

## React UI

| Component | Description |
|-----------|-------------|
| `Dashboard.tsx` | Tax compliance overview: active engagements, filing status, pending approvals |
| `TaxResearch.tsx` | AI-powered tax research query form with jurisdiction selection |
| `PositionList.tsx` | Tax positions with status filters (draft, prepared, submitted, approved, filed) |
| `PositionDetail.tsx` | Single position with evidence chain, workpaper, and approval history |
| `ApprovalQueue.tsx` | Four-eyes approval queue with materiality indicators |
| `FilingCalendar.tsx` | Upcoming deadlines with extension status and alert indicators |
| `EvidenceChain.tsx` | Cryptographic evidence chain viewer with integrity verification |
| `TransferPricing.tsx` | Transfer pricing analysis interface (OECD methods, benchmarking) |
| `TreatyNetwork.tsx` | Tax treaty lookup with WHT rates, PE definitions, tiebreaker rules |
| `StatusBadge.tsx` | Reusable status indicator component |
| `Layout.tsx` | App layout with navigation |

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
| `test_api_routes.py` | All 11 API endpoints |
| `test_tools.py` | 8 agent tool handlers |
| `test_orchestrator.py` | Agent loop with mocked Bedrock |
| `test_tax_engine.py` | Multi-jurisdiction tax calculations (US Fed, 5 states, UK, DE, SG) |
| `test_transfer_pricing.py` | OECD methods (CUP, cost-plus, TNMM, profit split, RPM) |
| `test_treaty_network.py` | 11 bilateral treaty lookups |
| `test_four_eyes.py` | Approval state machine + materiality routing |
| `test_evidence_chain.py` | Cryptographic chain integrity verification |
| `test_deadlines.py` | Filing calendar + extension logic |
| `test_xbrl.py` | US GAAP XBRL + UK iXBRL CT600 output |
| `test_schemas.py` | ORM + Pydantic model validation |
| `test_integration.py` | End-to-end tax research and filing workflow |

**Total**: 12 test files. Bedrock and ERP are mocked.

---

## Environment Variables

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `APP_NAME` | `Tax Compliance & Filing Agent` | No | Application name |
| `APP_VERSION` | `1.0.0` | No | Application version |
| `DEBUG` | `false` | No | Enable debug mode |
| `LOG_LEVEL` | `INFO` | No | Logging level |
| `DATABASE_URL` | `postgresql+asyncpg://taxagent:taxagent@localhost:5432/taxagent` | Yes | PostgreSQL connection |
| `DB_POOL_SIZE` | `20` | No | Database pool size |
| `DB_MAX_OVERFLOW` | `10` | No | Pool overflow limit |
| `REDIS_URL` | `redis://localhost:6379/0` | Yes | Redis connection |
| `REDIS_TTL_SECONDS` | `3600` | No | Cache TTL |
| `AWS_REGION` | `us-east-1` | Yes | AWS region |
| `AWS_ACCESS_KEY_ID` | -- | Yes | AWS access key |
| `AWS_SECRET_ACCESS_KEY` | -- | Yes | AWS secret key |
| `BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514` | Yes | Bedrock model ID |
| `BEDROCK_MAX_TOKENS` | `4096` | No | Max tokens per response |
| `S3_BUCKET_NAME` | `tax-compliance-evidence` | Yes | S3 bucket for evidence documents |
| `S3_REGION` | `us-east-1` | No | S3 region |
| `API_KEY_HEADER` | `X-API-Key` | No | API key header name |
| `API_KEYS` | `["dev-key-change-me"]` | Yes | Valid API keys (JSON array) |
| `JWT_SECRET` | `change-me-in-production` | Yes | JWT signing secret |
| `JWT_ALGORITHM` | `HS256` | No | JWT algorithm |
| `JWT_EXPIRY_MINUTES` | `60` | No | JWT token expiry |
| `MCP_SERVER_URL` | `http://localhost:3001` | No | MCP server URL |
| `ERP_BASE_URL` | -- | No | ERP API endpoint |
| `ERP_API_KEY` | -- | No | ERP API key |
| `ONESOURCE_BASE_URL` | -- | No | Thomson Reuters ONESOURCE endpoint |
| `ONESOURCE_API_KEY` | -- | No | ONESOURCE API key |
| `ALERT_EMAIL_FROM` | -- | No | Filing alert sender email |
| `ALERT_SMTP_HOST` | -- | No | SMTP host for alerts |
| `ALERT_SMTP_PORT` | `587` | No | SMTP port |

---

## Deployment

### AWS (Terraform -- Multi-region)

```bash
cd terraform
terraform init
terraform plan -var-file=prod.tfvars
terraform apply -var-file=prod.tfvars
```

**Infrastructure created**:
- **US region (us-east-1)**: ECS Fargate, RDS PostgreSQL, ElastiCache Redis, S3
- **EU region (eu-west-1)**: ECS Fargate, RDS PostgreSQL, ElastiCache Redis, S3
- Data residency: US tax data stays in US region, EU tax data stays in EU region
- IAM roles with Bedrock access
- CloudWatch log groups with 90-day retention

### Supported Jurisdictions

| Jurisdiction | Code | Corporate Rate | Key Features |
|-------------|------|---------------|--------------|
| US Federal | `US-FED` | 21% | GILTI, FDII, BEAT, Subpart F |
| California | `US-CA` | 8.84% | Franchise tax, unitary combined |
| New York | `US-NY` | 7.25% | MTA surcharge, PNOL |
| Texas | `US-TX` | 0.75% | Margin tax (no income tax) |
| Delaware | `US-DE` | 8.7% | Holding company rules |
| Illinois | `US-IL` | 9.5% | Replacement tax |
| United Kingdom | `UK` | 25% | DPT, R&D relief, iXBRL CT600 |
| Germany | `DE` | ~29.83% | KSt + SolZ + GewSt |
| Singapore | `SG` | 17% | Startup exemptions, IP regime |

### Four-Eyes Approval Workflow

```
draft -> prepared -> submitted -> under_review -> approved -> filed
                                              \-> returned -> prepared
```

**Materiality routing**:
- Below $100K: Associate review
- $100K -- $1M: Manager review
- Above $1M: Partner review

### Tax Treaty Network (11 treaties)

US-UK, US-DE, US-CA, US-JP, US-SG, US-CN, US-IN, UK-DE, UK-SG, US-NL, US-CH

### Production checklist

- [ ] Replace all default secrets and API keys
- [ ] Configure ERP integration credentials
- [ ] Set up SMTP for filing deadline alerts
- [ ] Enable RDS automated backups with encryption
- [ ] Configure S3 lifecycle for evidence document retention
- [ ] Set up CloudWatch alarms for filing deadline proximity
- [ ] Restrict API key list to authorized users
- [ ] Configure data residency routing (US/EU)

---

## Enterprise Patterns

| Pattern | Implementation |
|---------|---------------|
| **Multi-jurisdiction rules engine** | Tax rates, filing requirements, and calculation logic for US Federal, 5 US states, UK, Germany, and Singapore. Extensible to new jurisdictions. |
| **Transfer pricing (OECD)** | CUP, cost-plus, TNMM, profit split, and resale price methods. Interquartile range benchmarking with arm's length assessment. |
| **Tax treaty network** | 11 bilateral treaties with WHT rates (dividends, interest, royalties), PE definitions, tiebreaker rules, and limitation on benefits provisions. |
| **Four-eyes approval** | State machine with materiality-based routing. Preparers cannot approve their own work. Graduated reviewer tiers (Associate < Manager < Partner). |
| **Cryptographic evidence chain** | Evidence documents linked to tax positions with integrity verification. Each link includes hash, timestamp, and linkage type. |
| **XBRL/iXBRL generation** | US GAAP XBRL for SEC filings and UK iXBRL CT600 for HMRC submissions. |
| **Filing calendar** | Deadline tracking with extension options, alert status, and jurisdiction-specific calendars. |
| **Multi-region data residency** | US tax data in us-east-1, EU tax data in eu-west-1. Region-aware routing for compliance. |

## Disclaimer

This system produces AI-generated analysis for use as preliminary workpapers within professional tax engagements. It does not constitute tax advice, legal advice, or a tax opinion. All positions and conclusions require review and approval by a qualified tax professional before any reliance or filing.

## Model provider

This agent talks to the model through [`model_gateway.py`](model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
