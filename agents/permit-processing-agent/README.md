# Permit Processing AI Agent

An enterprise AI agent system for government agencies that automates building, zoning, and environmental permit application review, code compliance checking, plan review routing, inspection scheduling, and fee calculation. Powered by AWS Bedrock Claude for intelligent document analysis and code interpretation.

## Architecture Overview

```
                         +------------------+
                         |   React/Vite UI  |
                         |  (TypeScript +   |
                         |   Tailwind CSS)  |
                         +--------+---------+
                                  |
                                  v
                         +------------------+
                         |  FastAPI Backend  |
                         |  (Python 3.12)   |
                         +--------+---------+
                                  |
                    +-------------+-------------+
                    |                           |
                    v                           v
           +----------------+          +----------------+
           | AWS Bedrock    |          | PostgreSQL     |
           | Claude (AI)    |          | (AsyncPG)      |
           +----------------+          +----------------+
                    |
                    v
           +----------------+
           | MCP Server     |
           | (Tool Access)  |
           +----------------+
```

## Key Features

### Permit Application Intake
- **Automated completeness checking** against required document lists per permit type (building, electrical, plumbing, mechanical, grading, sign, fence, pool)
- **OTC vs plan check categorization** based on project description keywords (water heater, re-roof, solar, EV charger) and valuation thresholds ($5,000)
- **Intelligent review routing** to discipline reviewers (structural, fire, electrical, plumbing, zoning, environmental, accessibility, energy) based on permit type, building subtype, and project scale
- **Building subtypes**: new construction, addition, remodel, demolition, tenant improvement, ADU

### Zoning Compliance
- **12 zoning districts** with complete dimensional standards: R-1 through R-4 (residential), C-1 through C-3 (commercial), M-1/M-2 (industrial), PD (planned development), OS (open space), MU (mixed use)
- **Dimensional checks**: front/side/rear setbacks, height limits (25-65 ft), FAR (0.1-3.0), lot coverage (10-80%)
- **Land use table** with permitted, conditional, accessory, and not-permitted classifications
- **Parking requirements** by use type: residential (2/unit), retail (1/250sf), office (1/300sf), restaurant (1/100sf), ADU (exempt)
- **Variance identification** with itemized list of non-compliant items

### Building Code Review (IBC 2021)
- **Occupancy classification**: A (assembly), B (business), E (educational), F (factory), H (hazardous), I (institutional), M (mercantile), R (residential), S (storage), U (utility)
- **Construction type**: I-A through V-B with allowable area/height tables
- **Sprinkler modifications**: +200% area increase, +1 story allowance
- **Means of egress**: occupant load factors (5-300 sf/person), exit width calculations (0.2-0.3 in/occupant), travel distance (200-300 ft), exit count requirements (1-4 based on occupant load thresholds at 50, 500, 1000)
- **Fire separation ratings**: 1-4 hour requirements between occupancy groups per IBC Table 508.4
- **Accessibility (ADA/ICC A117.1)**: accessible parking ratios, 32" minimum door width, elevator requirements for multi-story
- **Energy code (IECC)**: R-value requirements by climate zone (1-8) for ceiling, wall, floor, and basement insulation

### Fee Calculation
- **ICC valuation-based schedule**: 8-tier progressive fee table from $0-$1M+ with per-$1,000 incremental rates
- **Plan check fee**: 65% of building permit fee (configurable)
- **Technology surcharge**: 4% of subtotal (configurable)
- **Flat fees**: electrical ($125), plumbing ($125), mechanical ($125), grading ($50-500 by cubic yards), sign ($150), fence ($75), pool ($250)
- **Electrical service fees**: by amperage (100A: $75, 200A: $100, 400A: $150, 600A: $200)
- **Fee waivers**: government projects, affordable housing, solar installations
- **Refund policy**: 80% if no review started, 50% if review in progress, 0% after approval

