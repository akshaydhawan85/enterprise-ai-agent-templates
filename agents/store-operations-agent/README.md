# Store Operations AI Agent

An enterprise-grade AI agent for retail store operations that automates labor scheduling, inventory management, shrinkage analysis, store performance benchmarking, task management, and customer traffic analysis. Built on AWS Bedrock Claude with a FastAPI backend, React dashboard, and MCP server for IDE integration.

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Key Features](#key-features)
- [Domain Concepts](#domain-concepts)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [AI Agent](#ai-agent)
- [MCP Server](#mcp-server)
- [Infrastructure](#infrastructure)
- [Configuration](#configuration)
- [Role-Based Access Control](#role-based-access-control)
- [Data Model](#data-model)

---

## Architecture Overview

```
+-------------------+     +------------------+     +-------------------+
|   React UI        |     |  MCP Server      |     |  Claude Desktop   |
|   (Vite + TW)     |     |  (stdio)         |     |  / IDE Plugin     |
+--------+----------+     +--------+---------+     +--------+----------+
         |                          |                        |
         |     REST/JSON            |     HTTP               |
         v                          v                        v
+--------+----------+     +--------+---------+     +--------+----------+
|   FastAPI Backend  |<----|   MCP Handlers   |     |   MCP Protocol    |
|   (async, RBAC)    |     +------------------+     +-------------------+
+--------+----------+
         |
    +----+----+-----+-----+
    |         |            |
    v         v            v
+---+---+ +--+----+ +-----+------+
|Postgres| | Redis | | AWS Bedrock|
| (async)| | cache | | Claude 3.5 |
+--------+ +-------+ +------------+
```

The system operates in a three-tier architecture:

1. **Frontend**: React SPA with Tailwind CSS, Recharts for data visualization, and a built-in AI chat interface for conversational operations management.
2. **Backend**: FastAPI with async SQLAlchemy, JWT authentication with 5-tier RBAC, and a Bedrock Converse agent loop that orchestrates 8 specialized tools.
3. **Infrastructure**: PostgreSQL for persistent storage, Redis for caching, AWS Bedrock for LLM inference, all deployable via Docker Compose or Terraform to ECS Fargate.

---

## Key Features

### 1. Demand-Based Labor Scheduling
- Generates weekly schedules aligned to forecasted traffic patterns
- Supports four shift types: opening, mid, closing, and split shifts
- Enforces labor law compliance: max weekly hours (40 FT / 28 PT), minimum rest between shifts (10 hours), meal breaks (30 min per 5 hours), rest breaks (10 min per 4 hours), predictive scheduling notice, minor labor restrictions
- Distributes hours across departments proportional to sales contribution
- Targets labor cost as a percentage of sales (configurable, default 12%)
- Coverage requirements: minimum 1 per department, 2 at registers, 1 manager on duty

### 2. Perpetual Inventory Management
- Real-time on-hand tracking with system count vs physical count comparison
- ABC-priority cycle counting: A items monthly, B quarterly, C annually
- On-hand accuracy calculation with configurable variance threshold (default 2%)
- Department-level accuracy breakdown with trend analysis
- Days of supply (DOS) calculation per item
- Phantom inventory detection (system shows stock, not on shelf)
- Automated recommendations for accuracy improvement

### 3. Shrinkage Root Cause Analysis
- Breaks down shrinkage by five root causes: external theft (37% industry avg), internal theft (28%), administrative error (21%), vendor fraud (6%), and damage/unknown (8%)
- Department-level shrinkage analysis with outlier detection
- Monthly trend computation with month-over-month change
- Exception-based reporting: flags high internal theft ratios, admin error spikes, concentrated department losses, high-value individual events, and accelerating shrinkage
- Actionable recommendations by cause category (EAS tagging, exception reporting, receiving audits, etc.)

### 4. Store Performance Scorecard
- Computes 10 KPIs: comp store sales growth, sales per square foot, sales per labor hour, conversion rate, UPT (units per transaction), ATV (average transaction value), labor % of sales, shrinkage %, CSAT score, and OSHA safety rate
- Weighted composite score (0-100) with configurable KPI weights
- District peer ranking with percentile computation
- Benchmarking against district or region peers with percentile rank per metric
- Identifies strengths (>70th percentile) and improvement areas (<30th percentile)

### 5. Operational Task Management
- Auto-generates daily tasks from templates: opening (5 tasks), closing (5 tasks), operations (3 tasks), plus weekly tasks (5 tasks on Mondays)
- Event-triggered task generation: inventory discrepancies trigger investigation tasks, unresolved shrinkage events trigger review tasks
- Priority scoring: urgency (due date proximity + priority level) x impact (category effect + priority multiplier) with compliance multiplier
- Auto-assignment to available employees based on role matching and workload balance
- Kanban-style task board with status transitions: pending -> in_progress -> completed
- Completion tracking with timestamps and optional photo verification

### 6. Customer Traffic Analysis
- Hourly traffic forecasting using exponential weighted moving average of historical same-day-of-week data
- Separate weekday and weekend traffic profiles with distinct hourly distributions
- Staffing recommendation engine: 1 associate per 18 customers/hour, minimum 3 per hour, extra at peak
- Staffing overlay: compares recommended vs scheduled staff to identify coverage gaps per hour
- Conversion rate analysis: identifies missed opportunity hours (high traffic, low conversion)
- Weather impact factors and external event consideration

### 7. AI Agent (Bedrock Converse Loop)
- Conversational interface powered by Claude 3.5 Sonnet via AWS Bedrock Converse API
- 8 registered tools: generate_schedule, audit_inventory, analyze_shrinkage, score_store, assign_tasks, forecast_traffic, optimize_labor, benchmark_stores
- Multi-turn conversation with up to 8 tool iterations per request
- Automatic tool result feeding back into conversation context
- Conversation history management with overflow trimming

### 8. MCP Server Integration
- Exposes all 8 agent tools as MCP protocol tools for IDE integration
- stdio transport for Claude Desktop and compatible MCP clients
- Proxies tool calls to the backend REST API
- Supports all tool parameters with full schema definitions

---

## Domain Concepts

### Retail KPI Definitions

| KPI | Formula | Typical Target |
|-----|---------|---------------|
| Comp Sales Growth | (Current Period Sales - Prior Year) / Prior Year x 100 | +2-5% |
| Sales per Sqft | Total Sales / Store Square Footage | $50+/month |
| Conversion Rate | Transactions / Customer Traffic x 100 | 20-35% |
| UPT (Units per Transaction) | Total Units Sold / Transaction Count | 2-4 (apparel) |
| ATV (Avg Transaction Value) | Total Sales / Transaction Count | $30-60 |
| Labor % of Sales | Total Labor Cost / Net Sales x 100 | 10-15% |
| Shrinkage Rate | (Book Inventory - Physical) / Sales x 100 | <1.4% |
| On-Hand Accuracy | SKUs within variance threshold / Total SKUs x 100 | >95% |
| Inventory Turn | COGS / Average Inventory | 4-12x/year |
| OSHA Safety Rate | Incidents / 200,000 hours worked | <3.0 |

### Shrinkage Root Causes (Industry Distribution)

| Cause | Industry Avg | Detection Methods |
|-------|-------------|-------------------|
| External Theft | 37% | EAS tags, video, LP officers |
| Internal Theft | 28% | Exception-based POS reporting |
| Administrative Error | 21% | Receiving audits, price change logs |
| Vendor Fraud | 6% | Blind receiving, PO verification |
| Damage/Unknown | 8% | Breakage logs, stock takes |

### Cycle Count ABC Classification

| Class | Value Share | Count Frequency | Variance Threshold |
|-------|-----------|----------------|-------------------|
| A | Top 80% of value | Monthly (30 days) | 2% |
| B | Next 15% | Quarterly (90 days) | 2% |
| C | Bottom 5% | Annually (365 days) | 2% |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2 |
| Database | PostgreSQL 16 (asyncpg driver) |
| Cache | Redis 7 |
| AI | AWS Bedrock (Claude 3.5 Sonnet), Converse API |
| Auth | JWT (python-jose), bcrypt, RBAC |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts |
| MCP | mcp Python SDK, stdio transport |
| Infra | Docker Compose, Terraform (AWS ECS Fargate, RDS, ElastiCache, ALB) |

---

## Project Structure

```
store-operations-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app factory, lifespan, router registration
│   │   ├── config.py                # Settings from env vars with typed defaults
│   │   ├── models.py                # 10 SQLAlchemy models with indexes and constraints
│   │   ├── schemas.py               # 30+ Pydantic request/response schemas
│   │   ├── database.py              # Async engine, session factory, init/close
│   │   ├── auth.py                  # JWT, bcrypt, RBAC, CurrentUser dependency
│   │   ├── routes/                  # 5 route modules with 25+ endpoints
│   │   │   ├── stores.py            # Store + Employee CRUD, auth login
│   │   │   ├── scheduling.py        # Schedule CRUD, generate, publish
│   │   │   ├── inventory.py         # Counts, audit, shrinkage events/analysis
│   │   │   ├── performance.py       # Metrics, scorecard, benchmark, tasks, traffic, agent
│   │   │   └── audit.py             # Audit log listing with filters
│   │   ├── services/                # 7 business logic services
│   │   │   ├── agent.py             # Bedrock Converse loop with tool dispatch
│   │   │   ├── labor_scheduler.py   # Demand-based scheduling with compliance
│   │   │   ├── inventory_manager.py # Accuracy audit, cycle counts, DOS
│   │   │   ├── shrinkage_analyzer.py# Root cause analysis with risk indicators
│   │   │   ├── performance_scorer.py# Scorecard, composite score, benchmarking
│   │   │   ├── task_manager.py      # Task generation, scoring, auto-assignment
│   │   │   ├── traffic_analyzer.py  # EWMA forecast, staffing recommendations
│   │   │   └── audit_service.py     # Structured audit log recording
│   │   └── tools/                   # 8 Bedrock Converse tools
│   │       ├── tool_registry.py     # Central registry and dispatch
│   │       ├── generate_schedule.py
│   │       ├── audit_inventory.py
│   │       ├── analyze_shrinkage.py
│   │       ├── score_store.py
│   │       ├── assign_tasks.py
│   │       ├── forecast_traffic.py
│   │       ├── optimize_labor.py
│   │       └── benchmark_stores.py
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/
│   ├── server.py                    # MCP server with 8 tool definitions
│   ├── handlers.py                  # HTTP dispatch to backend API
│   ├── requirements.txt
│   └── Dockerfile
├── ui/
│   ├── src/
│   │   ├── main.tsx                 # React entry point
│   │   ├── App.tsx                  # Root with auth, routing, store selection
│   │   ├── api.ts                   # 20+ API client functions
│   │   ├── types.ts                 # Complete TypeScript type definitions
│   │   ├── components/
│   │   │   ├── Layout.tsx           # App shell with nav tabs
│   │   │   ├── StoreDashboard.tsx   # KPI cards, daily table, AI chat
│   │   │   ├── ScheduleView.tsx     # Weekly grid with generate/publish
│   │   │   ├── InventoryPanel.tsx   # Accuracy audit with dept breakdown
│   │   │   ├── ShrinkageReport.tsx  # Pie/bar charts, risk indicators
│   │   │   ├── PerformanceScorecard.tsx # KPI grid, composite score, peer rank
│   │   │   ├── TaskBoard.tsx        # Kanban board with status transitions
│   │   │   ├── TrafficHeatmap.tsx   # Hourly heatmap + staffing overlay chart
│   │   │   └── AuditLog.tsx         # Paginated audit table
│   │   └── hooks/
│   │       ├── useStores.ts
│   │       ├── useScheduling.ts
│   │       └── usePerformance.ts
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── postcss.config.js
├── terraform/
│   ├── main.tf                      # VPC, RDS, ElastiCache, ECS, ALB
│   ├── variables.tf                 # 14 configurable variables
│   └── outputs.tf                   # 8 deployment outputs
├── docker-compose.yml               # Local dev: postgres, redis, backend, mcp, ui
└── README.md
```

---

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- Docker and Docker Compose
- AWS account with Bedrock access (Claude models enabled)

### Local Development with Docker Compose

```bash
# Clone and enter the project
cd store-operations-agent

# Start all services
docker compose up -d

# Backend API:    http://localhost:8000
# UI Dashboard:   http://localhost:5173
# API Docs:       http://localhost:8000/docs
```

### Manual Setup (without Docker)

**Backend:**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Set environment variables
export DATABASE_URL="postgresql+asyncpg://store_ops:store_ops@localhost:5432/store_operations"
export REDIS_URL="redis://localhost:6379/0"
export JWT_SECRET_KEY="your-secret-key"
export AWS_REGION="us-east-1"

# Run the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend:**

```bash
cd ui
npm install
npm run dev
```

**MCP Server:**

```bash
cd mcp_server
pip install -r requirements.txt
export BACKEND_URL="http://localhost:8000"
python server.py
```

### Claude Desktop MCP Configuration

Add to `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "store-operations": {
      "command": "python",
      "args": ["/path/to/store-operations-agent/mcp_server/server.py"],
      "env": {
        "BACKEND_URL": "http://localhost:8000",
        "MCP_API_TOKEN": "your-jwt-token"
      }
    }
  }
}
```

---

## API Reference

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/login` | Authenticate and receive JWT |

### Stores & Employees

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/stores` | List stores (filtered by role) |
| GET | `/api/stores/{id}` | Get store details |
| POST | `/api/stores` | Create store (admin/DM) |
| PATCH | `/api/stores/{id}` | Update store |
| GET | `/api/stores/{id}/employees` | List employees |
| POST | `/api/stores/{id}/employees` | Create employee |
| PATCH | `/api/stores/{id}/employees/{eid}` | Update employee |

### Scheduling

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/scheduling/{id}/schedules` | List schedules |
| POST | `/api/scheduling/{id}/schedules` | Create manual entry |
| POST | `/api/scheduling/{id}/generate` | Auto-generate weekly schedule |
| POST | `/api/scheduling/{id}/schedules/publish` | Publish week |
| DELETE | `/api/scheduling/{id}/schedules/{sid}` | Delete entry |

### Inventory & Shrinkage

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/inventory/items` | List inventory items |
| GET | `/api/inventory/{id}/counts` | List counts |
| POST | `/api/inventory/{id}/counts` | Record count |
| POST | `/api/inventory/{id}/audit` | Run accuracy audit |
| POST | `/api/inventory/{id}/shrinkage` | Record shrinkage event |
| GET | `/api/inventory/{id}/shrinkage` | List shrinkage events |
| POST | `/api/inventory/{id}/shrinkage/analysis` | Shrinkage analysis |

### Performance & Benchmarking

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/performance/{id}/metrics` | List daily metrics |
| POST | `/api/performance/{id}/metrics` | Record metric |
| POST | `/api/performance/{id}/scorecard` | Calculate scorecard |
| POST | `/api/performance/{id}/benchmark` | Benchmark vs peers |

### Tasks

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/tasks/{id}` | List tasks |
| POST | `/api/tasks/{id}` | Create task |
| PATCH | `/api/tasks/{id}/{tid}` | Update task |
| POST | `/api/tasks/{id}/generate` | Generate daily tasks |

### Traffic

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/traffic/{id}/records` | List traffic records |
| POST | `/api/traffic/{id}/records` | Record traffic data |
| POST | `/api/traffic/{id}/forecast` | Forecast traffic |

### Agent

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/agent/chat` | Send message to AI agent |

### Audit

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/audit/{id}/logs` | List store audit logs |
| GET | `/api/audit/global` | List all audit logs (admin) |

---

## AI Agent

The AI agent uses the AWS Bedrock Converse API with Claude 3.5 Sonnet. It follows a tool-use loop pattern:

1. User sends a natural language message
2. Agent receives message with system prompt describing all 6 operational domains
3. If the model requests a tool call, the agent executes it against real store data
4. Tool results are fed back to the model for analysis
5. Loop continues (up to 8 iterations) until the model produces a final text response

### Available Tools

| Tool | Description |
|------|-------------|
| `generate_schedule` | Generate optimal weekly labor schedule |
| `audit_inventory` | Run inventory accuracy analysis |
| `analyze_shrinkage` | Perform shrinkage root cause analysis |
| `score_store` | Calculate store performance scorecard |
| `assign_tasks` | Generate and prioritize daily tasks |
| `forecast_traffic` | Forecast hourly customer traffic |
| `optimize_labor` | Optimize labor allocation across departments |
| `benchmark_stores` | Benchmark store vs district/region peers |

### Example Conversations

**Scheduling:**
> "Generate next week's schedule for our store with a 13% labor budget"

The agent calls `generate_schedule` and returns a summary of shifts created, total hours, labor cost, labor % of sales, department coverage, and any compliance warnings.

**Shrinkage:**
> "What are the main causes of our shrinkage and how can we reduce it?"

The agent calls `analyze_shrinkage`, reviews the breakdown by cause and department, identifies high-risk indicators, and provides targeted recommendations.

**Performance:**
> "How does our store compare to others in the district?"

The agent calls `benchmark_stores` and `score_store`, then synthesizes a comparison showing percentile ranks, strengths, improvement areas, and specific actions.

---

## MCP Server

The MCP server exposes store operations tools to Claude Desktop and other MCP-compatible clients via stdio transport.

### Running

```bash
cd mcp_server
python server.py
```

### Tools Exposed

All 8 agent tools are available through the MCP protocol with full JSON schema input definitions. The MCP server proxies requests to the backend REST API.

---

## Infrastructure

### Terraform Resources

The `terraform/` directory provisions:

- **RDS PostgreSQL 16**: Multi-AZ in production, encrypted storage, performance insights
- **ElastiCache Redis 7**: Single node for session/cache
- **ECS Fargate Cluster**: Container orchestration with auto-scaling
- **Application Load Balancer**: HTTPS with TLS 1.3, HTTP->HTTPS redirect
- **IAM Roles**: ECS task execution + Bedrock invoke permissions
- **CloudWatch**: Log groups with 30-day retention
- **Security Groups**: Least-privilege network access

### Deployment

```bash
cd terraform

terraform init
terraform plan -var-file="production.tfvars"
terraform apply -var-file="production.tfvars"
```

---

## Configuration

All settings are loaded from environment variables with sensible defaults:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://store_ops:store_ops@localhost:5432/store_operations` | Async PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |
| `JWT_SECRET_KEY` | (dev default) | HMAC secret for JWT signing |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Token lifetime (8 hours) |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `BEDROCK_MODEL_ID` | `anthropic.claude-3-5-sonnet-20241022-v2:0` | Bedrock model identifier |
| `BEDROCK_MAX_TOKENS` | `4096` | Max response tokens |
| `BEDROCK_TEMPERATURE` | `0.3` | Sampling temperature |
| `DEFAULT_LABOR_PCT_TARGET` | `12.0` | Target labor cost % of sales |
| `DEFAULT_SHRINKAGE_TARGET` | `1.4` | Target shrinkage % |
| `DEFAULT_CONVERSION_TARGET` | `25.0` | Target conversion rate % |
| `DEFAULT_UPT_TARGET` | `3.0` | Target units per transaction |
| `MAX_WEEKLY_HOURS_FULLTIME` | `40` | Full-time max hours/week |
| `MAX_WEEKLY_HOURS_PARTTIME` | `28` | Part-time max hours/week |
| `MIN_REST_BETWEEN_SHIFTS_HOURS` | `10` | Minimum rest period |
| `PREDICTIVE_SCHEDULE_NOTICE_DAYS` | `14` | Advance schedule notice |
| `CYCLE_COUNT_A_FREQUENCY_DAYS` | `30` | A-class count frequency |
| `INVENTORY_VARIANCE_THRESHOLD_PCT` | `2.0` | Variance threshold for accuracy |
| `ON_HAND_ACCURACY_TARGET` | `95.0` | Target accuracy percentage |

---

## Role-Based Access Control

The system implements 5-tier RBAC:

| Role | Store Access | Read | Write | Generate | Admin |
|------|-------------|------|-------|----------|-------|
| `associate` | Own store | Yes | Limited | No | No |
| `assistant_manager` | Own store | Yes | Yes | Schedules | No |
| `store_manager` | Own store | Yes | Yes | All | No |
| `district_manager` | All in district | Yes | Yes | All | No |
| `admin` | All stores | Yes | Yes | All | Yes |

Access is enforced at two levels:
1. **Role check**: `require_roles()` dependency validates the JWT role claim
2. **Store check**: `require_same_store_or_admin()` ensures users only access their own store's data (unless admin or district manager)

---

## Data Model

### Entity Relationship Summary

```
Store 1--* Employee
Store 1--* Schedule
Store 1--* InventoryCount
Store 1--* ShrinkageEvent
Store 1--* Task
Store 1--* PerformanceMetric
Store 1--* TrafficRecord
Store 1--* AuditLog

Employee 1--* Schedule
Employee 1--* Task (assigned_to)

InventoryItem 1--* InventoryCount
InventoryItem 1--* ShrinkageEvent
```

### Key Indexes

- `ix_employees_store_role` - Fast employee lookup by store and role
- `ix_schedules_store_date` - Schedule queries by store and date range
- `ix_inv_counts_store_date` - Inventory count date-range queries
- `ix_shrinkage_store_date_cause` - Shrinkage filtering by cause
- `ix_tasks_store_status` - Task board queries by status
- `ix_traffic_store_date_hour` - Hourly traffic lookups
- `ix_audit_store_action` - Audit log filtering
- `ix_audit_created` - Audit log time-range queries

### Unique Constraints

- `stores.store_number` - One entry per store number
- `employees.email` - Unique email addresses
- `employees.employee_number` - Unique employee IDs
- `uq_employee_date_shift` - One shift type per employee per day
- `uq_performance_store_date` - One metric row per store per day
- `uq_traffic_store_date_hour_zone` - One traffic record per store/date/hour/zone

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
