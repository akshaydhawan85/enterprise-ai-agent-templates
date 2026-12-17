# Benefits Eligibility AI Agent

An enterprise-grade AI agent system for government social services that automates eligibility determination for public assistance programs. Built with AWS Bedrock Claude, FastAPI, and React, this system screens applicants across six federal programs, calculates benefits, manages verification workflows, and generates compliant notices -- all with full audit trails and role-based access control.

## Programs Supported

| Program | Full Name | Key Criteria |
|---------|-----------|--------------|
| **SNAP** | Supplemental Nutrition Assistance Program | Income <= 130% FPL (gross), <= 100% FPL (net), resource test |
| **Medicaid** | Medicaid (MAGI methodology) | Income thresholds by category (children, pregnant, adults, aged/disabled) |
| **TANF** | Temporary Assistance for Needy Families | Minor children required, 60-month lifetime limit, work participation |
| **Housing** | Housing Choice Voucher (Section 8) | Income <= 50% AMI, tenant pays 30% of adjusted income |
| **LIHEAP** | Low Income Home Energy Assistance Program | Income <= 150% FPL, priority for elderly/disabled/young children |
| **WIC** | Women, Infants, and Children | Pregnant/breastfeeding/infant/child under 5, income <= 185% FPL |

## Architecture

```
+------------------+     +-----------------+     +------------------+
|   React UI       |<--->|  FastAPI Backend |<--->|  PostgreSQL      |
|   (Vite + TW)    |     |  (async)        |     |  (asyncpg)       |
+------------------+     +--------+--------+     +------------------+
                                  |
                         +--------v--------+
                         |  AWS Bedrock     |
                         |  Claude Converse |
                         |  (Tool Use Loop) |
                         +--------+--------+
                                  |
                    +-------------+-------------+
                    |                           |
             +------v------+           +-------v-------+
             | Tool Registry|           | MCP Server    |
             | (8 tools)    |           | (stdio)       |
             +--------------+           +---------------+
```

### Backend Services

The backend is organized into a clean service layer that encapsulates all domain logic:

- **IncomeCalculator** -- SNAP income methodology with gross/net tests, earned income deduction (20%), standard deduction, dependent care, medical (elderly/disabled over $35), excess shelter (capped at $672 or uncapped for elderly/disabled), and child support deductions
- **HouseholdAnalyzer** -- Per-program household composition: SNAP (purchase/prepare together with mandatory inclusions), Medicaid (MAGI tax filing unit), TANF (parent + minor children), Housing (all residents), LIHEAP (shared heating), WIC (economic unit)
- **ProgramScreener** -- Multi-program simultaneous screening engine: citizenship checks, income tests, resource tests, categorical eligibility, work requirements, and cross-program interactions
- **BenefitCalculator** -- Benefit amount computation: SNAP (max allotment - 30% net income), Medicaid (coverage groups), TANF (state grant standard), Housing (subsidy = payment standard - 30% adjusted income), LIHEAP (tiered by income/burden), WIC (food package values)
- **VerificationEngine** -- Document verification management with the full hierarchy: electronic (IEVS, The Work Number, SSA, SAVE), paper documents, collateral contacts, self-declaration; expedited processing with postponed verifications
- **RedeterminationScheduler** -- Certification period management, change reporting evaluation, TANF time limit tracking, simplified reporting for elderly/disabled
- **AuditService** -- Comprehensive audit logging with PII sanitization, covering all eligibility determinations, benefit calculations, verification updates, and case actions

### Agent Tools (8 Bedrock Converse Tools)

| Tool | Description |
|------|-------------|
| `screen_programs` | Screen applicant for all eligible programs simultaneously |
| `calculate_income` | Calculate countable income with SNAP deductions |
| `determine_eligibility` | Full determination for a specific program |
| `calculate_benefit` | Calculate monthly benefit amount |
| `check_resources` | Resource/asset test (SNAP: $2,750 / $4,250 elderly) |
| `verify_documents` | Generate verification checklist with accepted documents |
| `schedule_review` | Schedule redetermination with certification periods |
| `generate_notice` | Generate official notice (approval/denial/adverse action) |

