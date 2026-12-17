# Intelligent Procurement AI Agent

An enterprise-grade AI agent that automates vendor selection, RFP analysis, contract negotiation support, spend analytics, and purchase order optimization. Built with AWS Bedrock Claude for analyzing supplier proposals, market intelligence, and procurement strategy recommendations.

## Architecture

```
+-------------------+     +-------------------+     +-------------------+
|                   |     |                   |     |                   |
|   React UI        +---->+   FastAPI Backend  +---->+ AWS Bedrock       |
|   (Tailwind,      |     |   (Python 3.12)   |     | (Claude 3.5)      |
|    Recharts)       |     |                   |     |                   |
+-------------------+     +--------+----------+     +-------------------+
                                   |
                          +--------+----------+
                          |  PostgreSQL / SQLite|
                          +-------------------+

+-------------------+
|   MCP Server      |     Exposes tools via Model Context Protocol
|   (stdio JSON-RPC)|     for external AI clients (Claude Desktop)
+-------------------+
```

## Key Capabilities

### 1. Multi-Criteria Vendor Evaluation
The vendor evaluation engine scores suppliers across five weighted dimensions:

| Dimension | Default Weight | Key Factors |
|-----------|---------------|-------------|
| Quality | 30% | Defect rate (PPM), returns rate, certifications (ISO 9001, AS9100, IATF 16949), audit scores |
| Cost | 25% | Unit price vs market, TCO, payment terms, volume discounts |
| Delivery | 20% | On-time delivery %, lead time consistency, flexibility/responsiveness |
| Risk | 15% | Financial stability (Altman Z-score), geographic diversification, BCP |
| ESG/Sustainability | 10% | Carbon footprint, labor practices, diversity certification, reporting |

**Composite Score = sum(weight_i x score_i)** where each score is 0-100.

**Classification tiers:**
- Strategic: >= 85
- Preferred: 70-84
- Approved: 55-69
- Conditional: 40-54
- Not Approved: < 40

### 2. RFP Response Analysis
Automated evaluation of vendor proposals against RFP requirements:
- **Compliance matrix**: Mandatory vs desirable requirements, met/partially met/not met status
- **Technical scoring**: Feature-by-feature comparison with weighted criteria
- **Commercial scoring**: Price normalization across vendors, payment terms, delivery timeline
- **Qualification check**: Certifications, references, experience validation
- **Recommendation engine**: Best value, lowest cost, and most compliant tags with rationale

### 3. Spend Analytics
Multi-dimensional spend analysis and compliance tracking:
- **Spend cube**: 3D analysis across category x vendor x business unit (or time, geography)
- **UNSPSC classification**: United Nations Standard Products and Services Code taxonomy
- **Maverick spend detection**: Identifies purchases outside contracted terms or preferred vendors
- **Tail spend analysis**: Pareto analysis -- typically 80% of vendors account for only 20% of spend
- **Savings identification**: Consolidation, renegotiation, demand management, spec change opportunities
- **Spend under management**: Percentage of total spend actively managed by procurement
- **Year-over-year trending**: Category and vendor spend comparison with budget variance

### 4. Price Benchmarking
Market-based pricing analysis and should-cost modeling:
- **Should-cost model**: Bottom-up cost buildup from raw materials (commodity indices), labor (by geography), overhead, SG&A, and margin
- **Market comparison**: Percentile ranking against comparable market prices (25th, median, 75th)
- **Total landed cost**: Unit price + freight + customs duties + insurance + handling
- **Price variance analysis**: Decomposition into rate, volume, and mix components with root cause identification
- **Commodity tracking**: Price indices for steel, copper, aluminum, resin, lumber, crude oil, and more

### 5. Supplier Risk Assessment
Five-dimensional risk scoring with the Altman Z-score financial model:

**Financial Risk (30%):**
- Altman Z-score: Z = 1.2X1 + 1.4X2 + 3.3X3 + 0.6X4 + 1.0X5
  - X1 = Working Capital / Total Assets
  - X2 = Retained Earnings / Total Assets
  - X3 = EBIT / Total Assets
  - X4 = Market Value of Equity / Total Liabilities
  - X5 = Sales / Total Assets
- Z > 2.99: Safe zone | 1.81-2.99: Grey zone | < 1.81: Distress zone
- Revenue trend, liquidity ratios, profitability

