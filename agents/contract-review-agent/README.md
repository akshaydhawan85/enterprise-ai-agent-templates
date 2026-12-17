# Contract Review Agent

Enterprise AI-powered contract review, clause extraction, risk scoring, and redline generation for legal teams. Built on AWS Bedrock Claude with a multi-turn tool-calling agent architecture.

## Overview

The Contract Review Agent automates the analysis of legal contracts (NDAs, MSAs, SaaS agreements, employment contracts, procurement contracts). It extracts clauses, identifies risks, tracks obligations, compares against market benchmarks, checks company playbook compliance, detects missing standard clauses, and generates redline suggestions with negotiation talking points.

### Key Capabilities

- **Clause Extraction**: Identifies and classifies 50+ clause types across 8 categories (Commercial, IP, Liability, Term, Confidentiality, Data, Governance, Employment)
- **Risk Scoring**: 5-level risk scale (Critical, High, Medium, Low, Acceptable) with weighted scoring based on contract type and company position
- **Obligation Tracking**: Extracts payment terms, deadlines, renewal dates, notice periods, SLA requirements, and deliverable schedules
- **Playbook Compliance**: Matches clauses against configurable company playbook rules with preferred, fallback, and reject positions
- **Market Comparison**: Compares contract terms against market benchmarks by contract type and industry
- **Missing Clause Detection**: Identifies standard clauses that should be present but are absent
- **Redline Generation**: Produces alternative clause language at three levels (preferred, acceptable, minimum) with tracked changes and negotiation talking points
- **Audit Trail**: Hash-chained immutable audit log for every action

## Architecture

```
                    +------------------+
                    |   React UI       |
                    |  (Vite + TW)     |
                    +--------+---------+
                             |
                    +--------v---------+
                    |   FastAPI Backend |
                    |   (async Python) |
                    +--------+---------+
                             |
              +--------------+--------------+
              |              |              |
     +--------v---+  +------v------+  +----v-------+
     | PostgreSQL  |  |   Redis     |  | AWS Bedrock|
     | (Aurora)    |  | (Cache)     |  | Claude     |
     +-------------+  +-------------+  +------------+

     +------------------+
     |   MCP Server     | <-- Claude Desktop integration
     +------------------+
```

### Backend Services

| Service | Description |
|---------|-------------|
| `ClauseExtractor` | Parses contracts into classified clause segments using keyword taxonomy and Bedrock Claude NLP |
| `RiskAnalyzer` | Scores risk per clause using pattern matching, position adjustments, and weighted aggregation |
| `ObligationTracker` | Extracts obligations with responsible party, deadline type, amounts, and SLA thresholds |
| `PlaybookEngine` | Matches clauses against configurable rules returning Accept/Negotiate/Escalate/Reject actions |
| `ComparisonEngine` | Compares terms against market benchmarks with deviation scoring |
| `RedlineGenerator` | Generates alternative language at three levels with diff computation and talking points |
| `AuditService` | Hash-chained audit trail with SHA-256 integrity verification |
| `ContractReviewAgent` | Orchestrates the full review pipeline using Bedrock Converse tool calling |

### Bedrock Agent Tools

The agent uses 8 tools registered with AWS Bedrock Converse API:

1. `extract_clauses` - Parse and classify contract clauses
2. `score_risk` - Score risk levels with recommendations
3. `check_playbook` - Validate against company playbook
4. `extract_obligations` - Extract deadlines and obligations
5. `compare_market` - Compare against market benchmarks
6. `generate_redline` - Suggest alternative clause language
7. `detect_missing_clauses` - Identify absent standard clauses
8. `summarize_contract` - Generate executive summary

## Data Model

### Core Entities

