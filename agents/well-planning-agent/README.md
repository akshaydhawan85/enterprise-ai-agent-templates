# Well Planning AI Agent

An enterprise AI agent for oil and gas well planning that automates drilling program optimization, directional well trajectory design, casing string engineering, drilling fluid selection, cost estimation (AFE), risk assessment, formation pressure analysis, and regulatory compliance. Powered by AWS Bedrock Claude for geological analysis and drilling engineering recommendations.

## Architecture Overview

```
                              +------------------+
                              |   React UI       |
                              |   (Vite + TS)    |
                              +--------+---------+
                                       |
                                       | REST API
                                       v
+------------------+          +------------------+          +------------------+
|  MCP Server      |          |   FastAPI        |          |  AWS Bedrock     |
|  (stdio)         +--------->+   Backend        +--------->+  Claude          |
|  Claude Desktop  |          |   (async)        |          |  (Converse API)  |
+------------------+          +--------+---------+          +------------------+
                                       |
                              +--------+---------+
                              |   PostgreSQL     |
                              |   (asyncpg)      |
                              +------------------+
```

The system consists of four components:

1. **Backend** -- FastAPI application with async SQLAlchemy, JWT authentication, RBAC, and an agent loop that communicates with AWS Bedrock Claude using the Converse API with tool use.
2. **MCP Server** -- Model Context Protocol server that exposes the same drilling engineering tools to MCP-compatible clients (Claude Desktop, Cursor, etc.).
3. **UI** -- React + TypeScript + Vite + Tailwind CSS application with Recharts-based visualizations for trajectory plots, casing schematics, mud weight windows, cost curves, risk matrices, and formation profiles.
4. **Terraform** -- Infrastructure-as-Code for AWS deployment (ECS Fargate, RDS, ElastiCache, ALB, CloudFront, S3).

## Domain Expertise

### Trajectory Planning (Minimum Curvature Method)

The agent designs directional well paths for vertical, S-curve, J-curve, horizontal, and extended-reach wells. Survey points are computed using the minimum curvature method:

- **Position deltas**:
  - delta_N = (delta_MD / 2) * (sin(I1)*cos(A1) + sin(I2)*cos(A2)) * RF
  - delta_E = (delta_MD / 2) * (sin(I1)*sin(A1) + sin(I2)*sin(A2)) * RF
  - delta_TVD = (delta_MD / 2) * (cos(I1) + cos(I2)) * RF
- **Ratio factor**: RF = (2 / DL) * tan(DL / 2), where DL is the dogleg angle
- **Dogleg severity**: Reported in degrees per 100 ft, with typical maximums of 3-5 deg/100ft
- **Torque and drag**: Side-force model with configurable friction factors (0.2-0.35 cased, 0.25-0.45 open hole)
- **Anti-collision**: 3D Euclidean closest approach distance to offset wells

### Casing Design (API 5CT)

Full burst, collapse, tension, and biaxial (von Mises) analysis:

- **Burst**: Barlow's formula with 87.5% wall tolerance. Design load is gas kick at surface. Safety factor >= 1.10.
- **Collapse**: API 5C3 four-region model (yield, plastic, transition, elastic). Design load is full evacuation. Safety factor >= 1.00.
- **Tension**: Body yield strength * cross-sectional area. Includes buoyancy and overpull. Safety factor >= 1.60.
- **Biaxial**: Von Mises ellipse -- axial tension reduces collapse resistance.
- **Grades**: H-40, J-55, K-55, N-80, L-80, C-90, C-95, T-95, P-110, Q-125, V-150.
- **Strings**: Conductor (30"), Surface (20"), Intermediate (13-3/8"), Production (9-5/8"), Liner (7").

### Drilling Fluids (Mud Engineering)

Three mud system types with full property calculation:

- **WBM (Water-Based Mud)**: Bentonite/polymer systems with KCl/glycol inhibition. Environmentally preferred.
- **OBM (Oil-Based Mud)**: Diesel or mineral oil base. Superior shale inhibition, lubricity, and thermal stability (400+ F).
- **SBM (Synthetic-Based Mud)**: Ester/olefin base. OBM performance with lower environmental impact.
- **ECD calculation**: ECD = MW + (annular pressure loss / 0.052 / TVD) using Bingham plastic model.
- **Mud weight window**: Ensures MW > pore pressure (prevent kicks) and ECD < fracture gradient (prevent losses).
- **Hydraulics**: Annular velocity, Reynolds number, flow regime, bit HSI, nozzle velocity.

### Cost Estimation (AFE)

Authorization for Expenditure (AFE) generation with:

- **Cost categories**: Rig (day rate * days), directional services, mud/chemicals, bits, logging, cementing, casing/tubing, completion, stimulation, facilities, overhead, contingency (10-20%).
- **Time-depth curve**: Planned depth vs days with drilling phases, flat time for casing/logging.
- **Cost per foot**: Total cost / total depth -- primary benchmarking metric.
- **NPT analysis**: Nonproductive time costing at full spread rate (1.3-1.8x rig day rate).
- **Industry benchmarks**: P10/P50/P90 cost-per-foot by depth range.

### Risk Assessment

Identification and scoring of eight drilling hazard categories:

| Category | Description | Key Mitigations |
|----------|-------------|-----------------|
| Lost Circulation | Fluid loss into formation | LCM pills, managed pressure drilling |
| Stuck Pipe | Differential or mechanical sticking | Keep pipe moving, minimize overbalance |
| Kick / Well Control | Formation fluid influx | Proper mud weight, BOP testing, flow checks |
| Wellbore Instability | Hole enlargement, breakout | Inhibitive mud, proper mud weight, limit exposure |
| Equipment Failure | Drill pipe, BHA, BOP failure | Preventive maintenance, inspection per API RP 7G-2 |
| H2S Exposure | Hydrogen sulfide gas hazard | Monitors, SCBA, NACE materials, scavengers |
| Shallow Water Flow | Deepwater shallow sand flow | Seismic hazard evaluation, pilot hole |
| Environmental | Spills, contamination, emissions | Containment, closed-loop systems, SPCC plan |

Risk matrix: 5x5 probability (1-5) x consequence (1-5), scored 1-25, color-coded green/yellow/orange/red.

### Formation Analysis (Eaton's Method)

Pore pressure and fracture gradient prediction:

- **Pore pressure (sonic)**: Pp = OBG - (OBG - Pp_normal) * (dt_normal / dt_observed)^3
- **Pore pressure (resistivity)**: Pp = OBG - (OBG - Pp_normal) * (R_observed / R_normal)^1.2
- **Fracture gradient**: Fg = (v / (1-v)) * (OBG - Pp) + Pp, where v = Poisson's ratio
- **Overburden gradient**: Integration of bulk density log
- **Geomechanics**: In-situ stress (sigma_H, sigma_h, sigma_v), Mohr-Coulomb breakout/fracture prediction
- **Mud weight window plot**: Classic depth vs gradient plot (pore pressure, frac gradient, overburden, mud weight)

### ROP Optimization

Rate of penetration optimization using modified Bourgoyne-Young model:

- **Bit selection**: PDC, roller cone, diamond impregnated by formation type
- **Drilling parameters**: WOB (weight on bit), RPM, flow rate
- **Formation-specific**: Recommendations for sandstone, shale, limestone, dolomite, salt, anhydrite, granite
- **MSE tracking**: Mechanical Specific Energy for real-time founder point detection

### Regulatory Compliance

State and federal regulation checking:

- **State agencies**: Texas RRC, Louisiana LDNR, New Mexico OCD, North Dakota DMR, Colorado ECMC
- **Federal offshore**: BSEE/BOEM, 30 CFR 250, SEMS
- **Coverage**: Permits, BOP requirements, casing rules, H2S regulations, environmental rules, reporting obligations
- **Permit checklists**: Auto-generated checklist with all required permits and certifications

## AI Agent Architecture

The Bedrock Converse agent loop implements a tool-use conversation pattern:

1. User message is sent to Claude via Bedrock Converse API with 8 tool definitions
2. Claude may request tool invocations (trajectory design, casing analysis, etc.)
3. Tool results are passed back to Claude for reasoning
4. Loop continues until Claude produces a final text response (up to 10 turns)
5. Response includes text, tool call history, and extracted recommendations

### Available Tools

| Tool | Description |
|------|-------------|
| `design_trajectory` | Compute directional survey points with torque/drag analysis |
| `design_casing` | Casing string design with burst/collapse/tension safety factors |
| `select_mud` | Drilling fluid selection, ECD calculation, mud weight window |
| `estimate_cost` | AFE generation with time-depth curve and cost breakdown |
| `assess_drilling_risk` | Risk register generation with mitigation plans |
| `analyze_formation` | Pore pressure prediction and fracture gradient estimation |
| `optimize_rop` | Bit selection, WOB/RPM optimization, ROP prediction |
| `check_regulations` | State/federal regulatory requirements and permit checklist |

## Data Model

### Core Tables

- **users** -- Authentication with bcrypt passwords, JWT tokens, RBAC roles
- **wells** -- Well programs with location, type, depth, status, operator
- **trajectories** -- Versioned survey points with torque/drag and anti-collision results
- **casing_designs** -- Versioned casing strings with burst/collapse/tension ratings
- **mud_programs** -- Hole section mud programs with ECD and additives
- **cost_estimates** -- AFE estimates with time-depth curves and breakdowns
- **risk_assessments** -- Scored risks with mitigations and monitoring plans
- **permits** -- Regulatory permits with status tracking
- **formation_tops** -- Formation properties (lithology, pore pressure, frac gradient)
- **audit_log** -- Full audit trail of all entity changes

### RBAC Roles

| Role | Permissions |
|------|-------------|
| `drilling_engineer` | Full CRUD on wells, trajectories, casing, mud, costs |
| `geologist` | Read/write formations, read all engineering data |
| `reservoir_engineer` | Read/write wells and costs, read engineering data |
| `hse_manager` | Read/write risks, read all data, access audit logs |
| `admin` | Full access including user management and audit logs |

## Project Structure

```
well-planning-agent/
  backend/
    app/
      main.py                    FastAPI application with lifespan management
      config.py                  Pydantic-settings configuration
      database.py                Async SQLAlchemy engine and session factory
      models.py                  ORM models (11 tables with relationships)
      schemas.py                 Pydantic request/response validation
      auth.py                    JWT + bcrypt + RBAC authorization
      routes/
        wells.py                 Well CRUD, formation tops, agent chat
        trajectory.py            Directional planning endpoints
        engineering.py           Casing and mud design endpoints
        costs.py                 AFE estimation and risk assessment endpoints
        audit.py                 Audit log query endpoints
      services/
        agent.py                 Bedrock Converse agent loop (tool use)
        trajectory_planner.py    Minimum curvature, torque/drag, anti-collision
        casing_designer.py       API 5CT burst/collapse/tension/biaxial
        mud_engineer.py          WBM/OBM/SBM design, ECD, hydraulics
        cost_estimator.py        AFE generation, time-depth curve, benchmarks
        risk_assessor.py         8-category risk register, 5x5 matrix
        formation_analyzer.py    Eaton pore pressure, frac gradient, geomechanics
        audit_service.py         Audit trail recording
      tools/
        tool_registry.py         Bedrock tool definitions and dispatch
        design_trajectory.py     Trajectory tool handler
        design_casing.py         Casing tool handler
        select_mud.py            Mud selection tool handler
        estimate_cost.py         Cost estimation tool handler
        assess_drilling_risk.py  Risk assessment tool handler
        analyze_formation.py     Formation analysis tool handler
        optimize_rop.py          ROP optimization tool handler
        check_regulations.py     Regulatory compliance tool handler
    requirements.txt
    Dockerfile
  mcp_server/
    server.py                    MCP stdio server with 8 tools
    handlers.py                  MCP tool handler wrappers
    requirements.txt
    Dockerfile
  ui/
    src/
      main.tsx                   React entry point
      App.tsx                    Router configuration
      api.ts                     Axios API client with JWT interceptors
      types.ts                   TypeScript type definitions
      components/
        Layout.tsx               App shell with navigation
        WellDashboard.tsx        Well program grid with filters
        TrajectoryViewer.tsx     3D trajectory plots (VS view, plan view, DLS)
        CasingSchematic.tsx      Concentric casing visualization + safety factors
        MudProgram.tsx           Mud weight window bars + section cards
        CostTracker.tsx          Time-depth curve + cost breakdown charts
        RiskMatrix.tsx           5x5 heat map + risk register cards
        FormationProfile.tsx     Pressure vs depth plot (PP, FG, OBG, MW)
        AuditLog.tsx             Filterable audit trail table
      hooks/
        useWells.ts              Well data fetching hook
        useTrajectory.ts         Trajectory data fetching hook
        useCosts.ts              Cost estimate fetching hook
    package.json
    tsconfig.json
    vite.config.ts
    tailwind.config.js
  terraform/
    main.tf                      VPC, RDS, ElastiCache, ECR, ECS, ALB, CloudFront, S3
    variables.tf                 Configurable parameters
    outputs.tf                   Infrastructure outputs
  docker-compose.yml             Local development environment
```

## Getting Started

### Prerequisites

- Docker and Docker Compose
- AWS account with Bedrock Claude access (for AI features)
- Node.js 20+ (for UI development without Docker)
- Python 3.12+ (for backend development without Docker)

### Quick Start with Docker Compose

```bash
# Clone and navigate to the project
cd well-planning-agent

# Start all services (PostgreSQL, Redis, Backend, UI)
docker compose up

# The services will be available at:
#   Backend API:  http://localhost:8000
#   API Docs:     http://localhost:8000/docs
#   UI:           http://localhost:5173
```

### Local Development (without Docker)

**Backend:**

```bash
cd backend

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export DATABASE_URL=postgresql+asyncpg://wellplan:wellplan@localhost:5432/wellplan
export AWS_REGION=us-east-1
export JWT_SECRET_KEY=dev-secret-change-in-production

# Start the server
uvicorn app.main:app --reload --port 8000
```

**UI:**

```bash
cd ui

# Install dependencies
npm install

# Start development server
npm run dev
```

### MCP Server (for Claude Desktop)

Add to your Claude Desktop configuration (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "well-planning": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "cwd": "/path/to/well-planning-agent"
    }
  }
}
```

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://wellplan:wellplan@localhost:5432/wellplan` | PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection string |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `AWS_ACCESS_KEY_ID` | (empty) | AWS credentials (or use IAM role) |
| `AWS_SECRET_ACCESS_KEY` | (empty) | AWS credentials (or use IAM role) |
| `BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514` | Bedrock model ID |
| `JWT_SECRET_KEY` | `dev-secret-change-in-production` | JWT signing secret |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | Allowed CORS origins |
| `ENVIRONMENT` | `development` | Environment name |
| `LOG_LEVEL` | `INFO` | Python logging level |

