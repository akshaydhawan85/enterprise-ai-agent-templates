# Credit Underwriting Agent

Enterprise AI agent for commercial loan underwriting. Analyzes financial statements, credit bureau data, industry benchmarks, and produces loan recommendations with risk ratings, stress tests, covenant packages, and tiered approval workflows.

Built for commercial lending teams at banks, credit unions, and specialty finance companies.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture](#2-architecture)
3. [Key Features](#3-key-features)
4. [Directory Structure](#4-directory-structure)
5. [Tech Stack](#5-tech-stack)
6. [Getting Started](#6-getting-started)
7. [Configuration](#7-configuration)
8. [API Reference](#8-api-reference)
9. [Agent Tools](#9-agent-tools)
10. [5C's Credit Scorecard](#10-5cs-credit-scorecard)
11. [Stress Testing](#11-stress-testing)
12. [Covenant Generation](#12-covenant-generation)
13. [MCP Server](#13-mcp-server)
14. [UI Dashboard](#14-ui-dashboard)
15. [Testing](#15-testing)

---

## 1. Overview

The Credit Underwriting Agent automates the credit analysis process for commercial loans. It orchestrates multiple analysis tools through an Amazon Bedrock Converse API agent loop, producing comprehensive underwriting packages that include:

- **Financial ratio analysis** (17 ratios across liquidity, leverage, coverage, efficiency, profitability)
- **5C's credit scorecard** (Character, Capacity, Capital, Collateral, Conditions)
- **Stress testing** (revenue decline, rate shock, combined worst-case scenarios)
- **Industry benchmarking** (comparison to SIC/NAICS industry medians)
- **Covenant auto-generation** (financial, reporting, affirmative, negative covenants calibrated to risk)
- **Portfolio concentration monitoring** (industry, geography, single borrower limits)
- **Tiered approval workflow** (Auto / VP / SVP / Committee based on loan size)
- **Hash-chained audit trail** (tamper-evident regulatory compliance log)

The system operates in mock mode without AWS credentials, generating deterministic credit bureau and financial data for demonstration purposes.

---

## 2. Architecture

```
                    +-------------------+
                    |   React/Tailwind  |
                    |    UI Dashboard   |
                    +--------+----------+
                             |
                    +--------v----------+
                    |   FastAPI Backend  |
                    |    (main.py)       |
                    +--------+----------+
                             |
              +--------------+--------------+
              |              |              |
     +--------v---+  +------v------+  +----v--------+
     |  Bedrock   |  | Analysis    |  | Auth &      |
     | Orchestrator| | Engine      |  | Workflow    |
     | (agent/)   |  | (analysis/) |  | (auth/)     |
     +--------+---+  +------+------+  +----+--------+
              |              |              |
     +--------v---+  +------v------+  +----v--------+
     |  8 Tools   |  | Credit      |  | Underwriting|
     | (toolSpec) |  | Bureau /    |  | Database    |
     |            |  | Financials  |  | (in-memory) |
     +------------+  +-------------+  +-------------+

                    +-------------------+
                    | MCP Server        |
                    | (Express/TS)      |
                    | Streamable HTTP   |
                    +-------------------+
```

### Data Flow

1. User submits a loan application via API or UI
2. System auto-loads financial statements (3-year history) and credit bureau reports (3 bureaus)
3. Agent orchestrator runs the analysis loop (up to 8 rounds of tool use)
4. Tools compute ratios, score creditworthiness, run stress tests, check benchmarks, generate covenants
5. System produces an `UnderwritingAnalysis` with risk rating and recommendation
6. Credit officer reviews and creates a decision (approve/decline/conditional)
7. Tiered approval workflow routes decision to the appropriate authority level
8. All actions are recorded in the hash-chained audit trail

---

## 3. Key Features

| Feature | Description |
|---|---|
| **Financial Ratio Engine** | 17 ratios: current ratio, quick ratio, D/E, interest coverage, DSCR, leverage, margins, ROE, ROA, DSO, asset turnover, EBITDA margin |
| **5C's Scorecard** | Weighted model: Character (20%), Capacity (30%), Capital (20%), Collateral (15%), Conditions (15%) with sub-factor granularity |
| **Stress Testing** | Revenue decline (-10%/-20%/-30%), rate shock (+200/+400 bps), combined worst-case. DSCR impact assessment per scenario |
| **Covenant Generation** | Auto-generated financial, reporting, affirmative, and negative covenants calibrated to risk rating |
| **Industry Benchmarks** | 12 industries with median ratios; percentile estimation; SIC/NAICS lookup |
| **Portfolio Concentration** | Industry, geography, single-borrower limits with breach detection |
| **Approval Workflow** | <$1M Auto, $1-10M VP, $10-50M SVP, >$50M Committee |
| **Audit Trail** | SHA-256 hash-chained immutable log; tamper detection; regulatory compliance |
| **Risk Ratings** | 7-tier scale: Excellent (85-100), Good (70-84), Acceptable (55-69), Watchlist (40-54), Substandard (25-39), Doubtful (10-24), Loss (0-9) |

---

## 4. Directory Structure

```
credit-underwriting-agent/
  main.py                    # FastAPI application, routes, serialization
  config.py                  # Pydantic Settings (CU_ env prefix)
  Dockerfile                 # Production container
  docker-compose.yml         # postgres + redis + api + mcp-server
  init.sql                   # PostgreSQL schema (production)
  requirements.txt           # Python dependencies
  requirements-test.txt      # Test dependencies
  pyproject.toml             # Project metadata, pytest config

  models/
    schemas.py               # All Pydantic models, enums, request/response types

  agent/
    orchestrator.py           # Bedrock Converse agent loop (run, run_streaming, mock)
    system_prompt.py          # Credit analyst persona and analysis protocol
    tools.py                  # 8 tool specs (toolSpec format) + execute_tool dispatcher

  analysis/
    ratio_engine.py           # 17 financial ratios + multi-year + trend analysis
    scorecard.py              # 5C's weighted scorecard (0-100) with sub-factors
    stress_test.py            # Revenue decline, rate shock, combined scenarios
    covenant_generator.py     # Auto-generates covenant packages by risk rating

  auth/
    audit_trail.py            # Hash-chained immutable audit log
    approval_workflow.py      # Tiered credit committee approval workflow

  integrations/
    underwriting_db.py        # In-memory database (async CRUD)
    credit_bureau.py          # Mock Experian/Equifax/TransUnion client
    financial_analysis.py     # Mock financial statement parser
    industry_data.py          # Industry benchmark database (12 SIC codes)

  risk/
    concentration.py          # Portfolio concentration analyzer

  mcp-server/
    src/
      server.ts               # Express 5 + Streamable HTTP MCP server
      tools/index.ts           # 10 MCP tools (8 analysis + list/get)
    package.json
    tsconfig.json

  ui/
    src/
      App.tsx                  # Page-based navigation
      api/client.ts            # API client
      components/              # Dashboard, ApplicationForm, AnalysisView,
                               # DecisionPanel, CovenantEditor, PortfolioView,
                               # AuditTrail, StatusBadge, Layout
    package.json
    tailwind.config.js
    vite.config.ts

  tests/
    conftest.py               # Shared fixtures, DB cleanup, sample factories
    test_schemas.py            # 36 tests: model validation, enums, defaults
    test_ratio_engine.py       # 28 tests: ratio computation, trends
    test_scorecard.py          # 25 tests: 5C's scoring, ratings, mitigants
    test_stress_test.py        # 23 tests: scenarios, pass/fail, custom configs
    test_covenant_generator.py # 30 tests: financial/reporting/affirmative/negative covenants
    test_credit_bureau.py      # 20 tests: known businesses, bureau variation, unknowns
    test_financial_analysis.py # 16 tests: statement structure, synthetic generation
    test_industry_data.py      # 18 tests: benchmark lookup, comparisons, industries
    test_concentration.py      # 11 tests: portfolio limits, breaches, pro-forma
    test_approval_workflow.py  # 26 tests: tiered approval, decisions, committee flow
    test_audit_trail.py        # 18 tests: hash chain, verification, retrieval
    test_underwriting_db.py    # 28 tests: CRUD operations, pagination, filters
    test_tools.py              # 26 tests: tool specs, dispatcher, implementations
    test_orchestrator.py       # 16 tests: mock mode, streaming, message building
    test_api_routes.py         # 19 tests: HTTP endpoints, validation, workflows
    test_integration.py        # 10 tests: end-to-end pipelines
```

---

## 5. Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3.11+, FastAPI, Pydantic v2, uvicorn |
| **AI Orchestration** | Amazon Bedrock Converse API, Claude Sonnet 4 |
| **MCP Server** | TypeScript, Express 5, Streamable HTTP, zod |
| **UI** | React 18, TypeScript, Tailwind CSS, Vite |
| **Database** | In-memory (development), PostgreSQL (production) |
| **Cache** | Redis (production) |
| **Container** | Docker, docker-compose |
| **Testing** | pytest, pytest-asyncio, httpx (ASGI transport) |

---

## 6. Getting Started

### Prerequisites

- Python 3.11+
- Node.js 20+ (for MCP server and UI)

### Backend

```bash
cd credit-underwriting-agent

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the server (mock mode - no AWS credentials needed)
python main.py
# Server starts at http://localhost:8000
```

### MCP Server

```bash
cd mcp-server
npm install
npm run dev
# MCP server starts at http://localhost:3001
```

### UI

```bash
cd ui
npm install
npm run dev
# UI starts at http://localhost:5173
```

### Docker (Full Stack)

```bash
docker-compose up --build
# API: http://localhost:8000
# MCP: http://localhost:3001
# UI:  http://localhost:5173
```

---

## 7. Configuration

All settings use the `CU_` environment variable prefix. Key settings:

| Variable | Default | Description |
|---|---|---|
| `CU_APP_NAME` | Credit Underwriting Agent | Application name |
| `CU_PORT` | 8000 | API server port |
| `CU_DEBUG` | false | Debug mode |
| `CU_AWS_REGION` | us-east-1 | Bedrock region |
| `CU_BEDROCK_MODEL_ID` | anthropic.claude-sonnet-4-20250514 | LLM model |
| `CU_AUTO_APPROVE_MAX_AMOUNT` | 1,000,000 | Auto-approval threshold |
| `CU_VP_APPROVAL_MAX_AMOUNT` | 10,000,000 | VP approval threshold |
| `CU_SVP_APPROVAL_MAX_AMOUNT` | 50,000,000 | SVP approval threshold |
| `CU_MIN_CREDIT_SCORE` | 620 | Minimum credit score |
| `CU_MIN_DSCR` | 1.25 | Minimum DSCR for approval |
| `CU_MAX_LEVERAGE_RATIO` | 4.0 | Maximum debt/equity |
| `CU_MAX_PORTFOLIO_CONCENTRATION_PCT` | 25.0 | Max industry concentration (%) |
| `CU_MAX_SINGLE_BORROWER_PCT` | 10.0 | Max single borrower exposure (%) |

Create a `.env` file in the project root for local overrides.

---

## 8. API Reference

### Applications

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/applications` | Submit a new loan application |
| `GET` | `/applications` | List applications (paginated, filterable) |
| `GET` | `/applications/{id}` | Get application detail |
| `POST` | `/applications/{id}/analyze` | Trigger AI underwriting analysis |

### Analysis

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/analyses/{id}` | Get analysis results (ratios, scorecard, stress test) |

### Decisions

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/decisions` | Create a credit decision |
| `POST` | `/decisions/{id}/approve` | Credit committee approval |

### Covenants

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/covenants/{application_id}` | Get or generate covenant package |

### Portfolio

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/portfolio/concentration` | Portfolio concentration report |

### Audit

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/audit/{entity_type}/{entity_id}` | Audit trail for an entity (with chain verification) |
| `GET` | `/audit/recent` | Recent audit activity |

### Agent

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/agent/chat` | Chat with the underwriting agent |

### Health

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check |

---

## 9. Agent Tools

The agent has access to 8 specialized tools, invoked via Bedrock Converse tool_use:

| Tool | Purpose |
|---|---|
| `get_credit_report` | Pull multi-bureau credit data (Experian, Equifax, TransUnion) |
| `analyze_financials` | Parse 3-year financial statements (income statement, balance sheet, cash flow) |
| `calculate_ratios` | Compute 17 financial ratios with year-over-year trends |
| `score_creditworthiness` | Apply 5C's credit scorecard (0-100 weighted score) |
| `run_stress_test` | Revenue decline, rate shock, and combined stress scenarios |
| `check_industry_benchmarks` | Compare ratios to industry medians by SIC/NAICS code |
| `generate_covenants` | Auto-generate covenant package based on risk profile |
| `check_concentration` | Check portfolio concentration impact of proposed loan |

The agent loop runs up to 8 rounds, calling tools as needed to build a comprehensive analysis narrative. When Bedrock is unavailable, the system falls back to mock mode that executes credit report and financial analysis tools directly.

---

## 10. 5C's Credit Scorecard

The scorecard model assigns a composite score (0-100) using five weighted factors:

### Character (20%)
- Years in business (25%)
- Management experience (20%)
- Credit history / bureau score (35%)
- Payment index (20%)

### Capacity (30%)
- DSCR (40%)
- Interest coverage (25%)
- Operating margin (20%)
- Liquidity / current ratio (15%)

### Capital (20%)
- Debt-to-equity (35%)
- Return on equity (25%)
- Working capital (20%)
- Guarantor strength (20%)

### Collateral (15%)
- LTV ratio (60%)
- Collateral type quality (40%)

### Conditions (15%)
- Industry risk (30%)
- Loan type suitability (20%)
- Loan/revenue ratio (25%)
- Purpose clarity (25%)

### Risk Rating Scale

| Rating | Score Range | Description |
|---|---|---|
| Excellent | 85-100 | Minimal risk. Standard terms. |
| Good | 70-84 | Low risk. Standard terms with routine monitoring. |
| Acceptable | 55-69 | Moderate risk. Enhanced covenants recommended. |
| Watchlist | 40-54 | Elevated risk. Additional collateral/guarantees required. |
| Substandard | 25-39 | High risk. Decline or restructure with significant mitigation. |
| Doubtful | 10-24 | Very high risk. Decline recommended. |
| Loss | 0-9 | Expected loss. Decline. |

---

## 11. Stress Testing

The stress test engine evaluates borrower resilience under adverse scenarios:

### Revenue Decline Scenarios
- **-10%**: Mild recession
- **-20%**: Moderate downturn
- **-30%**: Severe recession

Assumes 60% variable cost ratio (operating leverage adjustment).

### Rate Shock Scenarios
- **+200 bps**: Moderate tightening
- **+400 bps**: Severe tightening

Applied to 50% of outstanding debt (floating-rate assumption) plus proposed new debt.

### Combined Worst-Case
Maximum revenue decline + maximum rate shock simultaneously.

Each scenario reports:
- Stressed DSCR
- Pass/fail against minimum DSCR threshold (1.0x)
- Impact narrative

Overall assessment: PASS (all scenarios pass), MARGINAL PASS (1 failure), FAIL (2+ failures).

---

## 12. Covenant Generation

Covenants are auto-generated and calibrated to the borrower's risk rating:

### Financial Covenants
- Minimum DSCR (1.20x excellent to 2.00x doubtful)
- Maximum leverage ratio (4.0x excellent to 1.5x doubtful)
- Minimum current ratio (1.10x to 1.50x)
- Minimum interest coverage ratio (2.0x to 5.0x)
- Maximum capital expenditures (watchlist+ only)

### Reporting Covenants
- Annual financial statements (audited for loans >= $5M)
- Quarterly or monthly interim statements (monthly for watchlist+)
- Covenant compliance certificates
- Annual tax returns
- Insurance certificates

### Affirmative Covenants
- Maintenance of corporate existence
- Payment of taxes
- Maintenance of insurance
- Compliance with laws
- Maintenance of collateral (secured loans)

### Negative Covenants
- Limitation on indebtedness
- Limitation on liens
- Limitation on M&A
- Limitation on dividends (watchlist+ only)
- Key person covenant (watchlist/substandard only)

---

## 13. MCP Server

The Model Context Protocol (MCP) server exposes the credit underwriting tools to any MCP-compatible client (Claude Desktop, VS Code extensions, custom agents).

**Transport**: Streamable HTTP at `http://localhost:3001/mcp`
**Auth**: Bearer token (`CU_MCP_BEARER_TOKEN`)

### Available MCP Tools

All 8 agent tools plus:
- `list_applications` - List loan applications
- `get_analysis` - Get analysis results by ID

### Example Usage

```bash
# List tools
curl -X POST http://localhost:3001/mcp \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"tools/list","id":1}'
```

---

## 14. UI Dashboard

The React/Tailwind UI provides:

- **Dashboard**: Portfolio statistics, recent applications, quick actions
- **Application Form**: Multi-step borrower and loan detail entry
- **Application Detail**: Borrower info, loan terms, trigger analysis
- **Analysis View**: Tabbed display (scorecard, ratios, stress test, agent narrative)
- **Decision Panel**: Create and approve credit decisions
- **Covenant Editor**: Grouped covenant display by type
- **Portfolio View**: Concentration tables with breach indicators
- **Audit Trail**: Recent activity log

Dark theme with credit-accent color palette. Responsive layout with sidebar navigation.

---

## 15. Testing

### Test Suite Summary

- **16 test files**, **350 test functions**
- Covers all backend components: models, analysis engines, integrations, auth, API routes, agent tools, orchestrator
- End-to-end integration tests for complete underwriting pipelines

### Running Tests

```bash
# Install test dependencies
pip install -r requirements-test.txt

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run a specific test file
pytest tests/test_scorecard.py

# Run only integration tests
pytest -m integration

# Run with coverage (requires pytest-cov)
pytest --cov=. --cov-report=term-missing

# Skip slow tests
pytest -m "not slow"
```

### Test Organization

| File | Tests | Covers |
|---|---|---|
| `test_schemas.py` | 36 | Pydantic models, enums, validation, defaults |
| `test_ratio_engine.py` | 28 | Financial ratio computation, multi-year, trends |
| `test_scorecard.py` | 25 | 5C's scoring, rating thresholds, mitigants |
| `test_stress_test.py` | 23 | Revenue decline, rate shock, combined, custom |
| `test_covenant_generator.py` | 30 | All 4 covenant types, risk calibration |
| `test_credit_bureau.py` | 20 | Known businesses, bureau variation, synthetic |
| `test_financial_analysis.py` | 16 | Statement structure, synthetic generation |
| `test_industry_data.py` | 18 | Benchmark lookup, comparisons, industries |
| `test_concentration.py` | 11 | Portfolio limits, breaches, pro-forma |
| `test_approval_workflow.py` | 26 | Tiered approval, auto-approve, committee flow |
| `test_audit_trail.py` | 18 | Hash chain, tamper detection, retrieval |
| `test_underwriting_db.py` | 28 | CRUD, pagination, filtering, cleanup |
| `test_tools.py` | 26 | Tool specs, dispatcher, all 8 implementations |
| `test_orchestrator.py` | 16 | Mock mode, streaming, message building |
| `test_api_routes.py` | 19 | All HTTP endpoints, validation errors |
| `test_integration.py` | 10 | Full pipeline, multi-component workflows |

### Key Test Fixtures (conftest.py)

- `clean_db` (autouse) - Resets in-memory DB before/after each test
- `sample_borrower` / `distressed_borrower` - Pre-configured borrower entities
- `sample_application` / `large_application` / `small_application` - Various loan sizes
- `healthy_statements` / `distressed_statements` - 3-year financial data
- `good_credit_report` / `poor_credit_report` - Bureau reports
- `funded_application` - Application with financials + credit reports loaded
- `mock_bedrock` - Patches Bedrock client for offline testing
- `async_client` - HTTPX async client bound to FastAPI ASGI app

## Model provider

This agent talks to the model through [`model_gateway.py`](model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
