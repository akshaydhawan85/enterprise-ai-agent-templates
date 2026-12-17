# KYC/AML Compliance Agent

Enterprise AI-powered Know Your Customer (KYC) and Anti-Money Laundering (AML) compliance agent. Screens customers against sanctions lists, PEP databases, adverse media sources, analyzes transaction patterns for suspicious activity, and generates FinCEN Suspicious Activity Reports (SARs).

Built for compliance teams at regulated financial institutions (banks, broker-dealers, MSBs) who need automated screening with human-in-the-loop oversight.

---

## Overview

The KYC/AML Compliance Agent automates the most labor-intensive parts of BSA/AML compliance while keeping human analysts in control of all regulatory decisions. The system:

- **Screens customers** against OFAC SDN, EU, and UN sanctions lists with fuzzy name matching
- **Searches PEP databases** including associates and family members
- **Monitors adverse media** across news sources with category classification
- **Analyzes transaction patterns** for structuring, layering, velocity anomalies, and high-risk geography
- **Calculates weighted risk scores** (0-100) across six factor categories
- **Manages investigation cases** through a state-machine workflow
- **Generates FinCEN SARs** with structured Who/What/When/Where/Why/How narratives
- **Maintains an immutable audit trail** with cryptographic hash chaining

---

## Architecture

```
                         +------------------+
                         |   React UI       |
                         |   (Vite + TW)    |
                         +--------+---------+
                                  |
                         +--------v---------+
                         |   FastAPI         |
                         |   Backend         |
                         +---+----+----+----+
                             |    |    |
              +--------------+    |    +---------------+
              |                   |                    |
     +--------v-------+  +-------v--------+  +--------v-------+
     | Bedrock Agent   |  | Screening DB   |  | Audit Trail    |
     | (Converse API)  |  | (In-Memory /   |  | (Hash-Chained) |
     |                 |  |  PostgreSQL)    |  |                |
     +---+---+---+----+  +----------------+  +----------------+
         |   |   |
    +----+   |   +-----+
    |        |         |
+---v--+ +---v---+ +---v---+
|OFAC  | | PEP   | |Adverse|  +----------+  +----------+
|EU/UN | | DB    | |Media  |  |Transaction|  |Risk      |
|Lists | |       | |       |  |Monitor    |  |Scoring   |
+------+ +-------+ +-------+  +----------+  +----------+

         +------------------+
         |   MCP Server     |
         |   (TypeScript)   |
         +------------------+
```

---

## AI Concepts Demonstrated

| Concept | Implementation |
|---------|---------------|
| **Agentic Tool Use** | 8 tools executed in a Bedrock Converse loop (max 8 rounds) |
| **Multi-Source Screening** | Parallel sanctions, PEP, and adverse media checks |
| **Weighted Risk Scoring** | Six-factor weighted scoring with configurable thresholds |
| **Fuzzy Name Matching** | SequenceMatcher + token overlap for name comparison |
| **Transaction Pattern Detection** | Structuring, layering, velocity anomaly, geographic risk analysis |
| **State Machine Workflow** | Case management with enforced valid state transitions |
| **Hash-Chained Audit Log** | SHA-256 linked entries for tamper detection (BSA requirement) |
| **SAR Narrative Generation** | Structured Who/What/When/Where/Why/How framework |
| **MCP Integration** | TypeScript MCP server with Streamable HTTP transport |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python 3.11, FastAPI, Pydantic v2 |
| **AI Runtime** | Amazon Bedrock (Claude via Converse API) |
| **Database** | PostgreSQL 16 (SQL schema provided), in-memory for dev |
| **Cache** | Redis 7 |
| **MCP Server** | TypeScript, Express 5, @modelcontextprotocol/sdk |
| **Frontend** | React 19, Vite 6, Tailwind CSS 3 |
| **Testing** | pytest, pytest-asyncio, httpx |
| **Infrastructure** | Docker, docker-compose |

---

## Project Structure