- **Contract**: Uploaded document with metadata, type, status, and aggregate risk
- **Clause**: Extracted clause segment with type, category, text, offsets, confidence, and parent/child relationships
- **Risk**: Risk assessment per clause with level, score, factor, description, and recommendation
- **Obligation**: Extracted obligation with type, responsible party, deadline, amount, and SLA
- **PlaybookRule**: Configurable rule per clause type with preferred/fallback/reject positions
- **Redline**: Suggested alternative language with original, suggested, insertions, deletions, and talking points
- **Review**: Review session tracking status, counts, summary, and agent conversation log
- **AuditEntry**: Hash-chained audit record with action, entity, details, and cryptographic hash

### Contract Types

| Type | Description | Expected Clauses |
|------|-------------|-----------------|
| NDA | Non-Disclosure Agreement | 14 standard clauses |
| MSA | Master Services Agreement | 20 standard clauses |
| SaaS | Software-as-a-Service | 20 standard clauses |
| Employment | Employment Agreement | 15 standard clauses |
| Procurement | Procurement/Supply Contract | 18 standard clauses |
| SOW | Statement of Work | Variable |

### Risk Factors

| Factor | Base Score | Description |
|--------|-----------|-------------|
| `unlimited_liability` | 0.95 | Unlimited liability exposure |
| `perpetual_non_compete` | 0.85 | Overbroad non-compete restriction |
| `broad_ip_assignment` | 0.80 | Overly broad IP assignment |
| `unlimited_penalties` | 0.80 | Uncapped penalty provisions |
| `one_sided_indemnification` | 0.75 | One-sided indemnification |
| `auto_renewal_no_notice` | 0.70 | Auto-renewal without notice period |
| `weak_data_protection` | 0.65 | Vague data protection obligations |
| `weak_severance` | 0.65 | Missing severance provisions |
| `unilateral_termination` | 0.60 | One-sided termination right |
| `broad_confidentiality` | 0.55 | Overly broad confidential info definition |
| `no_consequential_damages_carveout` | 0.55 | No carve-outs for consequential damages |
| `missing_sla` | 0.55 | Missing service level agreement |
| `no_force_majeure` | 0.50 | Absent force majeure clause |
| `vague_deliverables` | 0.50 | Undefined deliverables |

## Authentication & RBAC

The system uses JWT-based authentication with four roles:

| Role | Permissions |
|------|-------------|
| `admin` | Full access including user management and audit validation |
| `attorney` | Create/edit playbook rules, trigger analysis, manage redlines |
| `paralegal` | Trigger analysis, view results, accept/reject redlines |
| `business_user` | Upload contracts, view results (read-only analysis) |

## API Endpoints

### Auth
- `POST /api/v1/auth/register` - Register a new user
- `POST /api/v1/auth/login` - Authenticate and get JWT

### Contracts
- `POST /api/v1/contracts` - Upload contract (PDF, DOCX, TXT)
- `GET /api/v1/contracts` - List contracts with pagination
- `GET /api/v1/contracts/{id}` - Get contract with full analysis data
- `DELETE /api/v1/contracts/{id}` - Delete a contract

### Analysis
- `POST /api/v1/analysis/trigger` - Trigger full AI analysis
- `GET /api/v1/analysis/reviews/{contract_id}` - Get all reviews
- `GET /api/v1/analysis/risk-summary/{contract_id}` - Risk summary
- `GET /api/v1/analysis/obligations/{contract_id}` - Obligation calendar
- `GET /api/v1/analysis/comparison/{contract_id}` - Market comparison
- `GET /api/v1/analysis/summary/{contract_id}` - Executive summary

### Playbook
- `POST /api/v1/playbook/rules` - Create playbook rule
- `GET /api/v1/playbook/rules` - List rules
- `PATCH /api/v1/playbook/rules/{id}` - Update rule
- `DELETE /api/v1/playbook/rules/{id}` - Deactivate rule

### Redlines
- `GET /api/v1/redlines/{contract_id}` - Get redline suggestions
- `POST /api/v1/redlines/accept` - Accept/reject a redline
- `POST /api/v1/redlines/regenerate/{contract_id}` - Regenerate redlines