### Inspection Scheduling
- **Required inspections** per permit type: building (foundation, framing, insulation, drywall, final), electrical (underground, rough, service, final), plumbing (underground, rough, water test, final), mechanical (rough, final)
- **Sequencing enforcement**: foundation before framing, rough before cover-up, all disciplines before final
- **Inspector capacity management**: configurable daily max (default 10), automatic overflow to next available day
- **Weekend exclusion**: scheduling skips Saturday and Sunday
- **Geographic assignment**: area-based inspector routing (north, south, east, west, central)
- **Result tracking**: Pass, Fail (with correction items), Partial (some items pass), Not Ready, Cancelled
- **Re-inspection fees**: applied for second+ inspections on failed items

### Timeline Estimation
- **Complexity scoring** (0-10 scale) based on: project valuation, building area, number of stories, building subtype, discipline count, department workload
- **Phase breakdown**: intake (2-3 days), plan review (5-30+ days), corrections (0-5 days), approval (2 days)
- **SLA target tracking**: 10-30 business days by permit type with within/exceed SLA indicator
- **Discipline duration estimates**: structural (10 days), fire (7), environmental (15), others (3-5)
- **Business day calculation**: skips weekends, accurate completion date projection

### Environmental Review
- **NEPA categories**: Categorical Exclusion (CatEx) for minor/solar/interior work, Environmental Assessment (EA) for wetlands/species/historical triggers, Environmental Impact Statement (EIS) for large disturbance (>10 acres) or combined triggers
- **Section 404 Clean Water Act**: wetland delineation, 100-ft buffer zones, mitigation ratios
- **Section 7 ESA**: endangered species biological assessment, avoidance measures
- **Section 106 NHPA**: historical review for 50+ year buildings, SHPO consultation
- **Stormwater**: NPDES permit for 1+ acre disturbance, SWPPP requirements, LID measures for >5000 sqft impervious
- **Flood zones**: FEMA zones A/AE/AH/AO/V/VE, ASCE 24 construction, base flood elevation

### AI Agent (AWS Bedrock)
- **Converse API integration** with tool-use loop for multi-step analysis
- **8 registered tools**: check_completeness, check_zoning, review_building_code, calculate_fees, route_review, schedule_inspection, estimate_timeline, check_environmental
- **Comprehensive application analysis**: automated review of all compliance areas with code section citations
- **Conversation history**: multi-turn interactions with context persistence
- **Configurable**: model ID, temperature, max tokens via environment variables

### Audit Trail
- **9 action types**: create, update, delete, status_change, review_decision, inspection_result, fee_calculation, payment, ai_analysis
- **Entity tracking**: indexed by entity type and ID for fast lookups
- **User attribution**: user ID, email, IP address on every entry
- **Query capabilities**: by entity, by user, by date range, by action type, with pagination

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, TypeScript, Vite 6, Tailwind CSS 3 |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 (async), Pydantic 2 |
| Database | PostgreSQL 16 with asyncpg driver |
| AI | AWS Bedrock (Claude Converse API) |
| Auth | JWT (PyJWT + bcrypt), RBAC with 5 roles |
| MCP | JSON-RPC stdio server with 8 tools |
| Infra | Docker Compose, Terraform (AWS ECS Fargate, RDS, ALB, ECR) |
| Testing | pytest with 240+ test functions |

## Project Structure

```
permit-processing-agent/
├── backend/                    # FastAPI application
│   ├── app/
│   │   ├── main.py            # Application factory, auth endpoints, health check
│   │   ├── config.py          # Environment-based settings (AWS, DB, Auth, MCP, Permit rules)
│   │   ├── models.py          # 10 SQLAlchemy models, 17 enums (permits, reviews, inspections, fees, audit)
│   │   ├── schemas.py         # 25+ Pydantic request/response schemas
│   │   ├── database.py        # Async engine, session factory, init/close lifecycle
│   │   ├── auth.py            # JWT tokens, bcrypt hashing, RBAC role checkers
│   │   ├── routes/            # 5 route modules (applications, reviews, inspections, fees, audit)
│   │   ├── services/          # 7 business logic services
│   │   └── tools/             # 8 agent tools + registry
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/                 # MCP protocol server
│   ├── server.py              # JSON-RPC handler, stdio transport
│   ├── handlers.py            # Tool dispatch to backend services
│   └── Dockerfile
├── ui/                         # React SPA
│   ├── src/
│   │   ├── App.tsx            # Route definitions
│   │   ├── api.ts             # Axios client with auth interceptor
│   │   ├── types.ts           # TypeScript interfaces matching backend schemas
│   │   ├── components/        # 9 page components
│   │   └── hooks/             # 3 data-fetching hooks
│   ├── package.json
│   └── vite.config.ts
├── tests/                      # 240+ pytest functions across 11 test files
├── terraform/                  # AWS infrastructure (VPC, RDS, ECS, ALB, ECR, IAM)
├── docker-compose.yml
└── README.md
```