```
kyc-aml-agent/
├── main.py                     # FastAPI app with all routes
├── config.py                   # Pydantic settings
├── requirements.txt            # Python dependencies
├── requirements-test.txt       # Test dependencies
├── pyproject.toml              # Project config + pytest settings
├── Dockerfile                  # API container
├── docker-compose.yml          # Full stack (postgres, redis, api, mcp)
├── init.sql                    # PostgreSQL schema (6 tables, triggers)
├── .env.example                # Environment variable template
│
├── agent/
│   ├── orchestrator.py         # Bedrock Converse loop (max 8 rounds)
│   ├── system_prompt.py        # Compliance analyst persona
│   └── tools.py                # 8 tools + dispatcher
│
├── models/
│   └── schemas.py              # Pydantic models + enums
│
├── integrations/
│   ├── sanctions.py            # OFAC SDN, EU, UN sanctions clients
│   ├── pep_database.py         # PEP database search
│   ├── adverse_media.py        # Adverse media screening
│   ├── transaction_monitor.py  # Transaction pattern analysis
│   └── screening_db.py         # In-memory CRUD (async interface)
│
├── auth/
│   ├── audit_trail.py          # Hash-chained immutable audit log
│   └── case_workflow.py        # Case state machine
│
├── risk/
│   ├── scoring.py              # Multi-factor risk scoring engine
│   └── sar_generator.py        # FinCEN SAR generation
│
├── tests/                      # 13 test files, 150+ test functions
│   ├── conftest.py
│   ├── test_schemas.py
│   ├── test_sanctions.py
│   ├── test_pep.py
│   ├── test_adverse_media.py
│   ├── test_transactions.py
│   ├── test_risk_scoring.py
│   ├── test_case_workflow.py
│   ├── test_audit_trail.py
│   ├── test_sar_generator.py
│   ├── test_tools.py
│   ├── test_orchestrator.py
│   ├── test_api_routes.py
│   └── test_integration.py
│
├── mcp-server/                 # TypeScript MCP server
│   ├── package.json
│   ├── tsconfig.json
│   ├── Dockerfile
│   └── src/
│       ├── server.ts           # Express 5 + MCP SDK
│       └── tools/index.ts      # 8 tools proxied to backend
│
└── ui/                         # React frontend
    ├── package.json
    ├── vite.config.ts
    ├── tailwind.config.js
    └── src/
        ├── App.tsx
        ├── api/client.ts
        ├── types/index.ts
        ├── hooks/usePolling.ts
        └── components/
            ├── Layout.tsx
            ├── Dashboard.tsx
            ├── ScreeningForm.tsx
            ├── ScreeningDetail.tsx
            ├── AlertQueue.tsx
            ├── CaseManager.tsx
            ├── SARGenerator.tsx
            ├── TransactionView.tsx
            ├── AuditTrail.tsx
            └── StatusBadge.tsx
```

---

## Quick Start

### Option 1: Docker (recommended)

```bash
# Clone and start all services
docker-compose up --build

# API:  http://localhost:8000
# UI:   http://localhost:5173
# MCP:  http://localhost:3001
```

### Option 2: Local Development

```bash
# Backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python main.py

# Frontend (separate terminal)
cd ui
npm install
npm run dev

# MCP Server (separate terminal)
cd mcp-server
npm install
npm run dev
```

### Option 3: Backend Only (no Docker, no DB)

The application runs with an in-memory database by default. No PostgreSQL or Redis required for development.

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

---

## API Reference

| Method | Route | Description |
|--------|-------|-------------|
| `POST` | `/screen` | Submit customer for AI screening |
| `GET` | `/screenings` | List screenings (paginated, filterable) |
| `GET` | `/screenings/{id}` | Screening detail with all matches |
| `GET` | `/alerts` | List alerts (paginated, filterable) |
| `GET` | `/alerts/{id}` | Alert detail |
| `POST` | `/alerts/{id}/acknowledge` | Acknowledge an alert |
| `GET` | `/cases` | List investigation cases |
| `GET` | `/cases/{id}` | Case detail |
| `POST` | `/cases/{id}/escalate` | Escalate case |
| `POST` | `/cases/{id}/resolve` | Resolve case |
| `POST` | `/sars` | Generate SAR |
| `GET` | `/sars` | List SARs |
| `GET` | `/sars/{id}` | SAR detail |
| `GET` | `/audit/{type}/{id}` | Audit trail for entity |
| `GET` | `/audit/verify/{type}/{id}` | Verify audit chain integrity |
| `GET` | `/audit/recent` | Recent audit activity |
| `POST` | `/agent/chat` | Chat with compliance agent |
| `GET` | `/health` | Health check |

### Example: Screen a Customer

```bash
curl -X POST http://localhost:8000/screen \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Viktor Bout",
    "nationality": "RU",
    "industry": "arms_defense"
  }'
```

---

## Agent Tools

The AI agent has access to 8 tools executed through Amazon Bedrock's Converse API:

| # | Tool | Description |
|---|------|-------------|
| 1 | `screen_customer` | Full KYC screening (sanctions + PEP + media + transactions + risk) |
| 2 | `check_sanctions` | Search OFAC SDN, EU, UN sanctions lists |
| 3 | `check_pep` | Search PEP database by name/country |
| 4 | `search_adverse_media` | Search negative news/media sources |
| 5 | `analyze_transactions` | Transaction pattern analysis (structuring, velocity, geography) |
| 6 | `calculate_risk_score` | Weighted risk score (0-100) with factor breakdown |
| 7 | `create_case` | Open investigation case with evidence |
| 8 | `generate_sar` | Generate FinCEN SAR with narrative |

---

## MCP Server

