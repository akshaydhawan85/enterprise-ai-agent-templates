# Demand Forecasting AI Agent

An enterprise-grade AI agent for supply chain demand planning. Combines
AWS Bedrock Claude with statistical/ML forecasting models to predict product
demand, optimise inventory levels, detect demand signals, and generate
Sales & Operations Planning (S&OP) recommendations.

## Architecture Overview

```
                    +-------------------+
                    |   React Frontend  |
                    |   (Vite + TW CSS) |
                    +---------+---------+
                              |
                         REST / JSON
                              |
                    +---------+---------+
                    |    FastAPI Backend |
                    |  (Async, SQLAlchemy|
                    |   + JWT Auth)     |
                    +---------+---------+
                              |
               +--------------+--------------+
               |              |              |
     +---------+--+  +--------+---+  +-------+--------+
     | Statistical |  | Bedrock    |  | MCP Server     |
     | Forecaster  |  | Agent Loop |  | (JSON-RPC 2.0) |
     | + Services  |  | + Tools    |  |                |
     +-------------+  +------------+  +----------------+
```

**Frontend**: React 18 + TypeScript + Recharts + Tailwind CSS.
Interactive dashboards for demand charts, decomposition, promotion
planning, inventory optimisation, forecast accuracy, hierarchy
drill-down, and S&OP reports.

**Backend**: FastAPI with async SQLAlchemy (aiosqlite for dev,
Postgres for production). JWT-based RBAC with five roles:
`demand_planner`, `supply_planner`, `sales`, `finance`, `admin`.

**Agent**: AWS Bedrock Converse API with eight registered tools.
Multi-turn loop automatically selects and chains tools to answer
complex supply-chain questions.

**MCP Server**: JSON-RPC 2.0 over stdio for Claude Desktop and
other MCP clients. Exposes the same eight tools as the agent.

## Key Capabilities

### 1. Statistical Forecasting

| Method | Use Case | Formula |
|--------|----------|---------|
| **Simple Moving Average** | Stable, no-trend demand | F(t+1) = (1/n) x Sum(D(t-i)) |
| **Exponential Smoothing** | Responsive level tracking | F(t+1) = alpha x D(t) + (1-alpha) x F(t) |
| **Holt's Linear** | Trend detection | F(t+h) = L(t) + h x T(t) |
| **Holt-Winters Additive** | Seasonal + trend (constant amplitude) | F(t+h) = L(t) + h x T(t) + S(t+h-m) |
| **Holt-Winters Multiplicative** | Seasonal + trend (scaling amplitude) | F(t+h) = (L(t) + h x T(t)) x S(t+h-m) |
| **Croston's Method** | Intermittent / lumpy demand | Separate smoothing of demand size and inter-arrival |
| **Auto Selection** | Any pattern | Tests seasonality, trend, intermittency and selects best |

All methods include prediction intervals based on residual standard
deviation scaled by the forecast horizon.

### 2. Demand Decomposition

STL-like iterative decomposition into three components:

- **Trend**: Extracted via centred moving average with edge filling
- **Seasonality**: Period-averaged indices normalised to sum to 1.0
  (multiplicative) or 0.0 (additive)
- **Residual**: Remaining signal after trend and season removal

Model type (additive vs. multiplicative) is auto-selected by
comparing coefficient of variation across halves of the series.
Seasonality strength is quantified as `1 - Var(residual) / Var(detrended)`.

### 3. Promotion Modelling

Estimates the full economic impact of a promotion:

- **Baseline demand**: Trimmed mean of non-promotional periods
- **Promotional lift**: Elasticity-based by promo type with
  diminishing returns for repeat promotions
- **Cannibalization**: % of lift stolen from own portfolio
- **Halo effect**: Positive spillover to related products
- **Post-promotion dip**: Pull-forward effect after promo ends
- **ROI**: Net incremental revenue vs. promotion cost

Supports price discount, BOGO, display, feature ad, and bundling types.

### 4. Inventory Optimisation

Calculates optimal stocking parameters:

- **Safety stock**: `Z(SL) x sqrt(LT x sigma_d^2 + d_bar^2 x sigma_LT^2)`
- **Reorder point**: `ROP = d_bar x LT + SS`
- **Economic order quantity**: `Q* = sqrt(2 x D x S / H)`
- **Fill rate**: Standard normal loss function approximation
- **ABC-XYZ classification**: Revenue-based ABC + variability-based XYZ
- **Days of supply**: `(on_hand + in_transit) / daily_demand`
- **Total annual cost**: Holding + ordering cost trade-off

### 5. Forecast Accuracy Tracking

Comprehensive error measurement:

