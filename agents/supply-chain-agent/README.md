# Supply Chain Control Tower Agent

![Python 3.13](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-Proprietary-red)

## Overview

AI-powered supply chain disruption management system for **Manufacturing** firms featuring multi-agent coordination (Supervisor + 3 Specialists), Monte Carlo simulation, real-time Kafka event streaming, SAP S/4HANA integration, and WebSocket-based live alerting.

**Consulting firm archetype**: Big-4 Supply Chain & Operations advisory practice helping global manufacturers build resilient, AI-augmented supply chain control towers.

---

## Architecture Diagram

```
 +---------------+       +------------------+       +------------------+
 |  React UI     | ----> |  FastAPI (Python) | <---> |  Apache Kafka    |
 |  :3000        |       |  REST + WebSocket |       |  Event Streaming |
 +-------+-------+       +--------+---------+       +------------------+
         |  WS /alerts            |
         +<-----------------------+
                                  |
                    +-------------v--------------+
                    |     Supervisor Agent        |
                    |     (Claude Haiku - fast)   |
                    +---+--------+----------+----+
                        |        |          |
               +--------v--+ +--v--------+ +v-----------+
               | Risk       | | Inventory | | Logistics  |
               | Analyst    | | Planner   | | Coordinator|
               | (Sonnet)   | | (Sonnet)  | | (Sonnet)   |
               +------+-----+ +-----+----+ +-----+------+
                      |              |            |
                +-----v-----+ +-----v-----+ +----v-------+
                | NOAA       | | SAP       | | DHL/FedEx/ |
                | Weather    | | S/4HANA   | | Maersk     |
                +------------+ +-----------+ +------------+
                                  |
                    +-------------v--------------+
                    |  MCP Server (TS) :3001     |
                    |  12 tools via StreamableHTTP|
                    +----------------------------+
```

---

## AI Concepts Used

| Concept | Where in Code | Description |
|---------|---------------|-------------|
| Multi-agent orchestration | `agent/supervisor.py` | Supervisor (Haiku) classifies queries and routes to 1-3 specialist agents |
| Specialist agents | `agent/specialists/` | Risk Analyst, Inventory Planner, Logistics Coordinator -- each with own tools and Sonnet model |
| Fast/full model split | `config.py` | Haiku for classification (fast, cheap), Sonnet for deep analysis (accurate) |
| Monte Carlo simulation | `simulation/engine.py` | Lognormal, normal, and beta distributions for stockout probability, cost, and delay estimation |
| Real-time event streaming | `events/producer.py`, `events/consumer.py` | Kafka producer/consumer for disruption alerts, simulation results, and PO events |
| WebSocket broadcasting | `main.py` (/alerts) | Real-time disruption alerts pushed to connected UI clients |
| SAP OData integration | `integrations/sap_client.py` | CSRF token handling + OData v4 batch requests for inventory and purchase orders |
| MCP tool exposure | `mcp-server/src/server.ts` | 12 tools exposed via Streamable HTTP for LLM integration |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.13, FastAPI, asyncio, Pydantic v2, uvicorn |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| LLM | Amazon Bedrock Converse (Haiku for supervisor, Sonnet for specialists) |
| MCP Server | TypeScript, Express 5, `@modelcontextprotocol/sdk` |
| Database | PostgreSQL (Aurora Serverless v2 in production) |
| Cache | Redis |
| Event Streaming | Apache Kafka (MSK in production) |
| Simulation | NumPy, SciPy (Monte Carlo engine) |
| ERP | SAP S/4HANA OData v4, Oracle SCM Cloud |
| Logistics | DHL, FedEx, Maersk carrier APIs |
| Weather | NOAA Weather Alerts (public API) |
| Infrastructure | Terraform (VPC, ECS Fargate, Aurora, ElastiCache, MSK, S3) |

---

## Project Structure

