# Pharmacovigilance AI Agent

An enterprise-grade AI-powered pharmacovigilance platform that automates adverse event detection, causality assessment, signal detection, and regulatory reporting (ICSR/E2B). Built with AWS Bedrock Claude for NLP extraction, FastAPI for the backend, and a full React dashboard.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [AI Agent Capabilities](#ai-agent-capabilities)
- [Domain Concepts](#domain-concepts)
- [Project Structure](#project-structure)
- [Quick Start](#quick-start)
- [Development Setup](#development-setup)
- [API Reference](#api-reference)
- [MCP Server](#mcp-server)
- [Testing](#testing)
- [Deployment](#deployment)
- [Configuration](#configuration)
- [Clinical Scenarios](#clinical-scenarios)
- [Compliance](#compliance)

---

## Overview

Pharmacovigilance (PV) is the science of detecting, assessing, understanding, and preventing adverse effects of pharmaceutical products. This platform automates key PV workflows that traditionally require significant manual effort:

- **Case Intake & Triage** -- Automated seriousness assessment, quality scoring, duplicate detection, and regulatory deadline calculation
- **Adverse Event Extraction** -- NLP-powered extraction of adverse events from narratives with MedDRA coding
- **Causality Assessment** -- Both WHO-UMC and Naranjo algorithm implementations with automated scoring
- **Signal Detection** -- Four statistical methods (PRR, ROR, BCPNN/IC, MGPS/EBGM) with composite scoring
- **Regulatory Reporting** -- E2B(R3) XML generation, CIOMS I forms, MedWatch 3500A forms
- **Literature Monitoring** -- PubMed search, relevance scoring, evidence aggregation
- **Audit Trail** -- Hash-chained immutable audit log for 21 CFR Part 11 / GVP compliance

## Architecture

```
+------------------+     +------------------+     +------------------+
|                  |     |                  |     |                  |
|   React UI       +---->+   FastAPI        +---->+   PostgreSQL     |
|   (Vite + TS)    |     |   Backend        |     |   (asyncpg)      |
|                  |     |                  |     |                  |
+------------------+     +--------+---------+     +------------------+
                                  |
                         +--------+---------+
                         |                  |
                         |   AWS Bedrock    |
                         |   Claude         |
                         |   (Converse API) |
                         |                  |
                         +------------------+
                                  |
                    +-------------+-------------+
                    |             |              |
              +-----+----+ +-----+-----+ +-----+-----+
              | AE       | | Causality | | Signal    |
              | Extractor| | Assessor  | | Detector  |
              +----------+ +-----------+ +-----------+
              | Narrative| | ICSR Gen  | | Literature|
              | Generator| | (E2B XML) | | Monitor   |
              +----------+ +-----------+ +-----------+
              | Labeling | | Expected- |
              | Check    | | ness Calc |
              +----------+ +-----------+

+------------------+
|                  |
|   MCP Server     |     JSON-RPC 2.0 over Streamable HTTP
|   (aiohttp)      |     Exposes all 8 tools via MCP protocol
|                  |
+------------------+
```

### Technology Stack

| Layer       | Technology                                    |
|-------------|-----------------------------------------------|
| Frontend    | React 18, TypeScript, Vite, Tailwind CSS      |
| Backend     | FastAPI, async SQLAlchemy, Pydantic v2         |
| Database    | PostgreSQL 16 (asyncpg driver)                 |
| Cache       | Redis 7                                        |
| AI/ML       | AWS Bedrock Converse API (Claude)               |
| MCP         | aiohttp, JSON-RPC 2.0, Streamable HTTP + SSE   |
| Auth        | JWT + bcrypt, Role-Based Access Control         |
| Infra       | Docker Compose, Terraform (AWS ECS Fargate)    |
| Testing     | pytest, pytest-asyncio, 230+ test functions     |

## AI Agent Capabilities

The Bedrock-powered agent loop (`backend/app/services/agent.py`) uses a multi-turn tool-calling architecture:

1. **System prompt** establishes the agent as a pharmacovigilance safety officer
2. **User prompt** is built from case data and requested tasks
3. **Tool dispatch loop** iterates until the model produces a final text response or hits max turns
4. **8 tools** are registered in Bedrock `toolConfig` format:

| Tool                         | Description                                              |
|------------------------------|----------------------------------------------------------|
| `extract_adverse_events`     | NLP extraction from narratives with MedDRA coding        |
| `assess_causality`           | WHO-UMC + Naranjo algorithm assessment                    |
| `detect_signals`             | PRR/ROR/BCPNN/MGPS disproportionality analysis           |
| `generate_icsr`              | E2B(R3) XML, CIOMS I, MedWatch 3500A generation          |
| `search_literature`          | PubMed literature search with relevance scoring           |
| `check_labeling`             | Product label lookup for labeled AEs and warnings         |
| `calculate_expectedness`     | RSI-based expectedness and reporting timeline              |
| `generate_narrative`         | CIOMS I compliant safety narrative from structured data    |

## Domain Concepts

### MedDRA (Medical Dictionary for Regulatory Activities)

Five-level hierarchy for standardized medical terminology:
- **SOC** (System Organ Class) -- highest grouping (e.g., "Nervous system disorders")
- **HLGT** (High Level Group Term) -- broad grouping within SOC
- **HLT** (High Level Term) -- narrow grouping
- **PT** (Preferred Term) -- the standard reporting level (e.g., "Headache")
- **LLT** (Lowest Level Term) -- verbatim entry terms mapping to PTs

### Causality Assessment

**WHO-UMC System** -- Six categories based on temporal relationship, pharmacological plausibility, rechallenge, and alternative explanations:
- Certain, Probable/Likely, Possible, Unlikely, Conditional/Unclassified, Unassessable

**Naranjo Algorithm** -- Weighted 10-question scoring system:
- Definite (>= 9), Probable (5-8), Possible (1-4), Doubtful (<= 0)

### Signal Detection (Disproportionality Analysis)

Four statistical methods calculated from 2x2 contingency tables:

| Method | Metric    | Threshold        | Description                           |
|--------|-----------|------------------|---------------------------------------|
| PRR    | PRR       | >= 2, chi-sq >= 4, N >= 3 | Proportional Reporting Ratio |
| ROR    | ROR       | Lower 95% CI > 1 | Reporting Odds Ratio                   |
| BCPNN  | IC / IC025| IC025 > 0        | Bayesian Confidence Propagation NN     |
| MGPS   | EBGM / EB05| EB05 >= 2       | Multi-item Gamma Poisson Shrinker      |

Composite signal detection requires >= 2 of 4 methods to flag a signal.

### E2B(R3) ICSR Reporting

Individual Case Safety Reports per ICH M2 standard, containing:
- Safety report identification
- Patient demographics and medical history
- Drug information (suspect, concomitant, interacting)
- Adverse event details with MedDRA coding
- Causality assessment results
- Narrative summary

### Seriousness Criteria (ICH E2A)

An adverse event is considered serious if it results in:
- Death
- Life-threatening condition
- Hospitalization (initial or prolonged)
- Persistent or significant disability/incapacity
- Congenital anomaly/birth defect
- Medically important event

## Project Structure

```
pharmacovigilance-agent/
|-- backend/
|   |-- app/
|   |   |-- __init__.py              # Package with version
|   |   |-- config.py                # Settings (pydantic-settings)
|   |   |-- database.py              # Async SQLAlchemy engine
|   |   |-- models.py                # SQLAlchemy ORM models
|   |   |-- schemas.py               # Pydantic request/response schemas
|   |   |-- auth.py                  # JWT + RBAC authentication
|   |   |-- main.py                  # FastAPI app entry point
|   |   |-- services/
|   |   |   |-- case_processor.py    # Case triage, quality, dedup
|   |   |   |-- ae_extractor.py      # AE extraction + MedDRA coding
|   |   |   |-- causality_assessor.py# WHO-UMC + Naranjo
|   |   |   |-- signal_detector.py   # PRR/ROR/BCPNN/MGPS
|   |   |   |-- narrative_generator.py# CIOMS I narrative
|   |   |   |-- literature_monitor.py# PubMed search + relevance
|   |   |   |-- audit_service.py     # Hash-chained audit trail
|   |   |   |-- agent.py             # Bedrock Converse agent loop
|   |   |-- tools/
|   |   |   |-- tool_registry.py     # 8 tool definitions
|   |   |   |-- extract_adverse_events.py
|   |   |   |-- assess_causality.py
|   |   |   |-- detect_signals.py
|   |   |   |-- generate_icsr.py
|   |   |   |-- search_literature.py
|   |   |   |-- check_labeling.py
|   |   |   |-- calculate_expectedness.py
|   |   |-- routes/
|   |       |-- cases.py             # Case CRUD + triage + process
|   |       |-- signals.py           # Signal detection + evaluate
|   |       |-- reports.py           # Report generation + submit
|   |       |-- analytics.py         # Summary + disproportionality
|   |       |-- audit.py             # Audit log + compliance
|   |-- requirements.txt
|   |-- Dockerfile
|-- mcp_server/
|   |-- server.py                    # JSON-RPC 2.0 + Streamable HTTP
|   |-- handlers.py                  # Tool dispatch handlers
|   |-- requirements.txt
|   |-- Dockerfile
|-- ui/
|   |-- src/
|   |   |-- App.tsx                  # Router + Auth context
|   |   |-- api.ts                   # Axios client + interceptors
|   |   |-- types.ts                 # TypeScript interfaces
|   |   |-- components/
|   |   |   |-- Layout.tsx           # Sidebar nav + main layout
|   |   |   |-- CaseIntake.tsx       # Case management + intake form
|   |   |   |-- CaseTimeline.tsx     # Drug/event timeline visual
|   |   |   |-- CausalityWorksheet.tsx# Naranjo + WHO-UMC worksheet
|   |   |   |-- SignalDashboard.tsx   # Signal detection dashboard
|   |   |   |-- MedDRABrowser.tsx    # MedDRA hierarchy browser
|   |   |   |-- RegulatoryReports.tsx# Report generation + submit
|   |   |   |-- LiteratureReview.tsx # Literature monitoring
|   |   |   |-- SafetyAnalytics.tsx  # Analytics dashboard
|   |   |   |-- AuditLog.tsx         # Audit trail + compliance
|   |   |-- hooks/
|   |       |-- useCases.ts          # Case management hook
|   |       |-- useSignals.ts        # Signal detection hook
|   |       |-- useAnalytics.ts      # Analytics data hook
|   |-- package.json
|   |-- vite.config.ts
|   |-- tailwind.config.js
|   |-- Dockerfile
|   |-- nginx.conf
|-- tests/
|   |-- conftest.py                  # 8 clinical scenario fixtures
|   |-- test_case_processor.py       # ~28 tests
|   |-- test_ae_extractor.py         # ~30 tests
|   |-- test_causality_assessor.py   # ~25 tests
|   |-- test_signal_detector.py      # ~25 tests
|   |-- test_narrative_generator.py  # ~15 tests
|   |-- test_literature_monitor.py   # ~18 tests
|   |-- test_audit.py                # ~17 tests
|   |-- test_e2b_report.py           # ~20 tests
|   |-- test_agent.py                # ~20 tests
|   |-- test_routes.py               # ~25 tests
|   |-- test_mcp_server.py           # ~15 tests
|   |-- test_integration.py          # ~15 tests
|-- terraform/
|   |-- main.tf                      # ECS Fargate + RDS + Redis + ALB
|   |-- variables.tf                 # Environment configuration
|   |-- outputs.tf                   # Resource endpoints
|-- docker-compose.yml               # 5 services with health checks
|-- README.md
```

## Quick Start

### Using Docker Compose

```bash
# Clone and start all services
cd pharmacovigilance-agent
docker-compose up --build

# Services will be available at:
# UI:  http://localhost:5173
# API: http://localhost:8000
# MCP: http://localhost:8001
# DB:  localhost:5432
```

### Demo Accounts

| Username          | Role              | Permissions                     |
|-------------------|-------------------|---------------------------------|
| admin             | admin             | Full access to all features     |
| safety_officer    | safety_officer    | Case management, triage         |
| medical_reviewer  | medical_reviewer  | Causality assessment, signals   |
| regulatory        | regulatory_affairs| Report generation, submission   |

All demo accounts use the password `password` (in development mode).

## Development Setup

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Start PostgreSQL and Redis (or use Docker)
docker run -d --name pv-pg -e POSTGRES_DB=pharmacovigilance \
  -e POSTGRES_USER=pv_user -e POSTGRES_PASSWORD=pv_secure_password \
  -p 5432:5432 postgres:16-alpine

docker run -d --name pv-redis -p 6379:6379 redis:7-alpine

# Set environment variables
export DATABASE_URL="postgresql+asyncpg://pv_user:pv_secure_password@localhost:5432/pharmacovigilance"
export JWT_SECRET="dev-secret-change-in-production"
export BEDROCK_MODEL_ID="us.anthropic.claude-sonnet-4-20250514"

# Run the API server
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd ui
npm install
npm run dev
# Opens at http://localhost:5173
```

### MCP Server

```bash
cd mcp_server
pip install -r requirements.txt
python server.py
# Listens on http://localhost:8001
```

## API Reference

### Authentication

```
POST /auth/token
Body: { "username": "admin", "password": "password" }
Response: { "access_token": "eyJ...", "role": "admin" }
```

All other endpoints require `Authorization: Bearer <token>` header.

### Cases

| Method | Endpoint                | Description              |
|--------|-------------------------|--------------------------|
| GET    | /api/v1/cases           | List cases (paginated)   |
| POST   | /api/v1/cases           | Create new case          |
| GET    | /api/v1/cases/{id}      | Get case details         |
| PATCH  | /api/v1/cases/{id}      | Update case              |
| POST   | /api/v1/cases/{id}/triage | Auto-triage case       |
| POST   | /api/v1/cases/process   | AI agent processing      |

### Signals

| Method | Endpoint                        | Description              |
|--------|---------------------------------|--------------------------|
| GET    | /api/v1/signals                 | List detected signals    |
| GET    | /api/v1/signals/{id}            | Get signal details       |
| POST   | /api/v1/signals/detect          | Run signal detection     |
| PATCH  | /api/v1/signals/{id}/evaluate   | Evaluate signal          |

### Reports

| Method | Endpoint                        | Description              |
|--------|---------------------------------|--------------------------|
| GET    | /api/v1/reports                 | List reports             |
| GET    | /api/v1/reports/{id}            | Get report details       |
| POST   | /api/v1/reports/generate        | Generate regulatory report|
| GET    | /api/v1/reports/{id}/xml        | Get report XML           |
| POST   | /api/v1/reports/{id}/submit     | Submit to authority      |
| POST   | /api/v1/reports/{id}/nullify    | Nullify report           |

### Analytics

| Method | Endpoint                              | Description                |
|--------|---------------------------------------|----------------------------|
| GET    | /api/v1/analytics/summary             | Dashboard summary stats    |
| GET    | /api/v1/analytics/disproportionality  | Run PRR/ROR/IC/EBGM       |
| GET    | /api/v1/analytics/trends              | Case trends over time      |

### Audit

| Method | Endpoint                              | Description                |
|--------|---------------------------------------|----------------------------|
| GET    | /api/v1/audit                         | List audit entries         |
| GET    | /api/v1/audit/entity/{type}/{id}      | Entity audit history       |
| POST   | /api/v1/audit/verify-chain            | Verify hash chain integrity|
| POST   | /api/v1/audit/compliance-check        | 21 CFR Part 11 check      |

## MCP Server

The MCP (Model Context Protocol) server exposes all 8 tools via JSON-RPC 2.0 over Streamable HTTP transport. This allows any MCP-compatible client (including Claude Desktop) to interact with the pharmacovigilance platform.

### Endpoints

- `POST /mcp` -- JSON-RPC 2.0 endpoint for tool calls
- `GET /mcp/sse` -- Server-Sent Events stream for notifications
- `GET /health` -- Health check

### Example Tool Call

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "extract_adverse_events",
    "arguments": {
      "narrative": "Patient developed severe headache and nausea after taking ibuprofen 400mg."
    }
  }
}
```

### Available Tools

Use `tools/list` method to discover all 8 available tools with their JSON Schema parameters.

## Testing

```bash
# Run all tests
cd tests
pytest -v

# Run specific test modules
pytest test_ae_extractor.py -v
pytest test_signal_detector.py -v
pytest test_integration.py -v

# Run with coverage
pytest --cov=backend/app --cov-report=html

# Run only clinical scenario tests
pytest test_integration.py -v -k "ssri or statin or vaccine"
```

### Test Coverage

The test suite includes 230+ test functions organized across 13 test files:

| Test File                  | Tests | Coverage Area                         |
|----------------------------|-------|---------------------------------------|
| test_case_processor.py     | ~28   | Case number, seriousness, triage      |
| test_ae_extractor.py       | ~30   | MedDRA coding, NLP extraction         |
| test_causality_assessor.py | ~25   | Naranjo scoring, WHO-UMC categories   |
| test_signal_detector.py    | ~25   | PRR, ROR, BCPNN, MGPS, composite     |
| test_narrative_generator.py| ~15   | CIOMS narrative, completeness         |
| test_literature_monitor.py | ~18   | PubMed query, relevance, aggregation  |
| test_audit.py              | ~17   | Hash chain, GVP, CFR Part 11         |
| test_e2b_report.py         | ~20   | E2B XML, CIOMS I, MedWatch 3500A     |
| test_agent.py              | ~20   | Bedrock loop, tool dispatch           |
| test_routes.py             | ~25   | Auth, JWT, API tools                  |
| test_mcp_server.py         | ~15   | JSON-RPC 2.0, MCP protocol           |
| test_integration.py        | ~15   | End-to-end clinical scenarios         |

### Clinical Scenario Fixtures

The test suite includes 8 realistic clinical scenarios:

1. **SSRI Hyponatremia** -- Elderly patient on sertraline developing sodium 118 mEq/L
2. **Statin Rhabdomyolysis** -- Atorvastatin + cyclosporine interaction with CK 15,000
3. **Vaccine Anaphylaxis** -- mRNA COVID-19 vaccine with onset within 15 minutes
4. **ACE Inhibitor Angioedema** -- Lisinopril causing airway compromise requiring intubation
5. **Checkpoint Inhibitor Hepatitis** -- Pembrolizumab grade 3 hepatotoxicity
6. **Metformin Lactic Acidosis** -- Renal impairment with fatal lactic acidosis
7. **QT Prolongation** -- Amiodarone + sotalol combination with torsades de pointes
8. **Literature Signal** -- Emerging signal from published case series

## Deployment

### AWS with Terraform

```bash
cd terraform

# Initialize
terraform init

# Plan
terraform plan -var="environment=production" \
  -var="db_password=your-secure-password" \
  -var="jwt_secret=your-jwt-secret"

# Apply
terraform apply -var="environment=production" \
  -var="db_password=your-secure-password" \
  -var="jwt_secret=your-jwt-secret"
```

The Terraform configuration provisions:
- **VPC** with public/private subnets across 2 AZs
- **ECS Fargate** cluster with API and MCP services
- **Aurora PostgreSQL Serverless v2** with encryption at rest
- **ElastiCache Redis** with encryption in transit
- **Application Load Balancer** with HTTPS redirect
- **ECR** repositories for container images
- **CloudWatch** log groups and CPU alarms
- **SSM Parameter Store** for secrets
- **IAM roles** with Bedrock access permissions

### CI/CD Pipeline

Push Docker images to ECR and update ECS services:

```bash
# Build and push API image
docker build -t pv-agent/api ./backend
aws ecr get-login-password | docker login --username AWS --password-stdin $ECR_URL
docker tag pv-agent/api:latest $ECR_URL/pv-agent/api:latest
docker push $ECR_URL/pv-agent/api:latest

# Force new deployment
aws ecs update-service --cluster pv-agent-production \
  --service pv-api --force-new-deployment
```

## Configuration

### Environment Variables

| Variable             | Default                          | Description                    |
|----------------------|----------------------------------|--------------------------------|
| DATABASE_URL         | postgresql+asyncpg://...         | PostgreSQL connection string   |
| REDIS_URL            | redis://localhost:6379/0         | Redis connection string        |
| JWT_SECRET           | (required)                       | JWT signing secret             |
| CORS_ORIGINS         | ["http://localhost:5173"]        | Allowed CORS origins           |
| BEDROCK_MODEL_ID     | us.anthropic.claude-sonnet-4-20250514 | AWS Bedrock model         |
| AWS_DEFAULT_REGION   | us-east-1                        | AWS region for Bedrock         |
| LOG_LEVEL            | INFO                             | Python logging level           |

### Signal Detection Thresholds

Configurable in `backend/app/config.py`:

| Parameter         | Default | Description                      |
|-------------------|---------|----------------------------------|
| PRR_THRESHOLD     | 2.0     | Minimum PRR for signal           |
| CHI_SQ_THRESHOLD  | 4.0     | Minimum chi-squared for PRR      |
| MIN_CASE_COUNT    | 3       | Minimum cases for signal         |
| ROR_CI_THRESHOLD  | 1.0     | Lower 95% CI for ROR > threshold |
| IC025_THRESHOLD   | 0.0     | IC lower 95% credible limit > 0  |
| EB05_THRESHOLD    | 2.0     | EB05 (EBGM lower bound) >= 2     |

## Compliance

This platform is designed with regulatory compliance in mind:

### 21 CFR Part 11 (Electronic Records)
- Hash-chained immutable audit trail
- Electronic signatures via JWT authentication
- Role-based access control (4 roles)
- Timestamped audit entries with user attribution

### EU GVP (Good Pharmacovigilance Practices)
- Module I: PV system master file compliance
- Module VI: Signal management workflow
- Module VII: Periodic Safety Update Reports
- Module IX: Signal detection methodology

### ICH Guidelines
- **E2A**: Clinical safety data management (seriousness criteria)
- **E2B(R3)**: Electronic transmission of ICSRs
- **E2D**: Post-approval safety data management
- **M2**: Electronic standards for safety data

### Reporting Timelines
- **Expedited (15 calendar days)**: Fatal or life-threatening unexpected ADRs
- **Periodic (90 calendar days)**: Non-serious or expected serious ADRs

---

## License

Internal use only. Proprietary and confidential.

## Contributing

1. Create a feature branch from `main`
2. Implement changes with tests (maintain 230+ test functions)
3. Ensure all clinical scenario tests pass
4. Submit PR with PV domain context in description
5. Requires approval from safety_officer or medical_reviewer role

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