## API Reference

### Authentication

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/auth/register` | POST | Register new user |
| `/api/auth/login` | POST | Login and receive JWT |
| `/api/auth/me` | GET | Get current user info |

### Wells

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/wells` | GET | List wells (paginated, filterable) |
| `/api/wells` | POST | Create a new well |
| `/api/wells/{id}` | GET | Get well details |
| `/api/wells/{id}` | PATCH | Update well fields |
| `/api/wells/{id}` | DELETE | Delete well (admin only) |
| `/api/wells/{id}/formations` | GET/POST | Formation tops management |
| `/api/wells/{id}/chat` | POST | Chat with AI agent about this well |

### Trajectory

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/wells/{id}/trajectories` | GET | List all trajectory versions |
| `/api/wells/{id}/trajectories` | POST | Design new trajectory |
| `/api/wells/{id}/trajectories/active` | GET | Get active trajectory |

### Engineering

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/wells/{id}/engineering/casing` | GET/POST | Casing design CRUD |
| `/api/wells/{id}/engineering/mud` | GET/POST | Mud program CRUD |

### Costs & Risk

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/wells/{id}/costs` | GET/POST | Cost estimates |
| `/api/wells/{id}/risks` | GET/POST | Risk assessments |

### Agent

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/chat` | POST | General AI agent chat |