### Audit
- `GET /api/v1/audit/contract/{contract_id}` - Get audit log
- `GET /api/v1/audit/validate/{contract_id}` - Validate chain integrity

## MCP Server Integration

The MCP server exposes contract review capabilities for Claude Desktop:

```json
{
  "mcpServers": {
    "contract-review": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "env": {
        "BACKEND_URL": "http://localhost:8000/api/v1"
      }
    }
  }
}
```

Available MCP tools: `upload_contract`, `analyze_contract`, `get_risk_summary`, `get_obligations`, `get_redlines`, `get_executive_summary`, `check_playbook`, `compare_market`.

## UI Components

| Component | Description |
|-----------|-------------|
| `ContractUpload` | Drag-and-drop file upload with contract type selection |
| `ContractViewer` | Side-by-side original text with clause annotations |
| `ClausePanel` | Extracted clauses with category badges and confidence scores |
| `RiskHeatmap` | Visual risk distribution and section breakdown |
| `ObligationTracker` | Calendar view of obligations by type and status |
| `RedlineEditor` | Track-changes style suggestions with accept/reject |
| `PlaybookManager` | Configure and manage legal playbook rules |
| `ComparisonView` | Side-by-side comparison with market standards |
| `AuditLog` | Timeline view of audit trail with chain validation |

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 20+
- Docker and Docker Compose
- AWS credentials configured for Bedrock access

### Local Development

```bash
# Start infrastructure
docker compose up -d db redis

# Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# UI
cd ui
npm install
npm run dev

# MCP Server
cd mcp_server
pip install -r requirements.txt
python server.py
```

### Docker Compose (Full Stack)

```bash
docker compose up --build
```

Services will be available at:
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- UI: http://localhost:5173
- Health Check: http://localhost:8000/health

## Testing

The test suite includes 250+ test functions covering all services, tools, routes, and integration scenarios.

```bash
cd backend
pip install -r requirements.txt
pytest tests/ -v --tb=short
```

### Test Categories

| File | Tests | Coverage |
|------|-------|----------|
| `test_clause_extractor.py` | 27 | Clause classification, boundary detection, nested clauses, taxonomy |
| `test_risk_analyzer.py` | 27 | Risk scoring, severity levels, aggregation, position adjustments |
| `test_obligation_tracker.py` | 22 | Deadline extraction, renewal, notice periods, SLA, party detection |
| `test_comparison_engine.py` | 21 | Market benchmarks, deviation scoring, assessment categories |
| `test_redline_generator.py` | 21 | Alternative language, tracked changes, diff computation, templates |
| `test_playbook_engine.py` | 22 | Rule matching, priority, override logic, numeric extraction |
| `test_agent.py` | 20 | Multi-turn tool calling, full review flow, summary generation |
| `test_routes.py` | 25 | All endpoints, auth, schemas, config, file upload |
| `test_audit.py` | 16 | Hash chain, immutability, linkage, pagination, validation |
| `test_missing_clauses.py` | 15 | Standard clause detection, categorization, contract types |
| `test_mcp_server.py` | 15 | MCP protocol, tool dispatch, registry, definitions |
| `test_integration.py` | 15 | End-to-end contract review across all contract types |

### Test Scenarios

- **SaaS Agreement**: Unlimited liability clause, auto-renewal with short notice, broad indemnification, weak data protection, one-sided IP assignment
- **NDA**: Standard confidentiality with exclusions, 30-day notice, arbitration clause
- **MSA with SOW**: Missing SLA, vague deliverables, broad confidentiality without exclusions
- **Employment Agreement**: Overbroad 5-year global non-compete, weak severance, broad IP assignment, perpetual confidentiality
- **Procurement Contract**: One-sided termination, unlimited penalties, one-way indemnification, audit rights

## Infrastructure

### AWS Resources (Terraform)