| Metric | Formula | Alert Threshold |
|--------|---------|----------------|
| MAPE | (1/n) x Sum(\|A-F\|/A) x 100 | > 25% |
| WMAPE | Sum(\|A-F\|) / Sum(A) x 100 | > 25% |
| Bias | Sum(F-A) / Sum(A) x 100 | > 10% |
| Tracking Signal | RSFE / MAD | \|TS\| > 4 |
| MAD | (1/n) x Sum(\|A-F\|) | Varies |
| RMSE | sqrt((1/n) x Sum((A-F)^2)) | Varies |
| FVA | (WMAPE_naive - WMAPE_fc) / WMAPE_naive x 100 | < 0% |

Outlier detection identifies periods where errors exceed 3 sigma.
Accuracy can be sliced by horizon (1/3/6 months) and hierarchy level.

### 6. Demand Sensing

Real-time signal detection:

- **CUSUM**: Cumulative sum control chart for structural breaks
- **Regime detection**: Sliding split-point comparison of segment means
- **Outlier detection**: Rolling z-score above threshold
- **Trend inflection**: Slope sign change between left/right windows
- **End-of-life**: Sustained decline pattern with last-time-buy qty
- **Leading indicators**: Cross-correlation with external signals
- **New product launch**: Analogous product weighted average forecast
- **Forecast blending**: Signal-adjusted forecast with decaying weight

### 7. Hierarchy Reconciliation

Three methods ensure forecasts are consistent across the product tree:

| Method | How it Works |
|--------|-------------|
| **Top-Down** | Keep total, distribute proportionally to children |
| **Bottom-Up** | Keep leaf forecasts, aggregate parents |
| **Middle-Out** | Fix middle level, aggregate up and disaggregate down |

Consistency check: parent forecast == sum of child forecasts.

### 8. S&OP Report Generation

Automated executive summary including:

- Total demand and revenue forecasts
- Average forecast accuracy
- Inventory health distribution (healthy / overstock / understock / critical)
- Top risks and opportunities across the portfolio
- Prioritised recommendations
- Executive narrative with key talking points

## Agent Tools

The AI agent has access to eight tools via the Bedrock Converse API:

| Tool | Description |
|------|-------------|
| `generate_forecast` | Run statistical forecast for any product + horizon |
| `decompose_demand` | Decompose demand into trend + seasonal + residual |
| `model_promotion` | Estimate promotion lift, cannibalization, halo, dip |
| `optimize_inventory` | Calculate safety stock, ROP, EOQ, service level |
| `measure_accuracy` | Compute MAPE, WMAPE, bias, tracking signal |
| `detect_demand_shift` | Find structural breaks, regime changes, EOL |
| `reconcile_hierarchy` | Top-down / bottom-up / middle-out reconciliation |
| `generate_sop_summary` | Produce S&OP executive summary |

## Roles & Permissions

| Role | Products | Forecasts | Inventory | Analytics | Audit | Chat |
|------|----------|-----------|-----------|-----------|-------|------|
| demand_planner | CRUD | Generate, Override, Consensus | View | View | View | Yes |
| supply_planner | View | View | Optimise, Update Stock | View | No | Yes |
| sales | View | Override | View | View | No | Yes |
| finance | View | View | View | View | No | Yes |
| admin | CRUD | All | All | All | All | Yes |

## Project Structure