### Audit

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/audit` | GET | List audit entries (admin/HSE) |
| `/api/audit/entity/{type}/{id}` | GET | Entity audit trail |

## Deployment

### AWS Infrastructure (Terraform)

```bash
cd terraform

# Initialize
terraform init

# Plan
terraform plan -var="db_password=YourSecurePassword" -var="environment=production"

# Apply
terraform apply -var="db_password=YourSecurePassword" -var="environment=production"
```

The Terraform configuration provisions:
- VPC with public/private subnets across 2 AZs
- RDS PostgreSQL 16 (Multi-AZ in production)
- ElastiCache Redis 7 (2 nodes in production)
- ECR repository for Docker images
- ECS Fargate cluster with task definition and service
- Application Load Balancer with HTTPS
- CloudFront distribution for UI static hosting
- S3 bucket for UI assets
- IAM roles with Bedrock access policy

### CI/CD Deployment

```bash
# Build and push Docker image
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account>.dkr.ecr.us-east-1.amazonaws.com
docker build -t well-planning-agent-backend ./backend
docker tag well-planning-agent-backend:latest <account>.dkr.ecr.us-east-1.amazonaws.com/well-planning-agent/backend:latest
docker push <account>.dkr.ecr.us-east-1.amazonaws.com/well-planning-agent/backend:latest

