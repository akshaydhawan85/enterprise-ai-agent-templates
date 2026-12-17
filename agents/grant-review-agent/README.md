# Grant Review AI Agent

An enterprise AI-powered grant application review system for government and nonprofit organizations. Automates eligibility verification, proposal scoring, budget analysis, compliance checking, conflict-of-interest detection, and narrative quality assessment using AWS Bedrock Claude.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Key Features](#key-features)
- [Domain Model](#domain-model)
- [Service Layer](#service-layer)
- [Agent Tools](#agent-tools)
- [API Endpoints](#api-endpoints)
- [Data Model](#data-model)
- [Frontend](#frontend)
- [MCP Server](#mcp-server)
- [Infrastructure](#infrastructure)
- [Setup and Installation](#setup-and-installation)
- [Configuration](#configuration)
- [Testing](#testing)
- [Regulatory References](#regulatory-references)
- [Security](#security)
- [Contributing](#contributing)

## Overview

The Grant Review AI Agent streamlines the federal grant review process by combining rule-based compliance checks with AI-powered narrative analysis. It supports the complete grant lifecycle from NOFO publication through application intake, eligibility screening, merit review, panel consensus, ranking, and award recommendation.

### Problem Statement

Federal grant programs receive hundreds to thousands of applications per funding cycle. Manual review is time-consuming, inconsistent, and prone to human error. Program officers spend weeks on eligibility screening alone. Reviewers apply evaluation criteria inconsistently across applications. Budget analysis requires deep knowledge of 2 CFR 200 cost principles that not all reviewers possess.

### Solution

This system automates the mechanical aspects of grant review while preserving human judgment for merit evaluation. The AI agent handles eligibility verification, budget compliance, and narrative quality assessment, freeing reviewers to focus on substantive merit evaluation and providing program officers with consistent, auditable review documentation.

## Architecture

```
+-------------------+     +------------------+     +------------------+
|                   |     |                  |     |                  |
|   React Frontend  +---->+  FastAPI Backend  +---->+  PostgreSQL DB   |
|   (Vite + TW)     |     |  (Async)         |     |  (Async)         |
|                   |     |                  |     |                  |
+-------------------+     +--------+---------+     +------------------+
                                   |
                          +--------v---------+
                          |                  |
                          |  AWS Bedrock     |
                          |  Claude (Agent)  |
                          |                  |
                          +--------+---------+
                                   |
                          +--------v---------+
                          |                  |
                          |  Tool Registry   |
                          |  (8 Tools)       |
                          |                  |
                          +------------------+

+-------------------+
|                   |
|  MCP Server       |
|  (stdio)          |
|                   |
+-------------------+
```

### Technology Stack

| Component | Technology |
|-----------|-----------|
| Backend API | Python 3.12, FastAPI, SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 16 with asyncpg driver |
| AI/NLP | AWS Bedrock Claude via Converse API |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Auth | JWT (PyJWT) with bcrypt password hashing |
| MCP Server | Python stdio transport (Model Context Protocol) |
| Infrastructure | AWS ECS Fargate, RDS, ALB, ECR |
| IaC | Terraform with AWS provider |
| Containerization | Docker, Docker Compose |

## Key Features

### 1. Eligibility Screening
Automated verification of 11 eligibility criteria against NOFO requirements:
- Entity type verification (501(c)(3), state/local government, tribal, educational, small business)
- SAM.gov active registration with expiration tracking
- UEI (Unique Entity Identifier) format validation (replaced DUNS April 2022)
- SAM.gov exclusion list check (debarment/suspension)
- Federal debt status verification
- Single audit requirement (2 CFR 200.501, $750,000 threshold)
- Cost sharing/matching fund verification with ratio calculation
- Geographic eligibility against program restrictions
- Required certifications and assurances (lobbying, debarment, drug-free workplace, civil rights)
- Award amount range verification
- Past performance evaluation on prior federal awards

Each check returns Pass, Fail, Warning, or N/A with detailed evidence and rationale.

### 2. Proposal Scoring
Rubric-based evaluation against five standard federal grant criteria with customizable weights:
- Merit/Significance (25%): problem importance, innovation, potential impact
- Approach/Methodology (30%): logic model, work plan, timeline, risk mitigation
- Organizational Capacity (20%): track record, key personnel, infrastructure
- Budget Justification (15%): cost reasonableness, resource allocation
- Evaluation Plan (10%): measurable outcomes, data collection, analysis methods

Features include:
- 5-point rubric scale (Excellent, Very Good, Good, Fair, Poor) with descriptors
- Weighted composite score (0-100) with automatic funding recommendation
- Multi-reviewer consensus calculation with agreement level assessment
- Reviewer calibration analysis (lenient/strict/calibrated) with Z-score normalization
- Per-criterion consensus tracking across the review panel
- Panel-wide statistics and score distribution analysis

### 3. Budget Analysis
Comprehensive budget review implementing 2 CFR 200 Subpart E cost principles:
- SF-424A category analysis (personnel, fringe, travel, equipment, supplies, contractual, construction, other direct, indirect)
- Allowability checking against 2 CFR 200.420-475 (entertainment, alcohol, lobbying, fines, bad debts, etc.)
- Prior approval identification (foreign travel, equipment >$5,000, pre-award costs)
- Salary reasonableness with program-specific caps (NIH $221,900)
- Indirect cost rate analysis (negotiated rate vs. 10% de minimis)
- Cost sharing/matching verification (cash and in-kind)
- Category allocation benchmarking against program norms
- Line-item-level analysis with allowability notes

### 4. Compliance Engine
2 CFR 200 (Uniform Guidance) compliance checking across seven areas:
- Administrative requirements (Subpart D): financial management, internal controls, records retention, property management
- Cost principles (Subpart E): allowable/unallowable costs, cost reasonableness
- Audit requirements (Subpart F): single audit threshold ($750,000), findings, corrective action
- Procurement standards: micro-purchase ($10,000), simplified acquisition ($250,000), competitive proposals
- Reporting: SF-425 financial reports, performance reports
- Closeout: 120-day final report deadline
- Subaward monitoring: pass-through entity responsibilities, FFATA reporting

Risk-based monitoring assigns grantees to low, moderate, or high risk based on compliance findings.

### 5. Conflict of Interest Detection
Automated COI screening between reviewers and applicant organizations:
- Financial conflicts: equity, consulting, advisory board positions
- Personal conflicts: family relationships, former colleagues, mentors
- Organizational conflicts: same institution, partner organizations, competitors
- Bias indicators: recent co-authorship (within 3 years), prior funding relationships

Automated mitigation recommendations: recusal, limited participation, or disclosure-only based on severity.

### 6. Narrative Assessment
AI-assisted evaluation of proposal narrative quality:
- Logic model completeness (inputs, activities, outputs, outcomes) with causal chain analysis
- SMART objectives scoring (Specific, Measurable, Achievable, Relevant, Time-bound)
- Evaluation plan assessment (process evaluation, outcome evaluation, data sources, methods)
- Sustainability plan analysis (funding strategy, institutional support, community engagement)
- Innovation assessment (novel approach indicators and evidence base)

### 7. Application Ranking
Automated ranking with funding line determination:
- Sort applications by composite score (highest to lowest)
- Calculate cumulative funding against available budget
- Determine funding line (last application whose cumulative total fits within funding)
- Generate above/below funding line indicators for each application

### 8. Panel Summary Report
Comprehensive narrative report generation for decision-makers including application overview, eligibility screening summary, scoring distribution, funding recommendations, ranked application list, and compliance notes.

## Domain Model

### Grant Program (NOFO/RFP)
Represents a funding opportunity with eligibility criteria, evaluation parameters, funding limits, and timeline.

### Application
A submitted grant application including applicant information, project narrative, budget, personnel, and certifications.

### Review
A reviewer's evaluation of an application, including per-criterion scores, overall assessment, and funding recommendation.

### Budget Item
Individual line items in the SF-424A budget form, categorized by cost type with allowability analysis.

### Compliance Check
Individual 2 CFR 200 compliance verification results with CFR references and corrective actions.

### Conflict Declaration
Reviewer COI disclosure with type classification, severity assessment, and mitigation determination.

### Narrative Assessment
AI-generated assessment of proposal narrative quality across five dimensions.

### Audit Log
Complete trail of all system actions for accountability and transparency.

## Service Layer

| Service | File | Purpose |
|---------|------|---------|
| Eligibility Checker | `eligibility_checker.py` | 11 checks against NOFO requirements |
| Proposal Scorer | `proposal_scorer.py` | Rubric scoring, calibration, consensus |
| Budget Analyzer | `budget_analyzer.py` | 2 CFR 200 cost principle analysis |
| Compliance Engine | `compliance_engine.py` | Uniform Guidance compliance |
| Conflict Checker | `conflict_checker.py` | COI detection and mitigation |
| Narrative Assessor | `narrative_assessor.py` | Logic model, SMART, evaluation plan |
| Audit Service | `audit_service.py` | Action logging and history queries |
| Agent | `agent.py` | Bedrock Converse agentic loop |

## Agent Tools

The Bedrock Converse agent has access to eight tools:

| Tool | Description |
|------|------------|
| `check_eligibility` | Verify applicant eligibility against NOFO requirements |
| `score_proposal` | Score against weighted evaluation criteria (0-100) |
| `analyze_budget` | Analyze budget for allowability, allocability, reasonableness |
| `check_compliance` | Check 2 CFR 200 compliance |
| `detect_conflicts` | Check reviewer-applicant conflicts of interest |
| `assess_narrative` | Evaluate proposal narrative quality |
| `rank_applications` | Rank all applications by composite score with funding line |
| `generate_summary` | Generate review panel summary report |

## API Endpoints

### Authentication
- `POST /api/auth/login` - Authenticate and receive JWT token
- `POST /api/auth/register` - Register new user

### Programs
- `POST /api/programs` - Create grant program
- `GET /api/programs` - List programs (filterable by status)
- `GET /api/programs/{id}` - Get program details
- `PATCH /api/programs/{id}` - Update program
- `GET /api/programs/{id}/stats` - Program statistics

### Applications
- `POST /api/applications` - Submit application
- `GET /api/applications` - List applications (filterable)
- `GET /api/applications/{id}` - Get application detail
- `PATCH /api/applications/{id}` - Update application
- `POST /api/applications/{id}/budget` - Add budget items
- `POST /api/applications/{id}/check-eligibility` - Run eligibility checks

### Reviews
- `POST /api/reviews` - Assign reviewer
- `GET /api/reviews` - List reviews
- `GET /api/reviews/{id}` - Get review with scores
- `POST /api/reviews/{id}/scores` - Submit scores
- `GET /api/reviews/application/{id}/consensus` - Get consensus

### Compliance
- `POST /api/compliance/{id}/check` - Run compliance checks
- `GET /api/compliance/{id}/checks` - Get compliance results
- `POST /api/compliance/conflicts` - Declare conflict
- `GET /api/compliance/conflicts` - List conflicts
- `PATCH /api/compliance/conflicts/{id}/clear` - Clear conflict
- `POST /api/compliance/{id}/narrative` - Run narrative assessment

### Audit
- `GET /api/audit` - Query audit log (admin)
- `GET /api/audit/resource/{type}/{id}` - Resource history
- `GET /api/audit/user/{id}` - User activity (admin)

### Agent
- `POST /api/agent/chat` - Chat with AI agent

## Data Model

The system uses 11 PostgreSQL tables with UUID primary keys:

- `users` - System users with role-based access
- `grant_programs` - Funding opportunities (NOFO/RFP)
- `applications` - Submitted grant applications
- `budget_items` - SF-424A budget line items
- `eligibility_checks` - Eligibility verification results
- `reviews` - Reviewer assignments and evaluations
- `review_scores` - Per-criterion scores for each review
- `compliance_checks` - 2 CFR 200 compliance results
- `conflict_declarations` - COI disclosures
- `narrative_assessments` - AI narrative quality assessments
- `audit_log` - Complete action audit trail

### RBAC Roles
- `program_officer` - Manages programs, assigns reviewers, runs eligibility
- `reviewer` - Scores applications, declares conflicts, assesses narratives
- `grants_manager` - Compliance monitoring, conflict resolution
- `finance` - Budget analysis and financial oversight
- `admin` - Full system access including audit log

## Frontend

React 18 SPA with TypeScript and Tailwind CSS:

| Component | Purpose |
|-----------|---------|
| `ProgramDashboard` | Grant program overview with statistics and status filtering |
| `ApplicationReview` | Application viewer with key metrics and action buttons |
| `EligibilityPanel` | Pass/fail/warning eligibility results with details |
| `BudgetReview` | Budget detail view grouped by SF-424A category |
| `ScoringMatrix` | Multi-reviewer scoring grid with consensus analysis |
| `RankingTable` | Ranked application list with funding line visualization |
| `ComplianceTracker` | Compliance monitoring dashboard by area |
| `ConflictManager` | COI declaration list with clear/resolve actions |
| `AuditLog` | Filterable audit trail viewer |

## MCP Server

The MCP (Model Context Protocol) server exposes all eight agent tools over stdio transport, enabling integration with MCP-compatible AI clients. It implements JSON-RPC 2.0 with the 2024-11-05 protocol version.

## Infrastructure

### Terraform Resources
- VPC with public/private subnets across 2 AZs
- RDS PostgreSQL 16 with encryption and automated backups
- ECS Fargate cluster with auto-scaling
- Application Load Balancer with health checks
- ECR repository with image scanning
- IAM roles with least-privilege Bedrock access
- CloudWatch log groups with 30-day retention

### Docker Compose
Local development environment with PostgreSQL, backend API, MCP server, and UI services.

## Setup and Installation

### Prerequisites
- Python 3.12+
- Node.js 20+
- PostgreSQL 16+
- AWS account with Bedrock access (Claude model enabled)
- Docker and Docker Compose (optional)

### Quick Start with Docker

```bash
# Clone and start all services
cd grant-review-agent
docker-compose up -d

# Backend: http://localhost:8000
# Frontend: http://localhost:5173
# API docs: http://localhost:8000/docs
```

### Manual Setup

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend
cd ui
npm install
npm run dev

# MCP Server
cd mcp_server
python server.py
```

## Configuration

Environment variables (see `backend/app/config.py`):

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL connection string |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `BEDROCK_MODEL_ID` | `anthropic.claude-3-5-sonnet...` | Bedrock model identifier |
| `JWT_SECRET` | `change-me-in-production` | JWT signing secret |
| `JWT_EXPIRY_MINUTES` | `480` | Token expiration (8 hours) |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed CORS origins |
| `LOG_LEVEL` | `INFO` | Application log level |

### Compliance Thresholds

| Threshold | Value | Reference |
|-----------|-------|-----------|
| Single audit | $750,000 | 2 CFR 200.501 |
| Micro-purchase | $10,000 | 2 CFR 200.320 |
| Simplified acquisition | $250,000 | 2 CFR 200.320 |
| Equipment | $5,000 | 2 CFR 200.313 |
| De minimis indirect rate | 10% | 2 CFR 200.414 |
| NIH salary cap | $221,900 | NOT-OD-24-057 |
| Records retention | 3 years | 2 CFR 200.334 |
| Closeout deadline | 120 days | 2 CFR 200.344 |

## Testing

The test suite contains 240+ test functions covering all service modules.

```bash
# Run all tests
cd grant-review-agent
python -m pytest tests/ -v

# Run specific test modules
python -m pytest tests/test_eligibility_checker.py -v    # 25+ tests
python -m pytest tests/test_proposal_scorer.py -v        # 25+ tests
python -m pytest tests/test_budget_analyzer.py -v        # 25+ tests
python -m pytest tests/test_compliance_engine.py -v      # 20+ tests
python -m pytest tests/test_conflict_checker.py -v       # 20+ tests
python -m pytest tests/test_narrative_assessor.py -v     # 20+ tests
python -m pytest tests/test_agent.py -v                  # 20+ tests
python -m pytest tests/test_routes.py -v                 # 25+ tests
python -m pytest tests/test_audit.py -v                  # 15+ tests
python -m pytest tests/test_ranking.py -v                # 15+ tests
python -m pytest tests/test_mcp_server.py -v             # 15+ tests
python -m pytest tests/test_integration.py -v            # 15+ tests
```

### Test Scenarios

The test suite covers five grant program types:

1. **NIH Research Grant (R01)**: Complex scientific proposal with F&A rate negotiation and salary cap enforcement
2. **Education Grant (Title I)**: School district application with maintenance of effort considerations
3. **Community Development (CDBG)**: Municipal application with low-mod income benefit requirements
4. **NSF Fellowship**: Individual investigator with intellectual merit and broader impacts criteria
5. **Nonprofit Social Services**: 501(c)(3) human services with cost sharing and subrecipient monitoring

### Test Coverage Areas

- Eligibility: entity type, SAM registration, UEI validation, exclusion, debt, single audit, matching, geography, certifications, award range, past performance
- Scoring: rubric labels, weighted calculations, composite scores, recommendations, calibration, normalization, consensus, custom weights, panel statistics
- Budget: allowability (7 unallowable categories), prior approval, salary caps, indirect costs, match analysis, category benchmarks, full analysis
- Compliance: financial management, internal controls, records retention, property management, cost allowability, reasonableness, single audit, procurement, reporting, closeout, subaward monitoring, risk assessment
- Conflicts: financial, personal, organizational, bias; severity levels; mitigation actions; full conflict reports
- Narrative: logic model completeness, SMART objectives (5 criteria), evaluation plan, sustainability, innovation, full assessment
- Agent: tool registry, tool execution, system prompt, tool config, session management
- Integration: full pipeline workflows, cross-service consistency, domain-specific scenarios

## Regulatory References

This system implements checks based on the following federal regulations:

- **2 CFR 200** (Uniform Administrative Requirements, Cost Principles, and Audit Requirements for Federal Awards)
  - Subpart D: Post-Federal Award Requirements (200.300-345)
  - Subpart E: Cost Principles (200.400-475)
  - Subpart F: Audit Requirements (200.500-521)
- **OMB Circular A-129** (Policies for Federal Credit Programs and Non-Tax Receivables)
- **Federal Acquisition Regulation (FAR)** thresholds for procurement
- **FFATA** (Federal Funding Accountability and Transparency Act) for subaward reporting
- **NIH Salary Cap** (NOT-OD-24-057, Executive Level II)

## Security

- JWT-based authentication with bcrypt password hashing
- Role-based access control (RBAC) with five roles
- Complete audit trail for all system actions
- AWS IAM least-privilege Bedrock access
- Database connection encryption (SSL)
- CORS configuration for frontend origin
- Input validation via Pydantic schemas
- SQL injection prevention via SQLAlchemy parameterized queries

## Model provider

This agent talks to the model through [`model_gateway.py`](backend/app/model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
