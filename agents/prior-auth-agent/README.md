# Prior Authorization Agent

Enterprise AI-powered Prior Authorization agent for healthcare providers. Reads payer rules, matches against patient records using FHIR R4 data, auto-submits prior authorization requests via X12 278 EDI transactions, tracks approvals against SLA deadlines, and generates clinically-grounded appeal letters with peer-reviewed citations.

Built for healthcare provider organizations (hospitals, physician groups, specialty practices) who need to reduce the 30+ minutes per case spent on manual prior auth workflows while maintaining HIPAA-compliant audit trails.

---

## Overview

The Prior Authorization Agent automates the clinical and administrative burden of prior auth while keeping human clinicians in control of all patient care decisions. The system:

- **Retrieves patient records** from FHIR R4-compliant EHR systems (demographics, conditions, medications, procedures, coverage)
- **Matches payer-specific rules** against clinical data for UnitedHealthcare, Aetna, Cigna, and Blue Cross Blue Shield
- **Assesses medical necessity** using InterQual-style scoring with configurable clinical guideline references
- **Verifies step therapy compliance** with fuzzy medication matching including drug category recognition
- **Submits prior auth requests** via X12 278 EDI transaction format
- **Tracks turnaround SLA** (urgent 24h, standard 14 days, retrospective 30 days) with payer-level compliance reporting
- **Generates appeal letters** for denied requests with peer-reviewed citations and regulatory arguments
- **Maintains an immutable audit trail** with SHA-256 cryptographic hash chaining (HIPAA compliance)

---

## Architecture

```
                         +------------------+
                         |   React UI       |
                         |   (Vite + TW)    |
                         +--------+---------+
                                  |
                         +--------v---------+
                         |   FastAPI         |
                         |   Backend         |
                         +---+----+----+----+
                             |    |    |
              +--------------+    |    +---------------+
              |                   |                    |
     +--------v-------+  +-------v--------+  +--------v-------+
     | Bedrock Agent   |  | Auth DB        |  | Audit Trail    |
     | (Converse API)  |  | (In-Memory /   |  | (Hash-Chained) |
     |                 |  |  PostgreSQL)    |  |                |
     +---+---+---+----+  +----------------+  +----------------+
         |   |   |
    +----+   |   +-----+
    |        |         |
+---v--+ +---v---+ +---v-----------+
|FHIR  | |Payer  | |X12 278        |
|R4    | |Rules  | |EDI Client     |
|Client| |Engine | |               |
+------+ +-------+ +---------------+

     +----+------+------+
     |Medical    |Step   |
     |Necessity  |Therapy|  +----------+  +----------+
     |Engine     |Matcher|  |Appeal    |  |Turnaround|
     |           |       |  |Generator |  |Tracker   |
     +----------+--------+  +----------+  +----------+

         +------------------+
         |   MCP Server     |
         |   (TypeScript)   |
         +------------------+
```

---

## AI Concepts Demonstrated

| Concept | Implementation |
|---------|---------------|
| **Agentic Tool Use** | 8 tools executed in a Bedrock Converse loop (max 8 rounds) |
| **Clinical Decision Support** | InterQual-style medical necessity scoring with guideline references |
| **Payer Rule Matching** | Multi-criteria rule engine with step therapy, quantity limits, age/gender checks |
| **FHIR R4 Integration** | Patient, Condition, Medication, Procedure, Coverage resource retrieval |
| **X12 EDI Transactions** | 278 Prior Authorization Request/Response simulation |
| **Fuzzy Drug Matching** | SequenceMatcher + drug category recognition (NSAIDs, SGLT2, etc.) |
| **State Machine Workflow** | Auth request lifecycle (draft -> submitted -> in_review -> approved/denied/appeal) |
| **Hash-Chained Audit Log** | SHA-256 linked entries for HIPAA-compliant tamper detection |
| **Appeal Letter Generation** | Structured appeals with peer-reviewed citations and regulatory language |
| **SLA Compliance Tracking** | Turnaround monitoring with urgent/standard/retrospective tiers |
| **MCP Integration** | TypeScript MCP server with Streamable HTTP transport and bearer auth |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python 3.11, FastAPI, Pydantic v2 |
| **AI Runtime** | Amazon Bedrock (Claude via Converse API) |
| **Database** | PostgreSQL 16 (SQL schema provided), in-memory for dev |
| **Cache** | Redis 7 |
| **MCP Server** | TypeScript, Express 5, @modelcontextprotocol/sdk |
| **Frontend** | React 19, Vite 6, Tailwind CSS 3 |
| **Testing** | pytest, pytest-asyncio, httpx |
| **Infrastructure** | Docker, docker-compose |
| **Healthcare Standards** | FHIR R4, X12 278 EDI, ICD-10-CM, CPT, HCPCS, NPI |

