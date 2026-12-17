# Portfolio Rebalancing AI Agent

An enterprise-grade AI agent for automated portfolio analysis, rebalancing recommendations, tax-loss harvesting, risk assessment, compliance monitoring, and performance attribution. Built with AWS Bedrock Claude for investment strategy analysis and client communication generation.

## Architecture Overview

The system comprises four main components:

1. **Backend API** (FastAPI + PostgreSQL) -- Async REST API handling portfolio CRUD, rebalancing workflows, risk analytics, compliance checks, and audit logging.
2. **AI Agent** (AWS Bedrock Converse) -- Agentic loop that orchestrates eight specialised tools to reason about portfolio management questions.
3. **MCP Server** (Model Context Protocol) -- Exposes all tools via MCP so external AI assistants (Claude Desktop, etc.) can invoke drift analysis, rebalancing, and tax optimisation.
4. **React UI** (Vite + Tailwind) -- Dashboard with allocation views, drift bars, trade proposals, tax harvesting, risk analytics (VaR, Sharpe), compliance alerts, Brinson attribution charts, and scenario modeling.

## Domain Capabilities

### 1. Drift Analysis

The drift analyser calculates how far each asset class, sub-asset class, and sector has deviated from target allocations.

- **Absolute drift**: `|current_weight - target_weight|` per slice
- **Relative drift**: `|current_weight - target_weight| / target_weight * 100%`
- **Tolerance bands**: rebalance triggers when any slice exceeds its upper or lower band
- **Calendar triggers**: periodic rebalancing (daily, weekly, monthly, quarterly, semi-annually, annually)
- **Cash flow triggers**: rebalance when contributions or withdrawals shift allocation beyond a percentage threshold
- **Multi-level drift**: hierarchical analysis at asset class, sub-asset class, sector, and individual security levels
- **Composite urgency score**: 0-100 score weighted by drift magnitude (40%), number of breaches (25%), worst breach (20%), and risk contribution (15%)

### 2. Rebalance Engine

Generates optimal trade proposals that minimise tracking error, tax impact, and trading costs while respecting real-world constraints.

- **Minimum trade filtering**: skip trades below a configurable threshold (default $1,000) where transaction costs would exceed the rebalancing benefit
- **Cash flow rebalancing**: direct new cash inflows to the most underweight positions, avoiding unnecessary sells
- **Tax-aware trade ordering**: prefer selling positions with unrealised losses or long-term capital gains over short-term gains
- **Round lot preference**: round equity trades to 100-share lots when the adjustment is within tolerance
- **Turnover cap**: enforce a maximum portfolio turnover percentage (default 25%) to prevent excessive trading
- **Restricted securities**: block buy orders for securities on the firm's restricted list while still permitting liquidation
- **Priority ranking**: trades ranked by urgency -- compliance violations first, then large drift, moderate drift, minor drift, and cash optimisation
- **Post-trade drift estimation**: preview the expected drift score after executing proposed trades

### 3. Tax Optimiser

Implements comprehensive tax management for taxable accounts.

**Tax-loss harvesting**:
- Scans all open tax lots for unrealised losses
- Estimates tax savings using actual marginal rates (37% short-term, 20% long-term)
- Prioritises short-term losses (higher savings rate) and larger absolute losses
- Net capital losses up to $3,000 deductible against ordinary income annually; excess carries forward indefinitely

**Wash sale compliance (IRC Section 1091)**:
- 61-day window: 30 days before through 30 days after any sale at a loss
- Cross-account wash sale detection across taxable, IRA, and other accounts held by the same taxpayer
- Substantially identical security analysis with a mapping of 30+ ETF substitution pairs (e.g., sell SPY, buy IVV)

**Lot selection methods**:
- FIFO (First In, First Out) -- default IRS method
- LIFO (Last In, First Out)
- HIFO (Highest In, First Out) -- maximises realised losses
- Specific identification -- user selects individual lots
- Tax-rate optimised -- matches lot gains/losses against year-to-date short-term and long-term gain buckets to minimise blended tax rate

**Tax alpha estimation**: annualised value added through active tax management, reported in basis points relative to portfolio value.

### 4. Risk Calculator

Computes portfolio-level and position-level risk metrics using historical and parametric methods.