## User Roles (RBAC)

| Role | Permissions |
|------|------------|
| `applicant` | Create/view own applications, estimate fees, check status |
| `plan_reviewer` | View/update assigned reviews, run code checks |
| `inspector` | View/update assigned inspections, record results |
| `building_official` | All reviewer + inspector permissions, approve/deny |
| `admin` | Full system access, user management, audit logs |

## Getting Started

### Prerequisites
- Python 3.12+
- Node.js 20+
- PostgreSQL 16+ (or Docker)
- AWS account with Bedrock access (for AI features)

### Local Development

```bash
# 1. Start database
docker compose up db -d

# 2. Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 3. Frontend
cd ui
npm install
npm run dev

# 4. Run tests
cd tests
pip install pytest pytest-asyncio
pytest -v
```

### Docker Compose (Full Stack)

```bash
docker compose up --build
```

- Backend API: http://localhost:8000
- Frontend UI: http://localhost:5173
- API docs: http://localhost:8000/docs

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://permit:permit@localhost:5432/permit_processing` | Database connection |
| `JWT_SECRET_KEY` | `dev-secret-change-in-production` | JWT signing secret |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `BEDROCK_MODEL_ID` | `anthropic.claude-3-sonnet-20240229-v1:0` | Claude model identifier |
| `BEDROCK_MAX_TOKENS` | `4096` | Max response tokens |
| `BEDROCK_TEMPERATURE` | `0.1` | Model temperature |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated CORS origins |
| `MAX_INSPECTIONS_PER_DAY` | `10` | Inspector daily capacity |
| `PLAN_CHECK_FEE_RATIO` | `0.65` | Plan check fee as ratio of building fee |
| `TECHNOLOGY_SURCHARGE_RATE` | `0.04` | Technology surcharge percentage |

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login and get JWT tokens

### Applications
- `POST /api/applications` - Create application (runs intake process)
- `GET /api/applications` - List with pagination and status filter
- `GET /api/applications/{id}` - Get single application
- `PATCH /api/applications/{id}` - Update application
- `POST /api/applications/{id}/analyze` - AI analysis (staff only)

### Reviews
- `POST /api/reviews` - Create plan review assignment
- `GET /api/reviews` - List reviews with filters
- `PATCH /api/reviews/{id}` - Update review status/comments

### Inspections
- `POST /api/inspections` - Schedule inspection
- `GET /api/inspections` - List with filters
- `PATCH /api/inspections/{id}` - Record result

### Fees
- `POST /api/fees/estimate` - Estimate fees (no record created)
- `POST /api/fees/{application_id}/calculate` - Calculate and save
- `GET /api/fees/{application_id}` - Get fee records
- `POST /api/fees/{fee_id}/pay` - Record payment

### Audit
- `GET /api/audit` - Search audit logs
- `GET /api/audit/entity/{type}/{id}` - Entity audit history
- `GET /api/audit/recent` - Recent entries

## Testing

The test suite contains 240+ test functions organized across 11 files:

| Test File | Count | Coverage Area |
|-----------|-------|--------------|
| `test_intake_processor.py` | 27 | Completeness, categorization, routing |
| `test_zoning_checker.py` | 30 | Use permissions, setbacks, FAR, parking, full compliance |
| `test_code_reviewer.py` | 29 | IBC area/height, egress, fire, ADA, energy |
| `test_fee_calculator.py` | 24 | Valuation fees, flat fees, waivers, refunds |
| `test_inspection_scheduler.py` | 22 | Sequencing, scheduling, capacity, results |
| `test_timeline_estimator.py` | 22 | Complexity scoring, SLA, business days |
| `test_environmental.py` | 22 | NEPA, wetlands, ESA, historical, stormwater, flood |
| `test_agent.py` | 20 | Tool registry, agent loop, Bedrock integration |
| `test_routes.py` | 25 | Auth, schemas, role checkers |
| `test_audit.py` | 15 | Audit logging, action types, queries |
| `test_mcp_server.py` | 16 | Protocol, tool dispatch, handlers |
| `test_integration.py` | 18 | Single-family, commercial, mixed-use, solar, ADU scenarios |

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_zoning_checker.py -v

# Run with coverage
pytest tests/ --cov=backend/app --cov-report=html
```

## Deployment (AWS)

### Terraform

```bash
cd terraform
terraform init
terraform plan -var="db_password=YOUR_PASSWORD" -var="jwt_secret_key=YOUR_SECRET"
terraform apply
```

Provisions:
- VPC with public/private subnets across 2 AZs
- RDS PostgreSQL 16 (Multi-AZ in production)
- ECS Fargate cluster with auto-scaling
- Application Load Balancer with health checks
- ECR repositories for backend and UI images
- IAM roles with Bedrock invoke permissions
- CloudWatch log groups with 30-day retention

### CI/CD Pipeline

```bash
# Build and push
aws ecr get-login-password | docker login --username AWS --password-stdin $ECR_URL
docker build -t permit-backend ./backend
docker tag permit-backend:latest $ECR_URL/permit-processing/backend:latest
docker push $ECR_URL/permit-processing/backend:latest

# Force new deployment
aws ecs update-service --cluster permit-processing-cluster --service permit-processing-backend --force-new-deployment
```

## MCP Server Integration

The MCP server exposes all 8 permit processing tools via the Model Context Protocol for integration with Claude Desktop or other MCP-compatible clients.

```json
{
  "mcpServers": {
    "permit-processing": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "env": {}
    }
  }
}
```

### Available Tools

| Tool | Description |
|------|------------|
| `check_completeness` | Verify application has all required documents |
| `check_zoning` | Check zoning compliance (use, setbacks, height, FAR, parking) |
| `review_building_code` | IBC 2021 compliance (occupancy, area, egress, fire, ADA, energy) |
| `calculate_fees` | Calculate fees from ICC valuation table |
| `route_review` | Determine discipline reviewers |
| `schedule_inspection` | Schedule required inspections in sequence |
| `estimate_timeline` | Estimate processing timeline with SLA tracking |
| `check_environmental` | Assess NEPA/CEQA/wetlands/ESA requirements |

## Domain Reference

### ICC Valuation-Based Fee Schedule

| Valuation Range | Base Fee | Per $1,000 Over |
|----------------|----------|-----------------|
| $0 - $500 | $23.50 | - |
| $501 - $2,000 | $23.50 | $3.05 |
| $2,001 - $25,000 | $69.25 | $14.00 |
| $25,001 - $50,000 | $391.25 | $10.10 |
| $50,001 - $100,000 | $643.75 | $7.00 |
| $100,001 - $500,000 | $993.75 | $5.60 |
| $500,001 - $1,000,000 | $3,233.75 | $4.75 |
| Over $1,000,000 | $5,608.75 | $3.65 |

### Zoning Dimensional Standards (Selected)

| District | Front | Side | Rear | Height | FAR | Coverage |
|----------|-------|------|------|--------|-----|----------|
| R-1 | 25 ft | 5 ft | 20 ft | 35 ft | 0.4 | 40% |
| R-3 | 15 ft | 5 ft | 15 ft | 45 ft | 0.75 | 50% |
| C-2 | 10 ft | 0 ft | 10 ft | 55 ft | 2.0 | 70% |
| MU | 5 ft | 0 ft | 10 ft | 65 ft | 3.0 | 80% |

### Inspection Sequence (Building Permit)

```
Foundation -> Framing -> Insulation -> Drywall -> Final
```

Each inspection must pass before the next can be scheduled. Failed inspections require corrections and re-inspection (with fee for second+ attempts).

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
