# Predictive Maintenance AI Agent

An enterprise-grade AI agent for industrial equipment predictive maintenance, powered by **AWS Bedrock Claude** and advanced sensor data analytics. The system predicts equipment failures before they occur, schedules optimal maintenance windows, manages work orders, and optimises spare parts inventory.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Key Capabilities](#key-capabilities)
- [Domain Concepts](#domain-concepts)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [Agent Tools](#agent-tools)
- [MCP Server](#mcp-server)
- [Testing](#testing)
- [Deployment](#deployment)
- [Configuration](#configuration)
- [Security](#security)

---

## Overview

Traditional maintenance approaches fall into two extremes: **reactive** (fix after failure) which causes costly unplanned downtime, or **preventive** (fixed schedules) which wastes money maintaining healthy equipment. This Predictive Maintenance Agent uses a combination of statistical anomaly detection, degradation curve fitting, and LLM-powered reasoning to implement truly **predictive** and **prescriptive** maintenance.

The system ingests IoT sensor telemetry (vibration, temperature, pressure, current, flow rate, dissolved gas analysis), detects statistical anomalies, fits degradation models (Weibull, exponential, linear), predicts Remaining Useful Life (RUL) with confidence intervals, identifies root causes via fault tree analysis, and schedules maintenance at the cost-optimal moment.

### What makes this different from basic threshold alerting?

1. **Contextual anomaly detection** -- the same vibration reading may be normal at low load but anomalous at high load.
2. **Multi-sensor correlation** -- when multiple sensors flag simultaneously, confidence increases dramatically.
3. **Degradation modeling** -- instead of binary thresholds, the system fits mathematical curves to predict *when* failure will occur.
4. **Cost-risk optimisation** -- maintenance is scheduled to minimise total cost (maintenance + risk x failure cost), not just "before it breaks."
5. **LLM reasoning** -- Claude reasons about equipment health using domain tools, combining quantitative signals with engineering knowledge.

## Architecture

```
+-------------------+     +-----------------+     +-------------------+
|                   |     |                 |     |                   |
|   React UI        |<--->|   FastAPI       |<--->|  AWS Bedrock      |
|   (Vite + TW)     |     |   Backend       |     |  Claude           |
|                   |     |                 |     |                   |
+-------------------+     +--------+--------+     +-------------------+
                                   |
                          +--------+--------+
                          |                 |
                          |  SQLite/        |
                          |  PostgreSQL     |
                          |                 |
                          +-----------------+

+-------------------+
|                   |
|   MCP Server      |--- Exposes tools to Claude Desktop / MCP clients
|   (stdio JSON-RPC)|
|                   |
+-------------------+
```

### Data Flow

1. **Sensor Ingestion** -- IoT gateways push telemetry to `/api/telemetry/readings` in batches.
2. **Anomaly Detection** -- Statistical methods (Z-score, IQR, rate-of-change) flag deviations.
3. **Degradation Modeling** -- Weibull, exponential, and linear models are fitted to sensor trends.
4. **Failure Prediction** -- RUL is estimated by extrapolating degradation curves to failure thresholds.
5. **Root Cause Analysis** -- Fault tree logic maps symptoms to probable causes with confidence scores.
6. **Maintenance Scheduling** -- Cost-risk optimisation finds the minimum total expected cost date.
7. **Work Order Generation** -- The agent creates structured work orders with parts lists and assignments.
8. **Parts Optimisation** -- EOQ, safety stock, and reorder points ensure parts availability.

## Key Capabilities

### 1. Anomaly Detection Engine

| Method | Description | Use Case |
|--------|-------------|----------|
| **Z-score** | Flags readings > Nσ from rolling mean | General-purpose spike detection |
| **IQR** | Flags values outside Q1-1.5*IQR to Q3+1.5*IQR | Robust to non-normal distributions |
| **Rate-of-change** | Detects sudden changes exceeding N x average delta | Sudden failure events |
| **Multi-sensor correlation** | Groups simultaneous anomalies across sensors | High-confidence composite alerts |
| **Contextual** | Buckets by operating load before applying Z-score | Load-dependent equipment |

Anomaly scores range from 0-100 and are classified into four severity levels:
- **Info** (0-39): Noted but no action required
- **Warning** (40-69): Investigate at next opportunity
- **Critical** (70-89): Schedule corrective action within days
- **Emergency** (90-100): Immediate intervention required

### 2. Degradation Modeling

Three mathematical models are fitted to sensor time-series data:

**Weibull distribution**: `P(t) = 1 - exp(-(t/eta)^beta)`
- beta < 1: Infant mortality failures (decreasing hazard rate)
- beta = 1: Random failures (constant hazard rate, exponential)
- beta > 1: Wear-out failures (increasing hazard rate)

**Exponential degradation**: `y(t) = a * exp(b*t) + c`
- Captures accelerating degradation curves
- Common for bearing wear, insulation breakdown

**Linear degradation**: `y(t) = slope * t + intercept`
- Steady wear patterns
- Belt wear, filter clogging, gradual corrosion

The best model is selected automatically based on R-squared goodness of fit.

### 3. Failure Prediction (RUL)

Remaining Useful Life combines:
- Degradation model extrapolation to failure threshold
- Anomaly signal severity (reduces RUL)
- Maintenance history (recent maintenance extends RUL)
- Multi-channel minimum (most critical sensor drives RUL)

Output includes:
- RUL in days with 80% and 95% confidence intervals
- Failure probability at 7, 30, and 90-day horizons
- Health index (0-100 composite score)
- Risk score and triggered alerts

### 4. Maintenance Scheduling

Cost-risk optimisation minimises:

```
Total Expected Cost = (1 - P_failure) * (Maintenance_Cost + Waste_Penalty)
                    + P_failure * Unplanned_Failure_Cost
```

Where:
- **Too early** = pays maintenance cost + wastes remaining useful life
- **Too late** = high probability of unplanned failure (3-10x more expensive)

The scheduler also considers:
- Technician availability
- Tool and parts availability
- Production schedule constraints
- Shift hours (aligns maintenance windows to shifts)

### 5. Root Cause Analysis

The fault tree engine maps observed symptoms to probable causes:
- **OR gates**: Any child cause can trigger the parent event
- **AND gates**: All child causes must be present
- **Symptom-cause correlation matrix**: Covers 6 equipment types with 25+ failure modes

Supported equipment types and common failure modes:
- **Pumps**: Cavitation, seal failure, bearing wear, impeller damage
- **Motors**: Winding insulation, bearing failure, misalignment, overheating
- **Compressors**: Valve failure, piston wear, oil contamination, refrigerant leak
- **Conveyors**: Belt misalignment, roller bearing failure, motor overload, chain wear
- **Transformers**: Insulation degradation, oil contamination, tap changer fault
- **CNC Machines**: Spindle bearing wear, tool wear, thermal expansion, backlash

### 6. Parts Inventory Optimisation

| Formula | Description |
|---------|-------------|
| `EOQ = sqrt(2*D*S / H)` | Economic Order Quantity |
| `SS = Z * σ_d * sqrt(L)` | Safety Stock |
| `ROP = d_avg * L + SS` | Reorder Point |
| `TAC = (D/Q)*S + (Q/2)*H` | Total Annual Cost |

Plus VED-ABC combined criticality classification and obsolescence risk assessment.

## Project Structure

```
predictive-maintenance-agent/
├── backend/                          # FastAPI backend
│   ├── app/
│   │   ├── main.py                   # Application entry point, lifespan, routes
│   │   ├── config.py                 # pydantic-settings configuration
│   │   ├── models.py                 # SQLAlchemy ORM models (10 tables)
│   │   ├── schemas.py                # Pydantic request/response schemas
│   │   ├── database.py               # Async database engine and session
│   │   ├── auth.py                   # JWT + RBAC (5 roles)
│   │   ├── routes/                   # API endpoints
│   │   │   ├── assets.py             # Equipment CRUD + sensors
│   │   │   ├── telemetry.py          # Sensor data ingestion/query
│   │   │   ├── predictions.py        # Prediction, anomaly, agent chat
│   │   │   ├── work_orders.py        # Work order + parts management
│   │   │   └── audit.py              # Audit log queries
│   │   ├── services/                 # Domain logic (pure functions)
│   │   │   ├── anomaly_detector.py   # 5 detection methods + composite scoring
│   │   │   ├── degradation_modeler.py # 3 models + best-fit selection
│   │   │   ├── failure_predictor.py  # RUL, health index, alerts
│   │   │   ├── maintenance_scheduler.py # Cost-risk optimisation
│   │   │   ├── root_cause_analyzer.py # Fault trees + symptom correlation
│   │   │   ├── parts_optimizer.py    # EOQ, safety stock, reorder
│   │   │   └── audit_service.py      # Audit log CRUD
│   │   └── tools/                    # Bedrock agent tools
│   │       ├── tool_registry.py      # Central dispatch
│   │       ├── detect_anomalies.py
│   │       ├── predict_failure.py
│   │       ├── analyze_root_cause.py
│   │       ├── schedule_maintenance.py
│   │       ├── check_parts_inventory.py
│   │       ├── estimate_downtime_cost.py
│   │       ├── get_maintenance_history.py
│   │       └── generate_work_order.py
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/                       # MCP protocol server
│   ├── server.py                     # JSON-RPC stdio server
│   ├── handlers.py                   # Tool handlers delegating to services
│   ├── requirements.txt
│   └── Dockerfile
├── ui/                               # React frontend
│   ├── src/
│   │   ├── App.tsx                   # Main app with view routing
│   │   ├── api.ts                    # API client
│   │   ├── types.ts                  # TypeScript domain types
│   │   ├── components/               # 9 view components
│   │   │   ├── AssetDashboard.tsx    # Fleet overview with status cards
│   │   │   ├── SensorMonitor.tsx     # Real-time sensor charts
│   │   │   ├── PredictionPanel.tsx   # RUL and failure probability
│   │   │   ├── AnomalyAlerts.tsx     # Anomaly alert feed
│   │   │   ├── WorkOrderManager.tsx  # Work order CRUD table
│   │   │   ├── MaintenanceCalendar.tsx # Calendar view
│   │   │   ├── RootCauseTree.tsx     # Interactive fault tree
│   │   │   ├── PartsInventory.tsx    # Stock levels and reorder alerts
│   │   │   └── AuditLog.tsx          # Audit trail viewer
│   │   └── hooks/                    # React data hooks
│   │       ├── useAssets.ts
│   │       ├── usePredictions.ts
│   │       └── useWorkOrders.ts
│   └── package.json
├── tests/                            # 235+ test functions
│   ├── conftest.py                   # Shared fixtures (5 scenarios)
│   ├── test_anomaly_detector.py      # 30 tests
│   ├── test_degradation_modeler.py   # 24 tests
│   ├── test_failure_predictor.py     # 29 tests
│   ├── test_maintenance_scheduler.py # 24 tests
│   ├── test_root_cause_analyzer.py   # 24 tests
│   ├── test_parts_optimizer.py       # 26 tests
│   ├── test_agent.py                 # 21 tests
│   ├── test_routes.py                # 25 tests
│   ├── test_audit.py                 # 15 tests
│   ├── test_downtime_cost.py         # 15 tests
│   ├── test_mcp_server.py            # 18 tests
│   └── test_integration.py           # 15 tests
├── terraform/                        # AWS infrastructure
│   ├── main.tf                       # VPC, ECS, ECR, RDS, ALB, IAM
│   ├── variables.tf
│   └── outputs.tf
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- AWS account with Bedrock access (Claude model enabled)
- Docker (optional, for containerised deployment)

### Backend Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Set environment variables
export AWS_REGION=us-east-1
export AWS_ACCESS_KEY_ID=your-key
export AWS_SECRET_ACCESS_KEY=your-secret
export JWT_SECRET=your-secret-key

# Run the server
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`. Default development users are seeded automatically:
- `admin@plant.local` / `admin123` (Admin role)
- `engineer@plant.local` / `engineer123` (Maintenance Engineer role)
- `tech@plant.local` / `tech123` (Technician role)

### Frontend Setup

```bash
cd ui
npm install
npm run dev
```

The UI will be available at `http://localhost:5173`.

### Docker Setup

```bash
docker-compose up --build
```

This starts the backend (port 8000), MCP server (port 8001), and UI (port 5173).

## API Reference

### Authentication

All endpoints except `/health` and `/api/auth/login` require a JWT Bearer token.

```bash
# Login
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@plant.local", "password": "admin123"}'

# Use the token
curl http://localhost:8000/api/assets \
  -H "Authorization: Bearer <token>"
```

### Role-Based Access Control

| Role | Assets | Telemetry | Predictions | Work Orders | Parts | Audit |
|------|--------|-----------|-------------|-------------|-------|-------|
| Admin | Full | Full | Full | Full | Full | Full |
| Plant Manager | Full | Read | Full | Full | Full | Read |
| Maintenance Engineer | Full | Read | Full | Full | Full | Read |
| Technician | Read | Read | Read | Create/Update | Read | -- |
| Analyst | Read | Read | Full | Read | Read | Read |

### Core Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/assets` | Register new equipment |
| GET | `/api/assets` | List assets with filters |
| GET | `/api/assets/{id}` | Get asset details |
| PATCH | `/api/assets/{id}` | Update asset |
| POST | `/api/assets/{id}/sensors` | Add sensor to asset |
| POST | `/api/telemetry/readings` | Ingest sensor readings batch |
| GET | `/api/telemetry/readings/{sensor_id}` | Query readings |
| GET | `/api/telemetry/statistics/{sensor_id}` | Get sensor statistics |
| POST | `/api/predictions/run` | Run failure prediction |
| GET | `/api/predictions/{asset_id}` | Get prediction history |
| GET | `/api/predictions/anomalies/{asset_id}` | Get anomalies |
| POST | `/api/predictions/chat` | Chat with AI agent |
| POST | `/api/work-orders` | Create work order |
| GET | `/api/work-orders` | List work orders |
| PATCH | `/api/work-orders/{id}` | Update work order |
| POST | `/api/work-orders/{id}/complete` | Complete work order |
| POST | `/api/parts` | Register spare part |
| GET | `/api/parts` | List parts (filter by low_stock) |
| GET | `/api/audit` | Query audit logs |

## Agent Tools

The AI agent has access to 8 specialised tools:

| Tool | Purpose | Key Inputs |
|------|---------|------------|
| `detect_anomalies` | Run statistical anomaly detection | sensor_data, zscore_threshold |
| `predict_failure` | Predict RUL and failure probability | sensor_channels, maintenance_history |
| `analyze_root_cause` | Fault tree analysis | equipment_type, symptoms |
| `schedule_maintenance` | Find optimal maintenance window | rul_days, failure_cost, maintenance_cost |
| `check_parts_inventory` | Check stock and reorder needs | parts list, service_level |
| `estimate_downtime_cost` | Calculate downtime financial impact | downtime_hours, is_planned |
| `get_maintenance_history` | Retrieve past work orders | asset_id |
| `generate_work_order` | Create a new work order | asset_id, title, priority |

### Example Agent Interaction

```
User: "The CNC machine in Bay 3 is making unusual noise and vibration is
       trending up. What should we do?"

Agent: [calls detect_anomalies with recent sensor data]
       [calls predict_failure with vibration channel]
       [calls analyze_root_cause with symptoms: high_vibration, spindle_noise]

       "Based on my analysis:

       1. **Anomaly Detection**: Vibration sensor shows a Z-score of 4.2,
          classified as CRITICAL (score: 78/100).

       2. **Failure Prediction**: Estimated RUL is 28 days (95% CI: 18-38
          days). Health index: 42%. Failure probability in 30 days: 65%.

       3. **Root Cause**: Top probable cause is spindle bearing wear (72%
          confidence) based on correlated vibration and noise symptoms.

       **Recommended Actions**:
       - Schedule spindle bearing inspection within 7 days
       - Order replacement bearings (part BRG-7206-BEP, 2 units)
       - Plan 6-hour maintenance window during weekend shift

       Shall I create a work order and check parts availability?"
```

## MCP Server

The MCP (Model Context Protocol) server exposes the predictive maintenance tools to any MCP-compatible client such as Claude Desktop.

### Configuration for Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "predictive-maintenance": {
      "command": "python",
      "args": ["path/to/mcp_server/server.py"]
    }
  }
}
```

### MCP Resources

- `maintenance://assets/fleet-overview` -- Live fleet health data
- `maintenance://knowledge/failure-modes` -- Failure mode database for all equipment types

## Testing

The test suite contains **235+ test functions** covering all domain logic, tools, routes, and integration scenarios.

```bash
cd tests
pip install pytest pytest-asyncio

# Run all tests
python -m pytest -v

# Run specific test files
python -m pytest test_anomaly_detector.py -v
python -m pytest test_failure_predictor.py -v
python -m pytest test_integration.py -v

# Run with coverage
python -m pytest --cov=app --cov-report=term-missing
```

### Test Scenarios

The test suite includes 5 realistic industrial scenarios:

1. **CNC Machine Spindle** -- Vibration increasing from bearing degradation, 30-day RUL estimate, root cause: spindle bearing wear
2. **Industrial Pump Cavitation** -- Pressure fluctuation and flow drop detected via multi-sensor correlation, root cause: inlet valve blockage
3. **HVAC Compressor Leak** -- Slow refrigerant pressure drop over 1000 hours, contextual temperature analysis considering seasonal load
4. **Conveyor Belt Misalignment** -- Motor current anomaly correlated with belt temperature rise, root cause: belt tracking/alignment
5. **Transformer DGA** -- Dissolved gas analysis trends indicating insulation degradation over 2000-hour monitoring window

## Deployment

### AWS Deployment with Terraform

```bash
cd terraform
terraform init
terraform plan -var="db_password=your-password"
terraform apply -var="db_password=your-password"
```

This provisions:
- VPC with public/private subnets across 2 AZs
- ECS Fargate cluster with container insights
- ECR repositories for backend, MCP server, and UI images
- Application Load Balancer with health checks
- RDS PostgreSQL instance (encrypted at rest)
- IAM roles with Bedrock InvokeModel permissions
- CloudWatch log groups (30-day retention)

### Required IAM Permissions

The ECS task role needs:
```json
{
  "Effect": "Allow",
  "Action": [
    "bedrock:InvokeModel",
    "bedrock:Converse",
    "bedrock:ConverseStream"
  ],
  "Resource": "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-*"
}
```

## Configuration

All configuration is via environment variables (or `.env` file), managed by pydantic-settings:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite+aiosqlite:///./pm.db` | Database connection string |
| `JWT_SECRET` | (must change) | Secret key for JWT signing |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `AWS_ACCESS_KEY_ID` | -- | AWS credentials |
| `AWS_SECRET_ACCESS_KEY` | -- | AWS credentials |
| `BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514` | Bedrock model |
| `BEDROCK_MAX_TOKENS` | `4096` | Max response tokens |
| `BEDROCK_TEMPERATURE` | `0.3` | Sampling temperature |
| `ZSCORE_THRESHOLD` | `3.0` | Default Z-score threshold |
| `IQR_MULTIPLIER` | `1.5` | Default IQR multiplier |
| `DEFAULT_FAILURE_THRESHOLD` | `0.8` | Default failure threshold |
| `DEFAULT_MAINTENANCE_COST` | `5000` | Default planned maintenance cost |
| `DEFAULT_FAILURE_COST` | `50000` | Default unplanned failure cost |
| `DEFAULT_SERVICE_LEVEL` | `0.95` | Parts inventory service level |
| `CORS_ORIGINS` | `localhost:5173,3000` | Allowed CORS origins |

## Security

- **Authentication**: JWT tokens with configurable expiry (default 8 hours)
- **Authorisation**: Role-based access control with 5 roles and per-endpoint enforcement
- **Password storage**: PBKDF2-SHA256 with 100,000 iterations
- **Audit trail**: Every create, update, delete, and agent interaction is logged with user ID, IP address, and timestamp
- **CORS**: Configurable allowed origins
- **Database**: Supports encrypted-at-rest PostgreSQL in production
- **Secrets**: All sensitive configuration via environment variables, never in code

### Production Hardening Checklist

- [ ] Change `JWT_SECRET` to a strong random value
- [ ] Use AWS IAM roles instead of access keys
- [ ] Enable HTTPS via ACM certificate on ALB
- [ ] Restrict CORS origins to production domain
- [ ] Enable RDS encryption and automated backups
- [ ] Set `ENVIRONMENT=production` and `DEBUG=false`
- [ ] Configure CloudWatch alarms for error rates
- [ ] Enable VPC Flow Logs for network auditing
- [ ] Rotate database credentials via Secrets Manager

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