The TypeScript MCP server exposes all tools via the Model Context Protocol (Streamable HTTP transport):

```bash
cd mcp-server
npm install
npm run dev    # http://localhost:3001/mcp
```

Authentication: Bearer token (set via `MCP_BEARER_TOKEN` env var).

Session management: Each MCP connection gets a unique session ID.

---

## React UI

Dark-themed compliance dashboard with:

- **Dashboard**: Alert counts by risk level, pending cases, SARs filed, screening volume
- **Screening Form**: Customer intake form with AI-powered screening
- **Alert Queue**: Alerts sorted by risk (CRITICAL/HIGH/MEDIUM/LOW) with acknowledge/investigate actions
- **Case Manager**: Investigation cases with status workflow, escalation, and SAR filing
- **SAR Reports**: FinCEN-format SAR viewer with full narrative
- **Transaction View**: Transaction pattern analysis with velocity, geography, and counterparty tables
- **Audit Trail**: Immutable audit log viewer with hash chain verification

```bash
cd ui
npm install
npm run dev    # http://localhost:5173
```

---

## Testing

```bash
# Install test dependencies
pip install -r requirements-test.txt

# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=term-missing

# Run specific test file
pytest tests/test_sanctions.py -v

# Run integration tests only
pytest -m integration -v

# Run a single test
pytest tests/test_risk_scoring.py::TestSanctionsScoring::test_high_confidence_match -v
```

Test coverage includes:
- 13 test files with 150+ test functions
- Unit tests for all integrations, models, and business logic
- API route tests for all endpoints
- Agent orchestrator tests (mock and real Bedrock)
- Full integration flow: screen -> alert -> case -> investigate -> SAR

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `KYC_DATABASE_URL` | `postgresql+asyncpg://...` | Database connection string |
| `KYC_REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `KYC_AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `KYC_AWS_ACCESS_KEY_ID` | — | AWS credentials |
| `KYC_AWS_SECRET_ACCESS_KEY` | — | AWS credentials |
| `KYC_BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514` | Bedrock model |
| `KYC_SANCTIONS_MATCH_THRESHOLD` | `0.85` | Sanctions fuzzy match threshold |
| `KYC_PEP_MATCH_THRESHOLD` | `0.80` | PEP fuzzy match threshold |
| `KYC_HIGH_RISK_SCORE_THRESHOLD` | `70` | Auto-alert threshold |
| `KYC_CRITICAL_RISK_SCORE_THRESHOLD` | `90` | Auto-escalation threshold |
| `KYC_SAR_AUTO_FILE_THRESHOLD` | `95` | Auto-SAR recommendation threshold |
| `KYC_STRUCTURING_THRESHOLD_USD` | `10000` | CTR structuring detection threshold |
| `KYC_MCP_BEARER_TOKEN` | — | MCP server authentication token |

See `.env.example` for the complete list.

---

## Deployment

### Production Considerations

1. **Database**: Replace in-memory store with PostgreSQL using `init.sql` schema
2. **Authentication**: Add JWT/OAuth2 middleware for API access control
3. **Encryption**: Enable TLS for all connections; encrypt PII at rest
4. **Rate Limiting**: Add rate limiting to screening endpoints
5. **Monitoring**: Add Datadog/CloudWatch metrics for screening latency, alert volume
6. **Compliance**: Configure audit log retention per BSA requirements (7+ years)
7. **Secrets**: Use AWS Secrets Manager or HashiCorp Vault for API keys

### AWS Deployment

```bash
# ECR + ECS
aws ecr create-repository --repository-name kyc-aml-agent
docker build -t kyc-aml-agent .
docker tag kyc-aml-agent:latest <account>.dkr.ecr.<region>.amazonaws.com/kyc-aml-agent:latest
docker push <account>.dkr.ecr.<region>.amazonaws.com/kyc-aml-agent:latest
```

---

## Enterprise Patterns

| Pattern | Implementation |
|---------|---------------|
| **Immutable Audit Log** | Hash-chained entries with tamper detection (BSA/AML requirement) |
| **State Machine Workflow** | Enforced case transitions with audit at every step |
| **Configurable Thresholds** | All screening thresholds externalized via environment variables |
| **Regulatory Compliance** | FinCEN SAR format, CTR threshold detection, 7-year audit retention |
| **Defense in Depth** | AI recommendations require human approval before regulatory action |
| **Fuzzy Name Matching** | Handles transliterations, aliases, name reordering |
| **Multi-Source Corroboration** | Six independent risk factors weighted into a single score |
| **Separation of Concerns** | Screening, case management, SAR filing, and audit as independent modules |
| **Mock-First Development** | Full functionality without external API keys or database |
| **MCP Protocol** | Standard model context protocol for AI tool interoperability |

## Model provider

This agent talks to the model through [`model_gateway.py`](model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
