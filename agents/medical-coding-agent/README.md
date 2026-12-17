# Medical Coding AI Agent

An enterprise AI agent that automates ICD-10, CPT, and HCPCS code assignment from clinical documentation. Uses AWS Bedrock Claude for NLP extraction of diagnoses, procedures, and modifiers from physician notes, operative reports, and discharge summaries.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [AI Concepts](#ai-concepts)
  - [Agent Loop](#agent-loop)
  - [Tool Calling](#tool-calling)
  - [Model Context Protocol (MCP)](#model-context-protocol-mcp)
- [Medical Coding Domain](#medical-coding-domain)
  - [ICD-10-CM/PCS](#icd-10-cmpcs)
  - [CPT/HCPCS](#cpthcpcs)
  - [MS-DRG Grouping](#ms-drg-grouping)
  - [NCCI Compliance](#ncci-compliance)
  - [Clinical Documentation Improvement](#clinical-documentation-improvement)
  - [Reimbursement Calculation](#reimbursement-calculation)
- [Project Structure](#project-structure)
- [Setup](#setup)
  - [Prerequisites](#prerequisites)
  - [Local Development](#local-development)
  - [Docker Compose](#docker-compose)
  - [AWS Deployment](#aws-deployment)
- [API Reference](#api-reference)
- [Testing](#testing)
- [MCP Server](#mcp-server-integration)
- [UI Components](#ui-components)

---

## Overview

Medical coding is the process of translating clinical documentation into standardized codes for billing, quality reporting, and clinical research. This agent automates the coding workflow:

1. **Document Upload** - Clinical documents (progress notes, operative reports, discharge summaries) are uploaded to the system
2. **NLP Extraction** - The agent parses clinical text to extract diagnoses, procedures, medications, and clinical context
3. **Code Assignment** - ICD-10-CM diagnosis codes and CPT/HCPCS procedure codes are assigned with confidence scores
4. **DRG Grouping** - For inpatient encounters, MS-DRG is calculated from assigned codes
5. **Compliance Checking** - NCCI edits, MUE limits, LCD/NCD medical necessity, and modifier validation are performed
6. **CDI Analysis** - Documentation specificity gaps are identified and physician queries are generated
7. **Reimbursement Estimation** - Expected payment is calculated using RVU-based fee schedules or DRG payment rates
8. **Human Review** - Coded encounters enter a review queue for approval, modification, or rejection

The system maintains a hash-chained immutable audit trail for all coding actions, supporting HIPAA compliance and audit readiness.

## Architecture

```
                    +-------------------+
                    |   React UI (SPA)  |
                    |  Vite + Tailwind  |
                    +--------+----------+
                             |
                             | REST API (JWT)
                             |
                    +--------v----------+
                    |  FastAPI Backend   |
                    |  - Routes          |
                    |  - Services        |
                    |  - Tools           |
                    +----+----+----+----+
                         |    |    |
              +----------+    |    +----------+
              |               |               |
     +--------v---+   +------v------+  +------v------+
     | PostgreSQL  |   | AWS Bedrock |  |    Redis    |
     |  (Async)    |   |   Claude    |  |   (Cache)   |
     +-------------+   +-------------+  +-------------+

                    +-------------------+
                    |   MCP Server      |
                    |  JSON-RPC 2.0     |
                    |  Streamable HTTP  |
                    +-------------------+
```

### Components

- **Backend (FastAPI)**: Async Python API with SQLAlchemy ORM, JWT auth, RBAC
- **NLP Engine**: Rule-based clinical NLP for diagnosis/procedure extraction with negation detection
- **ICD-10 Engine**: Code lookup, hierarchy navigation, Excludes1 validation, crosswalks
- **CPT Engine**: E&M level determination, NCCI edit checking, modifier logic, bundling rules
- **DRG Grouper**: MDC assignment, CC/MCC classification, surgical hierarchy, relative weight
- **Compliance Checker**: NCCI PTP edits, MUE limits, LCD/NCD medical necessity, age/sex edits
- **CDI Analyzer**: Specificity gap identification, physician query generation, SOI/ROM impact
- **Audit Service**: Hash-chained immutable audit trail with chain verification
- **MCP Server**: JSON-RPC 2.0 over Streamable HTTP exposing all tools to MCP clients
- **React UI**: 10-component SPA with coding workbench, review queue, DRG calculator, analytics

## AI Concepts

### Agent Loop

The coding agent implements the standard AWS Bedrock Converse multi-turn tool-calling pattern:

```python
async def run_coding_agent(encounter_text, encounter_type):
    messages = [{"role": "user", "content": [{"text": prompt}]}]
    tools = get_tool_definitions()  # 8 medical coding tools

    while True:
        response = bedrock.converse(
            modelId=MODEL_ID,
            messages=messages,
            toolConfig={"tools": tools},
            system=[{"text": SYSTEM_PROMPT}],
        )

        if response["stopReason"] == "end_turn":
            return parse_final_response(response)

        if response["stopReason"] == "tool_use":
            tool_results = []
            for block in response["output"]["message"]["content"]:
                if "toolUse" in block:
                    result = await dispatch_tool(block["toolUse"])
                    tool_results.append({"toolResult": {...}})
            messages.append(response["output"]["message"])
            messages.append({"role": "user", "content": tool_results})
```

The agent receives clinical text, calls tools in sequence (extract diagnoses, extract procedures, validate compliance, assign DRG, etc.), and produces a structured coding result with confidence scores.

### Tool Calling

Eight tools are registered with Bedrock's `toolConfig`:

| Tool | Purpose | Input | Output |
|------|---------|-------|--------|
| `extract_diagnoses` | NLP extraction of ICD-10 codes | Clinical text | Diagnoses with codes, confidence, context |
| `extract_procedures` | NLP extraction of CPT/HCPCS codes | Clinical text | Procedures with modifiers, E&M level |
| `validate_code_pair` | NCCI bundling edit check | Two codes | Edit status, modifier bypass rules |
| `assign_drg` | MS-DRG calculation | Dx + Proc codes | DRG code, weight, MDC, CC/MCC tier |
| `check_medical_necessity` | LCD/NCD coverage validation | Procedure + diagnoses | Coverage status, requirements |
| `suggest_modifiers` | CPT modifier recommendation | Code + context | Suggested modifiers with validation |
| `query_cdi` | CDI query generation | Diagnosis codes | Specificity gaps, queries, opportunities |
| `calculate_reimbursement` | Payment estimation | Procedure codes | RVU breakdown, DRG/APC payment |

### Model Context Protocol (MCP)

The MCP server exposes all 8 coding tools as MCP tools over Streamable HTTP transport. Any MCP-compatible client (Claude Desktop, Claude Code, custom agents) can connect and invoke the coding workflow.

Protocol flow:
1. Client sends `initialize` request, server returns capabilities
2. Client calls `tools/list` to discover available tools
3. Client calls `tools/call` with tool name and arguments
4. Server dispatches to the appropriate handler and returns results

The server implements JSON-RPC 2.0 with session management via the `Mcp-Session-Id` header.

## Medical Coding Domain

### ICD-10-CM/PCS

ICD-10-CM (Clinical Modification) codes classify diagnoses with up to 7 characters:

- **Chapter** (e.g., IX: Circulatory System)
- **Block** (e.g., I20-I25: Ischemic Heart Disease)
- **Category** (e.g., I50: Heart Failure) - 3 characters
- **Subcategory** (e.g., I50.2: Systolic Heart Failure) - 4-5 characters
- **Code** (e.g., I50.21: Acute Systolic HF) - up to 7 characters

Key concepts:
- **Billable vs. Header**: Only leaf-level codes are billable
- **Excludes1**: Codes that CANNOT be used together (mutual exclusion)
- **Excludes2**: Codes that CAN coexist but "not included here"
- **Code First / Use Additional**: Etiology/manifestation coding order
- **Laterality**: 5th/6th character specifies left/right/bilateral
- **7th Character Extension**: A (initial), D (subsequent), S (sequela) for injury codes

### CPT/HCPCS

CPT (Current Procedural Terminology) codes identify medical procedures:

- **E&M Codes** (99202-99499): Office visits, hospital care, consultations
  - 2021+ guidelines use MDM complexity: straightforward, low, moderate, high
  - Three elements: problems addressed, data reviewed, risk of management
- **Surgical Codes** (10000-69999): Procedures with global periods (0, 10, 90 days)
- **Radiology** (70000-79999), **Pathology** (80000-89999), **Medicine** (90000-99999)

Key concepts:
- **Global Period**: Post-operative follow-up included in surgical code
- **Add-on Codes**: Must be reported with a primary procedure code
- **Modifiers**: -25 (significant separate E&M), -59 (distinct service), -50 (bilateral), -LT/-RT (laterality)
- **NCCI Edits**: Column 1/Column 2 bundling rules from CMS

### MS-DRG Grouping

Medicare Severity Diagnosis Related Groups classify inpatient stays:

1. **Pre-MDC DRGs**: Transplants, tracheostomy, ECMO (assigned first)
2. **MDC Assignment**: Based on principal diagnosis (26 Major Diagnostic Categories)
3. **Surgical vs. Medical Partition**: Presence of OR procedure determines partition
4. **CC/MCC Subclassification**: Secondary diagnoses classified as:
   - **MCC** (Major Complication/Comorbidity): e.g., sepsis, respiratory failure, AKI
   - **CC** (Complication/Comorbidity): e.g., COPD, chronic HF, diabetes with complications
   - **NonCC**: e.g., hypertension alone, uncomplicated diabetes
5. **Relative Weight**: Payment multiplier (e.g., DRG 470 TKA = 1.9058)
6. **POA Indicators**: Present on Admission status affects whether secondary diagnoses count

### NCCI Compliance

The National Correct Coding Initiative prevents improper code pairs:

- **PTP Edits**: Column 1 (comprehensive) / Column 2 (component) code pairs
  - Some allow modifier bypass (-59, XE, XS, XP, XU)
  - Some do not allow bypass (component always bundled)
- **MUE (Medically Unlikely Edits)**: Maximum units per code per day/encounter
- **LCD/NCD**: Local/National Coverage Determinations linking procedures to diagnoses
- **Global Period Edits**: Procedures during another code's global period

### Clinical Documentation Improvement

CDI identifies documentation gaps that affect code specificity and DRG accuracy:

- **Specificity Gaps**: "Pneumonia" lacks organism; "Heart failure" lacks type (systolic/diastolic)
- **CC/MCC Capture**: Clinical indicators suggesting an unrecorded MCC (e.g., AKI, respiratory failure)
- **Query Generation**: Structured physician queries requesting clarification
- **SOI/ROM Impact**: Severity of Illness and Risk of Mortality scoring changes

### Reimbursement Calculation

Medicare payment methodology:

- **Professional Fee**: (Work RVU x Work GPCI + PE RVU x PE GPCI + MP RVU x MP GPCI) x Conversion Factor ($33.89)
- **GPCI**: Geographic Practice Cost Index adjusts by locality
- **DRG Payment** (Inpatient): Base Rate ($6,378.38) x Relative Weight
- **APC Payment** (Outpatient): Ambulatory Payment Classification rates
- **MPPR**: Multiple Procedure Payment Reduction (50% PE for 2nd+ procedures)
- **Bilateral**: 150% payment for modifier -50

## Project Structure

```
medical-coding-agent/
├── backend/                    # FastAPI + SQLAlchemy async backend
│   ├── app/
│   │   ├── main.py            # FastAPI app factory
│   │   ├── config.py          # Pydantic settings
│   │   ├── models.py          # SQLAlchemy ORM models
│   │   ├── schemas.py         # Pydantic request/response schemas
│   │   ├── database.py        # Async engine + session
│   │   ├── auth.py            # JWT + RBAC
│   │   ├── routes/            # API endpoints
│   │   ├── services/          # Domain logic engines
│   │   └── tools/             # Bedrock tool implementations
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/                 # MCP server (JSON-RPC 2.0)
├── ui/                         # React + TypeScript + Tailwind
├── tests/                      # 200+ pytest tests
├── terraform/                  # AWS infrastructure
├── docker-compose.yml          # Full stack deployment
└── README.md
```

## Setup

### Prerequisites

- Python 3.12+
- Node.js 20+
- PostgreSQL 16+
- Redis 7+
- AWS account with Bedrock access (Claude model enabled)

### Local Development

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Configure settings
uvicorn app.main:app --reload --port 8000

# UI
cd ui
npm install
npm run dev

# MCP Server
cd mcp_server
pip install -r requirements.txt
python server.py 8001
```

### Docker Compose

```bash
# Start all services
docker compose up -d

# Services:
# - PostgreSQL: localhost:5432
# - Redis: localhost:6379
# - API: localhost:8000
# - MCP: localhost:8001
# - UI: localhost:5173
```

### AWS Deployment

```bash
cd terraform
terraform init
terraform plan -var="db_password=YOUR_SECURE_PASSWORD"
terraform apply
```

## API Reference

### Authentication

All endpoints require JWT bearer token:
```
Authorization: Bearer <token>
```

Roles: `coder`, `reviewer`, `auditor`, `admin`

### Endpoints

#### Encounters

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/encounters/` | Create encounter |
| GET | `/api/v1/encounters/` | List encounters |
| GET | `/api/v1/encounters/{id}` | Get encounter |
| PATCH | `/api/v1/encounters/{id}` | Update encounter |
| DELETE | `/api/v1/encounters/{id}` | Delete (admin only) |

#### Coding

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/coding/auto-code` | Run deterministic auto-coding |
| POST | `/api/v1/coding/agent-code` | Run full Bedrock agent loop |

#### Reviews

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/reviews/queue` | Get review queue |
| POST | `/api/v1/reviews/` | Submit review decision |
| GET | `/api/v1/reviews/{encounter_id}` | Get reviews for encounter |

#### Analytics

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/analytics/summary` | Accuracy, productivity, denials |
| GET | `/api/v1/analytics/accuracy-trend` | Accuracy over time |

#### Audit

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/audit/entries` | List audit entries |
| POST | `/api/v1/audit/report` | Generate compliance report |
| GET | `/api/v1/audit/verify-chain` | Verify hash chain integrity |

#### Health & Tools

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/api/v1/tools` | List available coding tools |

### Example: Auto-Code an Encounter

```bash
# 1. Create encounter
curl -X POST http://localhost:8000/api/v1/encounters/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "patient_mrn": "MRN001",
    "patient_name": "John Smith",
    "encounter_number": "ENC-2024-001",
    "encounter_type": "inpatient",
    "service_date": "2024-01-15T10:00:00Z",
    "attending_physician": "Dr. Johnson",
    "facility_npi": "1234567890",
    "clinical_text": "Patient admitted with acute chest pain..."
  }'

# 2. Auto-code
curl -X POST http://localhost:8000/api/v1/coding/auto-code \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"encounter_id": "UUID_FROM_STEP_1"}'
```

## Testing

The test suite includes 200+ test functions across 12 test files:

```bash
cd backend
pytest ../tests/ -v --tb=short

# Run specific test file
pytest ../tests/test_nlp_extractor.py -v

# Run specific test class
pytest ../tests/test_drg_grouper.py::TestDRGGrouping -v
```

### Test Coverage

| Test File | Tests | Focus |
|-----------|-------|-------|
| `test_nlp_extractor.py` | 30 | Diagnosis extraction, negation, laterality, procedures, medications |
| `test_icd10_engine.py` | 28 | Code lookup, hierarchy, validation, Excludes1, crosswalks |
| `test_cpt_engine.py` | 27 | CPT assignment, E&M levels, NCCI edits, bundling, modifiers, MPPR |
| `test_drg_grouper.py` | 22 | MDC assignment, CC/MCC, DRG grouping, what-if, POA |
| `test_compliance_checker.py` | 22 | NCCI PTP, MUE, LCD/NCD, age/sex, global period |
| `test_cdi_analyzer.py` | 18 | Specificity gaps, CC/MCC opportunities, query generation, SOI/ROM |
| `test_agent.py` | 20 | Tool definitions, dispatch, prompt building, response parsing |
| `test_routes.py` | 25 | Auth, schemas, API structure, endpoint registration |
| `test_audit.py` | 15 | Hash computation, chain integrity, tamper detection |
| `test_reimbursement.py` | 17 | RVU calculation, GPCI, DRG payment, APC, modifiers, MPPR |
| `test_mcp_server.py` | 16 | JSON-RPC 2.0, sessions, tool list, tool call, protocol |
| `test_integration.py` | 17 | End-to-end workflows for 7 clinical scenarios |

### Clinical Scenarios

Tests use realistic clinical scenarios:

- **Chest pain**: ICD-10 R07.9/I20.9, CPT 99214/93000, E&M level determination
- **Total knee replacement**: ICD-10 M17.11, CPT 27447, DRG 469/470, modifier LT/RT
- **Appendectomy**: ICD-10 K35.80, CPT 44970, DRG 343, laparoscopic approach
- **Pneumonia**: ICD-10 J18.9 refined to J15.1, DRG 193-195, organism specificity
- **Diabetes with complications**: ICD-10 E11.65/E11.311, multiple specificity requirements
- **Heart failure exacerbation**: ICD-10 I50.23, CC/MCC classification, DRG 291-293
- **Colonoscopy with polypectomy**: CPT 45385, NCCI bundling with 45378/45380

## MCP Server Integration

Connect to the MCP server from Claude Desktop or any MCP client:

```json
{
  "mcpServers": {
    "medical-coding": {
      "url": "http://localhost:8001/mcp",
      "transport": "streamable-http"
    }
  }
}
```

Available tools via MCP:
- `extract_diagnoses` - Parse clinical text for ICD-10 codes
- `extract_procedures` - Parse clinical text for CPT/HCPCS codes
- `validate_code_pair` - Check NCCI bundling edits
- `assign_drg` - Calculate MS-DRG
- `check_medical_necessity` - Verify LCD/NCD coverage
- `suggest_modifiers` - Recommend CPT modifiers
- `query_cdi` - Generate CDI queries
- `calculate_reimbursement` - Estimate Medicare payment

## UI Components

| Component | Description |
|-----------|-------------|
| `Layout` | Sidebar navigation + header + content area |
| `EncounterUpload` | Drag-and-drop document upload + manual entry form |
| `CodingWorkbench` | Main workspace: document viewer + code suggestions + DRG + compliance |
| `CodeSearch` | ICD-10/CPT code search with hierarchy browser |
| `ReviewQueue` | Human review queue with approve/reject/modify actions |
| `DRGCalculator` | Interactive DRG grouper with what-if analysis |
| `CDIAlerts` | CDI query alerts and physician communication |
| `CompliancePanel` | NCCI edits, LCD checks, modifier validation results |
| `AnalyticsDashboard` | Accuracy rates, productivity metrics, denial trends |
| `AuditLog` | Immutable audit trail viewer with chain verification |

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://...` | Async PostgreSQL connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis cache connection |
| `AWS_REGION` | `us-east-1` | AWS region for Bedrock |
| `BEDROCK_MODEL_ID` | `anthropic.claude-sonnet-4-20250514` | Bedrock model ID |
| `JWT_SECRET_KEY` | `dev-secret-...` | JWT signing key |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | Allowed CORS origins |
| `AUTO_CODE_CONFIDENCE_THRESHOLD` | `0.85` | Min confidence for auto-approval |
| `MEDICARE_CONVERSION_FACTOR` | `33.8872` | CY 2024 Medicare CF |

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