**Geopolitical Risk (20%):** Country risk scores, sanctions exposure, natural disaster vulnerability, trade restrictions

**Concentration Risk (20%):** Single-vendor spend share, sole-source dependency, geographic concentration

**Operational Risk (15%):** Capacity utilization, quality trends, technology obsolescence, BCP presence

**ESG Risk (15%):** Environmental violations, labor disputes, governance concerns

### 6. Purchase Order Optimization
AI-driven recommendations for cost reduction:
- **PO Consolidation**: Merge multiple small POs to same vendor for volume discounts
- **Blanket orders**: Framework agreements for recurring high-frequency purchases
- **Payment term optimization**: Early payment discount analysis using annualized rate of return
  - Formula: APR = (discount / (1 - discount)) x (365 / (full_term - discount_days))
  - Example: 2/10 net 30 = 37.2% APR -- take if above cost of capital
- **Volume discount optimization**: Order quantity analysis considering carrying cost vs price break
- **Timing optimization**: Coordinate orders for full truck loads (FTL) to minimize freight
- **Split award analysis**: Risk mitigation through dual sourcing vs consolidation savings

### 7. Total Cost of Ownership (TCO)
Lifecycle cost analysis with NPV discounting:
- **Acquisition costs**: Purchase price, shipping, customs, installation, training
- **Operating costs**: Maintenance, consumables, energy, labor, downtime
- **Disposal costs**: Decommissioning, remediation, residual value (negative if asset has value)
- **Hidden costs**: Quality rework, expediting, administrative burden
- **NPV calculation**: Discount future costs to present value for fair comparison across different lifecycles
- **Annualized cost**: Spread NPV evenly for comparing assets with different useful lives

### 8. Category Strategy (Kraljic Matrix)
Strategic sourcing recommendations based on supply risk and profit impact:
- **Strategic** (high risk, high impact): Partnership, long-term agreements, joint innovation
- **Leverage** (low risk, high impact): Competitive bidding, volume consolidation, aggressive negotiation
- **Bottleneck** (high risk, low impact): Supply security, alternative development, safety stock
- **Non-Critical** (low risk, low impact): Simplify, automate, catalog/P-card programs

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Backend API | Python 3.12, FastAPI, SQLAlchemy (async), Pydantic v2 |
| AI Engine | AWS Bedrock (Claude 3.5 Sonnet), Converse API with tool use |
| Database | PostgreSQL 16 (production), SQLite (development) |
| Authentication | JWT (PyJWT) with RBAC (CPO, Category Manager, Buyer, Requisitioner, Admin) |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts |
| MCP Server | JSON-RPC over stdio, exposes 8 procurement tools |
| Infrastructure | Docker Compose, Terraform (AWS ECS Fargate, RDS, ALB) |
| Testing | pytest + pytest-asyncio, 235+ test functions |

## Project Structure

