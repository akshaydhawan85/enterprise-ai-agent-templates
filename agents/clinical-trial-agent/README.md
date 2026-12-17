# Clinical Trial Patient Matching Agent

![Python 3.13](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?logo=typescript&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-Proprietary-red)

## Overview

HIPAA-compliant AI agent for **Healthcare** organizations that matches patients from EHR systems to open clinical trials, enforcing PHI de-identification before any LLM processing, patient consent verification, IRB approval gates, and full HIPAA audit trails with 6-year retention.

**Consulting firm archetype**: Big-4 Life Sciences advisory practice helping hospital systems and CROs accelerate clinical trial enrollment while maintaining strict HIPAA/FDA compliance.

---

## Architecture Diagram

```
 +-----------------+       +-------------------+       +--------------------+
 |  React UI       | ----> |  FastAPI (Python)  | ----> |  Amazon Bedrock    |
 |  :3000          |       |  HIPAA Middleware   |       |  Claude Converse   |
 +-----------------+       +--------+----------+       +--------+-----------+
                                    |                           |
                       +------------+------------+     +--------v-----------+
                       |            |            |     |  Agent Loop         |
                  +----v---+  +----v---+  +-----v-+   |  6 tools,           |
                  |Postgres|  | Redis  |  | FHIR  |   |  PHI-safe output    |
                  | Audit  |  | PHI    |  | R4    |   +--------------------+
                  | Consent|  | Tokens |  | (EHR) |
                  +--------+  +--------+  +-------+
                                    |
                       +------------v------------+
                       |  MCP Server (TS) :3001  |
                       |  PHI Filter Gate        |
                       +-------------------------+
                                    |
                       +------------v-----------+
                       | ClinicalTrials.gov     |
                       | API v2                 |
                       +------------------------+
```

---

## AI Concepts Used

| Concept | Where in Code | Description |
|---------|---------------|-------------|
| Tool-calling agent loop | `agent/orchestrator.py` | Bedrock Converse API with multi-round tool use for patient matching |
| PHI de-identification | `phi/anonymizer.py` | All 18 HIPAA Safe Harbor identifiers stripped before LLM processing |
| Consent-gated data access | `phi/consent.py` | Patient research consent verified before every EHR data query |
| Immutable audit log | `phi/audit.py` | HIPAA-compliant access log: who, what, when, why, where (6-year retention) |
| HIPAA middleware | `main.py` (HIPAAMiddleware) | Strips PHI from error responses, adds security headers, logs all access |
| PHI-safe logging | `main.py` (PHISafeFormatter) | Custom log formatter strips SSN, email, phone, MRN, date patterns from all output |
| MCP PHI filter | `mcp-server/src/phi-filter.ts` | Scans all MCP responses for PHI patterns before crossing the MCP boundary |
| RBAC | `auth/rbac.py` | PI, CRC, and Sponsor roles with permission-based endpoint access |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.13, FastAPI, SQLAlchemy (async), Pydantic v2, uvicorn |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| LLM | Amazon Bedrock Converse API (Claude Sonnet) |
| MCP Server | TypeScript, Express 5, `@modelcontextprotocol/sdk` |
| Database | PostgreSQL (async via `asyncpg`) -- audit log, consent records |
| Cache | Redis -- PHI token store for de-identification/re-identification |
| EHR Integration | FHIR R4 (HAPI FHIR for local dev) |
| Trial Data | ClinicalTrials.gov API v2 |
| Encryption | AWS KMS (customer-managed key), TLS in transit |
| Infrastructure | Terraform (HIPAA-eligible VPC, ECS Fargate, RDS, S3, KMS) |

---

## Project Structure