**Value at Risk (VaR)**:
- Parametric: `VaR = portfolio_value * Z_alpha * sigma_portfolio * sqrt(t)` assuming normally distributed returns
- Historical: sort observed returns and select the alpha-percentile loss
- Conditional VaR (Expected Shortfall): average loss beyond the VaR threshold
- Reported at 95% and 99% confidence, 1-day and 10-day horizons

**Risk-adjusted performance**:
- Sharpe Ratio: `(R_p - R_f) / sigma_p`
- Sortino Ratio: `(R_p - R_f) / sigma_downside` using only negative return observations
- Information Ratio: `(R_p - R_b) / TE` measuring active return per unit of active risk

**Market sensitivity**:
- Beta: `Cov(R_p, R_m) / Var(R_m)` measuring portfolio sensitivity to market movements
- Tracking Error: annualised standard deviation of active returns `sigma(R_p - R_b)`

**Drawdown analysis**:
- Maximum drawdown: worst peak-to-trough decline as a fraction
- Full drawdown series for visualisation

**Diversification**:
- Pairwise correlation matrix across all asset classes
- Portfolio volatility from weights, individual volatilities, and correlation structure

### 5. Compliance Monitor

Continuous monitoring against investment guidelines, regulatory requirements, and client-specific constraints.

**Concentration limits**:
- Single security: default maximum 5% of portfolio value
- Single issuer: default maximum 10% (aggregates all securities from the same issuer)
- Single sector: default maximum 25%
- Hard breach (>2x limit) requires immediate remediation; soft breach requires cure within a defined period

**Restricted securities list**: any holding on the restricted list triggers a hard breach requiring liquidation. Pre-trade compliance blocks buy orders for restricted names.

**ESG exclusion screens**: configurable screens for tobacco, weapons, fossil fuels, gambling, and private prisons. Each screen maintains a set of excluded ticker symbols. Violations are soft breaches requiring replacement with ESG-compliant alternatives.

**Regulatory compliance**: Investment Company Act 75-5-10 diversification rule for RICs -- concentrated positions (>5% in any single issuer) may not aggregate beyond 25% of total assets.

**Risk tolerance validation**: checks equity allocation and historical maximum drawdown against client-stated risk tolerance (conservative through aggressive).

**Liquidity constraints**: monitors illiquid position concentration (alternatives, real estate, private equity) against a configurable maximum.

**Pre-trade vs. post-trade**: pre-trade compliance runs proposed trades through all rules on pro-forma holdings before execution. Post-trade monitoring runs continuously on actual holdings.

### 6. Performance Attributor

Implements the Brinson-Hood-Beebower (BHB) model to decompose portfolio active return into three effects.

**Allocation effect**: value added or subtracted by being over/underweight asset classes relative to the benchmark.
```
Allocation_i = (w_p,i - w_b,i) * (R_b,i - R_b_total)
```

**Selection effect**: value added by security selection (picking better/worse securities within each asset class).
```
Selection_i = w_b,i * (R_p,i - R_b,i)
```

**Interaction effect**: the combined impact of both allocation and selection decisions.
```
Interaction_i = (w_p,i - w_b,i) * (R_p,i - R_b,i)
```

**Total active return**: `Allocation + Selection + Interaction = R_p - R_b`

**Multi-period linking**: uses the Carino smoothing algorithm to link single-period attributions geometrically, avoiding the additivity problem inherent in arithmetic attribution.

**Attribution dimensions**: asset class, sector, and geography. Top contributors and detractors are ranked by total effect.

### 7. Scenario Modeler

What-if analysis for stress testing portfolio resilience.

- **Rate shock**: models interest rate changes using modified duration approximation (`delta_P/P = -D * delta_y`) for fixed income, with configurable equity rate sensitivity
- **Sector rotation**: applies user-specified return shocks per sector
- **Market drawdown**: applies beta-weighted drawdowns per asset class (equities fully exposed, bonds inversely correlated, alternatives partially exposed)
- **Custom scenarios**: arbitrary return shocks per symbol or per asset class

## Project Structure