```
demand-forecasting-agent/
  backend/
    app/
      main.py               # FastAPI application
      config.py              # Pydantic settings
      models.py              # SQLAlchemy ORM (6 tables)
      schemas.py             # Pydantic request/response schemas
      database.py            # Async engine + session
      auth.py                # JWT + RBAC
      routes/                # 5 route modules
      services/              # 7 domain services
      tools/                 # 8 agent tools + registry
  mcp_server/
    server.py                # MCP JSON-RPC server (stdio)
    handlers.py              # Tool handlers for MCP
  ui/
    src/
      App.tsx                # Router + auth
      api.ts                 # API client
      types.ts               # TypeScript interfaces
      components/            # 9 view components
      hooks/                 # 3 custom hooks
  tests/                     # 235+ test functions
  terraform/                 # ECS Fargate deployment
  docker-compose.yml         # Local development
```

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 20+
- AWS credentials with Bedrock access (for AI agent)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd ui
npm install
npm run dev
```

### Login

Open http://localhost:5173 and sign in with demo credentials:

| User | Password | Role |
|------|----------|------|
| alice_planner | plan123 | demand_planner |
| bob_supply | supply123 | supply_planner |
| carol_sales | sales123 | sales |
| dave_finance | fin123 | finance |
| eve_admin | admin123 | admin |

### Run Tests

```bash
cd tests
pip install pytest pytest-asyncio
python -m pytest -v
```

### Docker

```bash
docker-compose up --build
```

### MCP Server (Claude Desktop)

Add to your Claude Desktop config:

```json
{
  "mcpServers": {
    "demand-forecasting": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "cwd": "/path/to/demand-forecasting-agent"
    }
  }
}
```

## Test Coverage

| Test File | Tests | Coverage Area |
|-----------|-------|---------------|
| test_statistical_forecaster.py | 28 | SMA, EMA, Holt, Holt-Winters, Croston, auto-select |
| test_demand_decomposer.py | 22 | Trend, seasonality, STL decomposition, model selection |
| test_promotion_modeler.py | 22 | Lift, cannibalization, halo, post-promo dip, ROI |
| test_inventory_optimizer.py | 27 | Safety stock, EOQ, ROP, fill rate, ABC-XYZ, cost |
| test_accuracy_tracker.py | 22 | MAPE, WMAPE, bias, tracking signal, FVA, outliers |
| test_demand_sensing.py | 22 | CUSUM, regime, outliers, trend, EOL, blending |
| test_agent.py | 22 | Tool dispatch, specs, system prompt, agent loop |
| test_routes.py | 27 | Auth, schemas, all API endpoint contracts |
| test_audit.py | 16 | Log creation, querying, filtering, counting |
| test_hierarchy.py | 17 | Top-down, bottom-up, middle-out, consistency |
| test_mcp_server.py | 16 | Protocol, tool list, tool calls, error handling |
| test_integration.py | 17 | End-to-end pipelines across services |
| **Total** | **258** | |

## Industry Scenarios

The system is designed for and tested against five industry patterns:

1. **Consumer Electronics**: Strong Q4 seasonality (holiday spike),
   product lifecycle, promotion-driven demand. Holt-Winters
   multiplicative excels here.

2. **Pharmaceutical**: Highly stable demand, long lead times (30+ days),
   critical service levels (99%+). EMA with high safety stock.

3. **Fashion / Apparel**: Short lifecycle, high variability, markdown
   decline. Demand sensing and EOL detection are critical.

4. **Industrial Chemicals**: B2B lumpy demand, contract-based with
   spot market. Croston's method handles the intermittency.

5. **Food & Beverage**: Temperature-dependent seasonality, perishability
   constraints. Additive Holt-Winters with shelf-life-aware inventory.

## API Reference

### Authentication

```
POST /api/auth/token
Body: {"username": "alice_planner", "password": "plan123"}
Response: {"access_token": "...", "role": "demand_planner", "expires_in": 28800}
```

### Products

```
GET    /api/products                    # List products
POST   /api/products                    # Create product
GET    /api/products/{id}               # Get product
PATCH  /api/products/{id}               # Update product
DELETE /api/products/{id}               # Deactivate product
POST   /api/products/{id}/demand        # Add demand record
GET    /api/products/{id}/demand        # Get demand history
```

### Forecasts

```
POST   /api/forecasts/generate          # Generate statistical forecast
GET    /api/forecasts/{product_id}      # Get forecast points
POST   /api/forecasts/override          # Manual forecast override
POST   /api/forecasts/consensus         # Set consensus forecast
POST   /api/forecasts/decompose         # Decompose demand
POST   /api/forecasts/chat              # Chat with AI agent
```

### Inventory

```
POST   /api/inventory/optimize          # Optimise inventory parameters
GET    /api/inventory/{product_id}      # Get inventory status
GET    /api/inventory                   # List all inventory
POST   /api/inventory/{id}/update-stock # Update stock counts
```

### Analytics

```
GET    /api/analytics/{id}/accuracy        # Forecast accuracy metrics
GET    /api/analytics/{id}/demand-signals  # Demand sensing signals
POST   /api/analytics/{id}/promotion-impact # Promotion impact estimate
GET    /api/analytics/portfolio/abc-xyz    # ABC-XYZ classification
```

### Audit

```
POST   /api/audit/query                 # Query audit log
GET    /api/audit/count                 # Count audit entries
```

## Infrastructure

Terraform provisions on AWS:

- **ECS Fargate**: Backend runs as a containerised service
- **ECR**: Docker image repositories for backend and MCP server
- **CloudWatch**: Centralised logging with 30-day retention
- **IAM**: Task roles with Bedrock InvokeModel permissions
- **VPC**: Deployed into private subnets with security groups

## Configuration

All settings via environment variables (prefixed `DF_`):

| Variable | Default | Description |
|----------|---------|-------------|
| DF_DATABASE_URL | sqlite+aiosqlite:///./demand_forecast.db | Database connection |
| DF_JWT_SECRET | change-me-in-production | JWT signing secret |
| DF_AWS_REGION | us-east-1 | AWS region for Bedrock |
| DF_BEDROCK_MODEL_ID | anthropic.claude-sonnet-4-20250514 | Claude model ID |
| DF_DEFAULT_FORECAST_HORIZON | 12 | Default months to forecast |
| DF_DEFAULT_SERVICE_LEVEL | 0.95 | Default inventory service level |
| DF_TRACKING_SIGNAL_LIMIT | 4.0 | Bias alert threshold |
| DF_CORS_ORIGINS | ["http://localhost:5173"] | Allowed CORS origins |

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