---

## Project Structure

```
prior-auth-agent/
├── main.py                     # FastAPI app with all routes
├── config.py                   # Pydantic settings (PA_ prefix)
├── requirements.txt            # Python dependencies
├── requirements-test.txt       # Test dependencies
├── pyproject.toml              # Project config + pytest settings
├── Dockerfile                  # API container
├── docker-compose.yml          # Full stack (postgres, redis, api, mcp)
├── init.sql                    # PostgreSQL schema (5 tables, triggers)
├── .env.example                # Environment variable template
│
├── agent/
│   ├── orchestrator.py         # Bedrock Converse loop (max 8 rounds)
│   ├── system_prompt.py        # Clinical reviewer persona
│   └── tools.py                # 8 tools + dispatcher
│
├── models/
│   └── schemas.py              # Pydantic models + enums (30+ models)
│
├── integrations/
│   ├── fhir_client.py          # FHIR R4 patient data (4 mock patients)
│   ├── payer_rules.py          # Payer rule engine (4 payers, 9 rules)
│   ├── x12_client.py           # X12 278 EDI submission/status
│   └── auth_db.py              # In-memory CRUD (async interface)
│
├── analysis/
│   ├── medical_necessity.py    # InterQual-style MN scoring engine
│   ├── rule_matcher.py         # Payer rule + step therapy matcher
│   └── appeal_generator.py     # Appeal letter with peer citations
│
├── auth/
│   ├── audit_trail.py          # Hash-chained immutable audit log
│   └── review_workflow.py      # Auth request state machine
│
├── compliance/
│   └── turnaround.py           # SLA turnaround tracking + reporting
│
├── tests/                      # 13 test files, 200+ test functions
│   ├── conftest.py
│   ├── test_schemas.py
│   ├── test_fhir_client.py
│   ├── test_payer_rules.py
│   ├── test_medical_necessity.py
│   ├── test_rule_matcher.py
│   ├── test_x12_client.py
│   ├── test_appeal_generator.py
│   ├── test_audit_trail.py
│   ├── test_review_workflow.py
│   ├── test_turnaround.py
│   ├── test_tools.py
│   ├── test_orchestrator.py
│   ├── test_api_routes.py
│   └── test_integration.py
│
├── mcp-server/                 # TypeScript MCP server
│   ├── package.json
│   ├── tsconfig.json
│   ├── Dockerfile
│   └── src/
│       ├── server.ts           # Express 5 + MCP SDK
│       └── tools/index.ts      # 11 tools proxied to backend
│
└── ui/                         # React frontend
    ├── package.json
    ├── vite.config.ts
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── tsconfig.json
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── index.css
        ├── api/client.ts
        ├── types/index.ts
        ├── hooks/usePolling.ts
        └── components/
            ├── Layout.tsx
            ├── Dashboard.tsx
            ├── AuthRequestForm.tsx
            ├── AuthDetail.tsx
            ├── PayerRulesView.tsx
            ├── AppealGenerator.tsx
            ├── TurnaroundDashboard.tsx
            ├── AuditTrail.tsx
            └── StatusBadge.tsx
```

---

## Quick Start

### Option 1: Docker (recommended)