# Update ECS service
aws ecs update-service --cluster well-planning-agent-cluster --service well-planning-agent-backend --force-new-deployment

# Build and deploy UI
cd ui
npm run build
aws s3 sync dist/ s3://well-planning-agent-ui-production/ --delete
aws cloudfront create-invalidation --distribution-id <dist-id> --paths "/*"
```

## Engineering Formulas Reference

### Minimum Curvature Method
```
Dogleg angle: cos(DL) = cos(I2-I1) - sin(I1)*sin(I2)*(1-cos(A2-A1))
Ratio factor: RF = (2/DL) * tan(DL/2)
delta_N = (dMD/2) * (sin(I1)*cos(A1) + sin(I2)*cos(A2)) * RF
delta_E = (dMD/2) * (sin(I1)*sin(A1) + sin(I2)*sin(A2)) * RF
delta_TVD = (dMD/2) * (cos(I1) + cos(I2)) * RF
DLS = degrees(DL) / dMD * 100  [deg/100ft]
```

### Casing Design
```
Burst (Barlow):   P_burst = 2 * Yp * t / OD * 0.875
Collapse (API):   Four-region model (yield/plastic/transition/elastic)
Tension (body):   F_yield = Yp * A_cross_section
Biaxial:          C_reduced = C_original * sqrt(1 - 0.75*(Sa)^2) - 0.5*Sa
Buoyancy:         BF = 1 - MW/65.5
```

### ECD and Hydraulics
```
ECD = MW + (dP_annular / 0.052 / TVD)
Annular velocity: Va = Q / A_annular
Pressure gradient: dp/dL = (PV*Va)/(1000*(Dh-Dp)^2) + YP/(200*(Dh-Dp))
```

### Formation Pressure
```
Pore pressure (Eaton sonic): Pp = OBG - (OBG-Pp_n) * (dt_n/dt_obs)^3
Fracture gradient (Eaton):   Fg = (v/(1-v)) * (OBG-Pp) + Pp
Overburden:                  OBG = integral(rho_bulk * 0.4335) / (0.052*depth)
```

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Backend Framework | FastAPI 0.115 (Python 3.12) |
| Database | PostgreSQL 16 (asyncpg + SQLAlchemy 2.0) |
| Cache | Redis 7 |
| AI/LLM | AWS Bedrock Claude (Converse API with tool use) |
| MCP Server | Python MCP SDK (stdio transport) |
| Frontend | React 18 + TypeScript + Vite 6 |
| Styling | Tailwind CSS 3.4 |
| Charts | Recharts 2.15 |
| Auth | JWT (python-jose) + bcrypt (passlib) |
| Infrastructure | Terraform (AWS: ECS Fargate, RDS, ElastiCache, ALB, CloudFront) |
| Containers | Docker + Docker Compose |

## License

Proprietary - Internal use only.

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
