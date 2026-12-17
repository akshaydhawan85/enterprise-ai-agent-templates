# Customer 360 AI Agent

An enterprise-grade Customer 360 platform powered by AWS Bedrock Claude that automates customer segmentation, lifetime value prediction, churn risk scoring, next-best-action recommendations, campaign optimization, and sentiment analysis for retail and CRM teams.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Key Capabilities](#key-capabilities)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [Agent Tools](#agent-tools)
- [Domain Models](#domain-models)
- [Segmentation Engine](#segmentation-engine)
- [CLV Prediction](#clv-prediction)
- [Churn Prediction](#churn-prediction)
- [Recommendation Engine](#recommendation-engine)
- [Campaign Optimizer](#campaign-optimizer)
- [Sentiment Analysis](#sentiment-analysis)
- [MCP Server](#mcp-server)
- [Frontend UI](#frontend-ui)
- [Infrastructure](#infrastructure)
- [Authentication and Authorization](#authentication-and-authorization)
- [Configuration Reference](#configuration-reference)

## Overview

The Customer 360 AI Agent provides a unified view of every customer by combining transactional data, behavioral signals, engagement metrics, and predictive analytics into a single intelligent platform. CRM directors, marketing managers, analysts, and campaign managers interact with the system through a React dashboard or through natural language conversations with the AI agent.

The agent uses AWS Bedrock's Converse API with Claude to understand user questions, invoke specialized analytical tools, and return actionable insights. Each tool performs a specific analytical function: segmenting customers, predicting lifetime value, scoring churn risk, recommending next-best-actions, optimizing campaign targeting, or analyzing customer sentiment.

### Design Principles

- **Real analytical models**: RFM quintile scoring, BG/NBD lifetime value, exponential churn decay, collaborative filtering, and A/B test statistics are implemented with real mathematical formulations, not stubs.
- **Tool-based agent loop**: The Bedrock Converse agent loop supports multi-turn conversations with automatic tool dispatch. The agent decides which tools to call based on the user's question and synthesizes results into a coherent response.
- **Role-based access control**: Five distinct roles (admin, crm_director, marketing_manager, analyst, campaign_manager) with granular resource-level permissions enforced at every API endpoint.
- **Full audit trail**: Every create, update, delete, prediction, segmentation run, campaign action, and agent query is logged to the audit table with user attribution.
- **MCP integration**: An MCP server exposes all Customer 360 capabilities as tools for use in Claude Desktop, VS Code, or any MCP-compatible host.

## Architecture

```
                    +-------------------+
                    |   React UI        |
                    |   (Vite + TW)     |
                    +--------+----------+
                             |
                             | REST API
                             v
                    +-------------------+
                    |   FastAPI Backend  |
                    |   (Async)         |
                    +--------+----------+
                             |
              +--------------+--------------+
              |              |              |
     +--------v---+  +------v------+  +----v---------+
     | PostgreSQL  |  | AWS Bedrock |  | MCP Server   |
     | (asyncpg)   |  | (Claude)    |  | (stdio)      |
     +-------------+  +------+------+  +--------------+
                             |
                    +--------v----------+
                    |   Tool Registry   |
                    | 8 analytical tools|
                    +-------------------+
                             |
         +---+---+---+---+--+--+---+---+
         |   |   |   |   |     |   |   |
        Seg CLV Churn NBA Opt  Sent Prof ROI
```

**Data flow**: User actions in the React UI call REST endpoints on the FastAPI backend. Analytical requests invoke service-layer engines (segmentation, CLV, churn, recommendations, campaigns, sentiment). The AI agent endpoint accepts natural language, sends it to Bedrock Claude with tool definitions, and dispatches tool calls to the same service layer. Results flow back through Claude to produce a conversational response.

## Key Capabilities

| Capability | Description | Service |
|---|---|---|
| RFM Segmentation | Quintile-based Recency-Frequency-Monetary scoring with 11 named segments | `segmentation_engine.py` |
| Value Tiers | Platinum/Gold/Silver/Bronze classification by spend percentile | `segmentation_engine.py` |
| Behavioral Segments | Bargain Hunters, Brand Loyalists, Seasonal Shoppers, New, Lapsed | `segmentation_engine.py` |
| Cohort Analysis | Acquisition-period cohorts with retention and spend tracking | `segmentation_engine.py` |
| Heuristic CLV | AOV x frequency x lifespan calculation | `clv_predictor.py` |
| BG/NBD CLV | Probabilistic expected transactions x Gamma-Gamma monetary value | `clv_predictor.py` |
| Margin CLV | Revenue CLV x margin percentage with NPV discounting | `clv_predictor.py` |
| Churn Scoring | Multi-signal scoring: recency decay, engagement decline, transaction trends, risk factors | `churn_predictor.py` |
| Next-Best-Action | Retain/Grow/Engage/Buy prioritized actions per customer | `recommendation_engine.py` |
| Product Recommendations | Co-purchase collaborative filtering with popularity fallback | `recommendation_engine.py` |
| Market Basket Rules | Association rules with support, confidence, and lift | `recommendation_engine.py` |
| Channel Preference | Response-rate-based channel scoring (email, SMS, push, mail) | `recommendation_engine.py` |
| Timing Optimization | Best day-of-week and hour-of-day from interaction history | `recommendation_engine.py` |
| Campaign Targeting | Audience selection with CLV/churn filters and suppression rules | `campaign_optimizer.py` |
| A/B Testing | Sample size calculation, control/treatment splitting, uplift measurement | `campaign_optimizer.py` |
| Campaign ROI | Conversion rates, incremental lift, ROI %, CPA, attribution models | `campaign_optimizer.py` |
| Frequency Capping | Weekly/monthly contact limit enforcement | `campaign_optimizer.py` |
| Sentiment Analysis | Keyword-based scoring, topic extraction, NPS/CSAT/CES computation | `sentiment_analyzer.py` |
| Sentiment Trends | Time-series sentiment tracking with deterioration detection | `sentiment_analyzer.py` |

## Project Structure

```
customer-360-agent/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py               # FastAPI app, lifespan, agent endpoint
│   │   ├── config.py             # Environment-driven configuration
│   │   ├── models.py             # SQLAlchemy async models (9 tables)
│   │   ├── schemas.py            # Pydantic request/response schemas
│   │   ├── database.py           # Async engine, session factory
│   │   ├── auth.py               # JWT + RBAC (5 roles, permission checker)
│   │   ├── routes/
│   │   │   ├── customers.py      # CRUD + profile + transactions
│   │   │   ├── segments.py       # List, create, run segmentation
│   │   │   ├── predictions.py    # CLV, churn, recommendations, sentiment
│   │   │   ├── campaigns.py      # CRUD, launch/pause, audience, ROI
│   │   │   └── audit.py          # Audit log queries
│   │   ├── services/
│   │   │   ├── agent.py          # Bedrock Converse agent loop
│   │   │   ├── segmentation_engine.py
│   │   │   ├── clv_predictor.py
│   │   │   ├── churn_predictor.py
│   │   │   ├── recommendation_engine.py
│   │   │   ├── campaign_optimizer.py
│   │   │   ├── sentiment_analyzer.py
│   │   │   └── audit_service.py
│   │   └── tools/
│   │       ├── tool_registry.py  # Central registry + auto-import
│   │       ├── segment_customers.py
│   │       ├── predict_clv.py
│   │       ├── predict_churn.py
│   │       ├── recommend_action.py
│   │       ├── optimize_campaign.py
│   │       ├── analyze_sentiment.py
│   │       ├── profile_customer.py
│   │       └── measure_campaign_roi.py
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/
│   ├── server.py                 # MCP stdio server with 8 tools
│   ├── handlers.py               # HTTP dispatch to backend API
│   ├── requirements.txt
│   └── Dockerfile
├── ui/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx               # Page routing + auth
│   │   ├── api.ts                # API client
│   │   ├── types.ts              # TypeScript interfaces
│   │   ├── components/
│   │   │   ├── Layout.tsx        # Sidebar + AI chat panel
│   │   │   ├── CustomerDashboard.tsx
│   │   │   ├── CustomerProfile.tsx
│   │   │   ├── SegmentationView.tsx
│   │   │   ├── CLVAnalysis.tsx
│   │   │   ├── ChurnMonitor.tsx
│   │   │   ├── CampaignManager.tsx
│   │   │   ├── RecommendationPanel.tsx
│   │   │   └── AuditLog.tsx
│   │   └── hooks/
│   │       ├── useCustomers.ts
│   │       ├── useSegments.ts
│   │       └── useCampaigns.ts
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── postcss.config.js
├── terraform/
│   ├── main.tf                   # VPC, RDS, ECS, ALB, ECR, IAM
│   ├── variables.tf
│   └── outputs.tf
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- PostgreSQL 16+ (or Docker)
- AWS account with Bedrock access (for AI agent)

### Quick Start with Docker Compose

```bash
# Clone and navigate to the project
cd customer-360-agent

# Set environment variables
export AWS_ACCESS_KEY_ID=your-key
export AWS_SECRET_ACCESS_KEY=your-secret
export AWS_REGION=us-east-1

# Start all services
docker compose up -d

# The application will be available at:
# - UI:      http://localhost:5173
# - API:     http://localhost:8000
# - Swagger: http://localhost:8000/docs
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

# Set database connection (assumes local PostgreSQL)
export DB_HOST=localhost
export DB_USER=customer360
export DB_PASSWORD=customer360pass
export DB_NAME=customer360db

# Run the server
uvicorn app.main:app --reload --port 8000
```

**Frontend:**

```bash
cd ui
npm install
npm run dev
# Open http://localhost:5173
```

**MCP Server:**

```bash
cd mcp_server
pip install -r requirements.txt
python -m mcp_server.server
```

### Default Credentials

On first startup the system seeds an admin user:

- **Email**: `admin@customer360.local`
- **Password**: `admin123456`
- **Role**: `admin`

## API Reference

### Authentication

| Endpoint | Method | Description |
|---|---|---|
| `/api/auth/login` | POST | Authenticate and receive JWT |
| `/api/auth/register` | POST | Register new user |
| `/api/auth/me` | GET | Get current user profile |

### Customers

| Endpoint | Method | Description |
|---|---|---|
| `/api/customers` | GET | List customers (paginated, searchable) |
| `/api/customers/{id}` | GET | Get customer by ID |
| `/api/customers` | POST | Create customer |
| `/api/customers/{id}` | PATCH | Update customer fields |
| `/api/customers/{id}` | DELETE | Soft-delete customer |
| `/api/customers/{id}/profile` | GET | 360-degree profile |
| `/api/customers/{id}/transactions` | GET | List transactions |
| `/api/customers/{id}/transactions` | POST | Record transaction |

### Segments

| Endpoint | Method | Description |
|---|---|---|
| `/api/segments` | GET | List segments |
| `/api/segments/{id}` | GET | Get segment |
| `/api/segments/{id}/customers` | GET | Customers in segment |
| `/api/segments` | POST | Create custom segment |
| `/api/segments/run` | POST | Run automated segmentation |
| `/api/segments/{id}` | DELETE | Deactivate segment |

### Predictions

| Endpoint | Method | Description |
|---|---|---|
| `/api/predictions/clv` | POST | Run CLV predictions |
| `/api/predictions/clv/summary` | GET | Portfolio CLV summary |
| `/api/predictions/churn` | POST | Run churn scoring |
| `/api/predictions/churn/summary` | GET | Portfolio churn summary |
| `/api/predictions/customer/{id}` | GET | All predictions for customer |
| `/api/predictions/recommendations/{id}` | GET | Next-best-action |
| `/api/predictions/sentiment/{id}` | GET | Customer sentiment |
| `/api/predictions/sentiment` | GET | Portfolio sentiment |

### Campaigns

| Endpoint | Method | Description |
|---|---|---|
| `/api/campaigns` | GET | List campaigns |
| `/api/campaigns/{id}` | GET | Get campaign |
| `/api/campaigns` | POST | Create campaign |
| `/api/campaigns/{id}` | PATCH | Update campaign |
| `/api/campaigns/{id}/launch` | POST | Launch campaign |
| `/api/campaigns/{id}/pause` | POST | Pause campaign |
| `/api/campaigns/{id}/build-audience` | POST | Build target audience |
| `/api/campaigns/{id}/roi` | GET | Campaign ROI |
| `/api/campaigns/{id}/uplift` | GET | Uplift analysis |
| `/api/campaigns/tools/sample-size` | GET | A/B test sample size |

### Agent

| Endpoint | Method | Description |
|---|---|---|
| `/api/agent/chat` | POST | Natural language query to AI agent |

### Audit

| Endpoint | Method | Description |
|---|---|---|
| `/api/audit/logs` | GET | Query audit logs |
| `/api/audit/summary` | GET | Activity summary |

## Agent Tools

The AI agent has access to 8 specialized tools:

| Tool | Description |
|---|---|
| `segment_customers` | Run RFM, value tier, behavioral, or cohort segmentation |
| `predict_clv` | Predict Customer Lifetime Value (heuristic, BG/NBD, margin) |
| `predict_churn` | Score churn risk (30/90/365-day horizons) |
| `recommend_action` | Next-best-action with product/channel/timing options |
| `optimize_campaign` | Build audience, calculate sample size, estimate uplift, check frequency |
| `analyze_sentiment` | Customer or portfolio sentiment with NPS/CSAT/CES |
| `profile_customer` | Comprehensive 360-degree customer profile |
| `measure_campaign_roi` | Campaign ROI with 5 attribution models |

Example agent interactions:

- "Which customers are most likely to churn in the next 30 days?"
- "Run RFM segmentation on the last 6 months of data"
- "What is the CLV distribution across our customer base?"
- "Show me the profile for customer abc-123 and recommend the best action"
- "Calculate the sample size needed for an A/B test with 3% baseline conversion and 1% MDE"
- "What is the ROI of campaign xyz-456 using time decay attribution?"

## Domain Models

### Database Schema (9 tables)

- **customers**: Core customer demographics, acquisition data, and metadata
- **transactions**: Purchase records with amount, category, channel, discount, and return flag
- **interactions**: Non-purchase touchpoints (email opens, website visits, support tickets, reviews)
- **segments**: Named segments with type, criteria, and aggregate metrics
- **segment_memberships**: Customer-to-segment assignment with scores
- **campaigns**: Campaign definitions with status, budget, channel, offer, and frequency caps
- **campaign_targets**: Individual targeting records with control flag and funnel tracking
- **predictions**: CLV, churn, and other model outputs with confidence and model version
- **audit_logs**: Complete action log with user attribution
- **users**: Authentication records with role assignment

## Segmentation Engine

### RFM Analysis

RFM scoring divides customers into quintiles (1-5) across three dimensions:

- **Recency (R)**: Days since last purchase. Lower is better. Score 5 = most recent quintile.
- **Frequency (F)**: Number of purchases in the lookback period. Score 5 = most frequent.
- **Monetary (M)**: Total spend. Score 5 = highest spend.

The engine maps RFM score combinations to 11 named segments: Champions (high R, F, M), Loyal Customers, Potential Loyalists, New Customers, Promising, Need Attention, About to Sleep, At Risk (low R, high F/M), Can't Lose Them, Hibernating, and Lost (all 1s).

### Value Tiers

Customers are ranked by total spend and classified into four tiers:
- **Platinum**: Top 5% by spend
- **Gold**: Next 15% (percentiles 80-95)
- **Silver**: Next 30% (percentiles 50-80)
- **Bronze**: Bottom 50%

### Behavioral Segments

Classification based on purchase patterns: Bargain Hunters (>30% discount ratio), Brand Loyalists (6+ purchases in <=2 categories), Seasonal Shoppers (>60 day average purchase gap), New Customers (<30 days tenure), Lapsed (>180 days since last purchase), and Regular (everything else).

## CLV Prediction

Three calculation methods:

### Heuristic CLV
```
CLV = avg_order_value x purchase_frequency_per_year x lifespan_years
```

### BG/NBD + Gamma-Gamma
1. Estimate per-customer Poisson purchase rate (lambda) from frequency and recency
2. Estimate probability the customer is still "alive" using BG/NBD parameters
3. Expected future transactions = lambda x forecast_period x P(alive)
4. Expected average transaction value from Gamma-Gamma model
5. CLV = expected_transactions x expected_avg_value x discount_factor

### Margin-based NPV
```
Margin CLV = Heuristic CLV x margin_pct x (1 / (1 + discount_rate)^years)
```
Default margin: 30%. Default annual discount rate: 10%.

Confidence scores are computed from data quality: 50% weight on transaction frequency (min 10 for max score) and 50% weight on observation period (min 365 days for max score).

## Churn Prediction

Composite churn score (0-100) from four weighted components:

| Component | Weight | Signal |
|---|---|---|
| Recency decay | 35% | P(churned) = 1 - exp(-0.0115 x days_since_last_purchase) |
| Engagement decline | 25% | (prior_engagement - recent_engagement) / prior_engagement |
| Transaction trend | 20% | (prior_frequency - recent_frequency) / prior_frequency |
| Risk factors | 20% | Complaints, returns, basket shrinkage, category decline |

Horizon adjustment: 30-day predictions amplified by 1.15x; 12-month predictions dampened by 0.9x.

Churn drivers are identified when individual component scores exceed thresholds, producing labels like "high_inactivity_period", "declining_engagement", "decreasing_purchase_frequency", etc.

Win-back probability decreases with time: 75% (within 30 days), 55% (31-90 days), 35% (91-180 days), 15% (181-365 days), 5% (365+ days).

## Recommendation Engine

### Next-Best-Action Priority

1. **Retain** (priority 1): For churn score >= 60. Offers 15-20% discount.
2. **Grow** (priority 2): For loyal customers (frequency >= 4, churn < 40). Premium tier or bundle.
3. **Engage** (priority 3): For lapsing customers (30-120 days since purchase). Content or new arrivals.
4. **Buy** (priority 4): For active customers (recent + frequent). Cross-sell product recommendations.

### Collaborative Filtering

1. Find categories the target customer has purchased.
2. Find other customers who purchased the same categories.
3. Identify categories those similar customers bought that the target has not.
4. Rank by the number of similar customers who bought each category.
5. Confidence = similar_buyers / total_similar_customers.

### Market Basket Rules

- **Support**: frequency of item pair / total customers
- **Confidence**: frequency of pair / frequency of antecedent
- **Lift**: support / (P(A) x P(B)). Lift > 1 indicates positive association.

Minimum thresholds: support 1%, confidence 30%, lift 1.0.

### Channel Preference

Scores each channel (email, SMS, push, direct mail) using weighted response rates:
```
Score = 0.3 x open_rate + 0.3 x click_rate + 0.4 x conversion_rate
```

### Timing Optimization

Aggregates interaction timestamps (email opens, clicks, visits, app sessions) to find the most common day-of-week and hour-of-day for engagement.

## Campaign Optimizer

### Audience Building

1. Start with segment members or all active customers
2. Filter by minimum CLV threshold
3. Filter by churn score range (target at-risk or exclude high-risk)
4. Suppress recent purchasers (configurable days)
5. Suppress recently contacted customers (frequency capping)
6. Cap audience size
7. Split into treatment and control groups (configurable %)

### A/B Test Sample Size

Uses the two-proportion z-test formula:
```
n = (Z_alpha/2 + Z_beta)^2 x (p1(1-p1) + p2(1-p2)) / (p2 - p1)^2
```
Where Z values use the Beasley-Springer-Moro rational approximation for the inverse normal CDF.

### Uplift Measurement

Incremental lift = treatment_conversion_rate - control_conversion_rate. Confidence intervals use the Wald interval with z=1.96 (95% CI). Statistical significance when |z-statistic| > 1.96.

### Attribution Models

- **Last touch**: 100% credit to the campaign
- **First touch**: 100% credit to the campaign
- **Linear**: Equal credit across all touchpoints
- **Time decay**: 70% to most recent touchpoint
- **Position-based**: 40% first, 40% last, 20% middle

### Campaign ROI

```
ROI = ((incremental_revenue - campaign_cost) / campaign_cost) x 100%
CPA = campaign_cost / total_conversions
```

## Sentiment Analysis

### Multi-Source Scoring

Keyword-based sentiment scoring analyzes reviews, support tickets, survey responses, and social mentions. Positive and negative word lexicons (25+ words each) produce a score from -1.0 to +1.0.

### Topic Extraction

Six topic categories detected by keyword matching: shipping, product_quality, customer_service, price, returns, and website_app.

### NPS / CSAT / CES

- **NPS** (Net Promoter Score): (Promoters_9-10 - Detractors_0-6) / total x 100. Range: -100 to +100.
- **CSAT** (Customer Satisfaction): % of responses scoring 4-5 on a 5-point scale.
- **CES** (Customer Effort Score): Average score on a 1-7 scale (lower = easier).

### Trend Detection

Feedback is split chronologically in half. If the average sentiment of the recent half exceeds the early half by 0.15+, the trend is "improving". If it drops by 0.15+, "declining". Otherwise "stable".

Deteriorating customers (declining sentiment with 3+ feedback instances) are surfaced in the portfolio summary.

## MCP Server

The MCP server exposes all Customer 360 capabilities as tools for use in any MCP-compatible host:

```json
{
  "mcpServers": {
    "customer-360": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "env": {
        "BACKEND_URL": "http://localhost:8000",
        "API_TOKEN": "your-jwt-token"
      }
    }
  }
}
```

Tools available: `customer360_segment_customers`, `customer360_predict_clv`, `customer360_predict_churn`, `customer360_recommend_action`, `customer360_profile_customer`, `customer360_analyze_sentiment`, `customer360_campaign_roi`, `customer360_chat`.

## Frontend UI

The React/TypeScript UI provides 7 main views:

1. **Customer Dashboard**: KPI cards (total customers, portfolio CLV, at-risk count, avg churn), searchable customer table with pagination
2. **Customer Profile**: 360-degree view with demographics, transaction summary, RFM progress bars, segment memberships, CLV/churn predictions, top categories, recent interactions
3. **Segmentation View**: Segment cards with customer count, avg CLV, avg churn risk. Run segmentation buttons for RFM/value tier/behavioral with type filtering.
4. **CLV Analysis**: Portfolio KPIs (total, avg, median CLV), decile bar chart, top customers by CLV table
5. **Churn Monitor**: Risk distribution cards (high/medium/low), top at-risk customers list with drivers, churn driver frequency bars
6. **Campaign Manager**: Campaign table with status badges, create form, launch/pause controls, ROI modal with conversion funnel metrics
7. **Recommendation Panel**: Customer search with autocomplete, next-best-action card with priority and expected impact, product recommendations, channel preference scores, optimal contact time
8. **Audit Log**: Filterable log table with action/resource type selectors, pagination, and truncated detail preview

An AI chat panel is available from the sidebar for natural-language interaction with the agent.

## Infrastructure

The Terraform configuration provisions:

- **VPC**: 2 AZs, public and private subnets, NAT gateway
- **RDS PostgreSQL 16**: Encrypted storage, multi-AZ in production, 7-day backups
- **ECS Fargate**: Container cluster with CloudWatch Container Insights
- **ECR**: Repositories for backend and UI images with scan-on-push
- **ALB**: Application load balancer with health checks on `/health`
- **IAM**: Task execution role (ECR pull + logs), task role (Bedrock InvokeModel)
- **CloudWatch Logs**: 30-day retention for backend container logs

Deploy with:

```bash
cd terraform
terraform init
terraform plan -var="db_password=YOUR_PASSWORD"
terraform apply
```

## Authentication and Authorization

### Roles and Permissions

| Role | Customers | Segments | Predictions | Campaigns | Audit | Settings |
|---|---|---|---|---|---|---|
| admin | R/W/D | R/W/D | R/W | R/W/D | R | R/W |
| crm_director | R/W | R/W | R/W | R/W | R | - |
| marketing_manager | R | R/W | R | R/W | R | - |
| analyst | R | R | R/W | R | R | - |
| campaign_manager | R | R | R | R/W | R | - |

R = Read, W = Write, D = Delete

JWT tokens are issued on login with a configurable expiration (default: 60 minutes). The token payload includes user ID, email, role, and a unique JTI.

## Configuration Reference

All configuration is driven by environment variables with sensible defaults:

| Variable | Default | Description |
|---|---|---|
| `DB_HOST` | localhost | PostgreSQL hostname |
| `DB_PORT` | 5432 | PostgreSQL port |
| `DB_USER` | customer360 | Database username |
| `DB_PASSWORD` | customer360pass | Database password |
| `DB_NAME` | customer360db | Database name |
| `JWT_SECRET_KEY` | (dev default) | Secret for JWT signing |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | 60 | Token lifetime |
| `AWS_REGION` | us-east-1 | AWS region for Bedrock |
| `AWS_ACCESS_KEY_ID` | (from env/role) | AWS credentials |
| `AWS_SECRET_ACCESS_KEY` | (from env/role) | AWS credentials |
| `BEDROCK_MODEL_ID` | anthropic.claude-3-sonnet-20240229-v1:0 | Claude model ID |
| `BEDROCK_MAX_TOKENS` | 4096 | Max response tokens |
| `BEDROCK_TEMPERATURE` | 0.3 | Model temperature |
| `CORS_ORIGINS` | localhost:5173,localhost:3000 | Allowed CORS origins |
| `DEBUG` | false | Enable debug logging |

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