```bash
# Clone and start all services
docker-compose up --build

# API:  http://localhost:8000
# UI:   http://localhost:5174
# MCP:  http://localhost:3001
```

### Option 2: Local Development

```bash
# Backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python main.py

# Frontend (separate terminal)
cd ui
npm install
npm run dev

# MCP Server (separate terminal)
cd mcp-server
npm install
npm run dev
```

### Option 3: Backend Only (no Docker, no DB)

The application runs with an in-memory database by default. No PostgreSQL or Redis required for development.

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

---

## API Reference

| Method | Route | Description |
|--------|-------|-------------|
| `POST` | `/auth-requests` | Create a new prior authorization request |
| `GET` | `/auth-requests` | List auth requests (paginated, filterable by status/urgency/payer) |
| `GET` | `/auth-requests/{id}` | Auth request detail with reviews, appeals, and audit trail |
| `POST` | `/auth-requests/{id}/submit` | Submit auth request to payer via X12 278 |
| `GET` | `/auth-requests/{id}/status` | Check payer response status |
| `POST` | `/auth-requests/{id}/appeal` | Generate and submit appeal for denied request |
| `GET` | `/payer-rules` | List all payers with rule counts |
| `GET` | `/payer-rules/{payer_id}` | Get rules for a specific payer |
| `GET` | `/turnaround-report` | SLA compliance dashboard data |
| `GET` | `/audit/{type}/{id}` | Audit trail for entity |
| `GET` | `/audit/verify/{type}/{id}` | Verify audit chain integrity |
| `GET` | `/audit/recent` | Recent audit activity |
| `POST` | `/agent/chat` | Chat with the prior auth agent |
| `GET` | `/health` | Health check with DB/Redis status |

### Example: Create a Prior Auth Request

```bash
curl -X POST http://localhost:8000/auth-requests \
  -H "Content-Type: application/json" \
  -d '{
    "patient_first_name": "Robert",
    "patient_last_name": "Williams",
    "patient_date_of_birth": "1958-11-15",
    "payer_id": "unitedhealth",
    "payer_name": "UnitedHealthcare",
    "member_id": "UHC-44444",
    "service_type": "procedure",
    "urgency": "standard",
    "icd10_codes": ["M17.0"],
    "cpt_codes": ["27447"],
    "clinical_notes": "Bilateral knee OA. Failed 12 weeks PT, NSAIDs, steroid injections."
  }'
```

### Example: Submit to Payer

```bash
curl -X POST http://localhost:8000/auth-requests/{auth_id}/submit
```

### Example: Generate Appeal

```bash
curl -X POST http://localhost:8000/auth-requests/{auth_id}/appeal \
  -H "Content-Type: application/json" \
  -d '{
    "analyst_id": "dr-smith",
    "additional_evidence": "Latest MRI confirms bone-on-bone arthritis",
    "additional_clinical_notes": "Patient mobility severely impacted"
  }'
```

---

## Agent Tools

The AI agent has access to 8 tools executed through Amazon Bedrock's Converse API:

| # | Tool | Description |
|---|------|-------------|
| 1 | `get_patient_record` | Retrieve full FHIR R4 patient record (demographics, conditions, medications, procedures, coverage) |
| 2 | `check_coverage` | Verify insurance coverage details and in-network status |
| 3 | `match_payer_rules` | Match auth request against payer-specific prior auth rules |
| 4 | `check_step_therapy` | Verify step therapy compliance with fuzzy drug matching |
| 5 | `assess_medical_necessity` | InterQual-style clinical scoring with guideline references |
| 6 | `submit_prior_auth` | Submit prior auth via X12 278 EDI transaction |
| 7 | `check_auth_status` | Poll payer for authorization decision |
| 8 | `generate_appeal` | Generate appeal letter with peer-reviewed citations |

The agent uses a structured review protocol:
1. Retrieve patient record and verify coverage
2. Match applicable payer rules
3. Assess medical necessity against clinical guidelines
4. Verify step therapy and quantity limits
5. Submit if criteria met, or recommend documentation
6. Track turnaround against SLA deadlines