```
supply-chain-agent/
  main.py                          # FastAPI app, REST + WebSocket, Kafka lifecycle
  config.py                        # Pydantic-settings (app, DB, Kafka, SAP, carriers)
  requirements.txt                 # Python dependencies
  requirements-test.txt            # Test dependencies
  pyproject.toml                   # Project metadata
  Dockerfile                       # Multi-stage Python build
  docker-compose.yml               # Full stack (API, Postgres, Redis, Kafka, Zookeeper, MCP)
  .env.example                     # Environment variable template
  agent/
    supervisor.py                  # Multi-agent supervisor (Haiku classification + merge)
    specialists/
      risk_analyst.py              # Severity assessment, geopolitical/weather risk
      inventory_planner.py         # Stock levels, safety stock, alternative sourcing
      logistics_coordinator.py     # Shipment tracking, rerouting, cost estimation
    __init__.py
  events/
    producer.py                    # Kafka producer (disruption alerts, PO events, simulation)
    consumer.py                    # Kafka consumer with callback registration
  simulation/
    engine.py                      # Monte Carlo simulation (lognormal, normal, beta)
  integrations/
    sap_client.py                  # SAP S/4HANA OData v4 (CSRF, batch, inventory, POs)
    oracle_client.py               # Oracle SCM Cloud (OAuth2 client credentials)
    carrier_clients.py             # DHL, FedEx, Maersk logistics APIs
    noaa_client.py                 # NOAA weather alerts
  models/
    schemas.py                     # Pydantic models (Disruption, PO, Simulation, Alert, etc.)
  mcp-server/
    package.json
    tsconfig.json
    src/
      server.ts                    # MCP server with 12 tools
      tools/index.ts               # Tool definitions
  ui/
    package.json
    vite.config.ts
    src/
      components/
        Dashboard.tsx              # Main control tower overview
        DisruptionAlert.tsx        # Real-time disruption alert cards
        AnalysisView.tsx           # Multi-agent analysis results
        SimulationPanel.tsx        # Monte Carlo simulation controls and results
        InventoryView.tsx          # Material stock levels and pipeline
        ShipmentTracker.tsx        # Shipment tracking with carrier status
        SupplierMap.tsx            # Geographic supplier visualization
        StatusBadge.tsx            # Reusable status indicator
        Layout.tsx                 # App layout with navigation
  terraform/
    main.tf                        # AWS infra (VPC, ECS, Aurora, ElastiCache, MSK, S3)
    variables.tf
    outputs.tf
  tests/
    conftest.py                    # Shared fixtures
    test_api_routes.py             # REST + WebSocket endpoint tests
    test_supervisor.py             # Multi-agent supervisor routing tests
    test_risk_analyst.py           # Risk specialist tests
    test_inventory_planner.py      # Inventory specialist tests
    test_logistics.py              # Logistics specialist tests
    test_simulation.py             # Monte Carlo engine tests
    test_sap_client.py             # SAP OData client tests (mocked)
    test_tools.py                  # Tool handler tests
    test_schemas.py                # Pydantic model validation
    test_integration.py            # End-to-end disruption workflow
```

---

## Quick Start

### Prerequisites

- Python 3.13+
- Node.js 22+
- Docker and Docker Compose
- AWS credentials (for Bedrock access)

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env with your AWS credentials, SAP/Oracle credentials, and carrier API keys
```

### 2. Start all services (Docker Compose)

```bash
docker compose up --build
```

### 3. Start infrastructure only (for local Python dev)

```bash
docker compose up -d postgres redis kafka zookeeper

# Install dependencies and run
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py

# MCP Server (separate terminal)
cd mcp-server && npm install && npm run dev

# React UI (separate terminal)
cd ui && npm install && npm run dev
```

### 4. Access the application

| Service | URL |
|---------|-----|
| React UI | http://localhost:3000 |
| API (FastAPI) | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |
| WebSocket Alerts | ws://localhost:8000/alerts |
| MCP Server | http://localhost:3001 |

---

## API Reference

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/disruptions` | Report a supply chain disruption (triggers multi-agent analysis) | API Key |
| `GET` | `/disruptions/{id}` | Get disruption status + response plan | API Key |
| `POST` | `/simulate` | Run Monte Carlo what-if simulation | API Key |
| `GET` | `/inventory/{material}` | Current stock + pipeline for a material | API Key |
| `POST` | `/purchase-orders` | Create purchase order with optional auto-approval | API Key |
| `WS` | `/alerts` | Real-time disruption alerts (WebSocket) | None |
| `GET` | `/health` | Health check with dependency status (DB, Redis, Kafka) | Public |

### Example: Report a disruption

```bash
curl -X POST http://localhost:8000/disruptions \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Typhoon approaching Shenzhen port",
    "description": "Category 3 typhoon expected to make landfall in 48 hours",
    "disruption_type": "weather",
    "region": "South China",
    "affected_suppliers": ["SUP-001", "SUP-002"],
    "affected_materials": ["MAT-10045", "MAT-10046"]
  }'
```

### Example: Run Monte Carlo simulation

```bash
curl -X POST http://localhost:8000/simulate \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Typhoon impact scenario",
    "disruption_type": "weather",
    "lead_time_increase_pct": 75,
    "demand_change_pct": 10,
    "supplier_reliability_override": 0.6,
    "duration_days": 30,
    "iterations": 5000
  }'
```

---

## Agent Tools

### Supervisor routing

The Supervisor (Claude Haiku) classifies incoming queries and routes to one or more specialists:

| Specialist | Domain | Tools Available |
|-----------|--------|-----------------|
| **Risk Analyst** | Severity assessment, geopolitical risk, weather risk, cascading impacts | `assess_risk`, `get_weather_alerts` |
| **Inventory Planner** | Stock levels, safety stock calculation, alternative sourcing, demand | `get_inventory`, `calculate_safety_stock`, `find_alternative_suppliers` |
| **Logistics Coordinator** | Shipment tracking, rerouting, cost estimation | `track_shipment`, `get_shipping_cost` |

### All tools (12 total via MCP)

| Tool | Description | Key Parameters |
|------|-------------|----------------|
| `report_disruption` | Create a disruption record and trigger analysis | `title`, `description`, `disruption_type`, `region` |
| `get_disruption` | Retrieve disruption status and response plan | `disruption_id` |
| `run_simulation` | Execute Monte Carlo simulation | `name`, `disruption_type`, `iterations`, `duration_days` |
| `get_inventory` | Current stock + pipeline for a material | `material`, `plant` |
| `create_purchase_order` | Create PO with approval workflow | `supplier_id`, `lines`, `auto_approve` |
| `assess_risk` | Severity assessment with cascading impact analysis | `disruption_type`, `region`, `affected_materials` |
| `find_alternative_suppliers` | Find alternate suppliers for affected materials | `material`, `region`, `min_reliability` |
| `calculate_safety_stock` | Compute optimal safety stock levels | `material`, `lead_time_days`, `demand_variability` |
| `track_shipment` | Track shipment across DHL/FedEx/Maersk | `carrier`, `tracking_number` |
| `get_shipping_cost` | Estimate shipping cost for a route | `origin`, `destination`, `weight`, `carrier` |
| `get_weather_alerts` | Fetch NOAA weather alerts for a region | `region`, `severity` |
| `health_check` | System health check | (none) |

---

## MCP Server

The TypeScript MCP server exposes all 12 tools via Streamable HTTP (port 3001).

### Connect from Claude Desktop

```json
{
  "mcpServers": {
    "supply-chain": {
      "command": "node",
      "args": ["mcp-server/dist/server.js"],
      "env": {
        "API_BASE_URL": "http://localhost:8000"
      }
    }
  }
}
```

---

## React UI

| Component | Description |
|-----------|-------------|
| `Dashboard.tsx` | Control tower overview: active disruptions, severity heatmap, open POs |
| `DisruptionAlert.tsx` | Real-time disruption alert cards (via WebSocket) |
| `AnalysisView.tsx` | Multi-agent analysis results with specialist contributions |
| `SimulationPanel.tsx` | Monte Carlo simulation controls, confidence intervals, recommendations |
| `InventoryView.tsx` | Material stock levels, pipeline (in-transit, on-order, expected) |
| `ShipmentTracker.tsx` | Multi-carrier shipment tracking with status timeline |
| `SupplierMap.tsx` | Geographic supplier visualization with risk indicators |
| `StatusBadge.tsx` | Reusable status indicator component |
| `Layout.tsx` | App layout with navigation |

---

## Testing

```bash
# Install test dependencies
pip install -r requirements-test.txt

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=. --cov-report=term-missing
```

| Test File | Coverage |
|-----------|----------|
| `test_api_routes.py` | REST endpoints + WebSocket connection |
| `test_supervisor.py` | Multi-agent routing (classification + merge) |
| `test_risk_analyst.py` | Risk specialist tool execution |
| `test_inventory_planner.py` | Inventory specialist tool execution |
| `test_logistics.py` | Logistics specialist tool execution |
| `test_simulation.py` | Monte Carlo engine (distributions, confidence intervals) |
| `test_sap_client.py` | SAP OData client (CSRF, batch -- mocked HTTP) |
| `test_tools.py` | Tool handler dispatch |
| `test_schemas.py` | Pydantic model validation |
| `test_integration.py` | End-to-end disruption workflow |

**Total**: 10 test files. Bedrock, SAP, carrier APIs, and NOAA are mocked.

---

