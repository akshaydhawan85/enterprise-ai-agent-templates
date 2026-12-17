# Quality Inspection AI Agent

An enterprise AI-powered quality inspection platform for manufacturing environments. Automates defect detection, Statistical Process Control (SPC) analysis, CAPA management, process capability studies, acceptance sampling, and supplier quality scoring using AWS Bedrock Claude.

## Architecture Overview

```
+------------------+     +------------------+     +-------------------+
|   React UI       |---->|  FastAPI Backend  |---->| AWS Bedrock       |
|   (Vite + TS)    |     |  (Python 3.12)   |     | Claude Sonnet     |
+------------------+     +--------+---------+     +-------------------+
                                  |
                          +-------+-------+
                          |  SQLAlchemy   |
                          |  Async DB     |
                          +-------+-------+
                                  |
+------------------+      +-------+-------+
|   MCP Server     |----->|  Tool Engine  |
|   (SSE/JSON-RPC) |      |  (8 tools)    |
+------------------+      +---------------+
```

The system operates as an AI agent with a Bedrock Converse tool-use loop. The agent receives user messages, determines which quality analysis tools to call, executes them, and synthesizes the results into actionable recommendations.

## Key Capabilities

### 1. Defect Classification

Classifies manufacturing defects across four industry taxonomies with 30+ defect types:

- **Mechanical**: dimensional (oversize, undersize, roundness), surface (scratch, dent, porosity, crack), structural (void, delamination)
- **Electronics**: solder (bridge, cold joint, tombstone, insufficient), component (wrong, missing, reversed), PCB (trace break, short)
- **Pharmaceutical**: particulate, color deviation, weight variation, dissolution failure, potency
- **Automotive**: paint (orange peel, runs, fisheye), weld (undercut, porosity, incomplete fusion), fit/finish (gap, flush)

Each classification returns a defect code, severity grade (Critical/Major/Minor/Observation), root cause category, confidence score, and prioritized recommended actions.

### 2. Statistical Process Control (SPC)

Full implementation of seven SPC chart types with all eight Western Electric / Nelson rules:

**Variables Charts (Continuous Data)**
- **X-bar & R**: Subgroup means and ranges. UCL/LCL = X-double-bar plus/minus A2 times R-bar. Uses A2, D3, D4, d2 constants for subgroup sizes 2-25.
- **X-bar & S**: For larger subgroups (n > 10). Uses A3, B3, B4, c4 constants.
- **Individual & Moving Range (I-MR)**: Single measurements with E2 factor (2.660).

**Attributes Charts (Count Data)**
- **p-chart**: Proportion defective with variable sample size limits.
- **np-chart**: Number defective with constant sample size.
- **c-chart**: Defects per unit. UCL/LCL = c-bar plus/minus 3 times sqrt(c-bar).
- **u-chart**: Defects per unit with variable opportunity size.

**Western Electric / Nelson Rules** (all 8 implemented):
1. One point beyond 3 sigma
2. Nine consecutive points on same side of center line
3. Six consecutive points steadily increasing or decreasing
4. Fourteen points alternating up and down
5. Two of three points beyond 2 sigma (same side)
6. Four of five points beyond 1 sigma (same side)
7. Fifteen points within 1 sigma (stratification)
8. Eight points beyond 1 sigma on both sides (mixture)

### 3. Process Capability Analysis

Calculates all standard capability indices with supporting statistics:

| Index | Formula | Description |
|-------|---------|-------------|
| **Cp** | (USL - LSL) / (6 sigma_within) | Potential capability (ignores centering) |
| **Cpk** | min(USL - mean, mean - LSL) / (3 sigma_within) | Actual capability with centering |
| **Pp** | (USL - LSL) / (6 sigma_overall) | Process performance (long-term) |
| **Ppk** | min(USL - mean, mean - LSL) / (3 sigma_overall) | Performance index with centering |
| **Sigma Level** | 3 times Cpk | Process sigma (e.g., 6 sigma = Cpk 2.0) |
| **DPMO** | Tail probability times 1,000,000 | Defects Per Million Opportunities |

