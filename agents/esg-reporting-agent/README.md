# ESG Reporting AI Agent

An enterprise-grade AI agent that automates Environmental, Social, and Governance (ESG) data collection, metric calculation, framework alignment, and sustainability report generation. Built with AWS Bedrock Claude for narrative generation, gap analysis, and materiality assessment.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Key Capabilities](#key-capabilities)
- [Supported Frameworks](#supported-frameworks)
- [Project Structure](#project-structure)
- [Backend Services](#backend-services)
- [Agent Tools](#agent-tools)
- [API Reference](#api-reference)
- [UI Components](#ui-components)
- [MCP Server](#mcp-server)
- [Data Model](#data-model)
- [Authentication and Authorization](#authentication-and-authorization)
- [Getting Started](#getting-started)
- [Configuration](#configuration)
- [Testing](#testing)
- [Deployment](#deployment)
- [Domain Concepts](#domain-concepts)

## Overview

The ESG Reporting Agent addresses the growing complexity of sustainability reporting by providing an AI-powered platform that:

- **Calculates GHG emissions** across Scope 1 (direct), Scope 2 (indirect from energy), and all 15 Scope 3 (value chain) categories following the GHG Protocol Corporate Standard
- **Runs double materiality assessments** per EU CSRD requirements, evaluating both impact materiality (company's effect on people/environment) and financial materiality (ESG topics affecting financial performance)
- **Maps internal metrics to reporting frameworks** including GRI, SASB, TCFD, CDP, and EU CSRD/ESRS with automatic gap identification
- **Tracks science-based targets** with SBTi pathway validation, carbon budget calculation, and trajectory analysis
- **Generates AI-powered disclosure narratives** using AWS Bedrock Claude, producing framework-specific text that integrates quantitative data
- **Benchmarks ESG performance** against industry peers with percentile ranking
- **Scores overall ESG performance** with a composite 0-100 score, letter grade, and E/S/G pillar breakdown

## Architecture

```
                    +-------------------+
                    |   React UI (SPA)  |
                    |  Vite + Tailwind  |
                    +--------+----------+
                             |
                    +--------v----------+
                    |  FastAPI Backend   |
                    |  (Async Python)   |
                    +--+-----+------+---+
                       |     |      |
           +-----------+  +--+--+  ++----------+
           |              |     |              |
    +------v------+ +----v---+ +----v------+  |
    |  PostgreSQL  | | Bedrock| | MCP Server|  |
    |   (asyncpg)  | | Claude | | (stdio)   |  |
    +--------------+ +--------+ +-----------+  |
                                               |
                                    +----------v-+
                                    | Tool Registry|
                                    | (8 tools)    |
                                    +--------------+
```

The backend uses an async Python stack with FastAPI, SQLAlchemy (async), and asyncpg. The agent implements a Bedrock Converse tool-use loop that dispatches to specialized ESG calculation engines. The MCP server exposes the same tools via the Model Context Protocol for integration with external AI assistants.

## Key Capabilities

### Carbon Calculator (GHG Protocol)

The carbon calculator implements the full GHG Protocol Corporate Standard:

| Scope | Sources | Method |
|-------|---------|--------|
| Scope 1 | Stationary combustion, mobile combustion, fugitive emissions, process emissions | Activity data x emission factors |
| Scope 2 | Purchased electricity (location-based and market-based), steam, heating, cooling | kWh x grid/contractual EF |
| Scope 3 | All 15 categories including purchased goods, business travel, employee commuting, use of sold products, financed emissions | Spend-based, supplier-specific, distance-based, PCAF |

Emission factors sourced from EPA, eGRID, IPCC AR5 GWP-100 values. All results in metric tonnes CO2 equivalent (tCO2e).

### Double Materiality Engine

Implements EU CSRD-compliant double materiality per EFRAG Implementation Guidance 1:

- **Impact materiality**: Scored on scale (0-10), scope (0-10), irremediability (0-10), weighted by likelihood
- **Financial materiality**: Risk probability x magnitude, opportunity assessment, time horizon discounting
- **Stakeholder weighting**: Configurable weights for employees, investors, customers, suppliers, communities, regulators, NGOs
- **Material threshold**: Topic is material if it exceeds threshold on EITHER dimension (double materiality principle)
- **Industry defaults**: Pre-configured topic weights for technology, manufacturing, financial services, energy, and retail sectors

### Framework Mapper

Maps internal ESG metrics to disclosure requirements across five frameworks:

- **GRI**: 35+ disclosures across GRI 200 (Economic), 300 (Environmental), 400 (Social) series
- **SASB**: 77 industry-specific standards across 5 dimensions with metrics for technology, financial services, manufacturing, energy, and retail
- **TCFD**: All 11 recommendations across 4 pillars (Governance, Strategy, Risk Management, Metrics & Targets)
- **CDP**: 15 climate questionnaire sections with scoring estimation (A through D-)
- **CSRD/ESRS**: 12 standards across cross-cutting, environmental (E1-E5), social (S1-S4), and governance (G1)

### Gap Analyzer

Identifies missing disclosures with prioritized remediation:

- **Priority scoring**: Weighted by regulatory requirement, investor expectation, industry standard, and emission relevance
- **Remediation difficulty**: Low (5 days, data formatting) to Very High (60 days, organizational change)
- **Phased remediation plan**: Quick wins first, then infrastructure, then comprehensive coverage
- **Data source suggestions**: Recommends specific data sources for each missing disclosure
- **Readiness scoring**: Ready (90%+), Mostly Ready (70%+), Partially Ready (40%+), Not Ready (<40%)

### Target Tracker (SBTi-Aligned)

Supports science-based target setting and progress monitoring:

- **SBTi pathways**: 1.5C (4.2% annual reduction), Well Below 2C (2.5%), 2C (1.5%)
- **Sector pathways**: Power, steel, cement, transport, buildings (SDA methodology)
- **Linear trajectory**: Required vs actual with variance calculation
- **Carbon budget**: Cumulative emissions tracking against budget allocation
- **SBTi validation**: Checks timeframe, ambition level, scope coverage, and base year requirements
- **Status determination**: On Track, At Risk, Off Track, or Achieved based on trajectory gap

### ESG Scoring

Composite scoring with configurable weights:

| Pillar | Default Weight | Components |
|--------|---------------|------------|
| Environmental | 40% | Emissions intensity, renewable energy %, waste diversion, water intensity, YoY reduction |
| Social | 30% | Employee turnover, safety (TRIR), diversity %, training hours, living wage, gender pay ratio |
| Governance | 30% | Board independence %, board diversity %, ethics violations, ESG-linked compensation |

Letter grades from A+ (95+) to F (<40). Peer percentile estimation by industry.

## Supported Frameworks

| Framework | Organization | Focus | Status |
|-----------|-------------|-------|--------|
| GRI | Global Reporting Initiative | Universal sustainability reporting | Full mapping |
| SASB | Sustainability Accounting Standards Board | Industry-specific financial materiality | 5 industries |
| TCFD | Task Force on Climate-related Financial Disclosures | Climate risk and opportunity | All 11 recs |
| CDP | Carbon Disclosure Project | Climate, water, forests scoring | Score estimation |
| CSRD/ESRS | EU / EFRAG | Mandatory EU sustainability reporting | All 12 standards |

## Project Structure

```
esg-reporting-agent/
├── backend/                 # FastAPI async Python backend
│   ├── app/
│   │   ├── main.py         # Application entrypoint, lifespan, routes
│   │   ├── config.py       # Environment-based configuration
│   │   ├── models.py       # SQLAlchemy async ORM (9 tables)
│   │   ├── schemas.py      # Pydantic request/response validation
│   │   ├── database.py     # Async engine and session management
│   │   ├── auth.py         # JWT + RBAC (5 roles)
│   │   ├── routes/         # API route handlers
│   │   ├── services/       # Business logic services (7 services)
│   │   └── tools/          # Agent tool handlers (8 tools)
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/             # Model Context Protocol server
│   ├── server.py           # JSON-RPC stdio server
│   ├── handlers.py         # Tool call dispatch
│   └── Dockerfile
├── ui/                     # React SPA with Vite and Tailwind
│   ├── src/
│   │   ├── components/     # 9 page components with Recharts
│   │   └── hooks/          # React Query-style data hooks
│   └── package.json
├── tests/                  # 301 test functions across 12 files
├── terraform/              # AWS infrastructure (ECS, RDS, ALB, ECR)
├── docker-compose.yml
└── README.md
```

## Backend Services

### Carbon Calculator (`services/carbon_calculator.py`)

Pure-function calculation engine with no external dependencies. Implements emission factor databases for:

- Stationary combustion: Natural gas, diesel, propane, fuel oil, coal (kg CO2/MMBtu)
- Mobile combustion: Diesel, gasoline, jet fuel, LPG (kg CO2/gallon)
- Fugitive emissions: R-134a, R-410A, R-404A, R-407C, R-32, SF6, HFC series (GWP-100 multipliers)
- Grid emission factors: US eGRID regions, EU, UK, Germany, France, China, India, Japan, Australia, Brazil, Canada
- Scope 3: Spend-based EFs by category, transport EFs by mode, waste treatment EFs, travel EFs, commuting EFs

### Materiality Engine (`services/materiality_engine.py`)

Configurable assessment engine with 15 default topics and industry-specific weightings. Supports direct scoring, detailed impact/financial assessments, and stakeholder survey integration.

### Framework Mapper (`services/framework_mapper.py`)

Static mapping database connecting 20+ internal metrics to framework-specific disclosure IDs. Includes SASB industry metrics for 5 sectors and CDP scoring estimation.

### Gap Analyzer (`services/gap_analyzer.py`)

Builds on the framework mapper to identify missing disclosures, calculate priority scores, estimate remediation effort, and generate phased remediation plans.

### Target Tracker (`services/target_tracker.py`)

SBTi-aligned target analysis with compound reduction trajectories, sector decarbonization pathways, carbon budget calculation, and validation against SBTi minimum criteria.

### Narrative Generator (`services/narrative_generator.py`)

AWS Bedrock Claude integration for generating framework-specific disclosure narratives. Includes prompt templates for GRI, TCFD, CSRD, CDP, and SASB. Falls back to template-based responses when Bedrock is unavailable.

### Agent (`services/agent.py`)

Bedrock Converse agent loop implementing tool-use with up to 10 iterations. Manages conversation history, dispatches tool calls, and aggregates results into natural language responses.

## Agent Tools

The agent has 8 registered tools available during conversation:

| Tool | Description | Input |
|------|-------------|-------|
| `calculate_emissions` | GHG emissions by scope | Scope + activity data |
| `assess_materiality` | Double materiality assessment | Topics + threshold |
| `map_frameworks` | Map metrics to frameworks | Metrics + framework |
| `identify_gaps` | Gap analysis with remediation | Framework + metrics |
| `track_targets` | SBTi target progress | Target definitions |
| `generate_narrative` | AI disclosure narrative | Framework + data |
| `benchmark_peers` | Peer comparison | Metrics + industry |
| `score_esg` | Composite ESG score | E/S/G metrics |

## API Reference

### Metrics (`/api/v1/metrics`)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/metrics` | Create ESG metric definition |
| GET | `/metrics` | List metrics (filter by category, scope) |
| GET | `/metrics/{id}` | Get single metric |
| DELETE | `/metrics/{id}` | Delete metric |
| POST | `/metrics/data-points` | Record data point |
| GET | `/metrics/data-points/by-year` | List data points by year |
| POST | `/metrics/calculate-emissions` | Calculate GHG emissions |

### Reports (`/api/v1/reports`)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/reports` | Create report |
| GET | `/reports` | List reports (filter by framework, year, status) |
| GET | `/reports/{id}` | Get report |
| PATCH | `/reports/{id}` | Update report (content, status) |
| POST | `/reports/{id}/generate` | Generate with AI narratives + gap analysis |
| DELETE | `/reports/{id}` | Delete report (not published) |

### Frameworks (`/api/v1/frameworks`)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/frameworks` | List supported frameworks |
| GET | `/frameworks/{fw}/disclosures` | Get framework disclosures |
| GET | `/frameworks/{fw}/mapping` | Map metrics to framework |
| GET | `/frameworks/{fw}/gaps` | Run gap analysis |
| GET | `/frameworks/alignment/all` | Cross-framework alignment |
| GET | `/frameworks/readiness` | Overall reporting readiness |
| GET | `/frameworks/{fw}/cdp-score-estimate` | CDP score estimation |

### Targets (`/api/v1/targets`)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/targets` | Create target |
| GET | `/targets` | List targets (filter by category, status) |
| PATCH | `/targets/{id}` | Update progress |
| GET | `/targets/{id}/progress` | Detailed progress analysis |
| POST | `/targets/{id}/validate-sbti` | Validate SBTi alignment |

### Agent (`/api/v1/agent`)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/agent/chat` | Send message to ESG agent |
| POST | `/agent/clear/{id}` | Clear conversation history |

### Audit (`/api/v1/audit`)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/audit` | List audit entries |
| GET | `/audit/resource/{type}/{id}` | Resource history |
| GET | `/audit/user/{id}` | User activity |
| GET | `/audit/summary` | Activity summary |

## UI Components

| Component | Description |
|-----------|-------------|
| `ESGDashboard` | Overview with E/S/G score gauges, emissions trend stacked bar, target status pie, framework coverage bars |
| `EmissionsTracker` | Scope 1/2/3 breakdown with pie chart, category bars, location vs market-based comparison |
| `MaterialityMatrix` | Double materiality scatter plot with quadrant lines, category color coding, material topics list |
| `FrameworkAligner` | Framework coverage bars, disclosure detail list with covered/missing status indicators |
| `TargetProgress` | SBTi trajectory line chart (required vs actual), target cards with progress bars and status badges |
| `ReportBuilder` | 4-step wizard: select framework, review data, generate AI report, review and publish |
| `PeerBenchmark` | Radar chart comparing organization vs peer median vs top quartile, detailed comparison table |
| `DataCollection` | Tabbed input forms by ESG category with metric-specific units and validation |
| `AuditLog` | Filterable audit trail table with action badges and timestamps |

## MCP Server

The MCP server (`mcp_server/`) exposes all 8 ESG tools via the Model Context Protocol over JSON-RPC stdio. This allows external AI assistants (Claude Desktop, other MCP clients) to directly invoke ESG calculations.

Protocol: JSON-RPC 2.0 over stdin/stdout
Methods: `initialize`, `tools/list`, `tools/call`

## Data Model

Nine tables with async SQLAlchemy ORM:

- **users**: Authentication with bcrypt passwords and role assignment
- **organizations**: Company profile with industry, sector, employee count, revenue
- **esg_metrics**: Metric definitions with category, unit, emission scope, framework references
- **data_points**: Time-series metric values with source, verification status, metadata
- **reports**: Generated reports with framework, status workflow, narrative sections, gap analysis
- **framework_mappings**: Static framework disclosure definitions
- **materiality_topics**: Assessment results with impact/financial/combined scores
- **targets**: ESG targets with base/target/current values, SBTi pathway, progress
- **audit_log**: Complete trail with user, action, resource, timestamp, IP address

## Authentication and Authorization

JWT-based authentication with 5 RBAC roles:

| Role | Permissions |
|------|-------------|
| `admin` | Full access, user management, audit |
| `sustainability_officer` | Report generation, approval, target setting |
| `analyst` | Metric CRUD, data collection, analysis |
| `data_steward` | Data point management, verification |
| `executive` | Read-only dashboards and reports |

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- PostgreSQL 16+
- AWS credentials with Bedrock access (optional, falls back to templates)

### Quick Start with Docker

```bash
# Clone and start all services
cd esg-reporting-agent
docker compose up -d

# Backend:  http://localhost:8000
# UI:       http://localhost:5173
# API docs: http://localhost:8000/docs
```

### Local Development

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# UI
cd ui
npm install
npm run dev

# Tests
cd tests
pytest -v --tb=short
```

## Configuration

All settings via environment variables with `ESG_` prefix:

| Variable | Default | Description |
|----------|---------|-------------|
| `ESG_DATABASE_URL` | `postgresql+asyncpg://esg:esg@localhost:5432/esg_reporting` | Database connection |
| `ESG_JWT_SECRET` | `change-me-in-production` | JWT signing key |
| `ESG_JWT_EXPIRY_MINUTES` | `60` | Token expiry |
| `ESG_AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `ESG_BEDROCK_MODEL_ID` | `anthropic.claude-3-sonnet-20240229-v1:0` | Claude model |
| `ESG_CORS_ORIGINS` | `http://localhost:5173` | Allowed CORS origins |
| `ESG_LOG_LEVEL` | `INFO` | Logging level |

## Testing

301 test functions across 12 test files covering:

| Test File | Tests | Coverage |
|-----------|-------|----------|
| `test_carbon_calculator.py` | 48 | Scope 1 (combustion, fugitive), Scope 2 (location/market), all Scope 3 categories |
| `test_framework_mapper.py` | 32 | GRI, SASB (5 industries), TCFD, CDP scoring, CSRD, cross-framework |
| `test_materiality_engine.py` | 30 | Impact/financial assessment, stakeholder weighting, double materiality, industry defaults |
| `test_target_tracker.py` | 30 | Progress calculation, SBTi pathways, sector trajectories, carbon budget, validation |
| `test_scoring.py` | 26 | Metric scoring rubrics, pillar weights, letter grades, peer percentile |
| `test_routes.py` | 23 | Auth (JWT, passwords, RBAC), schema validation, configuration |
| `test_narrative_generator.py` | 21 | Templates, generation, sections, executive summary, gap narrative, refinement |
| `test_gap_analyzer.py` | 21 | Gap identification, priority scoring, remediation plans, readiness levels |
| `test_integration.py` | 21 | Manufacturing, tech, financial services, energy workflows, full pipeline |
| `test_agent.py` | 20 | Initialization, fallback responses, conversation management, tool execution |
| `test_audit.py` | 15 | Log actions, query filters, resource history, summary |
| `test_mcp_server.py` | 14 | Protocol handling, tool calls, error handling |

Run tests:

```bash
cd tests
pytest -v                      # All tests
pytest -v -k "carbon"          # Carbon calculator only
pytest -v -k "integration"     # Integration tests only
pytest --cov=app --cov-report=html  # With coverage
```

## Deployment

### AWS Infrastructure (Terraform)

The `terraform/` directory provisions:

- **ECS Fargate** cluster with auto-scaling backend service
- **RDS PostgreSQL 16** with multi-AZ in production, encrypted storage
- **Application Load Balancer** with health checks
- **ECR repositories** for backend and MCP server images
- **IAM roles** with Bedrock InvokeModel permissions
- **CloudWatch** log groups with 30-day retention

```bash
cd terraform
terraform init
terraform plan -var="db_password=..." -var="jwt_secret_arn=..."
terraform apply
```

### Docker Compose (Development/Staging)

```bash
docker compose up -d
docker compose logs -f backend
```

## Domain Concepts

### GHG Protocol Scopes

- **Scope 1**: Direct emissions from owned/controlled sources (combustion, refrigerants, processes)
- **Scope 2**: Indirect emissions from purchased electricity, steam, heating, cooling
- **Scope 3**: All other indirect emissions in the value chain (15 categories)

### Double Materiality (EU CSRD)

A topic is material if it meets the threshold on EITHER dimension:
- **Impact materiality**: Company's impact on people and environment (severity x likelihood)
- **Financial materiality**: ESG topics that create financial risks or opportunities for the company

### Science Based Targets (SBTi)

Emissions reduction targets aligned with climate science:
- **1.5C pathway**: 4.2% annual absolute reduction
- **Near-term targets**: 5-10 years, must cover Scope 1+2
- **Net-zero**: 90%+ reduction by 2050 with residual neutralization
- **Sectoral decarbonization**: Intensity targets following industry-specific pathways

### CDP Scoring

Letter grades from A (Leadership) through D- (Disclosure):
- **A/A-**: Leadership level with best practices and engagement
- **B/B-**: Management level with coordinated action
- **C/C-**: Awareness level with knowledge of impacts
- **D/D-**: Disclosure level with transparency

### ESG Scoring Methodology

Composite score 0-100 with configurable E/S/G weights. Each metric scored against best/worst benchmarks using linear interpolation. Lower-is-better metrics (emissions, turnover, incidents) scored inversely. Letter grades: A+ (95+) through F (<40).

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
