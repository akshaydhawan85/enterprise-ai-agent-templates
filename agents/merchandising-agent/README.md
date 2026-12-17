# Merchandising AI Agent

Enterprise-grade Merchandising AI Agent for retail that automates assortment planning, pricing optimization, markdown management, planogram optimization, and category performance analysis. Powered by AWS Bedrock Claude for market analysis and merchandising strategy recommendations.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Key Capabilities](#key-capabilities)
- [Domain Concepts](#domain-concepts)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [MCP Server Integration](#mcp-server-integration)
- [Agent Tools](#agent-tools)
- [UI Components](#ui-components)
- [Authentication and Authorization](#authentication-and-authorization)
- [Configuration](#configuration)
- [Infrastructure](#infrastructure)
- [Data Model](#data-model)

---

## Overview

The Merchandising AI Agent provides a comprehensive platform for retail category management teams to optimize their merchandising operations through AI-assisted decision making. The agent combines deep retail domain knowledge with AWS Bedrock Claude's analytical capabilities to deliver actionable recommendations across five core merchandising disciplines.

### What This Agent Does

1. **Assortment Planning** -- Determines which products to carry, in which stores, and at what depth using Pareto analysis, store clustering, and localization.
2. **Price Optimization** -- Calculates revenue-maximizing prices using price elasticity, competitive indexing, zone pricing, and good/better/best architecture.
3. **Markdown Management** -- Generates markdown cadence schedules to hit sell-through targets by season exit dates while minimizing margin erosion.
4. **Planogram Optimization** -- Allocates shelf space based on velocity, margin contribution, adjacency rules, and fixture type constraints.
5. **Category Performance Analysis** -- Produces scorecards with sales, margin, turns, GMROI, market share, basket analysis, and cross-shop intelligence.

### Technology Stack

| Layer | Technology |
|-------|-----------|
| AI Engine | AWS Bedrock (Claude 3 Sonnet) via Converse API |
| Backend | Python 3.12, FastAPI, SQLAlchemy async |
| Database | PostgreSQL 16 with asyncpg |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts |
| MCP Server | Model Context Protocol (stdio transport) |
| Auth | JWT (HS256) with bcrypt password hashing |
| Infrastructure | Terraform (AWS ECS Fargate, RDS, ALB, ECR) |
| Containerization | Docker, Docker Compose |

---

## Architecture

```
+-------------------+       +-------------------+       +-------------------+
|                   |       |                   |       |                   |
|   React UI        | <---> |   FastAPI Backend  | <---> |   PostgreSQL DB   |
|   (Vite + TS)     |       |   (async)          |       |   (asyncpg)       |
|                   |       |                   |       |                   |
+-------------------+       +--------+----------+       +-------------------+
                                     |
                                     | Bedrock Converse API
                                     v
                            +-------------------+
                            |                   |
                            |   AWS Bedrock     |
                            |   Claude 3 Sonnet |
                            |                   |
                            +-------------------+
                                     ^
                                     | Tool use loop
                                     |
                            +-------------------+
                            |   8 Agent Tools   |
                            |   (plan, price,   |
                            |    markdown, etc.) |
                            +-------------------+

+-------------------+
|   MCP Server      | <--- Claude Desktop / VS Code / other MCP clients
|   (stdio)         |
+-------------------+
```

The backend runs an autonomous agent loop: the user sends a natural language message, the agent reasons about which tools to invoke, executes them, feeds results back to the model, and continues until a final response is generated. Up to 10 iterations per request.

---

## Key Capabilities

### Assortment Planning
- **Pareto (ABC) analysis**: Top 20% of SKUs contribute ~80% of revenue. Products are ranked into A/B/C tiers.
- **Store clustering**: Groups stores by volume tier (A/B/C/D), location type (urban/suburban/rural), climate zone, and income level using K-means concepts.
- **Space-to-sales optimization**: Index = (% shelf space) / (% category sales). Target = 1.0. Flags over-spaced (>1.15) and under-spaced (<0.85) products.
- **SKU rationalization**: Deletion scoring based on velocity (<0.5 units/store/week), declining trend, negative margin, and Pareto class C.
- **Localization**: Cluster-specific assortments boosting products that match local preferences (organic, Hispanic, premium).
- **New item scoring**: Composite score from brand strength, margin, uniqueness, supplier support, and trend alignment.

### Price Optimization
- **Own-price elasticity**: E = (percent change in demand) / (percent change in price), estimated via midpoint arc elasticity from scan data.
- **Cross-price elasticity**: Detects substitutes (positive) and complements (negative) between products.
- **Revenue-maximizing price**: For elastic products (|E|>1), P* = unit_cost * |E| / (|E|-1). For inelastic, moderate price increases grow revenue.
- **KVI constraints**: Key Value Items (items customers know the price of) are constrained to +/-2% movement.
- **Competitive indexing**: Our price / avg competitor price x 100. Targets vary by category role (98 for staples, 105 for premium).
- **Zone pricing**: Different optimized prices by geographic zone accounting for local competition and demographics.
- **Promotional pricing**: Evaluates multiple TPR depth levels (10-40%) and selects the one maximizing incremental profit.
- **Good/Better/Best architecture**: Ensures price tier coverage for budget, mainstream, and premium shoppers.
- **Psychological pricing**: Rounds to .X9 or .X5 endings.

### Markdown Management
- **Sell-through tracking**: Units sold / units received x 100%. Standard targets: week 4 = 40%, week 8 = 65%, week 12 = 80%.
- **Markdown cadence optimization**: Initial (20-30%) -> Deeper (40-50%) -> Clearance (60-75%). Earlier, shallower markdowns outperform late, deep ones.
- **Velocity uplift modeling**: Each markdown increases sell rate based on price elasticity.
- **Weeks of supply**: Current inventory / weekly sell rate. Triggers deeper markdowns when WOS exceeds threshold.
- **GMROI tracking**: Gross margin $ / average inventory cost. Excellent >3.0, good 2.0-3.0, needs improvement <2.0.
- **Aging analysis**: Inventory distribution by age bucket (0-30, 31-60, 61-90, 90+ days) with risk level assessment.
- **Season exit enforcement**: Schedules ensure inventory clears by the exit date.

### Planogram Optimization
- **Velocity-based facings**: Facings = ceil(daily_velocity * target_DOS / depth_capacity). Target 2-3 days of supply.
- **Shelf position assignment**: Eye level (most valuable, 1.0x) > waist (0.85x) > top (0.65x) > bottom (0.50x). Premium brands at eye level, private label at waist.
- **Revenue-proportional space**: Allocation weighted 60% revenue share, 20% margin, 20% velocity.
- **Adjacency rules**: Complementary products placed together (chips/dips, pasta/sauce, coffee/creamer).
- **Blocking strategy**: Vertical blocking (brand columns) or horizontal blocking (size rows).
- **Fixture optimization**: Supports gondola, endcap, wing, clip strip, and dump bin fixtures.
- **Productivity metrics**: Sales per linear foot, profit per cubic foot, space utilization percentage.

### Category Performance Analysis
- **Category scorecard**: Sales, units, gross margin %, inventory turns, GMROI, market share, penetration, avg basket size.
- **Category roles**: Destination (traffic driver), Routine (everyday), Seasonal, Convenience -- each with different strategy implications.
- **Fair share index**: Category's % of department sales vs benchmark.
- **Market basket analysis**: Association rule mining with lift, support, and confidence metrics. Lift > 1 = positive association.
- **Cross-shop analysis**: Measures competitive leakage -- how much category spend goes to competitors. Identifies opportunity sizing.
- **Brand ranking**: Top brands by sales share with concentration analysis.

### Trend Detection
- **Product lifecycle classification**: Introduction -> Growth -> Maturity -> Decline based on YoY growth, distribution trend, and velocity trajectory.
- **Emerging trend detection**: Identifies attributes growing >20% YoY (organic, plant-based, sugar-free) with composite scoring.
- **Trend scoring**: Velocity factor x distribution factor x social media mentions x search trend index.
- **Cannibalization detection**: Flags new products that overlap with existing items on brand, segment, price tier, and attributes. Estimates velocity impact percentage.

---

## Domain Concepts

### Key Metrics Glossary

| Metric | Formula | Target |
|--------|---------|--------|
| Sell-Through Rate | Units Sold / Units Received x 100% | 80% by week 12 |
| Weeks of Supply | Current Inventory / Weekly Sell Rate | 4-8 weeks |
| GMROI | Gross Margin $ / Avg Inventory Cost | > 3.0 excellent |
| Space-to-Sales Index | % Shelf Space / % Category Sales | 1.0 (balanced) |
| Price Elasticity | % Change Demand / % Change Price | Varies by product |
| Basket Lift | P(A and B) / (P(A) x P(B)) | > 1.0 positive |
| Competitive Index | Our Price / Avg Competitor Price x 100 | 95-105 |
| Days of Supply | Facings x Depth / Daily Unit Sales | 2-3 days |
| Fair Share | Category % of Dept / Benchmark % | 1.0 |

### Role Hierarchy

| Role | Permissions |
|------|------------|
| admin | Full access, user management |
| merch_director | Approve pricing, view audit, all analytics |
| category_manager | Approve assortments/markdowns, write pricing |
| buyer | Write assortments/markdowns, read all |
| planner | Read all, write planograms |

---

## Project Structure

```
merchandising-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entry point, routes, auth endpoints, agent chat
│   │   ├── config.py                # Environment-based configuration (AWS, DB, auth, CORS)
│   │   ├── models.py                # SQLAlchemy async models (9 tables, 7 enums)
│   │   ├── schemas.py               # Pydantic request/response schemas
│   │   ├── database.py              # Async engine, session factory, init/close
│   │   ├── auth.py                  # JWT creation/validation, RBAC, bcrypt passwords
│   │   ├── routes/
│   │   │   ├── assortment.py        # CRUD + AI recommendation endpoints
│   │   │   ├── pricing.py           # Optimize, apply, elasticity endpoints
│   │   │   ├── markdown.py          # Schedule generation, status transitions
│   │   │   ├── performance.py       # Scorecard, trends, basket, planogram
│   │   │   └── audit.py             # Filtered log queries, entity history
│   │   ├── services/
│   │   │   ├── agent.py             # Bedrock Converse loop (up to 10 tool iterations)
│   │   │   ├── assortment_planner.py # Pareto, clustering, localization, deletion scoring
│   │   │   ├── price_optimizer.py   # Elasticity, competitive index, optimal price, promo
│   │   │   ├── markdown_engine.py   # Sell-through, cadence, GMROI, aging analysis
│   │   │   ├── planogram_optimizer.py # Facings, shelf position, space allocation
│   │   │   ├── category_analyzer.py # Scorecard, basket analysis, cross-shop
│   │   │   ├── trend_detector.py    # Lifecycle, emerging trends, cannibalization
│   │   │   └── audit_service.py     # Log recording and querying
│   │   └── tools/
│   │       ├── tool_registry.py     # 8 tool definitions + Bedrock inputSchema
│   │       ├── plan_assortment.py
│   │       ├── optimize_price.py
│   │       ├── schedule_markdown.py
│   │       ├── allocate_shelf_space.py
│   │       ├── analyze_category.py
│   │       ├── detect_trends.py
│   │       ├── calculate_elasticity.py
│   │       └── recommend_assortment.py
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/
│   ├── server.py                    # MCP stdio server with tool listing + calling
│   ├── handlers.py                  # Standalone handlers with sample data
│   ├── requirements.txt
│   └── Dockerfile
├── ui/
│   ├── src/
│   │   ├── main.tsx, App.tsx        # Entry point, page routing
│   │   ├── api.ts                   # Typed API client for all endpoints
│   │   ├── types.ts                 # Full TypeScript type definitions
│   │   ├── components/
│   │   │   ├── Layout.tsx           # Sidebar navigation, user info
│   │   │   ├── CategoryDashboard.tsx # KPIs, brand chart, scorecard table
│   │   │   ├── AssortmentPlanner.tsx # SKU matrix, Pareto badges, deletion table
│   │   │   ├── PricingPanel.tsx     # Elasticity curve, optimization card, promo
│   │   │   ├── MarkdownCalendar.tsx # Sell-through curve, aging bars, schedule table
│   │   │   ├── PlanogramView.tsx    # Visual shelf layout, placement details
│   │   │   ├── TrendRadar.tsx       # Growth chart, lifecycle transitions, cannibalization
│   │   │   ├── BasketAnalysis.tsx   # Lift chart, support/confidence scatter, cross-shop
│   │   │   └── AuditLog.tsx         # Filterable log table with action badges
│   │   └── hooks/
│   │       ├── useAssortment.ts, usePricing.ts, usePerformance.ts
│   ├── package.json, tsconfig.json, vite.config.ts
│   ├── tailwind.config.js, postcss.config.js
├── docker-compose.yml               # PostgreSQL, backend, MCP server, UI
├── terraform/
│   ├── main.tf                      # VPC, RDS, ECS Fargate, ALB, ECR, IAM
│   ├── variables.tf                 # All configurable parameters
│   └── outputs.tf                   # ALB URL, RDS endpoint, ECR URLs
└── README.md
```

---

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- Docker and Docker Compose
- AWS account with Bedrock access (Claude model enabled)
- PostgreSQL 16 (or use Docker)

### Quick Start with Docker Compose

```bash
# Clone and enter the project
cd merchandising-agent

# Set AWS credentials (required for AI agent features)
export AWS_ACCESS_KEY_ID=your-key
export AWS_SECRET_ACCESS_KEY=your-secret
export AWS_REGION=us-east-1

# Start all services
docker compose up --build

# Backend API:  http://localhost:8000
# Frontend UI:  http://localhost:5173
# API docs:     http://localhost:8000/docs
```

### Local Development (without Docker)

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Set environment variables
export DATABASE_URL="postgresql+asyncpg://merch_user:merch_pass@localhost:5432/merchandising_db"
export AWS_REGION="us-east-1"

# Run the backend
uvicorn app.main:app --reload --port 8000

# Frontend (separate terminal)
cd ui
npm install
npm run dev
```

### First Steps

1. **Register a user**: POST to `/api/auth/register` with email, password, full_name, role.
2. **Login**: POST to `/api/auth/login` to receive JWT tokens.
3. **Chat with the agent**: POST to `/api/agent/chat` with a message like "Analyze the performance of my Snacks category."
4. **Use specific endpoints**: Call `/api/assortment/recommend`, `/api/pricing/optimize`, etc. for targeted operations.

---

## API Reference

### Authentication

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/auth/register` | POST | Create a new user account |
| `/api/auth/login` | POST | Authenticate and receive JWT tokens |
| `/api/auth/refresh` | POST | Exchange refresh token for new tokens |
| `/api/auth/me` | GET | Get current user profile |

### Assortment

| Endpoint | Method | Role Required | Description |
|----------|--------|--------------|-------------|
| `/api/assortment/plans` | GET | assortment:read | List assortment plans |
| `/api/assortment/plans/{id}` | GET | assortment:read | Get specific plan |
| `/api/assortment/plans` | POST | assortment:write | Create new plan |
| `/api/assortment/plans/{id}/approve` | POST | assortment:approve | Approve a plan |
| `/api/assortment/recommend` | POST | assortment:read | Get AI recommendation |

### Pricing

| Endpoint | Method | Role Required | Description |
|----------|--------|--------------|-------------|
| `/api/pricing/rules/{product_id}` | GET | pricing:read | Get price rules |
| `/api/pricing/optimize` | POST | pricing:write | Run price optimization |
| `/api/pricing/optimize/{id}/apply` | POST | pricing:approve | Apply optimized price |
| `/api/pricing/elasticity/{id}` | POST | pricing:read | Calculate elasticity |

### Markdown

| Endpoint | Method | Role Required | Description |
|----------|--------|--------------|-------------|
| `/api/markdown/active` | GET | markdown:read | List active markdowns |
| `/api/markdown/product/{id}` | GET | markdown:read | Get product markdowns |
| `/api/markdown/schedule` | POST | markdown:write | Generate markdown schedule |
| `/api/markdown/schedule/{id}/apply` | POST | markdown:approve | Apply schedule |
| `/api/markdown/{id}/status` | PATCH | markdown:write | Update status |

### Performance

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/performance/scorecard/{id}` | POST | Category scorecard |
| `/api/performance/trends/{id}` | POST | Trend detection |
| `/api/performance/basket/{id}` | POST | Basket analysis |
| `/api/performance/planogram/optimize` | POST | Planogram optimization |
| `/api/performance/summary` | POST | Cross-category summary |

### Agent

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/agent/chat` | POST | Send message to AI agent |
| `/api/agent/clear/{id}` | POST | Clear conversation memory |

### Health

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Service health check |

---

## MCP Server Integration

The MCP server exposes all 8 merchandising tools over the Model Context Protocol, enabling integration with Claude Desktop, VS Code extensions, and other MCP-compatible clients.

### Claude Desktop Configuration

Add to your Claude Desktop `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "merchandising-agent": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "cwd": "/path/to/merchandising-agent"
    }
  }
}
```

### Available MCP Tools

The MCP server can operate standalone with simulated sample data (8 snack products) or connect to the backend for live database queries.

---

## Agent Tools

The Bedrock Converse agent has access to 8 tools that it can invoke autonomously:

| Tool | Description | Key Inputs |
|------|-------------|------------|
| `plan_assortment` | Generate assortment plan with Pareto + clustering | category_id, cluster_id, max_skus |
| `optimize_price` | Revenue-maximizing price with elasticity | product_id, competitor_prices |
| `schedule_markdown` | Markdown cadence to hit sell-through | product_id, inventory, exit_date |
| `allocate_shelf_space` | Planogram space allocation | store_id, category_id, linear_feet |
| `analyze_category` | Category scorecard + basket + cross-shop | category_id |
| `detect_trends` | Emerging trends + lifecycle + cannibalization | category_id |
| `calculate_elasticity` | Own + cross-price elasticity | product_id, history data |
| `recommend_assortment` | Full AI assortment combining all dimensions | category_id, optimization_goal |

The agent loop processes up to 10 iterations, executing tools and feeding results back to Claude until a final text response is produced.

---

## UI Components

| Component | Purpose | Key Visualizations |
|-----------|---------|-------------------|
| CategoryDashboard | KPI overview for category managers | Bar chart (brand sales), pie chart (role distribution), scorecard table |
| AssortmentPlanner | SKU selection with Pareto analysis | SKU table with Pareto badges, deletion candidates with scores |
| PricingPanel | Price optimization with elasticity | Elasticity curve (price vs demand/revenue), optimization card, promo recommendation |
| MarkdownCalendar | Markdown schedule with projections | Sell-through area chart, aging horizontal bars, week-by-week table |
| PlanogramView | Visual shelf layout | Interactive shelf grid, product placement with facings, STS indicators |
| TrendRadar | Emerging trends and lifecycle | Growth rate bar chart, trend cards with momentum badges, cannibalization alerts |
| BasketAnalysis | Cross-category purchase patterns | Lift bar chart, support/confidence scatter, competitive share bars |
| AuditLog | Action traceability | Filterable log table with action type badges |

All components render with demo data when the backend is unavailable, enabling UI development and review without infrastructure.

---

## Authentication and Authorization

### JWT Flow

1. User registers with email, password (bcrypt hashed), full name, and role.
2. Login returns an access token (60-min expiry) and refresh token (7-day expiry).
3. All API requests require `Authorization: Bearer <access_token>`.
4. Refresh tokens can be exchanged for new token pairs.

### Role-Based Access Control (RBAC)

Permissions are defined as `resource:action` pairs mapped to allowed roles:

- **Read** (all roles): View assortments, pricing, markdowns, performance data.
- **Write** (buyer+): Create/modify assortments, markdowns. Category manager+ for pricing.
- **Approve** (category_manager+): Approve assortment plans. Director+ for pricing.
- **Audit** (director+): View audit logs.
- **Admin** (admin only): User management.

---

## Configuration

All configuration is environment-variable driven with sensible defaults:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://merch_user:merch_pass@localhost:5432/merchandising_db` | Async PostgreSQL URL |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `BEDROCK_MODEL_ID` | `anthropic.claude-3-sonnet-20240229-v1:0` | Bedrock model ID |
| `BEDROCK_MAX_TOKENS` | `4096` | Max response tokens |
| `BEDROCK_TEMPERATURE` | `0.3` | Model temperature (low for consistency) |
| `JWT_SECRET_KEY` | `merch-agent-secret-change-in-production` | Token signing secret |
| `JWT_EXPIRE_MINUTES` | `60` | Access token expiry |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:3000` | Allowed CORS origins |
| `DB_POOL_SIZE` | `20` | Connection pool size |
| `DEBUG` | `false` | Enable debug mode |

---

## Infrastructure

### Terraform Resources

The `terraform/` directory provisions a production-ready AWS environment:

- **VPC**: 2 public subnets (ALB, NAT) + 2 private subnets (ECS, RDS)
- **RDS PostgreSQL 16**: Encrypted, multi-AZ in prod, auto-scaling storage
- **ECS Fargate**: Containerized backend with CloudWatch logging
- **ALB**: Application Load Balancer with health checks
- **ECR**: Docker image repositories for backend and UI
- **IAM**: Task execution role + Bedrock InvokeModel permission
- **Security Groups**: ALB (80/443) -> ECS (8000) -> RDS (5432)

### Deployment

```bash
cd terraform

# Initialize
terraform init

# Plan (review changes)
terraform plan -var="db_password=secure-password" -var="jwt_secret=production-secret"

# Apply
terraform apply -var="db_password=secure-password" -var="jwt_secret=production-secret"

# Build and push Docker images
aws ecr get-login-password | docker login --username AWS --password-stdin <account>.dkr.ecr.us-east-1.amazonaws.com
docker build -t merchandising-backend ./backend
docker tag merchandising-backend:latest <ecr-url>:latest
docker push <ecr-url>:latest

# Force new deployment
aws ecs update-service --cluster merchandising-agent-dev --service merchandising-agent-backend-dev --force-new-deployment
```

---

## Data Model

### Tables

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `users` | Authentication and RBAC | email, hashed_password, role (5 levels) |
| `categories` | Product categories with role and targets | name, department, category_role, target_margin_pct |
| `store_clusters` | Store groupings for localization | volume_tier, location_type, climate_zone, income_level |
| `stores` | Individual store locations | store_number, cluster_id, price_zone, total_shelf_feet |
| `products` | SKU master data | sku, brand, category_id, retail_price, margin_pct, weekly_velocity, price_elasticity, is_kvi |
| `assortment_plans` | Generated assortment plans | category_id, cluster_id, sku_list (JSON), status, approved_by |
| `price_rules` | Price optimization results per zone | product_id, price_zone, base_price, optimized_price, competitive_index |
| `markdowns` | Markdown schedule records | product_id, markdown_pct, sell_through_pct, status, schedule_json |
| `planograms` | Store/category shelf layouts | store_id, category_id, product_placements (JSON), fixture_type |
| `audit_log` | Complete action trail | user_id, action, entity_type, entity_id, details (JSON) |

### Indexes

All tables have appropriate indexes for query performance:
- Products: sku (unique), category_id, brand, lifecycle_stage
- Assortment plans: category_id + cluster_id composite, status
- Price rules: product_id + price_zone unique constraint
- Markdowns: product_id, status, date range
- Audit log: user_id, entity_type + entity_id composite, created_at

---

## Example Agent Conversations

### Assortment Review
> **User**: "Review our Snacks assortment and recommend changes for Q1."
>
> **Agent**: Invokes `analyze_category` for performance data, then `recommend_assortment` with balanced optimization. Returns scorecard metrics, top/bottom SKUs, deletion candidates, and strategic recommendations about private label gaps and trend alignment.

### Price Optimization
> **User**: "What should we price the Classic Potato Chips at? Walmart has them at $3.99."
>
> **Agent**: Invokes `calculate_elasticity` to assess demand sensitivity, then `optimize_price` with Walmart's price as competitive input. Returns optimal price, revenue impact, and notes KVI constraint limiting the change to +/-2%.

### Markdown Planning
> **User**: "I have 500 units of seasonal jackets at $29.99 that need to clear by March 31."
>
> **Agent**: Invokes `schedule_markdown` with inventory, price, and exit date. Returns a 12-week cadence from regular price through clearance, with projected sell-through, GMROI, and aging risk assessment.

### Trend Analysis
> **User**: "What product trends should we be watching in Snacks?"
>
> **Agent**: Invokes `detect_trends` to scan for emerging attributes. Reports plant-based growing at 78% YoY with strong momentum, identifies lifecycle transitions for specific SKUs, and flags a cannibalization risk between two products.

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