```
portfolio-rebalancing-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                        # FastAPI app, lifespan, auth endpoints
│   │   ├── config.py                      # Pydantic settings from env vars
│   │   ├── models.py                      # 12 SQLAlchemy async ORM models
│   │   ├── schemas.py                     # 30+ Pydantic request/response schemas
│   │   ├── database.py                    # Async engine, session factory
│   │   ├── auth.py                        # JWT + RBAC (5 roles)
│   │   ├── routes/
│   │   │   ├── portfolios.py              # Portfolio CRUD, holdings management
│   │   │   ├── rebalancing.py             # Drift analysis, proposals, execution
│   │   │   ├── risk.py                    # Risk metrics, scenario modeling
│   │   │   ├── compliance.py              # Compliance checks, violation management
│   │   │   └── audit.py                   # Audit log queries
│   │   ├── services/
│   │   │   ├── agent.py                   # Bedrock Converse agent loop
│   │   │   ├── drift_analyzer.py          # Multi-level drift analysis engine
│   │   │   ├── rebalance_engine.py        # Optimal trade generation
│   │   │   ├── tax_optimizer.py           # Tax-loss harvesting, lot selection
│   │   │   ├── risk_calculator.py         # VaR, Sharpe, Beta, drawdown
│   │   │   ├── compliance_monitor.py      # Guideline compliance checking
│   │   │   ├── performance_attributor.py  # Brinson BHB attribution
│   │   │   └── audit_service.py           # Audit log CRUD
│   │   └── tools/
│   │       ├── tool_registry.py           # Central tool registry for agent
│   │       ├── analyze_drift.py           # Drift analysis tool handler
│   │       ├── generate_trades.py         # Trade generation tool handler
│   │       ├── harvest_tax_losses.py      # Tax harvesting tool handler
│   │       ├── calculate_risk.py          # Risk metrics tool handler
│   │       ├── check_compliance.py        # Compliance check tool handler
│   │       ├── attribute_performance.py   # Attribution tool handler
│   │       ├── optimize_lots.py           # Lot selection tool handler
│   │       └── model_scenario.py          # Scenario modeling tool handler
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/
│   ├── server.py                          # MCP stdio server with 8 tools
│   ├── handlers.py                        # Re-exports backend tool handlers
│   ├── requirements.txt
│   └── Dockerfile
├── ui/
│   ├── src/
│   │   ├── App.tsx                        # Router with 9 views
│   │   ├── api.ts                         # Axios API client
│   │   ├── types.ts                       # TypeScript domain types
│   │   ├── components/
│   │   │   ├── Layout.tsx                 # Sidebar nav with portfolio selector
│   │   │   ├── PortfolioDashboard.tsx     # Overview with pie chart, drift bars
│   │   │   ├── AllocationView.tsx         # Current vs target with bar charts
│   │   │   ├── RebalanceProposal.tsx      # Trade list, approval workflow
│   │   │   ├── TaxHarvesting.tsx          # Loss harvesting with wash sale warnings
│   │   │   ├── RiskAnalytics.tsx          # VaR chart, Sharpe, correlation matrix
│   │   │   ├── ComplianceMonitor.tsx      # Violation dashboard
│   │   │   ├── PerformanceAttribution.tsx # Brinson waterfall chart
│   │   │   ├── ScenarioModeler.tsx        # Interactive what-if analysis
│   │   │   └── AuditLog.tsx              # Filterable audit log table
│   │   └── hooks/
│   │       ├── usePortfolios.ts
│   │       ├── useRebalancing.ts
│   │       └── useRisk.ts
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── postcss.config.js
├── tests/
│   ├── conftest.py                        # Shared fixtures (8 portfolios)
│   ├── test_drift_analyzer.py             # 34 tests
│   ├── test_rebalance_engine.py           # 25 tests
│   ├── test_tax_optimizer.py              # 29 tests
│   ├── test_risk_calculator.py            # 35 tests
│   ├── test_compliance_monitor.py         # 23 tests
│   ├── test_performance_attributor.py     # 20 tests
│   ├── test_agent.py                      # 18 tests
│   ├── test_routes.py                     # 23 tests
│   ├── test_audit.py                      # 14 tests
│   ├── test_scenario.py                   # 17 tests
│   ├── test_mcp_server.py                 # 13 tests
│   └── test_integration.py               # 16 tests
├── terraform/
│   ├── main.tf                            # VPC, RDS, ElastiCache, ECS, ALB, IAM
│   ├── variables.tf
│   └── outputs.tf
├── docker-compose.yml
└── README.md
```

## Technology Stack