---

## MCP Server

The TypeScript MCP server exposes 11 tools via the Model Context Protocol (Streamable HTTP transport):

```bash
cd mcp-server
npm install
npm run dev    # http://localhost:3001/mcp
```

The 11 MCP tools include the 8 core agent tools plus:
- `list_auth_requests` -- paginated auth request listing
- `list_payer_rules` -- all payer rule summaries
- `get_turnaround_report` -- SLA compliance report

Authentication: Bearer token (set via `MCP_BEARER_TOKEN` env var).

Session management: Each MCP connection gets a unique session ID for conversation isolation.

---

## React UI

Dark-themed clinical dashboard with 8 components:

- **Dashboard**: Pending auth counts, approval/denial rates, SLA compliance percentage, turnaround metrics, and recent auth request table with medical necessity scores
- **Auth Request Form**: Full intake form (patient demographics, insurance, service details with ICD-10/CPT codes, clinical notes) with real-time AI analysis on submission
- **Auth Detail**: Complete auth request view with patient info, coverage, diagnoses, procedures, medical necessity assessment, payer rule match results, action buttons (submit/check status/appeal), reviews, appeals, and audit timeline
- **Payer Rules View**: Interactive payer card selector with detailed rule display (CPT/ICD-10 codes, medical necessity criteria, step therapy drugs, documentation requirements)
- **Appeal Generator**: Form to generate clinically-grounded appeal letters with additional evidence input, peer-reviewed reference display, and letter preview
- **Turnaround Dashboard**: SLA compliance bar, breakdown by urgency level (urgent/standard/retrospective) and by payer, average turnaround metrics
- **Audit Trail**: Recent activity table with entity lookup, hash chain verification status, and action-colored event badges
- **Status Badge**: Contextual badges for auth status, urgency, payer decision, and medical necessity score

```bash
cd ui
npm install
npm run dev    # http://localhost:5174
```

---

## Testing

```bash
# Install test dependencies
pip install -r requirements-test.txt

# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=term-missing

# Run specific test file
pytest tests/test_medical_necessity.py -v

# Run integration tests only
pytest -m integration -v

# Run a single test
pytest tests/test_tools.py::TestGetPatientRecord::test_known_patient -v
```

Test coverage includes:
- 14 test files with 200+ test functions
- Unit tests for all integrations (FHIR, payer rules, X12, auth DB)
- Analysis engine tests (medical necessity scoring, rule matching, appeal generation)
- Compliance tests (audit trail hash chaining, review workflow transitions, turnaround SLA)
- Agent tests (orchestrator mock mode, Bedrock integration, tool dispatcher)
- API route tests for all 14 endpoints
- Full integration pipeline: create -> submit -> check status -> appeal

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PA_DATABASE_URL` | `postgresql+asyncpg://...` | Database connection string |
| `PA_REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `PA_AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `PA_AWS_ACCESS_KEY_ID` | -- | AWS credentials |
| `PA_AWS_SECRET_ACCESS_KEY` | -- | AWS credentials |
| `PA_BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514` | Bedrock model |
| `PA_FHIR_BASE_URL` | `http://localhost:8080/fhir` | FHIR R4 server endpoint |
| `PA_X12_ENDPOINT` | `http://localhost:9000/x12` | X12 EDI gateway |
| `PA_MEDICAL_NECESSITY_THRESHOLD` | `70` | Minimum MN score for auto-approval recommendation |
| `PA_URGENT_SLA_HOURS` | `24` | Urgent request SLA deadline |
| `PA_STANDARD_SLA_HOURS` | `336` | Standard request SLA deadline (14 days) |
| `PA_RETROSPECTIVE_SLA_HOURS` | `720` | Retrospective request SLA deadline (30 days) |
| `PA_MCP_BEARER_TOKEN` | -- | MCP server authentication token |

See `.env.example` for the complete list.

---

## Deployment

