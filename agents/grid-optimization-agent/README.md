# Grid Optimization AI Agent

An enterprise AI agent for electric utility grid operations. Automates load forecasting, renewable generation prediction, economic dispatch, demand response management, transmission congestion analysis, and real-time stability monitoring. Uses AWS Bedrock Claude for intelligent analysis of grid conditions and actionable optimization recommendations.

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Domain Concepts](#domain-concepts)
  - [Load Forecasting](#1-load-forecasting)
  - [Renewable Forecasting](#2-renewable-forecasting)
  - [Economic Dispatch](#3-economic-dispatch)
  - [Grid Stability Monitoring](#4-grid-stability-monitoring)
  - [Demand Response](#5-demand-response)
  - [Congestion Analysis](#6-congestion-analysis)
- [Project Structure](#project-structure)
- [AI Agent Architecture](#ai-agent-architecture)
- [API Reference](#api-reference)
- [MCP Server](#mcp-server)
- [Testing](#testing)
- [Deployment](#deployment)
- [Configuration](#configuration)
- [Security](#security)

---

## Architecture Overview

```
+------------------+     +------------------+     +--------------------+
|   React UI       |<--->|   FastAPI         |<--->|   PostgreSQL       |
|   (Vite + TW)    |     |   Backend         |     |   (async)          |
+------------------+     +--------+---------+     +--------------------+
                                  |
                          +-------+-------+
                          |               |
                   +------+------+ +------+------+
                   | Bedrock     | | MCP Server  |
                   | Converse    | | (stdio)     |
                   | (Claude)    | |             |
                   +------+------+ +------+------+
                          |               |
                   +------+------+ +------+------+
                   | Tool        | | Grid        |
                   | Registry    | | Resources   |
                   +-------------+ +-------------+
```

The system consists of four main components:

1. **React UI** -- Real-time grid dashboard with load forecast charts, generation mix visualization, dispatch schedule, renewable monitoring, demand response management, congestion heat maps, and an integrated AI chat panel. Built with Vite, TypeScript, Tailwind CSS, and Recharts.

2. **FastAPI Backend** -- Async Python API with JWT authentication and role-based access control (grid_operator, dispatcher, analyst, engineer, admin). Implements six core domain services, eight agent tools, and five route modules. Uses SQLAlchemy async with PostgreSQL.

3. **Bedrock Converse Agent** -- Tool-use agent loop that receives natural language queries, selects and executes appropriate grid analysis tools, and synthesizes results into actionable recommendations. Supports multi-turn conversations with up to 10 iterations per query.

4. **MCP Server** -- Model Context Protocol server exposing grid optimization tools and resources for integration with Claude Desktop, Claude Code, and other MCP-compatible clients. Provides both tool invocation and resource reading capabilities.

---

## Domain Concepts

### 1. Load Forecasting

The load forecaster predicts electricity demand using temperature regression with calendar adjustments.

**Temperature Regression Model:**

```
load_mw = alpha + beta1 * HDD + beta2 * CDD + beta3 * HDD^2 + beta4 * CDD^2
```

Where:
- **HDD** (Heating Degree Days) = max(0, 65F - T_avg) -- drives heating load
- **CDD** (Cooling Degree Days) = max(0, T_avg - 65F) -- drives cooling load (AC)
- Quadratic terms capture the non-linear response at extreme temperatures
- Default coefficients: alpha=5000 MW, beta1=80, beta2=120, beta3=1.5, beta4=2.5

**Time-of-Use Patterns** shape the daily load profile:
- Overnight valley (midnight-5am): 55-62% of peak
- Morning ramp (6-9am): 68-93%
- Daytime plateau (10am-5pm): 94-98%
- Evening peak (5-8pm): 95-100%
- Separate profiles for weekday, weekend, and holiday

**Forecast Horizons:**
- Day-ahead: 24 hourly values with confidence intervals
- Week-ahead: 7 daily values with widening confidence bands
- Seasonal: monthly peaks for capacity planning

**Accuracy Metrics:** MAPE (Mean Absolute Percentage Error), bias, peak day accuracy, RMSE.

### 2. Renewable Forecasting

**Solar Generation:**

```
P_solar = capacity * irradiance_ratio * temperature_factor * inverter_efficiency
```

- Irradiance ratio = actual GHI / 1000 W/m2 (Standard Test Conditions)
- Temperature derating: -0.4%/degC above 25degC for crystalline silicon
- Cloud cover impact: clear=100%, scattered=70%, broken=45%, overcast=20%
- Cell temperature model: T_cell = T_ambient + (NOCT - 20) * GHI / 800

**Wind Generation** follows the standard power curve:
- Below cut-in (3 m/s): zero output
- Cut-in to rated (3-12 m/s): cubic relationship P = capacity * ((v - v_cut_in) / (v_rated - v_cut_in))^3
- Rated to cut-out (12-25 m/s): full rated power
- Above cut-out (25 m/s): zero (protection shutdown)
- Hub height adjustment: v_hub = v_ref * (h_hub / h_ref)^0.14 (Hellmann exponent)

**Ramp Detection:** Flags rapid changes exceeding 25% of rated capacity in one hour. Severity levels: moderate (25-50%), severe (>50%).

### 3. Economic Dispatch

Minimizes total generation cost while meeting load and reserve requirements.

**Merit Order** (lowest cost dispatched first):
| Fuel Type | Marginal Cost ($/MWh) | Role |
|-----------|----------------------|------|
| Solar/Wind | $0 | Priority dispatch |
| Nuclear | $8-12 | Must-run baseload |
| Gas CC | $25-40 | Mid-merit |
| Coal | $30-50 | Mid-merit |
| Gas CT | $50-80 | Peaker |
| Oil | $80-120 | Emergency only |

**Objective Function:**

```
minimize SUM(fuel_cost_i * gen_i + startup_cost_i * commit_i + VOM_i * gen_i)
```

**Constraints enforced per generator:**
- Minimum/maximum output (MW)
- Ramp rate limits (MW/min) -- limits hour-to-hour output changes
- Minimum run time (hours) -- cannot shut down before minimum
- Minimum down time (hours) -- cannot restart before minimum
- Startup costs -- incurred only when unit transitions from off to on

**Reserve Requirements:**
- Spinning reserve >= max(10% of load, largest single contingency)
- Renewable curtailment applied when supply exceeds demand plus transmission capacity

### 4. Grid Stability Monitoring

Monitors three critical parameters in real time:

**Frequency** (nominal 60 Hz):
| Range | Alert Level | Action |
|-------|-------------|--------|
| 59.95-60.05 Hz | Normal | None |
| 59.90-59.95 Hz | Watch | AGC response |
| 59.75-59.90 Hz | Warning | Manual intervention |
| <59.75 Hz | Emergency | Under-frequency load shedding |
| <59.50 Hz | UFLS | Automatic load shedding |
| >60.50 Hz | OFGT | Over-frequency generator tripping |

**Voltage** (nominal 1.0 per-unit):
- Normal: +/-5% (0.95-1.05 pu)
- Warning: +/-5-10%
- Emergency: beyond +/-10% (voltage collapse or swell risk)

**Contingency Analysis:**
- N-1: Any single element outage. System must remain stable.
- N-1-1: Two sequential outages. System may shed load but must not cascade.
- Frequency nadir estimated from generation loss percentage.

### 5. Demand Response

DR programs reduce customer load during grid stress events.

**Program Types:**
1. **Direct Load Control (DLC):** Utility remotely cycles AC units and water heaters. Typical: 200 MW across 15,000 residential customers.
2. **Interruptible/Curtailable:** Large commercial/industrial customers curtail on notice. Typical: 30-minute notification, 4-hour max duration.
3. **Economic DR:** Customers respond when LMP exceeds threshold ($200/MWh default). Voluntary, market-driven.
4. **Emergency DR:** Last resort before rolling blackouts. All available capacity deployed.

**Baseline Calculation:** Average of highest 4 of 5 previous similar days, adjusted for weather. This establishes the counterfactual -- what load would have been without DR.

**Settlement:** Payment = verified_reduction * event_price * duration. Penalty for non-performance (<50% delivery) = 50% of shortfall cost.

**Fatigue Management:** Maximum 20 events per season, minimum 8 hours between events.

### 6. Congestion Analysis

**Locational Marginal Price (LMP)** decomposes the cost of serving load at each node:

```
LMP = Energy Component + Congestion Component + Loss Component
```

- **Energy:** System marginal cost (cost of next MW of generation)
- **Congestion:** Shadow price of binding transmission constraints. Positive at load-side of constraint (constrained-on), negative at generation-side (constrained-off).
- **Losses:** Marginal transmission losses (I^2*R relationship, increases with loading)

**Congestion Detection:** Lines above 90% utilization are flagged as congested. Shadow prices increase exponentially as utilization approaches 100%.

**Financial Transmission Rights (FTR):** Hedging instrument where FTR_value = (LMP_sink - LMP_source) * MW * hours.

---

## Project Structure

```
grid-optimization-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                      # FastAPI application, routes, health check
│   │   ├── config.py                    # Environment configuration (dataclass)
│   │   ├── models.py                    # SQLAlchemy ORM models (9 tables, 9 enums)
│   │   ├── schemas.py                   # Pydantic request/response schemas
│   │   ├── database.py                  # Async engine and session factory
│   │   ├── auth.py                      # JWT + bcrypt + RBAC (5 roles)
│   │   ├── routes/
│   │   │   ├── generation.py            # CRUD for generators, fleet summary
│   │   │   ├── forecasting.py           # Load and renewable forecast creation
│   │   │   ├── dispatch.py              # Economic dispatch optimization
│   │   │   ├── demand_response.py       # DR programs, events, settlement
│   │   │   └── audit.py                 # Audit log query (admin only)
│   │   ├── services/
│   │   │   ├── agent.py                 # Bedrock Converse agent loop
│   │   │   ├── load_forecaster.py       # Temperature regression + TOD shapes
│   │   │   ├── renewable_forecaster.py  # Solar irradiance + wind power curve
│   │   │   ├── economic_dispatch.py     # Merit order + constraint optimization
│   │   │   ├── stability_monitor.py     # Frequency/voltage/reserve monitoring
│   │   │   ├── demand_response.py       # DR baseline, dispatch, settlement
│   │   │   ├── congestion_analyzer.py   # LMP decomposition, shadow pricing
│   │   │   └── audit_service.py         # Audit CRUD operations
│   │   └── tools/
│   │       ├── tool_registry.py         # Collects all 8 tools for the agent
│   │       ├── forecast_load.py         # Tool: generate load forecast
│   │       ├── forecast_renewable.py    # Tool: solar/wind forecast
│   │       ├── optimize_dispatch.py     # Tool: economic dispatch
│   │       ├── check_stability.py       # Tool: stability assessment
│   │       ├── trigger_demand_response.py # Tool: DR trigger evaluation
│   │       ├── analyze_congestion.py    # Tool: congestion report
│   │       ├── calculate_lmp.py         # Tool: LMP calculation
│   │       └── assess_reserves.py       # Tool: reserve adequacy check
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/
│   ├── server.py                        # MCP protocol server (stdio)
│   ├── handlers.py                      # Tool handlers for MCP
│   ├── requirements.txt
│   └── Dockerfile
├── ui/
│   ├── src/
│   │   ├── App.tsx                      # View router
│   │   ├── api.ts                       # API client
│   │   ├── types.ts                     # TypeScript interfaces
│   │   ├── components/
│   │   │   ├── Layout.tsx               # Sidebar nav + AI chat panel
│   │   │   ├── GridDashboard.tsx        # Real-time metrics overview
│   │   │   ├── LoadForecast.tsx         # 24-hour forecast chart
│   │   │   ├── GenerationMix.tsx        # Stacked area generation chart
│   │   │   ├── DispatchSchedule.tsx     # Unit commitment table
│   │   │   ├── RenewableMonitor.tsx     # Solar/wind actual vs forecast
│   │   │   ├── DemandResponse.tsx       # DR programs and events
│   │   │   ├── CongestionMap.tsx        # Line utilization + LMP bars
│   │   │   └── AuditLog.tsx             # Activity log table
│   │   └── hooks/
│   │       ├── useGrid.ts              # Grid status polling hook
│   │       ├── useForecasts.ts         # Forecast generation hook
│   │       └── useDispatch.ts          # Dispatch management hook
│   ├── package.json
│   ├── vite.config.ts
│   └── tailwind.config.js
├── tests/                               # 236 test functions
│   ├── conftest.py                      # Shared fixtures
│   ├── test_load_forecaster.py          # 30 tests
│   ├── test_renewable_forecaster.py     # 25 tests
│   ├── test_economic_dispatch.py        # 28 tests
│   ├── test_stability_monitor.py        # 25 tests
│   ├── test_demand_response.py          # 25 tests
│   ├── test_congestion_analyzer.py      # 22 tests
│   ├── test_agent.py                    # 20 tests
│   ├── test_routes.py                   # 25 tests
│   ├── test_audit.py                    # 15 tests (+ parametrized)
│   ├── test_reserves.py                 # 18 tests
│   ├── test_mcp_server.py              # 18 tests
│   └── test_integration.py             # 20 tests
├── terraform/
│   ├── main.tf                          # VPC, RDS, ECS Fargate, IAM
│   ├── variables.tf                     # Configurable parameters
│   └── outputs.tf                       # Resource identifiers
├── docker-compose.yml
└── README.md
```

---

## AI Agent Architecture

The agent uses the **Bedrock Converse tool-use loop** pattern:

```
User Message
    |
    v
+-------------------+
| Bedrock Converse  |<----+
| (Claude)          |     |
+--------+----------+     |
         |                |
    tool_use?             |
    /        \            |
  yes         no          |
   |           |          |
   v           v          |
Execute     Return        |
  Tool      Response      |
   |                      |
   v                      |
Feed result               |
back to model +-----------+
```

**Eight registered tools:**

| Tool | Description | Key Inputs |
|------|-------------|------------|
| `forecast_load` | Load forecast for a zone | zone, temperature, hour |
| `forecast_renewable` | Solar or wind generation forecast | type, capacity, weather |
| `optimize_dispatch` | Economic dispatch optimization | total_load, reserve_pct |
| `check_stability` | Frequency, voltage, reserve check | freq, voltage, load, gen |
| `trigger_demand_response` | DR trigger evaluation | forecast, capacity, LMP |
| `analyze_congestion` | Transmission congestion report | (uses system state) |
| `calculate_lmp` | Locational Marginal Price | zone, marginal_cost, congestion |
| `assess_reserves` | Operating reserve adequacy | load, capacity, spinning |

The agent can chain multiple tools in a single conversation. For example, when asked "Is the grid stable enough for the evening peak?", it might:
1. Call `forecast_load` to get the evening peak forecast
2. Call `forecast_renewable` to check solar decline
3. Call `check_stability` with the projected conditions
4. Call `assess_reserves` to verify reserve adequacy
5. Synthesize findings into a recommendation

---

## API Reference

### Authentication

```
POST /api/auth/login
Body: { "username": "operator", "password": "gridopt2024" }
Response: { "access_token": "...", "role": "grid_operator", "expires_in": 28800 }
```

All subsequent requests require `Authorization: Bearer <token>`.

### Roles and Permissions

| Role | Generation | Forecasting | Dispatch | DR Events | Audit |
|------|-----------|-------------|----------|-----------|-------|
| admin | Full | Full | Full | Full | Full |
| grid_operator | Create/Update | Read | Approve | Activate | Read |
| dispatcher | Update | Create | Create/Approve | Create/Settle | - |
| analyst | Read | Create | Read | Read | - |
| engineer | Read | Read | Read | Read | - |

### Core Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/grid/status` | Real-time grid overview |
| POST | `/api/agent/chat` | AI agent conversation |
| GET | `/api/generation/generators` | List generators |
| POST | `/api/generation/generators` | Create generator |
| GET | `/api/generation/summary` | Fleet summary by fuel type |
| POST | `/api/forecasting/load` | Generate load forecast |
| POST | `/api/forecasting/renewable` | Generate renewable forecast |
| POST | `/api/dispatch/optimize` | Run economic dispatch |
| POST | `/api/dispatch/plans/{id}/approve` | Approve dispatch plan |
| GET | `/api/demand-response/programs` | List DR programs |
| POST | `/api/demand-response/events` | Create DR event |
| POST | `/api/demand-response/events/{id}/settle` | Settle DR event |
| GET | `/api/audit/logs` | Query audit logs (admin) |

---

## MCP Server

The MCP server exposes grid tools and resources for Claude Desktop integration.

### Resources

| URI | Description |
|-----|-------------|
| `grid://status/current` | Real-time grid frequency, load, generation |
| `grid://fleet/summary` | Generation fleet by fuel type |
| `grid://transmission/congestion` | Current congestion analysis |

### Configuration for Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "grid-optimization": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "cwd": "/path/to/grid-optimization-agent"
    }
  }
}
```

---

## Testing

The test suite contains **236+ test functions** across 12 test modules covering all domain services, agent tools, API routes, MCP handlers, and end-to-end integration scenarios.

### Running Tests

```bash
cd grid-optimization-agent
pip install -r backend/requirements.txt
pip install pytest pytest-asyncio

# Run all tests
pytest tests/ -v

# Run specific test modules
pytest tests/test_load_forecaster.py -v
pytest tests/test_economic_dispatch.py -v

# Run integration scenarios
pytest tests/test_integration.py -v

# Run with coverage
pytest tests/ --cov=backend/app --cov-report=term-missing
```

### Test Scenarios

The integration test suite covers five real-world scenarios:

1. **Summer Peak Day** -- 40 degC heat wave driving AC load to system peak. Validates load increase from temperature regression, solar afternoon dip, DR trigger activation, and dispatch meeting peak load.

2. **Wind Ramp Event** -- Rapid wind generation drop from rated to cut-in speed in 2 hours. Tests ramp detection, stability impact assessment, reserve adequacy under stress, and thermal dispatch compensation.

3. **Duck Curve** -- High solar midday with steep evening ramp as solar drops off. Validates midday surplus, net load ramp calculation, and peaker dispatch for fast ramping.

4. **Winter Storm** -- Extreme cold driving heating load spike with gas supply constraints. Tests load response to sub-zero temperatures, emergency DR activation, and multi-parameter stability degradation.

5. **Transmission Outage** -- N-1-1 contingency with congestion re-pricing. Validates double-outage assessment, alternate route congestion, and LMP spread between generation-rich and load-center zones.

---

## Deployment

### Docker Compose (Development)

```bash
# Start all services
docker compose up -d

# Services:
#   postgres   - localhost:5432
#   backend    - localhost:8000
#   mcp-server - localhost:8001
#   ui         - localhost:5173
```

### Terraform (AWS Production)

```bash
cd terraform

# Initialize
terraform init

# Plan
terraform plan \
  -var="db_password=secure-password" \
  -var="ecr_repo_url=123456789.dkr.ecr.us-east-1.amazonaws.com/gridopt"

# Apply
terraform apply
```

Infrastructure provisioned:
- VPC with public and private subnets across 2 AZs
- RDS PostgreSQL 16 (Multi-AZ in production)
- ECS Fargate cluster with backend service
- IAM roles with Bedrock InvokeModel and Converse permissions
- CloudWatch log group with 30-day retention

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://gridopt:gridopt@localhost:5432/gridopt` | Async PostgreSQL connection string |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `BEDROCK_MODEL_ID` | `anthropic.claude-3-sonnet-20240229-v1:0` | Bedrock model identifier |
| `JWT_SECRET` | `dev-secret-change-in-production` | JWT signing secret |
| `JWT_EXPIRY_MINUTES` | `480` | Token expiration (8 hours) |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed CORS origins |

---

## Configuration

### Grid Parameters (config.py)

| Parameter | Default | Description |
|-----------|---------|-------------|
| `nominal_frequency_hz` | 60.0 | System nominal frequency |
| `frequency_normal_band_hz` | 0.05 | +/- normal frequency deviation |
| `ufls_threshold_hz` | 59.5 | Under-frequency load shedding trigger |
| `voltage_tolerance_pct` | 5.0 | Normal voltage tolerance band |
| `planning_reserve_margin_pct` | 15.0 | Target planning reserve margin |
| `spinning_reserve_pct` | 10.0 | Required spinning reserve (% of load) |
| `base_temperature_f` | 65.0 | Base temperature for HDD/CDD |
| `max_dr_events_per_season` | 20 | Maximum DR events per season |
| `min_hours_between_dr_events` | 8 | Minimum rest between DR events |

---

## Security

- **Authentication:** JWT tokens with bcrypt password hashing. Tokens expire after 8 hours.
- **Authorization:** Five-tier RBAC (grid_operator, dispatcher, analyst, engineer, admin). Each endpoint enforces minimum role requirements.
- **Audit Trail:** Every create, update, approve, and settle action is logged with user ID, timestamp, resource type, and change detail. Admin-only query access.
- **Data Protection:** Database credentials via environment variables, not in code. RDS encryption at rest. CORS restricted to allowed origins.
- **AWS Security:** ECS task roles with least-privilege Bedrock permissions. Private subnets for database. Security groups restrict inter-service traffic.

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