| Layer | Technology |
|-------|-----------|
| AI Model | AWS Bedrock Claude (Converse API) |
| Backend Framework | FastAPI 0.115 (async) |
| Database | PostgreSQL 16 via SQLAlchemy 2.0 (async) |
| Cache | Redis 7 |
| Authentication | JWT (python-jose) + bcrypt |
| MCP Server | Model Context Protocol SDK |
| Frontend | React 18 + TypeScript + Vite 5 |
| Styling | Tailwind CSS 3 |
| Charts | Recharts |
| Infrastructure | Terraform (AWS ECS Fargate, RDS, ElastiCache, ALB) |
| Containerisation | Docker + Docker Compose |

## Data Model

The system uses 12 database tables:

- **users** -- Authentication and RBAC (portfolio_manager, analyst, compliance_officer, client_advisor, admin)
- **portfolios** -- Portfolio metadata, risk tolerance, rebalance frequency, drift thresholds
- **holdings** -- Current positions with market values, weights, cost basis, unrealised gain/loss
- **target_allocations** -- Target weights with upper/lower tolerance bands per asset class
- **benchmarks** -- Benchmark definitions with component weights and return history
- **rebalance_proposals** -- Proposed trades with status workflow (proposed -> approved -> executing -> completed)
- **transactions** -- Executed trades linked to proposals and tax lots
- **tax_lots** -- Individual tax lots with acquisition dates, cost basis, holding period classification
- **compliance_violations** -- Detected violations with severity, cure status, and resolution tracking
- **investment_guidelines** -- Portfolio-specific compliance rules
- **audit_logs** -- Complete audit trail for regulatory compliance (7-year default retention)

## Authentication and Authorisation

Five roles with graduated permissions:

| Role | Capabilities |
|------|-------------|
| `admin` | Full access to all operations |
| `portfolio_manager` | Create/update portfolios, propose/approve/execute rebalances |
| `compliance_officer` | Approve proposals, resolve violations, access audit logs |
| `client_advisor` | View portfolios and analysis results |
| `analyst` | View portfolios and analysis results |

JWT tokens are issued on login with configurable expiration (default 60 minutes).

## Agent Architecture

The AI agent uses the Bedrock Converse API with an agentic tool-use loop:

1. User sends a natural language message about portfolio management
2. Agent receives the message with system prompt and 8 tool definitions
3. Agent reasons about which tools to call and in what order
4. Each tool call invokes a handler that executes domain logic
5. Tool results are returned to the agent for further reasoning
6. Loop continues until the agent produces a final text response (max 10 turns)

### Available Tools

| Tool | Description |
|------|-------------|
| `analyze_drift` | Calculate portfolio drift with urgency scoring |
| `generate_trades` | Generate optimal rebalancing trade proposals |
| `harvest_tax_losses` | Find tax-loss harvesting opportunities |
| `calculate_risk` | Compute VaR, Sharpe, Beta, drawdown metrics |
| `check_compliance` | Validate against investment guidelines |
| `attribute_performance` | Run Brinson performance attribution |
| `optimize_lots` | Select optimal tax lots for liquidation |
| `model_scenario` | Stress test with rate/sector/drawdown scenarios |

## MCP Server Integration

The MCP server exposes all 8 tools via the Model Context Protocol, enabling external AI assistants to invoke portfolio analysis capabilities directly.

```json
{
  "mcpServers": {
    "portfolio-rebalancing": {
      "command": "python",
      "args": ["mcp_server/server.py"]
    }
  }
}
```

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 18+
- Docker and Docker Compose
- AWS credentials configured for Bedrock access

### Development Setup

```bash
# Start infrastructure
docker-compose up -d postgres redis

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend
cd ui
npm install
npm run dev

# Run tests
cd ..
python -m pytest tests/ -v --tb=short
```

### Docker Compose

```bash
docker-compose up --build
```

Access the application:
- UI: http://localhost:5173
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

### Production Deployment

```bash
cd terraform
terraform init
terraform plan -var="db_password=YOUR_SECURE_PASSWORD" -var="ecr_repository_url=YOUR_ECR_URL"
terraform apply
```

## Test Scenarios

The test suite includes 267 test functions covering five realistic portfolio scenarios:

### 1. Retirement Portfolio (60/40)
Equity drifted from 60% to 68% after a market rally. Tests verify drift detection, appropriate sell-equity/buy-bond trades, and post-rebalance compliance.

### 2. Tax-Managed Account
Multiple tax lots with mixed gains and losses across taxable and tax-advantaged accounts. Tests verify loss harvesting identification, wash sale detection across accounts, and substitute security suggestions.

