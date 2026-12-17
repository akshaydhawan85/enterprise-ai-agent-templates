# Regulatory Reporting AI Agent

An enterprise AI agent platform for financial institutions that automates regulatory report preparation, data validation, filing management, and compliance monitoring across multiple regulatory frameworks. Built with AWS Bedrock Claude for intelligent data interpretation and report narrative generation.

## Table of Contents

- [Overview](#overview)
- [Supported Regulatory Frameworks](#supported-regulatory-frameworks)
- [Architecture](#architecture)
- [Key Features](#key-features)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Backend API](#backend-api)
- [Service Layer](#service-layer)
- [Agent Tools](#agent-tools)
- [MCP Server](#mcp-server)
- [Frontend UI](#frontend-ui)
- [Testing](#testing)
- [Deployment](#deployment)
- [Regulatory Domain Reference](#regulatory-domain-reference)
- [Configuration](#configuration)

## Overview

Financial institutions face significant compliance burden in preparing and filing regulatory reports. This agent automates the end-to-end process:

1. **Data Collection**: Gather financial data from source systems
2. **Report Generation**: Produce schedule-level regulatory reports (Call Report, FR Y-9C, FR 2052a)
3. **Data Validation**: Run 50+ validation rules across 6 categories (intra-report, inter-report, trend analysis, reasonableness, XBRL, calculation)
4. **Capital Calculation**: Compute Basel III/IV capital ratios (CET1, Tier 1, Total Capital, leverage ratio) with buffer requirements
5. **Liquidity Analysis**: Calculate LCR and NSFR with HQLA classification and stress assumptions
6. **Filing Management**: Generate XBRL instance documents, track filing lifecycle, manage amendments
7. **Stress Testing**: Run CCAR/DFAST scenarios with 9-quarter capital trajectory projections
8. **Calendar Management**: Track filing deadlines, business-day adjustments, automated reminders
9. **Narrative Generation**: AI-powered management commentary for regulatory submissions
10. **Audit Trail**: SOX-compliant audit logging of all regulatory actions

## Supported Regulatory Frameworks

| Framework | Reports | Regulator |
|-----------|---------|-----------|
| **Call Reports** | FFIEC 031/041/051 | FDIC, OCC, Federal Reserve |
| **BHC Reports** | FR Y-9C, FR Y-14A/Q | Federal Reserve |
| **Liquidity** | FR 2052a | Federal Reserve |
| **Stress Testing** | CCAR, DFAST | Federal Reserve |
| **Capital** | Basel III/IV | Basel Committee / US regulators |
| **SOX** | Section 302, 404 | SEC |

## Architecture

```
+-------------------+     +-------------------+     +------------------+
|   React UI        |---->|   FastAPI Backend  |---->|  AWS Bedrock     |
|   (Vite + TW)     |     |   (Async Python)   |     |  Claude          |
+-------------------+     +--------+----------+     +------------------+
                                   |
                          +--------+----------+
                          |                   |
                   +------+------+    +-------+-------+
                   | PostgreSQL  |    |     Redis      |
                   | (Reports,   |    | (Cache,        |
                   |  Filings,   |    |  Sessions)     |
                   |  Audit)     |    +---------------+
                   +-------------+
                          |
                   +------+------+
                   |  MCP Server |
                   | (stdio/SSE) |
                   +-------------+
```

**Tech Stack:**
- **Backend**: Python 3.12, FastAPI, SQLAlchemy async, PostgreSQL
- **AI**: AWS Bedrock (Claude 3.5 Sonnet) via Converse API with tool use
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts
- **Infrastructure**: Docker, Terraform (AWS ECS, RDS, ElastiCache, ALB)
- **Protocol**: MCP (Model Context Protocol) for external AI system integration

## Key Features

### Report Generator
- Generates complete Call Reports (FFIEC 031/041/051) with all schedules:
  - Schedule RC (Balance Sheet) with asset/liability/equity breakdown
  - Schedule RI (Income Statement) with NII, provision, non-interest components
  - Schedule RC-R (Regulatory Capital) with full Basel III/IV computation
  - Schedule RC-C (Loans) with real estate, commercial, consumer detail
  - Schedule RC-L (Off-Balance Sheet) with derivatives and commitments
- FR Y-9C generation with multi-subsidiary consolidation and intercompany eliminations
- FR 2052a liquidity monitoring with maturity bucket cash flow projections
- Automatic derived field calculation (ROA, ROE, NIM, efficiency ratio)
- Integrated quality scoring from built-in validation

### Capital Calculator
- **CET1 Capital**: Common stock + retained earnings + AOCI - goodwill - intangibles - DTAs
- **Risk-Weighted Assets**: Standardized approach (0% government, 20% banks, 50% mortgages, 100% corporate, 150% subprime)
- **Capital Buffers**: Conservation (2.5%), countercyclical (0-2.5%), G-SIB surcharge (1-3.5%), stress capital buffer
- **Leverage Ratio**: Tier 1 / Total Exposure with G-SIB enhanced minimum (5%)
- Surplus/deficit analysis against minimum + buffer requirements

### Liquidity Analyzer
- **LCR**: HQLA Level 1/2A/2B classification with haircuts (0%, 15%, 25-50%), composition caps (40% Level 2, 15% Level 2B)
- **Cash Outflows**: Retail stable (3%), less stable (10%), wholesale operational (25%), non-operational (100%)
- **Cash Inflows**: Capped at 75% of outflows
- **NSFR**: Available Stable Funding (ASF) and Required Stable Funding (RSF) factor mappings

### Data Validator
- 6 validation categories with 50+ rules
- Intra-report: balance sheet equation, asset totals, income computation, capital hierarchy
- Inter-report: Call Report vs FR Y-9C consistency
- Trend analysis: >10% variance flagging with explanation requirements
- Reasonableness: NIM (1-5%), efficiency ratio (40-90%), ROA (-2% to 3%), NPL ratio
- XBRL: context, entity, period, taxonomy namespace, calculation linkbase, dimension consistency
- Quality scoring: 0-100 weighted score (errors full weight, warnings half)

### Stress Testing
- CCAR scenarios: baseline, adverse, severely adverse with Fed-specified macroeconomic variables
- 9-quarter projection horizon with quarter-by-quarter capital trajectory
- Loss estimation: PD x LGD x EAD with scenario-specific multipliers
- PPNR projection under stressed conditions
- Capital floor check: CET1 must remain above 4.5% under severely adverse
- Custom scenario support with user-defined parameters

### Filing Manager
- XBRL instance document generation with FFIEC taxonomy mapping
- Filing lifecycle: Draft -> Under Review -> Approved -> Filed -> Accepted -> Amended
- Valid transition enforcement with status history tracking
- Submission ID generation and regulatory receipt processing
- Amendment handling with change tracking and original filing reference
- XBRL validation: structure, entities, periods, duplicate facts

## Project Structure

```
regulatory-reporting-agent/
├── backend/                    # FastAPI backend application
│   ├── app/
│   │   ├── main.py            # Application entry point, lifespan, routes
│   │   ├── config.py          # Environment-based configuration
│   │   ├── models.py          # SQLAlchemy ORM models (12 models, 11 enums)
│   │   ├── schemas.py         # Pydantic request/response schemas
│   │   ├── database.py        # Async engine and session management
│   │   ├── auth.py            # JWT + RBAC (5 roles, hierarchy-based guards)
│   │   ├── routes/            # API endpoint modules
│   │   ├── services/          # Business logic layer
│   │   └── tools/             # Bedrock agent tool implementations
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/                # Model Context Protocol server
│   ├── server.py              # JSON-RPC stdio server
│   ├── handlers.py            # Tool handler implementations
│   └── Dockerfile
├── ui/                        # React frontend
│   ├── src/
│   │   ├── components/        # 9 page-level components
│   │   ├── hooks/             # Data fetching hooks
│   │   ├── api.ts             # Axios API client
│   │   └── types.ts           # TypeScript type definitions
│   └── package.json
├── tests/                     # 235+ test functions
│   ├── test_capital_calculator.py    # 25 tests
│   ├── test_data_validator.py        # 25 tests
│   ├── test_report_generator.py      # 25 tests
│   ├── test_liquidity_analyzer.py    # 20 tests
│   ├── test_filing_manager.py        # 20 tests
│   ├── test_calendar_engine.py       # 15 tests
│   ├── test_stress_test.py           # 15 tests
│   ├── test_agent.py                 # 20 tests
│   ├── test_routes.py                # 25 tests
│   ├── test_audit.py                 # 15 tests
│   ├── test_mcp_server.py            # 15 tests
│   └── test_integration.py           # 15 tests
├── terraform/                 # AWS infrastructure
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- Docker and Docker Compose
- AWS account with Bedrock access (for AI features)

### Local Development

```bash
# Clone and navigate
cd regulatory-reporting-agent

# Start infrastructure
docker-compose up -d db redis

# Backend setup
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Set environment variables
export DATABASE_URL="postgresql+asyncpg://regagent:regagent@localhost:5432/regulatory_reporting"
export AWS_REGION="us-east-1"

# Run backend
uvicorn app.main:app --reload --port 8000

# Frontend setup (new terminal)
cd ui
npm install
npm run dev
```

### Docker Setup

```bash
docker-compose up --build
```

Access:
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Frontend: http://localhost:5173

### Running Tests

```bash
cd tests
pip install pytest pytest-asyncio pytest-cov
python -m pytest -v --tb=short
python -m pytest --cov=app --cov-report=html
```

## Backend API

### Authentication

```bash
# Get token
POST /api/auth/token?email=analyst@bank.com&password=secret

# Use token
Authorization: Bearer <access_token>
```

**Roles**: `admin`, `chief_compliance`, `reviewer`, `regulatory_analyst`, `data_steward`

### Report Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/reports/generate` | Generate a regulatory report |
| POST | `/api/reports/capital-ratios` | Calculate Basel III/IV capital ratios |
| POST | `/api/reports/liquidity-metrics` | Calculate LCR and NSFR |
| POST | `/api/reports/stress-test` | Run CCAR/DFAST stress test |
| POST | `/api/reports/compare-periods` | Period-over-period variance analysis |

### Filing Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/filings/` | Create a new filing |
| GET | `/api/filings/{id}` | Get filing details |
| PUT | `/api/filings/{id}/status` | Update filing status |
| POST | `/api/filings/{id}/xbrl` | Generate and attach XBRL |
| POST | `/api/filings/{id}/submit` | Submit to regulator |
| POST | `/api/filings/{id}/amend` | Create amendment |

### Validation Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/validations/run` | Run all validation rules |
| POST | `/api/validations/balance-sheet` | Balance sheet checks |
| POST | `/api/validations/reasonableness` | Ratio reasonableness |
| POST | `/api/validations/trend` | Trend analysis |

### Calendar Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/calendar/upcoming` | Upcoming deadlines |
| GET | `/api/calendar/overdue` | Overdue deadlines |
| GET | `/api/calendar/reminders` | Pending reminders |
| GET | `/api/calendar/next/{type}` | Next deadline for type |

### Agent Endpoint

```bash
POST /api/agent/chat
{
  "message": "Calculate CET1 ratio for $50B bank with $2.3B common equity and $30B RWA",
  "conversation_id": "optional-thread-id"
}
```

## Service Layer

### CapitalCalculator
Implements the full Basel III/IV capital adequacy framework. Input a `CapitalComponents` dataclass and receive a `CapitalResult` with all ratios, buffers, surplus/deficit analysis, and compliance flags.

### LiquidityAnalyzer
Computes LCR and NSFR per Basel III requirements. Handles HQLA composition caps, run-off rate assumptions, inflow caps, and ASF/RSF factor mappings.

### DataValidator
Runs 50+ validation rules across 6 categories. Returns a `ValidationReport` with individual findings and an aggregate quality score.

### ReportGenerator
Generates complete regulatory reports with schedule-level detail. Orchestrates capital calculation, validation, and derived field computation.

### FilingManager
Manages the filing lifecycle from draft through acceptance with XBRL generation, status transition enforcement, and amendment tracking.

### CalendarEngine
Tracks regulatory filing deadlines with business-day adjustment, grace periods, and configurable reminders.

## Agent Tools

The agent has 8 tools available via the Bedrock Converse API:

| Tool | Description |
|------|-------------|
| `generate_report` | Generate Call Report, FR Y-9C, or FR 2052a |
| `validate_data` | Run data quality validation rules |
| `calculate_capital` | Compute Basel III/IV capital ratios |
| `calculate_liquidity` | Calculate LCR and NSFR |
| `check_filing_status` | Check deadlines and filing status |
| `compare_periods` | Period-over-period variance analysis |
| `generate_narrative` | Generate management commentary |
| `run_stress_test` | Run CCAR/DFAST stress scenarios |

## MCP Server

The MCP server exposes all 8 tools via the Model Context Protocol (stdio transport), allowing external AI systems (Claude Desktop, other agents) to interact with regulatory reporting capabilities.

```json
{
  "mcpServers": {
    "regulatory-reporting": {
      "command": "python",
      "args": ["mcp_server/server.py"]
    }
  }
}
```

## Frontend UI

The React frontend provides 9 views:

1. **Dashboard**: Overview with upcoming filings, quality scores, capital ratios, LCR
2. **Report Builder**: Step-by-step wizard for report configuration and generation
3. **Validation Results**: Filterable table of validation findings with quality score
4. **Capital Ratios**: Visual ratio bars with regulatory minimums and buffer analysis
5. **Liquidity Metrics**: LCR/NSFR gauges, HQLA composition, cash flow breakdown
6. **Filing Calendar**: List and timeline views of regulatory deadlines
7. **Stress Test Results**: Scenario comparison with quarter-by-quarter projections
8. **Period Comparison**: Side-by-side variance analysis with material variance flags
9. **Audit Log**: Filterable SOX-compliant activity log

## Testing

The test suite contains 235+ test functions covering all services, tools, routes, and integration scenarios:

- **test_capital_calculator.py**: CET1, AT1, Tier 2, RWA, ratios, buffers, projections
- **test_liquidity_analyzer.py**: HQLA, outflows, inflows, LCR, NSFR, caps
- **test_data_validator.py**: Balance sheet, income, capital, trends, reasonableness, XBRL
- **test_report_generator.py**: All schedules (RC, RI, RC-R, RC-C, RC-L), Call Report, Y-9C, 2052a
- **test_filing_manager.py**: Creation, transitions, XBRL, submission, amendments
- **test_calendar_engine.py**: Business days, deadlines, reminders, custom rules
- **test_stress_test.py**: Loss estimation, PPNR, all scenarios, capital depletion
- **test_agent.py**: Agent loop, tool registry, conversation management
- **test_routes.py**: Auth, all route logic, period comparison
- **test_audit.py**: Audit detail creation, all action types
- **test_mcp_server.py**: All 8 MCP tool handlers
- **test_integration.py**: End-to-end lifecycle, cross-report consistency, multi-scenario

## Deployment

### Terraform (AWS)

```bash
cd terraform
terraform init
terraform plan -var="db_password=<secure-password>"
terraform apply
```

Provisions: ECS cluster, RDS PostgreSQL (Multi-AZ for prod), ElastiCache Redis, ALB, ECR repositories, IAM roles with Bedrock access, CloudWatch log groups.

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://regagent:regagent@localhost:5432/regulatory_reporting` |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `AWS_REGION` | AWS region | `us-east-1` |
| `BEDROCK_MODEL_ID` | Bedrock model | `anthropic.claude-3-5-sonnet-20241022-v2:0` |
| `JWT_SECRET_KEY` | JWT signing key | (change in production) |

## Regulatory Domain Reference

### Basel III/IV Capital Requirements

| Ratio | Minimum | With Conservation Buffer |
|-------|---------|------------------------|
| CET1 | 4.5% | 7.0% |
| Tier 1 | 6.0% | 8.5% |
| Total Capital | 8.0% | 10.5% |
| Leverage | 3.0% (5.0% G-SIB) | N/A |

### Risk Weights (Standardized Approach)

| Asset Class | Risk Weight |
|-------------|------------|
| Government bonds | 0% |
| Bank exposures | 20% |
| Residential mortgages | 50% |
| Corporate loans | 100% |
| Subprime/high-risk | 150% |

### LCR Run-off Rates

| Category | Run-off Rate |
|----------|-------------|
| Retail stable deposits | 3% |
| Retail less stable deposits | 10% |
| Wholesale operational | 25% |
| Wholesale non-operational | 100% |
| Cash inflow cap | 75% of outflows |

### Filing Deadlines

| Report | Frequency | Deadline |
|--------|-----------|----------|
| Call Report (031/041/051) | Quarterly | 30 days after quarter end |
| FR Y-9C | Quarterly | 40 days after quarter end |
| FR 2052a | Monthly/Daily | 15 days after month end |
| CCAR/DFAST | Annual | April 5 |

## Configuration

See `backend/app/config.py` for all configurable parameters including regulatory thresholds, validation ranges, filing timeouts, and buffer percentages. All settings can be overridden via environment variables using their uppercase names.

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