```
procurement-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI application entry point
│   │   ├── config.py                # pydantic-settings configuration
│   │   ├── models.py                # SQLAlchemy ORM (vendors, RFPs, proposals, POs, spend, contracts, audit)
│   │   ├── schemas.py               # Pydantic request/response schemas
│   │   ├── database.py              # Async database engine and session
│   │   ├── auth.py                  # JWT authentication + role-based access control
│   │   ├── routes/                  # API route handlers
│   │   │   ├── vendors.py           # Vendor CRUD + evaluation endpoints
│   │   │   ├── rfps.py              # RFP lifecycle + proposal management
│   │   │   ├── orders.py            # Purchase order lifecycle
│   │   │   ├── analytics.py         # Spend analytics + spend record creation
│   │   │   └── audit.py             # Audit log retrieval + summary
│   │   ├── services/                # Business logic services
│   │   │   ├── agent.py             # Bedrock Converse agent loop (tool-use)
│   │   │   ├── vendor_evaluator.py  # Multi-criteria vendor scoring engine
│   │   │   ├── rfp_analyzer.py      # RFP response comparison + recommendation
│   │   │   ├── spend_analyzer.py    # Spend cube, maverick, tail spend, savings
│   │   │   ├── price_benchmarker.py # Should-cost, market benchmark, landed cost
│   │   │   ├── risk_assessor.py     # Altman Z-score, geopolitical, concentration risk
│   │   │   ├── po_optimizer.py      # Consolidation, blanket, payment, timing
│   │   │   └── audit_service.py     # Audit log creation + retrieval
│   │   └── tools/                   # Bedrock tool implementations
│   │       ├── tool_registry.py     # Central registry mapping names to executors
│   │       ├── evaluate_vendor.py   # Vendor scoring tool
│   │       ├── compare_proposals.py # Proposal comparison tool
│   │       ├── analyze_spend.py     # Spend analytics tool
│   │       ├── benchmark_price.py   # Price benchmarking tool
│   │       ├── assess_supplier_risk.py  # Risk assessment tool
│   │       ├── optimize_order.py    # PO optimization tool
│   │       ├── calculate_tco.py     # TCO calculation tool
│   │       └── recommend_strategy.py # Category strategy tool
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/                      # Model Context Protocol server
│   ├── server.py                    # MCP JSON-RPC server (stdio transport)
│   ├── handlers.py                  # Tool handler mapping for MCP
│   ├── requirements.txt
│   └── Dockerfile
├── ui/                              # React frontend
│   ├── src/
│   │   ├── App.tsx                  # Main app with view routing
│   │   ├── api.ts                   # API client functions
│   │   ├── types.ts                 # TypeScript type definitions
│   │   ├── components/
│   │   │   ├── Layout.tsx           # Sidebar navigation + AI chat panel
│   │   │   ├── SpendDashboard.tsx   # Spend KPIs, category/compliance charts, trends
│   │   │   ├── VendorScorecard.tsx  # Radar chart vendor evaluation with classification
│   │   │   ├── RFPWorkbench.tsx     # RFP table with status filters
│   │   │   ├── ProposalComparison.tsx # Side-by-side scoring with recommendation
│   │   │   ├── PriceAnalysis.tsx    # Benchmark bars, commodity trends, cost breakdown
│   │   │   ├── RiskHeatmap.tsx      # Color-coded risk matrix with alerts
│   │   │   ├── OrderOptimizer.tsx   # Consolidation, blanket, payment analysis
│   │   │   ├── SavingsTracker.tsx   # Pipeline funnel, initiatives table
│   │   │   └── AuditLog.tsx         # Filterable audit trail
│   │   └── hooks/                   # React data hooks
│   ├── package.json
│   ├── vite.config.ts
│   └── tailwind.config.js
├── tests/                           # 235+ test functions across 12 test files
│   ├── conftest.py                  # Shared fixtures (DB, auth, HTTP client)
│   ├── test_vendor_evaluator.py     # 30 tests: scoring, classification, comparison
│   ├── test_rfp_analyzer.py         # 22 tests: compliance, scoring, recommendation
│   ├── test_spend_analyzer.py       # 27 tests: cube, maverick, tail, savings, YoY
│   ├── test_price_benchmarker.py    # 22 tests: should-cost, benchmark, landed, variance
│   ├── test_risk_assessor.py        # 22 tests: financial, geo, concentration, composite
│   ├── test_po_optimizer.py         # 22 tests: consolidation, blanket, payment, split
│   ├── test_tco.py                  # 16 tests: NPV, lifecycle, server comparison
│   ├── test_agent.py                # 20 tests: formatting, registry, agent loop
│   ├── test_routes.py               # 25 tests: auth, vendors, RFPs, orders
│   ├── test_audit.py                # 15 tests: logging, filtering, summary
│   ├── test_mcp_server.py           # 16 tests: init, tools, calls, edge cases
│   └── test_integration.py          # 15 tests: cross-service scenarios
├── terraform/                       # AWS infrastructure
│   ├── main.tf                      # ECS Fargate, RDS, ALB, IAM, CloudWatch
│   ├── variables.tf
│   └── outputs.tf
├── docker-compose.yml               # Full stack: backend, MCP, UI, PostgreSQL
└── README.md
```

## RBAC (Role-Based Access Control)

| Role | Permissions |
|------|------------|
| **Admin** | Full access to all endpoints |
| **CPO** (Chief Procurement Officer) | All procurement operations, audit access, vendor deactivation |
| **Category Manager** | Vendor evaluation, RFP management, analytics, order approval |
| **Buyer** | Vendor creation, order management, spend recording |
| **Requisitioner** | Order receiving, basic viewing |

Role hierarchy is enforced: higher roles inherit all lower-role permissions.

## AI Agent Tools

The agent exposes 8 tools through the Bedrock Converse API:

| Tool | Description |
|------|------------|
| `evaluate_vendor` | Multi-criteria vendor scoring with configurable weights |
| `compare_proposals` | Side-by-side RFP response comparison and ranking |
| `analyze_spend` | Spend cube analysis with maverick/tail spend detection |
| `benchmark_price` | Market price comparison with should-cost modeling |
| `assess_supplier_risk` | Five-dimensional risk assessment with Altman Z-score |
| `optimize_order` | PO consolidation, blanket orders, payment optimization |
| `calculate_tco` | Total Cost of Ownership with NPV analysis |
| `recommend_strategy` | Kraljic matrix category strategy recommendation |

The agent uses a tool-use loop: it reasons about the user's question, selects appropriate tools, executes them, and synthesizes results into actionable recommendations.

## Quick Start

### Prerequisites
- Python 3.12+
- Node.js 20+
- Docker (optional, for full stack)
- AWS credentials with Bedrock access (optional, for AI features)

### Development Setup

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend (separate terminal)
cd ui
npm install
npm run dev

# Run tests
cd ..
PYTHONPATH=backend pytest tests/ -v --tb=short
```

### Docker Compose

```bash
# Set environment variables
export AWS_ACCESS_KEY_ID=your-key
export AWS_SECRET_ACCESS_KEY=your-secret
export JWT_SECRET=$(openssl rand -hex 32)

# Start all services
docker-compose up -d

# Access:
# - UI: http://localhost:5173
# - API: http://localhost:8000/docs
# - MCP: stdio on port 8001
```

### MCP Configuration (Claude Desktop)

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "procurement-agent": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "cwd": "/path/to/procurement-agent"
    }
  }
}
```

## Test Scenarios

### IT Hardware Procurement
Server vendor selection comparing Dell Enterprise vs BudgetServers on TCO:
- Purchase price + 5-year support + power + rack space
- Dell: Higher upfront ($25K) but lower 5-year TCO due to better support and reliability
- BudgetServers: Lower upfront ($22K) but higher operational costs

### Raw Materials Sourcing
Steel supplier evaluation with dual-source strategy:
- Should-cost model using commodity indices (hot rolled steel at $750/ton)
- Landed cost comparison China vs Mexico (freight, duties, insurance)
- Concentration risk assessment and alternative qualification

### Professional Services RFP
Consulting firm selection with qualitative + quantitative scoring:
- McKBain Consulting: Higher price but 15 years experience, full compliance
- Budget Advisors: Lower price but fails mandatory requirement (industry experience)
- AI recommendation: Award to McKBain with rationale

### MRO Consolidation
Tail spend cleanup from 500 vendors to 50:
- 50 small vendors account for <5% of MRO spend but 90% of vendor management effort
- Consolidation savings estimated at 15% through volume leverage
- P-card programs recommended for sub-$5K transactions

### Strategic Sourcing
Packaging materials category strategy using Kraljic matrix:
- Supply risk: 35 (moderate), Profit impact: 65 (high) -> Leverage quadrant
- Recommended: Competitive bidding, 2-3 preferred vendors, should-cost negotiation
- Contract expiring in 4 months: start sourcing process immediately

## API Documentation

When the backend is running, interactive API documentation is available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Infrastructure

The Terraform configuration provisions:
- **ECS Fargate** cluster with auto-scaling
- **RDS PostgreSQL 16** with encryption and automated backups
- **Application Load Balancer** with health checks
- **IAM roles** with least-privilege Bedrock access
- **CloudWatch** log groups with 30-day retention
- **Security groups** for network isolation
- **VPC** private subnets for compute, public for ALB

## Environment Variables

| Variable | Description | Default |
|----------|------------|---------|
| `DATABASE_URL` | Database connection string | `sqlite+aiosqlite:///./procurement.db` |
| `JWT_SECRET` | Secret key for JWT tokens | (required in production) |
| `AWS_REGION` | AWS region for Bedrock | `us-east-1` |
| `AWS_ACCESS_KEY_ID` | AWS access key | (from environment/role) |
| `AWS_SECRET_ACCESS_KEY` | AWS secret key | (from environment/role) |
| `BEDROCK_MODEL_ID` | Bedrock model identifier | `anthropic.claude-3-5-sonnet-20241022-v2:0` |
| `CORS_ORIGINS` | Allowed CORS origins | `http://localhost:5173,http://localhost:3000` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `ENVIRONMENT` | Deployment environment | `development` |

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