### 3. Endowment Fund
$10M endowment with 20% in alternatives (illiquid). Tests verify liquidity constraint violations, spending rule cash flow rebalancing (5% AUM withdrawal), and multi-asset attribution.

### 4. ESG Portfolio
Portfolio holding tobacco (PM), fossil fuel (XOM), and defence (LMT) stocks. Tests verify ESG screen violations are detected for all three categories and remediation recommendations are generated.

### 5. High Net Worth
$1M portfolio with a 50% concentrated position in a single stock (TSLA). Tests verify concentration limit violations at both security and issuer levels, elevated risk metrics from lack of diversification.

## API Endpoints

### Authentication
- `POST /api/auth/register` -- Register a new user
- `POST /api/auth/login` -- Authenticate and receive JWT

### Portfolios
- `POST /api/portfolios/` -- Create portfolio with holdings and targets
- `GET /api/portfolios/` -- List portfolios
- `GET /api/portfolios/{id}` -- Get portfolio detail with holdings
- `PUT /api/portfolios/{id}` -- Update portfolio
- `DELETE /api/portfolios/{id}` -- Soft delete
- `POST /api/portfolios/{id}/holdings` -- Add holding
- `GET /api/portfolios/{id}/holdings` -- List holdings

### Rebalancing
- `POST /api/rebalancing/analyze-drift/{id}` -- Run drift analysis
- `POST /api/rebalancing/propose/{id}` -- Generate rebalance proposal
- `POST /api/rebalancing/approve/{id}` -- Approve proposal
- `POST /api/rebalancing/execute/{id}` -- Execute approved proposal
- `GET /api/rebalancing/proposals/{id}` -- List proposals
- `POST /api/rebalancing/agent` -- Chat with AI agent

### Risk
- `GET /api/risk/metrics/{id}` -- Get risk metrics
- `POST /api/risk/scenario` -- Run scenario analysis

### Compliance
- `POST /api/compliance/check/{id}` -- Run compliance check
- `GET /api/compliance/violations/{id}` -- List violations
- `POST /api/compliance/resolve/{id}` -- Resolve violation

### Audit
- `GET /api/audit/logs` -- Query audit logs with filters
- `GET /api/audit/logs/resource/{type}/{id}` -- Resource audit trail
- `GET /api/audit/logs/user/{id}` -- User activity log

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection string |
| `SECRET_KEY` | (required) | JWT signing secret |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `BEDROCK_MODEL_ID` | `anthropic.claude-3-sonnet-...` | Bedrock model identifier |
| `BEDROCK_MAX_TOKENS` | `4096` | Max response tokens |
| `DEFAULT_DRIFT_THRESHOLD_PCT` | `5.0` | Default drift tolerance |
| `MINIMUM_TRADE_AMOUNT` | `1000.0` | Minimum trade size |
| `SHORT_TERM_TAX_RATE` | `0.37` | Federal short-term cap gains rate |
| `LONG_TERM_TAX_RATE` | `0.20` | Federal long-term cap gains rate |
| `SINGLE_SECURITY_LIMIT_PCT` | `5.0` | Max single security weight |
| `SINGLE_ISSUER_LIMIT_PCT` | `10.0` | Max single issuer weight |
| `SINGLE_SECTOR_LIMIT_PCT` | `25.0` | Max single sector weight |

## Key Financial Formulas

**Parametric VaR**: `VaR = V * Z_alpha * sigma * sqrt(t)`

**Sharpe Ratio**: `SR = (R_p - R_f) / sigma_p`

**Sortino Ratio**: `SoR = (R_p - R_f) / sigma_downside`

**Beta**: `beta = Cov(R_p, R_m) / Var(R_m)`

**Tracking Error**: `TE = sigma(R_p - R_b) * sqrt(252)`

**Information Ratio**: `IR = (R_p - R_b) / TE`

**Brinson Allocation**: `A_i = (w_p,i - w_b,i) * (R_b,i - R_b)`

**Brinson Selection**: `S_i = w_b,i * (R_p,i - R_b,i)`

**Brinson Interaction**: `I_i = (w_p,i - w_b,i) * (R_p,i - R_b,i)`

**Duration Approximation**: `delta_P / P = -D * delta_y`

**Tax Alpha**: `alpha_bps = (harvested_losses * tax_rate) / portfolio_value * 10000`

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