### Federal Poverty Level (2024)

| Household Size | 100% FPL | 130% FPL (SNAP Gross) | 185% FPL (WIC) |
|:-:|:-:|:-:|:-:|
| 1 | $15,060 | $19,578 | $27,861 |
| 2 | $20,440 | $26,572 | $37,814 |
| 3 | $25,820 | $33,566 | $47,767 |
| 4 | $31,200 | $40,560 | $57,720 |
| Each additional | +$5,380 | +$6,994 | +$9,953 |

### SNAP Benefit Calculation

```
Max Allotment (HH size):  1=$292  2=$536  3=$768  4=$975

Gross Income = Earned + Unearned (excluding TANF lump, LIHEAP, loans, student aid)
  - Self-employment: gross - 50% business expenses

Deductions:
  1. Standard deduction:     1-3=$198, 4=$208, 5=$244, 6+=$279
  2. 20% earned income deduction
  3. Dependent care:         max $200/child, $175/adult
  4. Medical (elderly/disabled): costs over $35
  5. Child support paid:     full amount
  6. Excess shelter:         shelter costs - 50%(income after above deductions)
                            capped at $672 (uncapped for elderly/disabled)

Net Income = Gross - Total Deductions

SNAP Benefit = Max Allotment - 30% of Net Income
Minimum benefit: $23 for 1-2 person households
```

### Expedited SNAP Processing

Applicants qualify for 7-day processing if:
- Gross monthly income < $150 AND liquid resources < $100
- Destitute migrant or seasonal farm worker

Verifications may be postponed; benefits issued first.

### Verification Hierarchy

1. **Electronic** -- IEVS, The Work Number, SSA (SVES/SOLQ), SAVE, state DMV, financial institution data exchange
2. **Paper documents** -- Pay stubs, birth certificates, bank statements, lease agreements, etc.
3. **Collateral contacts** -- Third-party verification from employers, landlords, or other knowledgeable sources
4. **Self-declaration** -- Applicant's signed statement (last resort when other methods unavailable)

### Notice Requirements

- **Adequate notice**: 10 calendar days before adverse action (benefit reduction or closure)
- **Fair hearing rights**: 90-day window to request hearing; aid-pending if requested before effective date
- **Content**: action taken, effective date, reason, regulation citation, fair hearing rights
- **Language access**: notices in applicant's primary language

## Technology Stack

| Layer | Technology |
|-------|-----------|
| **AI** | AWS Bedrock Claude (Converse API with tool use) |
| **Backend** | Python 3.12, FastAPI, SQLAlchemy 2.0 (async), asyncpg |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS |
| **Database** | PostgreSQL 16 |
| **Auth** | JWT + bcrypt, role-based access control (5 roles) |
| **MCP** | Model Context Protocol server (stdio transport) |
| **Infra** | Docker Compose, Terraform (AWS ECS Fargate, RDS, ALB) |
| **Testing** | pytest (271 tests), pytest-asyncio |

## Project Structure

```
benefits-eligibility-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entry-point with lifespan
│   │   ├── config.py                # Settings with FPL tables and SNAP parameters
│   │   ├── models.py                # SQLAlchemy ORM (10 models, 15+ enums)
│   │   ├── schemas.py               # Pydantic request/response schemas
│   │   ├── database.py              # Async engine and session management
│   │   ├── auth.py                  # JWT + RBAC (5 roles)
│   │   ├── routes/                  # 5 route modules (applications, eligibility, cases, analytics, audit)
│   │   ├── services/               # 7 service modules (core domain logic)
│   │   └── tools/                  # 8 agent tools + registry
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/                     # MCP server with 8 tool handlers
├── ui/                             # React + TypeScript + Tailwind
│   └── src/
│       ├── components/             # 9 components (wizard, results, worksheet, etc.)
│       └── hooks/                  # 3 custom hooks
├── tests/                          # 271 test functions across 11 files
├── terraform/                      # AWS infrastructure (VPC, ECS, RDS, ALB)
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- PostgreSQL 16+ (or Docker)
- AWS credentials with Bedrock access

### Local Development

```bash
# 1. Start the database
docker compose up postgres -d