```
clinical-trial-agent/
  main.py                          # FastAPI app, HIPAA middleware, PHI-safe logging
  config.py                        # Settings from environment (pydantic-settings)
  requirements.txt                 # Python dependencies
  requirements-test.txt            # Test dependencies
  pyproject.toml                   # Project metadata
  Dockerfile                       # HIPAA-hardened container
  docker-compose.yml               # Full local dev stack (API, Postgres, Redis, FHIR, MCP)
  .env.example                     # Environment variable template
  agent/
    orchestrator.py                # Bedrock Converse agent loop with PHI-safe I/O
    system_prompt.py               # CRC persona with strict safety rules
    tools.py                       # 6 tools in Bedrock toolSpec format + ToolExecutor class
  integrations/
    fhir_client.py                 # FHIR R4 client (Condition, Medication, Observation, etc.)
    clinical_trials.py             # ClinicalTrials.gov API v2 client
  phi/
    anonymizer.py                  # HIPAA Safe Harbor de-identification (18 identifiers)
    audit.py                       # Immutable access audit log with 6-year retention
    consent.py                     # Patient consent verification service
  auth/
    rbac.py                        # Role-based access control (PI, CRC, Sponsor)
  models/
    schemas.py                     # Pydantic models (Match, Trial, IRBSubmission, etc.)
  mcp-server/
    package.json
    tsconfig.json
    src/
      server.ts                    # MCP server (Streamable HTTP)
      tools/index.ts               # Tool definitions (Zod schemas)
      phi-filter.ts                # PHI detection and redaction at MCP boundary
  ui/
    package.json
    vite.config.ts
    src/
      components/
        Dashboard.tsx              # Overview: active matches, trial count, pending IRB
        MatchingForm.tsx           # Submit patient for trial matching
        MatchDetail.tsx            # Match results with criterion-by-criterion breakdown
        PatientSearch.tsx          # De-identified patient search
        TrialSearch.tsx            # ClinicalTrials.gov trial search
        IRBQueue.tsx               # IRB submission queue
        AuditTrail.tsx             # HIPAA audit log viewer
        StatusBadge.tsx            # Reusable status indicator
        Layout.tsx                 # App layout with role-based navigation
  terraform/
    main.tf                        # HIPAA-eligible AWS infrastructure
    variables.tf                   # Configuration variables
    outputs.tf                     # Infrastructure outputs
  tests/
    conftest.py                    # Shared fixtures (mock FHIR, mock Bedrock, etc.)
    test_api_routes.py             # Endpoint tests (all 6 endpoints)
    test_tools.py                  # Agent tool unit tests
    test_orchestrator.py           # Agent loop tests
    test_anonymizer.py             # PHI de-identification tests (all 18 identifiers)
    test_audit.py                  # Audit log creation and query tests
    test_consent.py                # Consent verification tests
    test_rbac.py                   # Role-based access control tests
    test_fhir_client.py            # FHIR R4 client tests (mocked HTTP)
    test_clinical_trials.py        # ClinicalTrials.gov API tests (mocked HTTP)
    test_schemas.py                # Pydantic model validation tests
    test_integration.py            # End-to-end HIPAA workflow tests
```

---

## Quick Start

### Prerequisites

- Python 3.13+
- Node.js 20+
- Docker and Docker Compose
- AWS credentials (for Bedrock access)

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env with your AWS credentials, FHIR server URL, and JWT secret
```

### 2. Start all services

```bash
docker compose up -d
```

### 3. Verify

```bash
curl http://localhost:8000/health
curl http://localhost:3001/health
```

### 4. Access the application

| Service | URL |
|---------|-----|
| React UI | http://localhost:3000 |
| API (FastAPI) | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |
| MCP Server | http://localhost:3001 |
| FHIR Server (local) | http://localhost:8080/fhir |

### 5. Local development (without Docker)

```bash
# Python API
pip install -r requirements.txt
python main.py

# MCP Server (separate terminal)
cd mcp-server && npm install && npm run dev

# React UI (separate terminal)
cd ui && npm install && npm run dev
```

---

## API Reference

| Method | Path | Description | Roles | Auth |
|--------|------|-------------|-------|------|
| `POST` | `/match` | Submit patient for trial matching | PI, CRC | JWT |
| `GET` | `/matches/{id}` | Get match results (Sponsors see de-identified aggregates only) | PI, CRC, Sponsor | JWT |
| `GET` | `/trials/search` | Search ClinicalTrials.gov for open trials | PI, CRC, Sponsor | JWT |
| `POST` | `/irb-review` | Submit match for IRB committee review | PI, CRC | JWT |
| `GET` | `/audit-log` | Query HIPAA audit log (immutable access records) | PI only | JWT |
| `GET` | `/health` | Health check with service dependency status | Public | None |

### Example: Submit patient for matching

```bash
curl -X POST http://localhost:8000/match \
  -H "Authorization: Bearer <jwt-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "patient_token": "PT-abc123",
    "conditions": ["breast cancer"],
    "include_phases": ["PHASE3"],
    "location_state": "CA"
  }'