Benchmarks: Cpk < 1.0 (incapable), 1.0-1.33 (marginal), 1.33-1.67 (capable), > 1.67 (excellent/Six Sigma).

Includes Shapiro-Wilk normality testing, histogram generation, and before/after capability comparison for improvement verification.

### 4. CAPA Management (8D Methodology)

Complete 8D problem-solving lifecycle:

| Step | Name | Key Activities |
|------|------|---------------|
| D1 | Form the Team | Cross-functional team with champion, leader, SMEs |
| D2 | Define the Problem | 5W2H analysis (What, When, Where, Who, Why, How, How Many) |
| D3 | Interim Containment | Quarantine, sort, notify customer, temporary controls |
| D4 | Root Cause Analysis | 5-Why analysis, Ishikawa diagram (6M: Man, Machine, Method, Material, Measurement, Environment) |
| D5 | Corrective Actions | Solution selection, feasibility assessment, verification planning |
| D6 | Implement & Validate | Deploy fix, collect evidence, run validation production |
| D7 | Prevent Recurrence | Update FMEA, control plans, SOPs, training |
| D8 | Close & Recognize | Effectiveness verification with metrics, lessons learned |

Features: step checklists with quality tips, due date tracking with priority-based escalation (low/medium/high/critical), recurrence detection using root cause similarity matching, effectiveness verification with before/after metric comparison.

### 5. AQL Sampling Plans (ANSI/ASQ Z1.4)

Implements MIL-STD-105E / ANSI/ASQ Z1.4 acceptance sampling:

- **12 AQL levels**: 0.065%, 0.10%, 0.15%, 0.25%, 0.40%, 0.65%, 1.0%, 1.5%, 2.5%, 4.0%, 6.5%, 10.0%
- **16 code letters** (A through R) mapped from lot size and general inspection level (I, II, III)
- **3 inspection severities**: Normal, Tightened, Reduced
- **Switching rules**:
  - Normal to Tightened: 2 of 5 consecutive lots rejected
  - Tightened to Normal: 5 consecutive lots accepted
  - Normal to Reduced: 10 consecutive lots accepted + production steady
  - Reduced to Normal: 1 lot rejected
- **Operating Characteristic (OC) curves**: Probability of acceptance vs. actual lot quality
- **Lot disposition**: Accept/reject determination with recommendations

### 6. Supplier Quality Scoring

Weighted composite scoring system:

| Metric | Default Weight | Scoring |
|--------|---------------|---------|
| Quality PPM | 40% | 0 PPM = 100 pts, 500 PPM = 75 pts, 5000 PPM = 30 pts |
| On-Time Delivery | 25% | 100% = 100 pts, 95% = 80 pts, 90% = 60 pts |
| CAPA Responsiveness | 20% | 0 days = 100 pts, 10 days = 75 pts, 30 days = 40 pts |
| Audit Score | 15% | Direct 0-100 mapping |

Classification: Preferred (90+), Approved (70-89), Conditional (50-69), Disqualified (< 50).

Includes rolling trend analysis (improving/stable/degrading), multi-supplier comparison rankings, and automated improvement action generation based on lowest-scoring components.

### 7. Pareto Analysis

Identifies the vital few defect categories causing the majority of quality issues (80/20 rule). Accepts defect count data, sorts by frequency, calculates cumulative percentages, and identifies the threshold-based vital few vs. trivial many split.

### 8. Specification Checking

Validates measurement sets against engineering specifications (nominal, USL, LSL). Returns conformance rate, in-spec/out-of-spec counts, per-measurement detail with zone classification (in_spec, above_usl, below_lsl), and worst deviation identification.

## Technology Stack

| Layer | Technology |
|-------|-----------|
| **AI Engine** | AWS Bedrock Claude (Converse API with tool use) |
| **Backend** | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2 |
| **Database** | SQLite (dev) / PostgreSQL (prod) via aiosqlite/asyncpg |
| **Authentication** | JWT + RBAC (5 roles: admin, quality_manager, inspector, engineer, supplier_quality) |
| **MCP Server** | FastAPI + SSE transport, JSON-RPC 2.0 protocol |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts |
| **Infrastructure** | Docker Compose, Terraform (AWS ECS Fargate, ECR, CloudWatch) |