| Resource | Purpose |
|----------|---------|
| ECS Fargate | Container orchestration for backend and MCP server |
| Aurora PostgreSQL Serverless v2 | Primary database with auto-scaling |
| ElastiCache Redis | Caching and rate limiting |
| Application Load Balancer | HTTPS termination and routing |
| ECR | Container image registry |
| CloudWatch | Logging and monitoring |
| IAM | Bedrock access policies |

### Deployment

```bash
cd terraform
terraform init
terraform plan -var="db_password=YOUR_SECRET" -var="acm_certificate_arn=arn:..."
terraform apply
```

## Configuration

All settings are managed via environment variables with the `CRA_` prefix:

| Variable | Default | Description |
|----------|---------|-------------|
| `CRA_DATABASE_URL` | `postgresql+asyncpg://cra:cra@localhost:5432/contract_review` | Database connection |
| `CRA_REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `CRA_JWT_SECRET` | (change in prod) | JWT signing secret |
| `CRA_AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `CRA_BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514` | Bedrock model ID |
| `CRA_UPLOAD_DIR` | `/tmp/cra_uploads` | File upload directory |
| `CRA_MAX_UPLOAD_MB` | `50` | Maximum file size |
| `CRA_DEFAULT_LIABILITY_CAP_MULTIPLE` | `2.0` | Default liability cap |
| `CRA_MARKET_DEVIATION_WARNING_PCT` | `20.0` | Market deviation warning |
| `CRA_MARKET_DEVIATION_CRITICAL_PCT` | `50.0` | Market deviation critical |

## Clause Taxonomy (50+ Types)

### Commercial
`payment_terms`, `pricing`, `volume_commitment`, `most_favored_nation`, `price_escalation`, `audit_rights`, `taxes`

### Intellectual Property
`ip_ownership`, `license_grant`, `background_ip`, `work_for_hire`, `ip_indemnification`, `source_code_escrow`

### Liability
`limitation_of_liability`, `liability_cap`, `liability_carveouts`, `indemnification_mutual`, `indemnification_one_way`, `warranty`, `warranty_disclaimer`, `consequential_damages`, `insurance`

### Term
`term_duration`, `auto_renewal`, `termination_for_convenience`, `termination_for_cause`, `notice_period`, `survival`, `transition_assistance`

### Confidentiality
`confidential_info_definition`, `confidentiality_exclusions`, `confidentiality_term`, `return_destruction`, `permitted_disclosures`

### Data Protection
`data_protection`, `gdpr_compliance`, `ccpa_compliance`, `data_processing`, `breach_notification`, `data_location`

### Governance
`governing_law`, `jurisdiction`, `dispute_resolution`, `force_majeure`, `assignment`, `entire_agreement`, `amendment`, `severability`, `waiver`, `notices`

### Employment
`non_compete`, `non_solicitation`, `change_of_control`, `restrictive_covenants`, `compensation`, `severance`

## Playbook Rules

Default playbook rules cover 12 clause types with preferred, fallback, and reject positions. Rules are configurable per contract type and support numeric acceptable ranges.

Example rule:
```
Clause: limitation_of_liability
Preferred: Mutual cap at 1x annual fees with standard carve-outs
Fallback: Mutual cap at 2x annual fees with IP/confidentiality carve-outs
Reject: Unlimited liability or cap exceeding 3x annual fees
Range: 1.0x - 3.0x
Priority: 95
```

## Market Benchmarks

Benchmarks are maintained for 15+ clause types with contract-type-specific standards:

- Liability caps (1x-2x annual fees for SaaS, 1x-3x PO value for procurement)
- Auto-renewal notice periods (60-90 days)
- Breach notification timelines (24-72 hours)
- Non-compete durations (12-24 months)
- Payment terms (Net-30 to Net-45)
- Confidentiality terms (3-5 years)

## Security

- JWT authentication with bcrypt password hashing
- Role-based access control (RBAC) with 4 roles
- Hash-chained audit trail for tamper detection
- File upload validation (type, size limits)
- SQL injection protection via SQLAlchemy ORM
- CORS configuration for production domains
- Encryption at rest (Aurora) and in transit (TLS)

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
