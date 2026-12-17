# Insurance Claims Agent

Enterprise AI agent for insurance claims processing. Reads claim documents (accident reports, medical records, police reports, photos), detects fraud patterns, estimates reserves, and routes claims through adjudication workflows.

Built for property & casualty carriers and similar enterprise insurers.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Key Capabilities](#key-capabilities)
3. [Technology Stack](#technology-stack)
4. [Project Structure](#project-structure)
5. [Getting Started](#getting-started)
6. [Configuration](#configuration)
7. [API Reference](#api-reference)
8. [Agent Tools](#agent-tools)
9. [Fraud Detection Engine](#fraud-detection-engine)
10. [Reserve Estimation](#reserve-estimation)
11. [Adjudication Workflow](#adjudication-workflow)
12. [MCP Server](#mcp-server)
13. [UI Dashboard](#ui-dashboard)
14. [Testing](#testing)
15. [Deployment](#deployment)

---

## Architecture Overview

```
                        +------------------+
                        |   React UI       |
                        |  (Dashboard,     |
                        |   Claim Forms,   |
                        |   Fraud Viz)     |
                        +--------+---------+
                                 |
                        +--------v---------+
                        |   FastAPI        |
                        |   (REST API)     |
                        +--------+---------+
                                 |
              +------------------+------------------+
              |                  |                  |
     +--------v------+  +-------v-------+  +-------v-------+
     | Agent          |  | Analysis      |  | Integrations  |
     | Orchestrator   |  | - Fraud       |  | - Doc Parser  |
     | (Bedrock       |  | - Reserves    |  | - Policy      |
     |  Converse,     |  | - Damages     |  | - Medical     |
     |  8 tools,      |  | - Subrogation |  |   Codes       |
     |  max 8 rounds) |  +---------------+  | - Claims DB   |
     +----------------+                     +-------+-------+
                                                    |
                                            +-------v-------+
                                            | PostgreSQL    |
                                            | (Claims,      |
                                            |  Policies,    |
                                            |  Documents,   |
                                            |  Audit Trail) |
                                            +---------------+
```

The agent uses AWS Bedrock Converse API with Claude as the underlying model. It operates in an agentic loop (max 8 rounds), calling tools as needed to process claims. Each tool call maps to a backend analysis or integration module.

---

## Key Capabilities

- **Document Processing**: Parse PDFs, images, and text documents. Classify document types automatically (police reports, medical records, repair estimates). Extract key fields including dates, amounts, medical codes, and party information.

- **Fraud Detection**: 10-indicator fraud scoring engine covering timing anomalies, prior claims frequency, inconsistent statements, staged accidents, phantom injuries, inflated damages, provider mills, material misrepresentation, policy inception proximity, and geographic patterns.

- **Reserve Estimation**: Severity-based case reserves, IBNR (Incurred But Not Reported) factors by claim type, and loss development factor projections. Produces adequacy ratings and confidence levels.

- **Damage Assessment**: Vehicle repair vs. total loss determination (state-specific thresholds), property damage valuation, bodily injury economic damages, and pain & suffering calculation with aggravating/mitigating factor adjustments.

- **Subrogation Analysis**: Liability determination by accident type, state comparative negligence rule application (pure, modified 50%, modified 51%, contributory), and third-party recovery potential calculation.

- **Adjudication Workflow**: FNOL through settlement/denial with authority limits ($10K auto, $10K-$50K supervisor, $50K-$250K manager, $250K+ director). Valid status transition enforcement and workflow stage guidance.

- **Regulatory Compliance**: State-specific prompt pay requirements, bad faith risk assessment, documentation requirements by status, and late payment penalty calculation.

- **Audit Trail**: Immutable logging of every claim action — status changes, document uploads, fraud alerts, approvals, payments — for regulatory compliance.

---

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Backend API | Python 3.12, FastAPI, Uvicorn |
| AI Agent | AWS Bedrock Converse API (Claude) |
| Database | PostgreSQL 16, SQLAlchemy async |
| MCP Server | MCP SDK (Model Context Protocol) |
| Frontend | React 18, React Router, Vite |
| Container | Docker, Docker Compose |
| Testing | pytest, pytest-asyncio, 200+ tests |

---

## Project Structure

```
insurance-claims-agent/
├── main.py                     # FastAPI application with all API routes
├── config.py                   # Environment-based configuration
├── requirements.txt            # Python dependencies
├── Dockerfile                  # Backend container
├── docker-compose.yml          # Full stack orchestration
├── init.sql                    # Database schema and seed data
├── .env.example                # Environment variable template
│
├── agent/
│   ├── orchestrator.py         # Bedrock Converse agentic loop (max 8 rounds)
│   ├── system_prompt.py        # Claims adjuster AI persona
│   └── tools.py                # 8 tool definitions and execution dispatch
│
├── models/
│   └── schemas.py              # Pydantic models and enums
│
├── integrations/
│   ├── claims_db.py            # SQLAlchemy ORM models and async CRUD
│   ├── document_parser.py      # PDF/image/text parsing and classification
│   ├── policy_lookup.py        # Policy verification and coverage mapping
│   └── medical_codes.py        # ICD-10/CPT lookup and cost estimation
│
├── analysis/
│   ├── fraud_detector.py       # 10-indicator fraud scoring engine
│   ├── reserve_estimator.py    # Case reserves, IBNR, loss development
│   ├── damage_assessor.py      # Vehicle, property, bodily injury, P&S
│   └── subrogation.py          # Liability and recovery analysis
│
├── auth/
│   ├── audit_trail.py          # Immutable audit logging
│   └── adjudication_workflow.py # Workflow, authority limits, status transitions
│
├── compliance/
│   └── regulatory.py           # State regulations, prompt pay, bad faith
│
├── mcp_server/
│   └── server.py               # MCP server exposing 8 tools
│
├── ui/
│   ├── src/
│   │   ├── App.jsx             # Main app with routing
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx   # Claims pipeline, reserves, fraud alerts
│   │   │   ├── ClaimForm.jsx   # FNOL intake form
│   │   │   └── ClaimDetailPage.jsx # Full claim detail with tabs
│   │   ├── components/
│   │   │   ├── DocumentViewer.jsx  # Document upload and viewer
│   │   │   ├── FraudAnalysis.jsx   # 10-indicator visualization
│   │   │   ├── ReserveView.jsx     # Reserve breakdown and charts
│   │   │   ├── SettlementPanel.jsx # Settlement offer and approval
│   │   │   ├── PaymentHistory.jsx  # Payment issuance and tracking
│   │   │   └── AuditTrail.jsx      # Timeline of claim actions
│   │   ├── hooks/useApi.js     # Data fetching hooks
│   │   └── utils/api.js        # API client
│   ├── package.json
│   ├── vite.config.js
│   └── Dockerfile              # Frontend container
│
└── tests/
    ├── conftest.py             # Shared fixtures
    ├── unit/
    │   ├── test_fraud_detector.py      # 30+ fraud detection tests
    │   ├── test_reserve_estimator.py   # 18+ reserve estimation tests
    │   ├── test_damage_assessor.py     # 20+ damage assessment tests
    │   ├── test_document_parser.py     # 18+ document parsing tests
    │   ├── test_medical_codes.py       # 22+ medical code tests
    │   ├── test_subrogation.py         # 16+ subrogation tests
    │   ├── test_adjudication_workflow.py # 26+ workflow tests
    │   ├── test_regulatory.py          # 20+ compliance tests
    │   ├── test_policy_lookup.py       # 14+ policy tests
    │   ├── test_schemas.py             # 15+ schema tests
    │   └── test_config.py              # 10+ config tests
    ├── integration/
    │   ├── test_tools.py               # Agent tool integration tests
    │   ├── test_mcp_server.py          # MCP server tests
    │   └── test_workflow_e2e.py         # Full claim lifecycle tests
    └── e2e/
        └── test_api_endpoints.py       # API endpoint tests
```

---

## Getting Started

### Prerequisites

- Python 3.12+
- PostgreSQL 16+
- Node.js 20+ (for UI)
- AWS credentials with Bedrock access
- Docker & Docker Compose (optional)

### Quick Start with Docker

```bash
# Clone and enter the project
cd insurance-claims-agent

# Copy environment file
cp .env.example .env
# Edit .env with your AWS credentials

# Start everything
docker compose up --build

# API:  http://localhost:8000
# UI:   http://localhost:5173
# Docs: http://localhost:8000/docs
```

### Manual Setup

```bash
# Backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Database
psql -U postgres -c "CREATE DATABASE claims_db"
psql -U postgres -d claims_db -f init.sql

# Start API
python main.py

# Frontend (separate terminal)
cd ui
npm install
npm run dev
```

### MCP Server (Claude Desktop)

Add to your Claude Desktop MCP configuration:

```json
{
  "mcpServers": {
    "insurance-claims": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/path/to/insurance-claims-agent"
    }
  }
}
```

---

## Configuration

All configuration is via environment variables (see `.env.example`):

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL async connection string | `postgresql+asyncpg://...localhost/claims_db` |
| `AWS_REGION` | AWS region for Bedrock | `us-east-1` |
| `BEDROCK_MODEL_ID` | Bedrock model identifier | `anthropic.claude-sonnet-4-20250514` |
| `FRAUD_SCORE_THRESHOLD` | Score above which claims are flagged | `0.7` |
| `FRAUD_AUTO_REFER_THRESHOLD` | Score for automatic SIU referral | `0.85` |
| `DEFAULT_STATE` | Default state for regulations | `CA` |
| `PROMPT_PAY_DAYS` | Default prompt pay deadline | `30` |

---

## API Reference

### Claims

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/claims` | File new claim (FNOL) |
| `GET` | `/claims` | List claims (paginated, filterable) |
| `GET` | `/claims/{id}` | Claim detail with all related data |
| `POST` | `/claims/{id}/documents` | Upload claim document |
| `POST` | `/claims/{id}/assess` | Trigger AI assessment |
| `GET` | `/claims/{id}/fraud` | Get fraud analysis |
| `GET` | `/claims/{id}/reserves` | Get reserve estimates |
| `POST` | `/claims/{id}/settle` | Create settlement offer |
| `POST` | `/claims/{id}/approve` | Authority approval |
| `POST` | `/claims/{id}/pay` | Issue payment |

### System

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/audit/{entity_type}/{entity_id}` | Audit trail for any entity |
| `GET` | `/health` | Application health check |

Full OpenAPI documentation available at `/docs` when the server is running.

---

## Agent Tools

The AI agent has access to 8 specialized tools:

| # | Tool | Purpose |
|---|------|---------|
| 1 | `parse_claim_document` | Parse uploaded documents, extract text, classify type, identify key fields |
| 2 | `verify_policy` | Check policy coverage, limits, deductibles, exclusions, effective dates |
| 3 | `assess_damages` | Estimate vehicle, property, bodily injury, and pain & suffering damages |
| 4 | `detect_fraud` | Run 10 fraud indicators, calculate risk score, generate recommendations |
| 5 | `estimate_reserves` | Calculate case reserves, IBNR, and loss development projections |
| 6 | `check_medical_codes` | Validate ICD-10/CPT codes, classify severity, estimate treatment costs |
| 7 | `analyze_subrogation` | Determine liability, apply negligence rules, calculate recovery potential |
| 8 | `generate_settlement` | Generate settlement offer with itemized breakdown and authority check |

The orchestrator runs up to 8 rounds of tool calls before producing a final assessment.

---

## Fraud Detection Engine

10 weighted indicators scored independently and aggregated:

| Code | Indicator | Weight | What It Detects |
|------|-----------|--------|-----------------|
| FR-001 | Timing Anomalies | 10% | Claim reported before loss or with excessive delay |
| FR-002 | Prior Claims Frequency | 12% | Abnormally high historical claim rate |
| FR-003 | Inconsistent Statements | 15% | Contradictions across documents and interviews |
| FR-004 | Staged Accident | 15% | Patterns matching staged collision schemes |
| FR-005 | Phantom Injuries | 12% | Injuries disproportionate to accident severity |
| FR-006 | Inflated Damages | 10% | Costs significantly above expected ranges |
| FR-007 | Provider Mills | 8% | Treatment at fraud-associated referral networks |
| FR-008 | Material Misrepresentation | 10% | False information on application or claim |
| FR-009 | Policy Inception Proximity | 4% | Loss suspiciously close to coverage start |
| FR-010 | Geographic Pattern | 4% | Loss in known fraud hotspot area |

Risk levels: Low (0-29%), Medium (30-49%), High (50-74%), Critical (75%+).
Auto-referral to SIU at 85%+.

---

## Reserve Estimation

Three-component reserve model:

1. **Case Reserves**: Severity-based benchmarks (1-5 scale) for medical, lost wages, pain & suffering, and property. Incorporates known costs when available.

2. **IBNR (Incurred But Not Reported)**: Claim-type-specific factors (5% for auto comprehensive up to 30% for workers compensation) applied to case reserves.

3. **Loss Development Factors**: Time-based projections by claim type and maturity (months since loss). Factors decrease as claims mature — e.g., auto collision at 3 months: 1.25x, at 48 months: 1.00x.

Adequacy ratings: Preliminary (< 3 months), Developing (severe + < 6 months), Adequate (moderate + > 6 months), Under Review (all other).

---

## Adjudication Workflow

### Status Lifecycle

```
FNOL --> Investigation --> Evaluation --> Negotiation --> Approved --> Settled --> Closed
  |          |               |              |                           |
  +-> Denied +-> Litigation  +-> Denied     +-> Litigation             +-> Subrogation
       |                                                                     |
       +-> Reopened                                                          +-> Closed
```

### Authority Limits

| Level | Settlement Range | Role |
|-------|-----------------|------|
| Auto | $0 - $10,000 | System auto-approve |
| Supervisor | $10,001 - $50,000 | Team supervisor |
| Manager | $50,001 - $250,000 | Claims manager |
| Director | $250,001+ | Claims director |

---

## MCP Server

The MCP server exposes all 8 agent tools via the Model Context Protocol for use with Claude Desktop and other MCP-compatible clients.

```bash
# Run standalone
python -m mcp_server.server

# Or via Docker
docker compose up mcp
```

All tools work without a database connection (analysis and calculation tools use in-memory data). The `verify_policy` and `parse_claim_document` tools provide limited functionality without database access.

---

## UI Dashboard

The React UI provides:

- **Dashboard**: Claims pipeline visualization, reserve adequacy metrics, fraud alerts summary, payment activity, and system health status.
- **Claim Form (FNOL)**: Full first notice of loss intake form with policy lookup and claim type selection.
- **Claim Detail**: Tabbed interface with Overview, Documents, Fraud Analysis, Reserves, Settlement, Payments, and Audit Trail.
- **Document Viewer**: Upload, classify, and view extracted data from claim documents.
- **Fraud Analysis**: Visual 10-indicator breakdown with bar charts, risk scores, and SIU referral alerts.
- **Reserve View**: Three-component reserve breakdown with composition charts and adequacy ratings.
- **Settlement Panel**: Generate offers, view itemized breakdowns, and process authority approvals.
- **Payment History**: Issue payments, track statuses, and view transaction history.
- **Audit Trail**: Chronological timeline of all claim actions with change detail expansion.

---

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=term-missing

# Run specific test categories
pytest tests/unit/                    # Unit tests only
pytest tests/integration/             # Integration tests
pytest tests/e2e/                     # API endpoint tests

# Run specific test files
pytest tests/unit/test_fraud_detector.py -v
pytest tests/integration/test_workflow_e2e.py -v
```

Test coverage includes:
- **200+ tests** across 13 test files
- Unit tests for every analysis module, integration, and schema
- Integration tests for all 8 agent tools and MCP server
- End-to-end workflow tests simulating complete claim lifecycles
- API endpoint registration and validation tests

---

## Deployment

### Production Docker Compose

```bash
# Set production environment variables
export APP_ENV=production
export JWT_SECRET=$(openssl rand -hex 32)
export AWS_ACCESS_KEY_ID=your-key
export AWS_SECRET_ACCESS_KEY=your-secret

# Build and deploy
docker compose up -d --build

# Verify health
curl http://localhost:8000/health
```

### Environment Requirements

- PostgreSQL 16+ with `uuid-ossp` and `pg_trgm` extensions
- AWS IAM role or credentials with `bedrock:InvokeModel` permission
- Minimum 2GB RAM for API container
- S3 bucket for document storage (production)

### Monitoring

- Health endpoint: `GET /health` returns database status, active claim count, and uptime
- Audit trail provides complete operational logging
- Structured logging via `structlog` for integration with log aggregation tools

## Model provider

This agent talks to the model through [`model_gateway.py`](model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