## Environment Variables

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `APP_NAME` | `Supply Chain Control Tower` | No | Application name |
| `DEBUG` | `false` | No | Enable debug mode |
| `LOG_LEVEL` | `INFO` | No | Logging level |
| `HOST` | `0.0.0.0` | No | Server bind host |
| `PORT` | `8000` | No | Server bind port |
| `WORKERS` | `4` | No | Uvicorn worker count |
| `DATABASE_URL` | `postgresql+asyncpg://...` | Yes | PostgreSQL connection |
| `DB_POOL_SIZE` | `20` | No | Database connection pool size |
| `DB_MAX_OVERFLOW` | `10` | No | Pool overflow limit |
| `REDIS_URL` | `redis://localhost:6379/0` | Yes | Redis connection |
| `REDIS_CACHE_TTL` | `300` | No | Cache TTL in seconds |
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:9092` | Yes | Kafka broker addresses |
| `KAFKA_CONSUMER_GROUP` | `supply-chain-agent` | No | Kafka consumer group ID |
| `KAFKA_TOPICS_EVENTS` | `supply-chain-events` | No | Events topic name |
| `KAFKA_TOPICS_ALERTS` | `supplier-alerts` | No | Alerts topic name |
| `AWS_REGION` | `us-east-1` | Yes | AWS region |
| `AWS_ACCESS_KEY_ID` | -- | Yes | AWS access key |
| `AWS_SECRET_ACCESS_KEY` | -- | Yes | AWS secret key |
| `BEDROCK_FAST_MODEL` | `anthropic.claude-haiku-3-5-20241022` | No | Fast model for supervisor |
| `BEDROCK_FULL_MODEL` | `anthropic.claude-sonnet-4-20250514` | No | Full model for specialists |
| `S3_BUCKET` | `supply-chain-agent-data` | Yes | S3 bucket for data |
| `SAP_BASE_URL` | -- | No | SAP S/4HANA OData endpoint |
| `SAP_USERNAME` | -- | No | SAP username |
| `SAP_PASSWORD` | -- | No | SAP password |
| `SAP_CLIENT` | `100` | No | SAP client number |
| `ORACLE_BASE_URL` | -- | No | Oracle SCM Cloud endpoint |
| `ORACLE_TOKEN_URL` | -- | No | Oracle OAuth2 token URL |
| `ORACLE_CLIENT_ID` | -- | No | Oracle OAuth2 client ID |
| `ORACLE_CLIENT_SECRET` | -- | No | Oracle OAuth2 client secret |
| `DHL_API_KEY` | -- | No | DHL API key |
| `FEDEX_CLIENT_ID` | -- | No | FedEx client ID |
| `FEDEX_CLIENT_SECRET` | -- | No | FedEx client secret |
| `MAERSK_API_KEY` | -- | No | Maersk API key |
| `SIMULATION_ITERATIONS` | `1000` | No | Default Monte Carlo iterations |
| `SIMULATION_CONFIDENCE_LEVEL` | `0.95` | No | Confidence level for intervals |
| `MCP_SERVER_URL` | `http://localhost:3001` | No | MCP server URL |

---

## Deployment

### AWS (Terraform)

```bash
cd terraform
terraform init
terraform plan -var="db_password=<secure-password>" -var="container_image=<ecr-uri>"
terraform apply
```

**Infrastructure created**:
- VPC with public + private subnets
- ECS Fargate cluster (API + MCP containers)
- Aurora PostgreSQL Serverless v2 (auto-scaling)
- ElastiCache Redis cluster
- Amazon MSK (Managed Kafka)
- S3 bucket for disruption data
- EventBridge scheduled disruption checks
- IAM roles with Bedrock access policies

### Production checklist

- [ ] Replace all default secrets and API keys
- [ ] Configure SAP S/4HANA OData credentials
- [ ] Set up carrier API keys (DHL, FedEx, Maersk)
- [ ] Configure MSK cluster with encryption and authentication
- [ ] Enable Aurora auto-scaling and backups
- [ ] Set up CloudWatch alarms for disruption processing latency
- [ ] Configure EventBridge rules for scheduled disruption scanning
- [ ] Restrict CORS origins and WebSocket access

---

## Enterprise Patterns

| Pattern | Implementation |
|---------|---------------|
| **Multi-agent orchestration** | Supervisor (Haiku, fast) classifies and routes to 1-3 specialist agents (Sonnet, accurate). Results merged into unified response plan. |
| **Fast/full model split** | Haiku for classification (~100ms, low cost), Sonnet for deep analysis (~2-5s, high quality). Optimizes cost and latency. |
| **Monte Carlo simulation** | Lognormal (lead time), normal (demand), beta (supplier reliability) distributions. Confidence intervals at configurable level (default 95%). |
| **Event-driven architecture** | Kafka producer/consumer for disruption alerts, simulation results, and PO events. Decouples analysis from notification. |
| **Real-time alerting** | WebSocket endpoint broadcasts alerts to all connected clients. Kafka events converted to alerts automatically. |
| **SAP integration** | CSRF token handling, OData v4 batch requests, inventory position queries, and purchase order creation. |
| **Multi-carrier logistics** | DHL, FedEx, and Maersk API integrations for shipment tracking and cost estimation. |
| **Graceful degradation** | Kafka, SAP, and carrier API failures fall back to local processing and demo data. |

## Model provider

This agent talks to the model through [`model_gateway.py`](model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply. The supervisor's separate "fast" and "main" Bedrock models both map to the one model you name. Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