### Production Considerations

1. **Database**: Replace in-memory store with PostgreSQL using `init.sql` schema
2. **FHIR Integration**: Point `PA_FHIR_BASE_URL` to production FHIR R4 server (Epic, Cerner, etc.)
3. **X12 Gateway**: Configure `PA_X12_ENDPOINT` for production EDI clearinghouse (Availity, Change Healthcare)
4. **Authentication**: Add JWT/OAuth2 middleware with SMART on FHIR scopes for EHR integration
5. **Encryption**: Enable TLS for all connections; encrypt PHI at rest per HIPAA requirements
6. **Rate Limiting**: Add rate limiting to submission endpoints to prevent duplicate X12 transactions
7. **Monitoring**: Add CloudWatch/Datadog metrics for SLA compliance, submission latency, denial rates
8. **Compliance**: Configure audit log retention per HIPAA requirements (6+ years)
9. **Secrets**: Use AWS Secrets Manager for API keys, FHIR credentials, and EDI certificates

### AWS Deployment

```bash
# ECR + ECS
aws ecr create-repository --repository-name prior-auth-agent
docker build -t prior-auth-agent .
docker tag prior-auth-agent:latest <account>.dkr.ecr.<region>.amazonaws.com/prior-auth-agent:latest
docker push <account>.dkr.ecr.<region>.amazonaws.com/prior-auth-agent:latest
```

---

## Enterprise Patterns

| Pattern | Implementation |
|---------|---------------|
| **FHIR R4 Data Model** | Patient, Condition, Medication, Procedure, Coverage resources with proper coding systems |
| **X12 278 EDI** | Prior auth request/response using standard healthcare EDI transaction format |
| **InterQual-Style Scoring** | Clinical guideline-based medical necessity assessment with criteria tracking |
| **Payer Rule Engine** | Multi-criteria rule matching (CPT, ICD-10, step therapy, quantity limits, age/gender) |
| **Step Therapy Verification** | Fuzzy drug matching with category recognition (NSAIDs, sulfonylureas, SGLT2 inhibitors) |
| **Immutable Audit Log** | Hash-chained entries with tamper detection (HIPAA requirement) |
| **State Machine Workflow** | Enforced auth request transitions with audit at every step |
| **SLA Compliance Tracking** | Turnaround monitoring per CMS/state regulatory requirements |
| **Appeal Letter Generation** | Structured appeals with peer-reviewed citations and regulatory language |
| **Configurable Thresholds** | All clinical and SLA thresholds externalized via environment variables |
| **Defense in Depth** | AI recommendations require clinician approval before payer submission |
| **Mock-First Development** | Full functionality without external FHIR server, EDI gateway, or database |
| **MCP Protocol** | Standard model context protocol for AI tool interoperability |

---

## Clinical Data

The system ships with 4 realistic mock patients for development:

| Patient ID | Name | Condition | Service |
|-----------|------|-----------|---------|
| PAT-001 | Maria Garcia | Type 2 Diabetes + Knee OA | Medications + TKA |
| PAT-002 | James Thompson | Non-Small Cell Lung Cancer | Keytruda immunotherapy |
| PAT-003 | Susan Chen | Lumbar Disc Herniation | MRI Lumbar Spine |
| PAT-004 | Robert Williams | Bilateral Knee OA | Total Knee Arthroplasty |

Each patient includes FHIR R4 Condition, Medication, Procedure, and Coverage resources with proper ICD-10-CM, CPT, NDC, and RxNorm coding.

### Supported Payers

| Payer ID | Name | Rules |
|----------|------|-------|
| `unitedhealth` | UnitedHealthcare | 3 rules (TKA, imaging, medications) |
| `aetna` | Aetna | 2 rules (TKA, oncology) |
| `cigna` | Cigna | 2 rules (imaging, DME) |
| `bluecross` | Blue Cross Blue Shield | 2 rules (procedures, behavioral health) |

## Model provider

This agent talks to the model through [`model_gateway.py`](model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