# 2. Start the backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 3. Start the frontend
cd ui
npm install
npm run dev
```

### Docker Compose (Full Stack)

```bash
docker compose up --build
```

Access the UI at http://localhost:5173 and the API at http://localhost:8000/docs.

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://benefits:benefits@localhost:5432/benefits_eligibility` | PostgreSQL connection |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `BEDROCK_MODEL_ID` | `anthropic.claude-3-5-sonnet-20241022-v2:0` | Claude model ID |
| `JWT_SECRET` | `change-me-in-production` | JWT signing key |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed CORS origins |

## Running Tests

```bash
cd tests
pip install pytest pytest-asyncio
PYTHONPATH=../backend pytest -v

# Run specific test suites
pytest test_income_calculator.py -v      # 28 tests
pytest test_household_analyzer.py -v     # 22 tests
pytest test_program_screener.py -v       # 27 tests
pytest test_benefit_calculator.py -v     # 27 tests
pytest test_verification_engine.py -v    # 22 tests
pytest test_redetermination.py -v        # 17 tests
pytest test_agent.py -v                  # 22 tests
pytest test_routes.py -v                 # 26 tests
pytest test_audit.py -v                  # 16 tests
pytest test_notices.py -v                # 17 tests
pytest test_mcp_server.py -v             # 16 tests
pytest test_integration.py -v            # 22 tests (end-to-end scenarios)
```

### Test Scenarios

The test suite covers five primary personas:

1. **Single mother with 2 children** -- Part-time employment, screens for SNAP + Medicaid + TANF + WIC + LIHEAP, income deductions with dependent care
2. **Elderly couple on SSI** -- Fixed income, categorically eligible for Medicaid, SNAP elderly provisions (24-month cert, uncapped shelter deduction, simplified reporting)
3. **Immigrant family (mixed status)** -- LPR applicant, undocumented spouse (pro-rated SNAP), US citizen child, emergency Medicaid for undocumented
4. **Working adult (expansion state)** -- Income at 130% FPL, Medicaid expansion eligible, SNAP eligible with deductions
5. **Expedited SNAP applicant** -- Destitute (income < $150, resources < $100), 7-day processing, postponed verifications

## API Endpoints

### Applications
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/applications/applicants` | Create applicant with household and income |
| GET | `/api/applications/applicants/:id` | Get applicant details |
| POST | `/api/applications` | Create benefits application |
| GET | `/api/applications` | List applications with filters |
| POST | `/api/applications/:id/submit` | Submit draft application |

### Eligibility
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/eligibility/determine` | Run multi-program eligibility determination |
| POST | `/api/eligibility/income-breakdown` | Detailed income calculation worksheet |
| POST | `/api/eligibility/agent` | Chat with AI agent for case analysis |

### Cases
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/cases/:app_id/approve` | Approve application, create cases |
| GET | `/api/cases` | List cases with status/program filters |
| PATCH | `/api/cases/:id` | Update case status or benefit |
| POST | `/api/cases/:app_id/verifications` | Add verification requirement |
| PATCH | `/api/cases/verifications/:id` | Update verification status |

### Analytics & Audit
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/analytics/dashboard` | Dashboard metrics (active cases, MTD, overdue) |
| GET | `/api/analytics/programs/:program` | Per-program analytics |
| GET | `/api/audit/logs` | Query audit logs with filters |

## MCP Server

The MCP server exposes all eight agent tools over the Model Context Protocol (stdio transport), enabling any MCP-compatible AI client to perform eligibility operations:

```bash
cd mcp_server
pip install -r requirements.txt
python server.py
```

Configure in Claude Desktop or any MCP client:
```json
{
  "mcpServers": {
    "benefits-eligibility": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "cwd": "/path/to/benefits-eligibility-agent"
    }
  }
}
```

