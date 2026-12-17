# Litigation Risk Assessment AI Agent

An enterprise-grade AI agent that predicts litigation outcomes, estimates damages exposure,
evaluates settlement strategies, and monitors case portfolios. Built with **AWS Bedrock Claude**
for intelligent multi-turn reasoning, **FastAPI** for the backend, **React + TypeScript** for
the UI, and a **Model Context Protocol (MCP)** server for Claude Desktop integration.

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Key Features](#key-features)
4. [Domain Services](#domain-services)
5. [Agent Tools](#agent-tools)
6. [Tech Stack](#tech-stack)
7. [Project Structure](#project-structure)
8. [Getting Started](#getting-started)
9. [Configuration](#configuration)
10. [API Reference](#api-reference)
11. [Authentication and RBAC](#authentication-and-rbac)
12. [MCP Server](#mcp-server)
13. [Testing](#testing)
14. [Infrastructure](#infrastructure)
15. [Domain Concepts](#domain-concepts)
16. [Contributing](#contributing)

---

## Overview

The Litigation Risk Assessment Agent assists legal teams and corporate counsel in making
data-driven decisions about active and potential litigation. It combines quantitative risk
models with AI-powered analysis to provide:

- **Risk Scoring**: 16-factor weighted model producing a 0-100 composite score across
  liability, damages, procedural, and strategic categories.
- **Damages Estimation**: Three-tier analysis (compensatory, punitive, statutory) with
  probability-weighted expected values and state-specific caps.
- **Settlement Strategy**: BATNA/ZOPA analysis, Nash Bargaining Solution, decision tree
  modeling, and scenario comparison.
- **Reserve Calculation**: ASC 450 / IAS 37 compliant accrual with disclosure language
  generation and quarterly change tracking.
- **Monte Carlo Simulation**: Probabilistic outcome modeling with VaR, CVaR, histogram,
  and tornado sensitivity charts.
- **Portfolio Analytics**: Aggregate exposure tracking, HHI concentration analysis, aging
  analysis, and trend identification.
- **Case Precedent Search**: 25-entry case law database with Jaccard similarity scoring
  and outcome statistics.

The agent uses the **AWS Bedrock Converse API** tool-calling loop: it receives case facts,
reasons about what analyses to perform, invokes the appropriate tools, inspects results,
and synthesizes a final recommendation -- all in a multi-turn conversation.

---

## Architecture

```
+-------------------+       +------------------+       +-------------------+
|    React UI       | <---> |  FastAPI Backend  | <---> |  PostgreSQL DB    |
|  (TypeScript +    |  REST |  (async, RBAC)    |       |  (SQLAlchemy)     |
|   Tailwind CSS)   |       +--------+---------+       +-------------------+
+-------------------+                |
                                     | Bedrock Converse API
                                     v
                            +------------------+
                            |  AWS Bedrock     |
                            |  Claude 3.5      |
                            |  Sonnet v2       |
                            +--------+---------+
                                     |
                              Tool-calling loop
                                     |
                    +----------------+----------------+
                    |        |        |        |      |
                    v        v        v        v      v
               assess_   estimate  search   calc   model
               liability damages   prec.    settle  scenarios
                                   ...and 3 more tools
```

The MCP Server provides a separate integration path for Claude Desktop:

```
+--------------------+       +------------------+       +-------------------+
| Claude Desktop     | <---> |  MCP Server      | <---> |  Domain Services  |
| (stdin/stdout)     |  MCP  |  (JSON-RPC 2.0)  |       |  (Python)         |
+--------------------+       +------------------+       +-------------------+
```

---

## Key Features

| Feature                          | Description                                                    |
|----------------------------------|----------------------------------------------------------------|
| Multi-factor risk scoring        | 16 factors, 4 categories, weighted composite score 0-100       |
| Three-tier damages estimation    | Compensatory + punitive + statutory with state-specific caps   |
| BMW v. Gore punitive analysis    | Three guideposts with constitutional ratio constraints         |
| BATNA / ZOPA settlement          | Present-value adjusted, Nash Bargaining Solution               |
| Decision tree modeling           | 3-branch tree: settle, trial, trial+appeal with expected values|
| ASC 450 / IAS 37 reserves       | Probability classification, accrual, disclosure text           |
| Monte Carlo simulation           | LogNormal damages, Bernoulli liability, VaR/CVaR              |
| Tornado sensitivity charts       | Factor-by-factor impact analysis for key inputs                |
| Case precedent database          | 25 real case law entries with Jaccard similarity matching      |
| Portfolio HHI concentration      | Herfindahl-Hirschman Index by type, jurisdiction, counsel      |
| Multi-turn agent loop            | Bedrock Converse with automatic tool invocation                |
| Role-based access control        | 5 roles with granular permissions (JWT)                        |
| Audit trail                      | Complete action logging with export capability                 |
| MCP server                       | Claude Desktop integration via Model Context Protocol          |

---

## Domain Services

### 1. Risk Scorer (`risk_scorer.py`)

Implements a 16-factor weighted risk scoring model:

**Categories and Weights:**
- Liability (40%): legal theory strength, factual support, adverse evidence, comparative fault
- Damages (25%): quantum, certainty, punitive risk, fee shifting
- Procedural (20%): jurisdiction favorability, judge history, litigation stage, class cert risk
- Strategic (15%): publicity risk, regulatory exposure, precedent risk, business impact

Each factor scores 1-10. Category scores are weighted averages, normalized to 0-100. Risk
levels: low (0-25), moderate (26-50), high (51-75), critical (76-100).

Includes case-type calibration (antitrust premium, patent willfulness, securities class
action survival rates) and factor sensitivity analysis for tornado charts.

### 2. Damages Estimator (`damages_estimator.py`)

Three-tier damages computation:

- **Compensatory**: Lost profits (but-for analysis), consequential (Hadley v. Baxendale),
  reliance/out-of-pocket. Multi-plaintiff sub-linear scaling.
- **Punitive**: BMW v. Gore guideposts, State Farm v. Campbell ratio, state-specific caps
  for 15 jurisdictions, repeat offender enhancement, wealth factor.
- **Statutory**: Per-violation penalties for 7 statutes (TCPA, FCRA, CAN-SPAM, FDCPA,
  FLSA, ADA, Title VII), employer size caps, class action caps.
- **Treble Damages**: Antitrust, RICO, patent willful, Lanham Act, FCA.
- **Fee Shifting**: Lodestar method with prevailing probability adjustment.

Returns probability-weighted expected value using triangular distribution approximation.

### 3. Precedent Analyzer (`precedent_analyzer.py`)

Database of 25 real case law entries across 6 case types (employment, patent, securities,
antitrust, product liability, contract). Features:

- **Jaccard Similarity**: Matches on case type, claim types, fact tags, and jurisdiction.
- **Outcome Statistics**: Win rates, average damages, class action rates.
- **Trend Analysis**: Era-based grouping (pre-2000, 2000-2010, 2010-2020, 2020+).
- **Distinguishing Factors**: Identifies key differences from comparable cases.

### 4. Settlement Advisor (`settlement_advisor.py`)

BATNA/ZOPA-based settlement analysis:

- **BATNA Calculation**: Present-value adjusted, role-aware (defendant vs. plaintiff).
- **ZOPA**: Zone of Possible Agreement with gap analysis when ZOPA does not exist.
- **Nash Bargaining**: Asymmetric bargaining power solution.
- **Decision Tree**: Three-branch model (settle, trial, trial+appeal) with expected values.
- **Cost Projection**: Phase-by-phase litigation costs for simple/complex/mega cases.
- **Scenario Comparison**: Early settlement, late settlement, trial win, trial loss.

### 5. Reserve Calculator (`reserve_calculator.py`)

Financial reserve estimation per accounting standards:

- **ASC 450 (US GAAP)**: Probable (>75%), reasonably possible (25-75%), remote (<25%).
  Accrue at low end of range.
- **IAS 37 (IFRS)**: Probable (>50%), possible (10-50%), remote (<10%).
  Accrue at best estimate.
- **Components**: Damages + defense costs + prejudgment interest.
- **Disclosure Generation**: Standard-specific financial statement language.
- **Quarterly Tracking**: Change classification (significant/moderate/minor).
- **Portfolio Aggregate**: Correlation-adjusted reserve with variance formula.

### 6. Portfolio Analyzer (`portfolio_analyzer.py`)

Aggregate analytics across the litigation portfolio:

- **Summary**: Total cases, exposure, reserves, reserve adequacy ratio.
- **Concentration**: HHI by case type, jurisdiction, business unit, outside counsel.
- **Aging**: Bucketed by duration (0-6mo, 6-12mo, 1-2yr, 2-3yr, 3+ yr).
- **Trends**: Monthly exposure and case count time series.
- **Cost Analysis**: Total defense spend, cost per case, budget utilization.
- **Risk Distribution**: Histogram of scores, level counts, avg by type.

### 7. Audit Service (`audit_service.py`)

Complete audit trail:

- **Logging**: Every action (create, read, update, delete, assess, analyze) with user,
  IP, timestamp, and details.
- **Querying**: Filtered, paginated retrieval by user, action, resource, date range.
- **Summary**: Action counts and top users for a case.
- **Export**: Formatted audit data for compliance reporting.

---

## Agent Tools

The agent has 8 tools registered for the Bedrock Converse tool-calling loop:

| Tool                    | Description                                            | Key Inputs                          |
|-------------------------|--------------------------------------------------------|-------------------------------------|
| `assess_liability`      | Score 16 risk factors, produce composite risk score    | case_facts, claim_types, case_type  |
| `estimate_damages`      | Calculate damages ranges with expected value           | claimed_amount, claim_types         |
| `search_precedents`     | Find similar cases with outcome stats                  | case_type, claim_types              |
| `calculate_settlement`  | BATNA/ZOPA analysis with Nash point                    | expected_judgment, probability, costs|
| `estimate_reserves`     | ASC 450 / IAS 37 reserve computation                   | damages range, probability_of_loss  |
| `analyze_jurisdiction`  | Jurisdictional advantage/disadvantage evaluation       | jurisdiction_state, case_type       |
| `assess_discovery_risk` | Discovery phase risk assessment                        | document_risk, witness_risk         |
| `model_scenarios`       | Monte Carlo simulation with tornado sensitivity        | liability_prob, damages_mean/std    |

---

## Tech Stack

| Layer          | Technology                                                    |
|----------------|---------------------------------------------------------------|
| AI Engine      | AWS Bedrock Claude 3.5 Sonnet v2 (Converse API)              |
| Backend        | Python 3.12, FastAPI, async SQLAlchemy, Pydantic v2           |
| Database       | PostgreSQL 16 with JSONB columns and indexes                  |
| Auth           | JWT (HS256) with role-based permissions                       |
| Frontend       | React 18, TypeScript, Tailwind CSS, Recharts, Vite            |
| MCP Server     | JSON-RPC 2.0 over stdin/stdout                                |
| Infrastructure | Docker Compose, Terraform (ECS, RDS, ALB, ECR)               |
| Testing        | pytest, pytest-asyncio (255+ test functions)                  |

---

## Project Structure

```
litigation-risk-agent/
+-- README.md
+-- docker-compose.yml
+-- backend/
|   +-- Dockerfile
|   +-- requirements.txt
|   +-- app/
|       +-- __init__.py
|       +-- config.py                # Pydantic-settings configuration
|       +-- database.py              # Async SQLAlchemy engine
|       +-- models.py                # 7 SQLAlchemy ORM models
|       +-- schemas.py               # Pydantic request/response schemas
|       +-- auth.py                  # JWT auth, RBAC, demo users
|       +-- main.py                  # FastAPI application entry point
|       +-- services/
|       |   +-- risk_scorer.py       # 16-factor weighted scoring
|       |   +-- damages_estimator.py # Three-tier damages engine
|       |   +-- precedent_analyzer.py# Case law similarity search
|       |   +-- settlement_advisor.py# BATNA/ZOPA/Nash analysis
|       |   +-- reserve_calculator.py# ASC 450 / IAS 37 reserves
|       |   +-- portfolio_analyzer.py# Portfolio-level analytics
|       |   +-- audit_service.py     # Audit logging and export
|       |   +-- agent.py             # Bedrock Converse agent loop
|       +-- tools/
|       |   +-- tool_registry.py     # 8-tool dispatch table
|       |   +-- assess_liability.py
|       |   +-- estimate_damages.py
|       |   +-- search_precedents.py
|       |   +-- calculate_settlement.py
|       |   +-- estimate_reserves.py
|       |   +-- analyze_jurisdiction.py
|       |   +-- assess_discovery_risk.py
|       |   +-- model_scenarios.py
|       +-- routes/
|           +-- cases.py             # CRUD endpoints
|           +-- risk.py              # Risk assessment endpoints
|           +-- damages.py           # Damages analysis endpoints
|           +-- portfolio.py         # Portfolio endpoints
|           +-- audit.py             # Audit log endpoints
+-- mcp_server/
|   +-- server.py                    # MCP JSON-RPC protocol handler
|   +-- handlers.py                  # Service bridge
|   +-- requirements.txt
+-- ui/
|   +-- Dockerfile
|   +-- package.json
|   +-- vite.config.ts
|   +-- tailwind.config.js
|   +-- tsconfig.json
|   +-- src/
|       +-- App.tsx                  # Router and auth state
|       +-- api.ts                   # Axios client with JWT
|       +-- types.ts                 # TypeScript interfaces
|       +-- index.css                # Tailwind directives
|       +-- components/
|       |   +-- Layout.tsx           # Sidebar navigation
|       |   +-- CaseIntake.tsx       # Case creation form
|       |   +-- RiskScorecard.tsx    # Radar chart, factor bars
|       |   +-- DamagesCalculator.tsx# Bar chart, components table
|       |   +-- PrecedentBrowser.tsx # Outcome stats, similarity cards
|       |   +-- SettlementAnalysis.tsx# BATNA/ZOPA visualization
|       |   +-- PortfolioDashboard.tsx# Pie chart, risk distribution
|       |   +-- ReserveTracker.tsx   # Reserve classification, disclosure
|       |   +-- ScenarioModeler.tsx  # Histogram, tornado chart
|       |   +-- AuditLog.tsx         # Filtered table with pagination
|       +-- hooks/
|           +-- useCases.ts
|           +-- useRisk.ts
|           +-- usePortfolio.ts
+-- terraform/
|   +-- main.tf                      # VPC, ECS, RDS, ECR, IAM, ALB
|   +-- variables.tf
|   +-- outputs.tf
+-- tests/
    +-- conftest.py
    +-- test_risk_scorer.py          # ~30 tests
    +-- test_damages_estimator.py    # ~28 tests
    +-- test_precedent_analyzer.py   # ~22 tests
    +-- test_settlement_advisor.py   # ~22 tests
    +-- test_reserve_calculator.py   # ~22 tests
    +-- test_portfolio_analyzer.py   # ~22 tests
    +-- test_scenario_modeler.py     # ~18 tests
    +-- test_agent.py                # ~20 tests
    +-- test_routes.py               # ~25 tests
    +-- test_audit.py                # ~15 tests
    +-- test_mcp_server.py           # ~16 tests
    +-- test_integration.py          # ~18 tests
```

---

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- Docker and Docker Compose (for containerized deployment)
- AWS account with Bedrock access (Claude 3.5 Sonnet v2)

### Quick Start with Docker Compose

```bash
# Clone and enter the project
cd litigation-risk-agent

# Set environment variables
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
export JWT_SECRET_KEY=$(openssl rand -hex 32)

# Start all services
docker compose up --build

# The application will be available at:
#   UI:      http://localhost:5173
#   API:     http://localhost:8000
#   MCP:     http://localhost:8001
```

### Local Development

**Backend:**

```bash
cd backend

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set up PostgreSQL (via Docker or local install)
docker run -d --name litigation-pg \
  -e POSTGRES_DB=litigation_risk \
  -e POSTGRES_USER=litigation \
  -e POSTGRES_PASSWORD=litigation \
  -p 5432:5432 postgres:16-alpine

# Run the backend
uvicorn app.main:app --reload --port 8000
```

**Frontend:**

```bash
cd ui

# Install dependencies
npm install

# Start dev server
npm run dev
```

**Run Tests:**

```bash
# From project root
cd tests
pip install pytest pytest-asyncio

# Run all tests
pytest -v

# Run specific test file
pytest test_risk_scorer.py -v

# Run with coverage
pytest --cov=app --cov-report=html
```

---

## Configuration

All configuration is via environment variables, managed by Pydantic Settings:

| Variable                 | Default                          | Description                      |
|--------------------------|----------------------------------|----------------------------------|
| `DATABASE_URL`           | `postgresql+asyncpg://...`       | Async PostgreSQL connection URL  |
| `AWS_REGION`             | `us-east-1`                      | AWS region for Bedrock           |
| `AWS_ACCESS_KEY_ID`      | (required)                       | AWS credentials                  |
| `AWS_SECRET_ACCESS_KEY`  | (required)                       | AWS credentials                  |
| `BEDROCK_MODEL_ID`       | `anthropic.claude-3-5-sonnet...` | Bedrock model identifier         |
| `BEDROCK_MAX_TOKENS`     | `4096`                           | Max tokens per Bedrock response  |
| `BEDROCK_TEMPERATURE`    | `0.1`                            | Sampling temperature             |
| `JWT_SECRET_KEY`         | (change in production)           | Secret for JWT signing           |
| `JWT_ALGORITHM`          | `HS256`                          | JWT algorithm                    |
| `JWT_EXPIRATION_MINUTES` | `480`                            | Token lifetime (8 hours)         |
| `CORS_ORIGINS`           | `["http://localhost:5173"]`      | Allowed CORS origins             |
| `MONTE_CARLO_SIMULATIONS`| `10000`                          | Default simulation count         |
| `LOG_LEVEL`              | `INFO`                           | Logging level                    |
| `ENVIRONMENT`            | `development`                    | Environment name                 |

---

## API Reference

### Authentication

```
POST /auth/login          # Login with username/password, returns JWT
GET  /auth/me             # Get current user info
```

### Cases

```
POST   /api/cases                        # Create a new case
GET    /api/cases                        # List cases (filtered, paginated)
GET    /api/cases/{case_id}              # Get case details
PUT    /api/cases/{case_id}              # Update a case
DELETE /api/cases/{case_id}              # Delete a case (admin only)
```

### Risk Assessment

```
POST /api/risk/assess                    # Run risk assessment
GET  /api/risk/assessments/{case_id}     # Get assessments for a case
POST /api/risk/agent                     # Run full AI agent analysis
POST /api/risk/scenarios                 # Run Monte Carlo scenarios
```

### Damages

```
POST /api/damages/estimate               # Estimate damages
GET  /api/damages/analyses/{case_id}     # Get damages analyses
POST /api/damages/settlement             # Analyze settlement
```

### Portfolio

```
GET  /api/portfolio/summary              # Portfolio summary
GET  /api/portfolio/concentration        # Concentration analysis
POST /api/portfolio/reserves             # Create reserve entry
```

### Audit

```
GET  /api/audit/entries                  # List audit entries
GET  /api/audit/summary/{case_id}        # Audit summary for case
GET  /api/audit/export                   # Export audit data
```

### Health

```
GET /health                              # Health check
```

---

## Authentication and RBAC

The system implements role-based access control with 5 predefined roles:

| Role                  | Level | Key Permissions                                      |
|-----------------------|-------|------------------------------------------------------|
| `admin`               | 100   | Full access: cases, risk, damages, reserves, users   |
| `general_counsel`     | 80    | Cases CRUD, risk, damages, reserves approval         |
| `litigation_attorney` | 60    | Cases read/write, risk read/write, damages read      |
| `risk_analyst`        | 40    | Cases read, risk read/write, damages read, portfolio |
| `finance`             | 20    | Cases read, reserves read, portfolio read            |

**Demo Users (development only):**

| Username       | Password       | Role                  |
|----------------|----------------|-----------------------|
| `admin`        | `admin123`     | admin                 |
| `gc_smith`     | `counsel123`   | general_counsel       |
| `atty_jones`   | `attorney123`  | litigation_attorney   |
| `analyst_lee`  | `analyst123`   | risk_analyst          |
| `fin_chen`     | `finance123`   | finance               |

---

## MCP Server

The MCP (Model Context Protocol) server allows Claude Desktop to use the litigation
risk tools directly. It implements JSON-RPC 2.0 over stdin/stdout.

### Available MCP Tools

| Tool                           | Description                                       |
|--------------------------------|---------------------------------------------------|
| `assess_litigation_risk`       | Run risk assessment on case facts                 |
| `estimate_litigation_damages`  | Calculate damages with three-tier analysis        |
| `calculate_settlement_range`   | BATNA/ZOPA settlement analysis                    |
| `search_case_precedents`       | Find and analyze similar cases                    |
| `estimate_litigation_reserves` | Calculate accounting reserves                     |
| `run_monte_carlo_simulation`   | Probabilistic outcome simulation                  |

### Claude Desktop Configuration

Add to your Claude Desktop `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "litigation-risk": {
      "command": "python",
      "args": ["/path/to/litigation-risk-agent/mcp_server/server.py"],
      "env": {
        "AWS_REGION": "us-east-1"
      }
    }
  }
}
```

---

## Testing

The project includes **255+ test functions** across 12 test files:

| Test File                    | Count | Coverage Area                              |
|------------------------------|-------|--------------------------------------------|
| `test_risk_scorer.py`        | ~30   | Factor scoring, categories, calibration    |
| `test_damages_estimator.py`  | ~28   | Compensatory, punitive, statutory, treble  |
| `test_precedent_analyzer.py` | ~22   | Similarity, search, statistics, trends     |
| `test_settlement_advisor.py` | ~22   | BATNA, ZOPA, Nash, decision tree, costs    |
| `test_reserve_calculator.py` | ~22   | ASC 450, IAS 37, disclosure, quarterly     |
| `test_portfolio_analyzer.py` | ~22   | Summary, HHI, aging, risk distribution     |
| `test_scenario_modeler.py`   | ~18   | Monte Carlo, tornado, seed reproducibility |
| `test_agent.py`              | ~20   | Prompt building, parsing, tool dispatch    |
| `test_routes.py`             | ~25   | Auth, roles, schema validation             |
| `test_audit.py`              | ~15   | Audit formatting, fields, sorting          |
| `test_mcp_server.py`         | ~16   | MCP protocol, tool calls, errors           |
| `test_integration.py`        | ~18   | End-to-end cross-service workflows         |

### Running Tests

```bash
# All tests
pytest tests/ -v

# With coverage report
pytest tests/ --cov=backend/app --cov-report=term-missing

# Specific service
pytest tests/test_risk_scorer.py -v

# Integration only
pytest tests/test_integration.py -v

# Async tests
pytest tests/test_agent.py tests/test_mcp_server.py -v
```

---

## Infrastructure

### Docker Compose

The `docker-compose.yml` defines 4 services:

- **postgres**: PostgreSQL 16 Alpine with health check
- **backend**: FastAPI application, depends on postgres
- **mcp_server**: MCP protocol server
- **ui**: React app served by nginx, proxies API to backend

### Terraform (AWS)

The `terraform/` directory provisions:

- **VPC**: Public and private subnets across 2 AZs
- **ECS Fargate**: Backend and MCP server tasks
- **RDS PostgreSQL**: Multi-AZ database instance
- **ECR**: Container registries for backend, MCP, and UI images
- **ALB**: Application Load Balancer with health checks
- **IAM**: Bedrock InvokeModel permission for ECS tasks
- **CloudWatch**: Log groups for all services

```bash
cd terraform
terraform init
terraform plan -var="db_password=your_secure_password"
terraform apply
```

---

## Domain Concepts

### Risk Scoring Model

The 16-factor model uses a two-level weighted average:

1. **Factor Level**: Each factor scores 1-10, weighted within its category.
2. **Category Level**: Category scores weighted by overall importance.
3. **Normalization**: Raw 1-10 average mapped to 0-100 via `(score - 1) / 9 * 100`.
4. **Calibration**: Case-type-specific adjustments (e.g., antitrust +3-8 points).

Confidence is computed from factor score variance -- lower variance indicates more
certain assessment.

### Damages Methodology

Compensatory damages use a combined evidence factor:
```
combined_factor = (fact_strength / 10 + doc_quality / 10) / 2
lost_profits_mid = claimed_amount * 0.6 * combined_factor
```

Punitive damages follow BMW v. Gore:
1. Reprehensibility (egregiousness score)
2. Ratio to compensatory (State Farm: 4:1 close to limit)
3. Civil penalties comparison

Constitutional single-digit multiplier ceiling per State Farm v. Campbell.

### Settlement Economics

BATNA for defendant: `(prob_losing * PV_judgment) + remaining_costs`
BATNA for plaintiff: `(prob_winning * PV_judgment) - remaining_costs`

ZOPA exists when defendant BATNA > plaintiff BATNA. Nash Bargaining Solution splits
the surplus based on bargaining power:
```
nash_point = plaintiff_batna + plaintiff_power * (defendant_batna - plaintiff_batna)
```

### Reserve Accounting

**ASC 450** (US GAAP): Accrue when loss is "probable" (>75%) and estimable. Use low
end of range when no single best estimate exists.

**IAS 37** (IFRS): Recognize provision when outflow is "probable" (>50%). Use best
estimate (expected value / midpoint).

Aggregate portfolio reserve includes correlation adjustment:
```
adjustment_factor = sqrt(1 + (n-1) * correlation)
```

### Monte Carlo Simulation

- **Damages**: LogNormal distribution -- `exp(mu + sigma * Z)` where Z is standard normal.
- **Liability**: Bernoulli trial with given probability.
- **Output per simulation**: `liability_outcome * damages_draw`
- **Statistics**: Expected value, VaR (95th percentile), CVaR (expected shortfall),
  percentiles (5/25/50/75/95), histogram bins.
- **Tornado**: Fix all inputs, vary one factor at a time between low/high bounds, measure
  swing in expected value.

---

## Contributing

1. Create a feature branch from `main`.
2. Write tests for any new functionality (maintain 255+ coverage).
3. Ensure all existing tests pass: `pytest tests/ -v`.
4. Follow existing code patterns -- all services are pure functions (no global state),
   all tools are async, all routes use dependency injection.
5. Update this README if adding new tools, services, or endpoints.

---

Built with AWS Bedrock Claude, FastAPI, React, and domain expertise in litigation
risk management and legal analytics.

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