```

---

## Agent Tools

All tools operate on de-identified data. Raw PHI never crosses the agent boundary.

| Tool | Description | Key Parameters |
|------|-------------|----------------|
| `search_patient_records` | Query EHR via FHIR R4 for de-identified clinical data (Condition, Medication, Observation, Procedure, AllergyIntolerance) | `patient_token` (required), `resource_types`, `condition_code` |
| `search_clinical_trials` | Search ClinicalTrials.gov for matching open trials | `condition` (required), `intervention`, `status`, `phase`, `location_state`, `max_results` |
| `assess_eligibility` | Criterion-by-criterion eligibility check against trial inclusion/exclusion criteria | `patient_token`, `nct_id`, `patient_summary`, `eligibility_criteria` |
| `check_contraindications` | Drug interaction and condition conflict detection | `patient_medications`, `patient_conditions`, `patient_allergies`, `trial_interventions` |
| `get_matching_score` | Weighted eligibility score (0-1) with per-criterion breakdown | `inclusion_results`, `exclusion_results`, `contraindications` |
| `request_irb_review` | Submit patient-trial match for IRB committee review (min score 0.5) | `patient_token`, `nct_id`, `match_score`, `justification` |

---

## MCP Server

The TypeScript MCP server exposes all 6 tools with a **PHI filter gate** that scans every response for PHI patterns before crossing the MCP boundary.

### Connect from Claude Desktop

```json
{
  "mcpServers": {
    "clinical-trial": {
      "command": "node",
      "args": ["mcp-server/dist/server.js"],
      "env": {
        "API_BASE_URL": "http://localhost:8000",
        "MCP_AUTH_TOKEN": "your-mcp-token"
      }
    }
  }
}
```

---

## React UI

| Component | Description |
|-----------|-------------|
| `Dashboard.tsx` | Overview: active matches, trial count, pending IRB submissions |
| `MatchingForm.tsx` | Submit a patient for AI-powered trial matching |
| `MatchDetail.tsx` | Match results with criterion-by-criterion eligibility breakdown |
| `PatientSearch.tsx` | Search patients using de-identified tokens |
| `TrialSearch.tsx` | Browse and filter ClinicalTrials.gov trials |
| `IRBQueue.tsx` | IRB submission queue with approval status tracking |
| `AuditTrail.tsx` | HIPAA audit log viewer with date/user/resource filters |
| `StatusBadge.tsx` | Reusable status indicator component |
| `Layout.tsx` | Role-based navigation (PI sees all; Sponsors see restricted views) |

---

## Testing

```bash
# Install test dependencies
pip install -r requirements-test.txt

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=. --cov-report=term-missing
```

| Test File | Coverage |
|-----------|----------|
| `test_api_routes.py` | All 6 API endpoints with role-based access checks |
| `test_tools.py` | All 6 agent tool implementations |
| `test_orchestrator.py` | Agent loop with mocked Bedrock (multi-round tool use) |
| `test_anonymizer.py` | All 18 HIPAA Safe Harbor identifiers + age capping |
| `test_audit.py` | Audit log creation, querying, retention |
| `test_consent.py` | Consent verification (present, missing, expired) |
| `test_rbac.py` | Role permissions (PI, CRC, Sponsor) |
| `test_fhir_client.py` | FHIR R4 client (mocked HTTP responses) |
| `test_clinical_trials.py` | ClinicalTrials.gov API (mocked HTTP responses) |
| `test_schemas.py` | Pydantic model validation |
| `test_integration.py` | Full HIPAA-compliant matching workflow |

**Total**: 11 test files. Bedrock, FHIR, and ClinicalTrials.gov are mocked.

---

## Environment Variables

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `APP_NAME` | `clinical-trial-agent` | No | Application name |
| `ENVIRONMENT` | `development` | No | Runtime environment |
| `DEBUG` | `true` | No | Enable debug mode (Swagger docs visible) |
| `LOG_LEVEL` | `INFO` | No | Logging level |
| `DATABASE_URL` | `postgresql+asyncpg://clinical:clinical@localhost:5432/clinical_trials` | Yes | Async PostgreSQL connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Yes | Redis for PHI token store |
| `AWS_REGION` | `us-east-1` | Yes | AWS region |
| `AWS_ACCESS_KEY_ID` | -- | Yes | AWS access key |
| `AWS_SECRET_ACCESS_KEY` | -- | Yes | AWS secret key |
| `BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514` | Yes | Bedrock model ID |
| `BEDROCK_MAX_TOKENS` | `4096` | No | Max tokens per Bedrock response |
| `S3_BUCKET_NAME` | `clinical-trial-agent-data` | Yes | S3 bucket for data storage |
| `KMS_KEY_ARN` | -- | Yes (prod) | Customer-managed KMS key for encryption |
| `FHIR_SERVER_URL` | `http://localhost:8080/fhir` | Yes | FHIR R4 server endpoint |
| `FHIR_AUTH_TOKEN` | -- | No | FHIR server auth token |
| `CLINICAL_TRIALS_API_URL` | `https://clinicaltrials.gov/api/v2/studies` | No | ClinicalTrials.gov API URL |
| `MCP_SERVER_URL` | `http://localhost:3001` | No | MCP server URL |
| `MCP_SERVER_PORT` | `3001` | No | MCP server port |
| `JWT_SECRET` | `CHANGE-ME-IN-PRODUCTION` | Yes | JWT signing secret |
| `JWT_ALGORITHM` | `HS256` | No | JWT algorithm |
| `CONSENT_CHECK_ENABLED` | `true` | No | Enable consent verification |
| `AUDIT_RETENTION_YEARS` | `6` | No | HIPAA audit log retention period |