## Infrastructure (Terraform)

The Terraform configuration provisions a production-ready AWS deployment:

- **VPC** with public and private subnets across 2 AZs
- **ECS Fargate** cluster running the backend container
- **RDS PostgreSQL 16** in private subnets with encryption and multi-AZ (production)
- **Application Load Balancer** with health checks
- **IAM roles** with least-privilege Bedrock access
- **CloudWatch Logs** with 30-day retention

```bash
cd terraform
terraform init
terraform plan -var="db_password=<secret>" -var="ecr_repository_url=<url>" -var="jwt_secret_arn=<arn>"
terraform apply
```

## Security & Compliance

- **RBAC**: Five roles (case_worker, supervisor, eligibility_specialist, quality_reviewer, admin) with endpoint-level authorization
- **Audit trail**: Every action logged with user ID, timestamp, resource, sanitized details
- **PII protection**: SSN, passwords, and tokens automatically redacted in audit logs
- **Due process**: Adequate notice (10-day rule), fair hearing rights included in all notices
- **Data encryption**: RDS storage encryption, JWT signed tokens, bcrypt password hashing

## Database Schema

The system uses 10 SQLAlchemy models with full relationship mapping:

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `users` | System users with RBAC roles | username, email, role, hashed_password |
| `applicants` | Benefit applicants | name, DOB, citizenship, disability flags |
| `household_members` | Household composition | relationship, citizenship, purchase/prepare together |
| `income_records` | Applicant income sources | type (earned/unearned/excluded), monthly amount |
| `member_income_records` | Income for household members | linked to household_members |
| `applications` | Benefits applications | programs requested, costs, resources, status |
| `program_determinations` | Per-program eligibility results | eligible, denial reasons, benefit amount, reasoning |
| `verifications` | Document verification tracking | type, status, method, due date |
| `cases` | Active benefit cases | case number, program, benefit, redetermination date |
| `notices` | Generated notices | type, content, effective date, fair hearing rights |
| `audit_log` | Compliance audit trail | action, resource, user, sanitized details |

## Categorical Eligibility Rules

The system implements several cross-program categorical eligibility pathways:

- **Broad-based categorical eligibility (BBCE)**: SNAP applicants receiving any TANF-funded benefit are exempt from the gross income test and resource test. The net income test still applies.
- **SSI recipients**: Automatically eligible for Medicaid in most states. The system flags SSI income and disability status to apply this rule.
- **Adjunctive eligibility for WIC**: Applicants already enrolled in SNAP, Medicaid, or TANF are automatically income-eligible for WIC. The system checks for cross-program eligibility during multi-program screening.
- **Medicaid for children**: States may extend Medicaid to children up to 300% FPL, with a 5% income disregard applied on top of the threshold.

## Change Reporting and Interim Actions

The redetermination scheduler handles two types of change reporting:

### Immediate Reporting (10 days)
- SNAP: income exceeding 130% FPL, household member leaving, employment changes
- TANF: all income changes, household changes, address changes, employment changes

### Periodic Reporting
- Simplified reporting (elderly/disabled SNAP): report only if income exceeds 130% FPL
- Semi-annual reporting: TANF and WIC at 6-month intervals
- Annual reporting: SNAP (standard), Medicaid, Housing at 12-month intervals

### Adverse Action Requirements
When a change results in benefit reduction or case closure:
1. Generate adverse action notice with 10-day adequate notice period
2. Include fair hearing rights and aid-pending instructions
3. If hearing requested before effective date, continue benefits at current level
4. Log all actions in the audit trail with regulation citations

## Regulatory References

- SNAP: 7 CFR 273 (Certification of eligible households)
- Medicaid: 42 CFR 435 (Eligibility in the states)
- TANF: 45 CFR 261 (Ensuring that recipients work)
- Housing: 24 CFR 982 (Section 8 tenant-based assistance)
- LIHEAP: 45 CFR 96 (Block grants to states)
- WIC: 7 CFR 246 (Special supplemental nutrition program)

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