## Project Structure

```
quality-inspection-agent/
  backend/
    app/
      main.py              FastAPI application with lifespan management
      config.py             pydantic-settings configuration (env vars)
      models.py             15 SQLAlchemy models with enums
      schemas.py            30+ Pydantic request/response schemas
      database.py           Async engine, session factory, init/close
      auth.py               JWT creation/verification, RBAC decorators
      routes/               5 route modules (inspections, spc, capa, suppliers, audit)
      services/             7 business logic services
      tools/                8 agent tools + registry
  mcp_server/               MCP protocol server (SSE + JSON-RPC)
  ui/                       React frontend with 9 page components
  tests/                    240+ test functions across 11 test files
  terraform/                AWS infrastructure (ECS, ECR, IAM, CloudWatch)
  docker-compose.yml        Multi-service orchestration
```

## Database Schema

The system uses 11 tables:

- **users**: Authentication with role-based access (5 roles)
- **inspections**: Inspection records with type, result, part/lot tracking
- **defects**: Defect findings linked to inspections with code, category, severity
- **measurements**: Dimensional measurements with spec limits and in-spec flag
- **spc_chart_configs**: Chart configuration (type, part, characteristic, limits)
- **spc_data_points**: Time-series subgroup data with computed statistics
- **capas**: CAPA records with 8D fields (D1-D8), priority, due dates
- **suppliers**: Supplier master with classification and current scores
- **supplier_score_history**: Period-over-period supplier performance
- **audit_log**: Complete action audit trail with user, entity, details

## Roles and Permissions

| Role | Inspections | SPC | CAPA | Suppliers | Audit |
|------|------------|-----|------|-----------|-------|
| admin | Full | Full | Full | Full | Full |
| quality_manager | Full | Full | Full | Full | Read |
| inspector | Create/Update | Read | Read | Read | Read |
| engineer | Read | Create/Update | Read | Read | Read |
| supplier_quality | Read | Read | Read | Create/Update | Read |

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 20+
- AWS account with Bedrock access (optional - falls back to local tools)

### Development Setup

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend (separate terminal)
cd ui
npm install
npm run dev

# MCP Server (separate terminal)
cd mcp_server
pip install -r requirements.txt
uvicorn server:app --port 8001
```

### Docker

```bash
docker compose up --build
```

Services:
- Backend API: http://localhost:8000
- Frontend UI: http://localhost:5173
- MCP Server: http://localhost:8001
- API Docs: http://localhost:8000/docs

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| DATABASE_URL | sqlite+aiosqlite:///./quality_inspection.db | Database connection string |
| JWT_SECRET_KEY | (change in prod) | JWT signing key |
| AWS_REGION | us-east-1 | AWS region for Bedrock |
| AWS_ACCESS_KEY_ID | | AWS credentials |
| AWS_SECRET_ACCESS_KEY | | AWS credentials |
| BEDROCK_MODEL_ID | anthropic.claude-sonnet-4-20250514 | Bedrock model |
| CORS_ORIGINS | http://localhost:5173 | Allowed CORS origins |

## Running Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-cov httpx

# Run all tests
cd tests
python -m pytest -v

# Run with coverage
python -m pytest --cov=app --cov-report=term-missing

# Run specific test file
python -m pytest test_spc_engine.py -v

# Run specific test class
python -m pytest test_capability_analyzer.py::TestCalculateCapability -v
```

The test suite contains 240+ test functions covering:

| Test File | Tests | Coverage |
|-----------|-------|----------|
| test_defect_classifier.py | 37 | Defect taxonomy, severity grading, code lookup |
| test_spc_engine.py | 35 | All chart types, Western Electric rules, process shift |
| test_capability_analyzer.py | 30 | Cp/Cpk/Pp/Ppk, sigma/DPMO conversion, normality |
| test_capa_manager.py | 25 | 8D steps, 5-Why, Ishikawa, effectiveness verification |
| test_sampling_planner.py | 25 | AQL tables, switching rules, OC curves, lot disposition |
| test_supplier_scorer.py | 25 | PPM/OTD scoring, composite, trending, comparison |
| test_agent.py | 20 | Fallback responses, conversation management, chat |
| test_routes.py | 25 | API endpoints, CRUD operations, auth, tools |
| test_audit.py | 15 | Audit logging, trail queries, formatting |
| test_pareto.py | 18 | 80/20 analysis, thresholds, edge cases |
| test_mcp_server.py | 15 | Tool list, handlers, protocol |
| test_integration.py | 15 | End-to-end scenarios (automotive, electronics, pharma) |

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register a new user
- `POST /api/auth/login` - Login and receive JWT token

### Inspections
- `POST /api/inspections` - Create inspection
- `GET /api/inspections` - List inspections (filter by part_number, result)
- `GET /api/inspections/stats` - Dashboard statistics
- `GET /api/inspections/{id}` - Get inspection details
- `PATCH /api/inspections/{id}` - Update result/notes
- `POST /api/inspections/{id}/defects` - Add defect finding
- `POST /api/inspections/{id}/measurements` - Add measurement

### SPC
- `POST /api/spc/charts` - Create chart configuration
- `GET /api/spc/charts` - List active charts
- `POST /api/spc/charts/{id}/data` - Add data point
- `POST /api/spc/charts/{id}/analyze` - Run SPC analysis
- `POST /api/spc/capability` - Calculate process capability

### CAPA
- `POST /api/capas` - Create CAPA
- `GET /api/capas` - List CAPAs (filter by status, owner)
- `GET /api/capas/stats` - CAPA statistics
- `PATCH /api/capas/{id}` - Update CAPA (advance 8D steps)

### Suppliers
- `POST /api/suppliers` - Register supplier
- `GET /api/suppliers` - List suppliers
- `POST /api/suppliers/{id}/recalculate-score` - Recalculate composite score
- `GET /api/suppliers/{id}/history` - Score history
- `GET /api/suppliers/rankings/all` - Supplier rankings

### Audit
- `GET /api/audit` - Query audit log
- `GET /api/audit/entity/{type}/{id}` - Entity audit trail
- `GET /api/audit/user/{id}` - User activity log

### Agent
- `POST /api/agent/chat` - AI agent conversation

### Direct Tool Access
- `POST /api/tools/{tool_name}` - Execute a tool directly

## MCP Server Integration

The MCP server exposes all 8 quality tools via the Model Context Protocol for use with Claude Desktop, VS Code, and other MCP clients.

```json
{
  "mcpServers": {
    "quality-inspection": {
      "url": "http://localhost:8001/sse"
    }
  }
}
```

Available MCP tools:
- `classify_defect` - Classify defect type, severity, root cause
- `run_spc_analysis` - Generate SPC charts with control limits
- `calculate_capability` - Process capability Cp/Cpk/Pp/Ppk
- `create_capa` - Initiate 8D CAPA
- `determine_sampling` - AQL sampling plan calculation
- `score_supplier` - Supplier composite quality score
- `analyze_pareto` - Pareto analysis of defect data
- `check_specifications` - Validate measurements against spec

## Infrastructure (Terraform)

The Terraform configuration provisions:

- **ECS Cluster** with container insights enabled
- **ECR Repositories** for backend and MCP server images
- **Fargate Tasks** with Bedrock IAM permissions
- **CloudWatch Log Groups** with 30-day retention
- **Security Groups** for VPC-internal communication

Deploy:
```bash
cd terraform
terraform init
terraform plan -var="environment=staging"
terraform apply -var="environment=staging"
```

## Quality Standards Alignment

This system supports quality management practices aligned with:

- **ISO 9001:2015** - Quality management systems
- **IATF 16949** - Automotive quality management
- **AS9100D** - Aerospace quality management
- **ISO 13485** - Medical device quality management
- **ANSI/ASQ Z1.4** - Acceptance sampling procedures
- **AIAG SPC Reference Manual** - Statistical process control
- **AIAG PPAP** - Production Part Approval Process
- **IPC-A-610** - Acceptability of electronic assemblies

## License

MIT License. See the LICENSE file at the repository root.

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