---

## Deployment

### AWS (Terraform -- HIPAA-eligible)

```bash
cd terraform
terraform init
terraform plan -var-file="production.tfvars"
terraform apply
```

**Infrastructure decisions for HIPAA**:
- No public subnets for any service handling PHI
- VPC endpoints for S3 and Bedrock (traffic stays on AWS backbone)
- Customer-managed KMS key for all encryption (at rest and in transit)
- RDS in isolated subnets with no internet access
- CloudTrail with log file validation enabled
- S3 lifecycle: Standard -> Glacier (90 days) -> Expire (7 years)
- ECS tasks run in private subnets behind ALB

### Production checklist

- [ ] Replace all default secrets (`JWT_SECRET`, API keys)
- [ ] Set `DEBUG=false` to disable Swagger docs in production
- [ ] Configure customer-managed KMS key (`KMS_KEY_ARN`)
- [ ] Enable RDS automated backups with 35-day retention
- [ ] Set `CONSENT_CHECK_ENABLED=true`
- [ ] Restrict CORS origins to your clinical portal domain
- [ ] Configure CloudWatch alarms for PHI access anomalies
- [ ] Enable WAF on ALB for additional protection
- [ ] Conduct BAA (Business Associate Agreement) review with AWS

---

## Enterprise Patterns

| Pattern | Implementation |
|---------|---------------|
| **PHI de-identification** | All 18 HIPAA Safe Harbor identifiers stripped before LLM processing. Age capped at 89. PHI tokens stored in Redis for internal re-identification only. |
| **Consent verification** | Every patient data access verifies active research consent. Expired or missing consent blocks the operation. |
| **Immutable audit log** | Every PHI access logged with: user, role, action, resource, patient, justification, IP, session. 6-year retention. |
| **RBAC** | PI (full access), CRC (match + search), Sponsor (de-identified aggregates only). Permission decorators on every endpoint. |
| **HIPAA middleware** | Strips PHI from error responses, adds security headers (HSTS, X-Frame-Options, no-cache), logs all requests. |
| **PHI-safe logging** | Custom log formatter strips SSN, email, phone, MRN, and date patterns from all log output. |
| **MCP PHI filter** | All MCP responses scanned for PHI patterns before crossing the MCP boundary to external agents. |
| **Conservative matching** | Agent never recommends enrollment. Uncertain criteria marked as "unable to determine". All matches require clinician review. |
| **IRB gating** | Matches below score threshold (0.5) rejected for IRB submission. No enrollment action permitted until IRB approval. |
| **Network isolation** | PHI services in private subnets. VPC endpoints for AWS services. No public internet exposure. |

## Model provider

This agent talks to the model through [`model_gateway.py`](model_gateway.py). It defaults to **AWS Bedrock** and can run on the **Anthropic API** or any **OpenAI-compatible** server by setting environment variables, with no code changes:

| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | for `anthropic` (you choose the model) |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | for `openai` (base URL optional, for compatible servers) |

On other providers the single model you name replaces the Bedrock model ids in this agent's settings, Bedrock-only features such as guardrails are refused, and streaming is replayed after the full reply.  Details and limits: [`templates/model-gateway`](../../templates/model-gateway).
