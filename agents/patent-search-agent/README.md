# Patent Search & Analysis AI Agent

An enterprise AI agent that automates prior art searches, patentability analysis, freedom-to-operate (FTO) assessments, and patent landscape mapping. Uses AWS Bedrock Claude for semantic analysis of patent claims, technical descriptions, and prosecution history.

## Architecture Overview

```
                    +-------------------+
                    |   React UI (Vite) |
                    |  TypeScript + TW  |
                    +---------+---------+
                              |
                    +---------v---------+
                    | FastAPI Backend    |
                    | (async, JWT RBAC) |
                    +---------+---------+
                              |
              +---------------+---------------+
              |               |               |
     +--------v------+ +-----v-------+ +-----v--------+
     | Patent Search  | | Analysis    | | Landscape    |
     | Service        | | Engine      | | Mapper       |
     +--------+------+ +-----+-------+ +-----+--------+
              |               |               |
     +--------v---------------v---------------v--------+
     |           Bedrock Converse Agent Loop            |
     |  (multi-turn tool calling, semantic analysis)    |
     +--------+----------------------------------------+
              |
     +--------v----------------------------------------+
     | Tool Registry: search_prior_art, parse_claims,   |
     | analyze_novelty, assess_obviousness,              |
     | map_fto_claims, build_landscape,                  |
     | find_design_around, monitor_filings               |
     +--------------------------------------------------+
              |
     +--------v-----------+    +-------------------------+
     | Patent Databases    |    | MCP Server (stdio)     |
     | USPTO, EPO, WIPO,  |    | Patent analysis tools   |
     | Google Patents      |    | for Claude Desktop      |
     +--------------------+    +-------------------------+
```

## Core Capabilities

### 1. Prior Art Search
- **Multi-database search**: USPTO (PatFT/AppFT), EPO (Espacenet/OPS), WIPO (PatentScope), Google Patents
- **Search strategies**: keyword (Boolean), CPC/IPC classification, semantic embedding-based, citation chain traversal, combined
- **CPC hierarchy**: Section -> Class -> Subclass -> Group -> Subgroup with tree distance scoring
- **Patent family deduplication**: DOCDB family and INPADOC family deduplication across databases
- **Relevance scoring**: weighted composite of keyword overlap, semantic similarity, classification match, and citation proximity
- **Non-patent literature (NPL)**: integration with Semantic Scholar for academic papers and standards

### 2. Claim Analysis
- **Structural parsing**: preamble, transitional phrase (comprising/consisting of/consisting essentially of), body with limitations
- **Claim hierarchy**: independent vs dependent claim tree construction with inheritance
- **Means-plus-function**: 35 USC 112(f) element identification and scope limitation awareness
- **Scope assessment**: breadth scoring (0.0 narrow to 1.0 broad) based on limitation count, transitional phrase, and claim type
- **Element extraction**: key technical elements for comparison and mapping

### 3. Patentability Analysis

#### 35 USC 101 - Subject Matter Eligibility (Alice/Mayo)
- **Step 1**: Judicial exception detection (abstract idea categories: mathematical concepts, mental processes, organizing human activity; laws of nature; natural phenomena)
- **Step 2A Prong 2**: Practical application indicators (improvement to technology, particular machine, transformation, specific treatment)
- **Step 2B**: Significantly more analysis (non-conventional elements beyond routine activity)

#### 35 USC 102 - Novelty (Anticipation)
- **Element-by-element mapping**: each claim limitation mapped to prior art disclosure
- **Disclosure types**: explicit, inherent, obvious identification
- **Single reference analysis**: proper anticipation requires all elements in one reference
- **Confidence scoring**: per-element and per-claim confidence levels

#### 35 USC 103 - Non-Obviousness (Graham v. John Deere)
- **Graham factors**: scope/content of prior art, differences from claims, level of ordinary skill, secondary considerations
- **KSR rationales**: 7 rationale categories for motivation to combine (combining known elements, simple substitution, known technique with predictable results, obvious to try, etc.)
- **Secondary considerations**: commercial success, long-felt need, failure of others, teaching away, unexpected results, copying, licensing
- **Multi-reference analysis**: combination of references with motivation assessment

### 4. Freedom-to-Operate (FTO) Analysis
- **Claim chart construction**: automated mapping of product features to patent claim elements
- **Literal infringement**: element-by-element matching with confidence scores
- **Doctrine of equivalents**: function-way-result test for each unmatched element
- **Risk classification**: HIGH (literal infringement likely), MEDIUM (possible under DOE), LOW (design-around possible), CLEAR (no overlap)
- **Risk matrix**: product-by-patent aggregation across multiple products and patents
- **Design-around suggestions**: per-element strategies with feasibility and effort assessment

### 5. Patent Landscape Mapping
- **Filing trends**: applications over time by jurisdiction with trend direction analysis
- **Assignee analysis**: top filers, portfolio size, focus areas, growth rates, citation intensity
- **Geographic strategy**: filing distribution with strategy classification (global/regional/bilateral/domestic)
- **White space identification**: low-density technology areas with opportunity scoring
- **Citation clusters**: interconnected patent groups with central patent identification
- **Technology evolution**: CPC focus changes across time periods
- **Competitive positioning**: player comparison by portfolio size, citations, and focus

### 6. Similarity Scoring
- **Semantic similarity**: embedding-based comparison via Bedrock Titan Embeddings (fallback: TF-IDF word overlap)
- **Structural similarity**: claim element overlap ratio
- **Classification similarity**: CPC code tree distance
- **Citation similarity**: shared citation networks (bibliographic coupling, co-citation)
- **Hybrid scoring**: configurable weighted combination of all dimensions

## Technology Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python 3.12, FastAPI, SQLAlchemy (async), PostgreSQL |
| **AI/ML** | AWS Bedrock Claude (Converse API), Titan Embeddings |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts |
| **Auth** | JWT (python-jose), bcrypt, RBAC (4 roles) |
| **MCP Server** | JSON-RPC over stdio, 7 tools, 4 resource guides |
| **Infrastructure** | Docker Compose, Terraform (ECS Fargate, RDS, CloudWatch) |
| **Testing** | pytest, pytest-asyncio, 235+ test functions |

## User Roles (RBAC)

| Role | Permissions |
|------|------------|
| `admin` | Full access to all resources including audit logs |
| `patent_attorney` | Create/manage analyses, searches, landscapes, monitors |
| `analyst` | Create/manage analyses, searches, landscapes |
| `inventor` | Create searches, view own results |

## Project Structure

```
patent-search-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app with lifespan, auth, health
│   │   ├── config.py                # Settings via pydantic-settings
│   │   ├── models.py                # 10 SQLAlchemy models, 8 enums
│   │   ├── schemas.py               # 25+ Pydantic request/response schemas
│   │   ├── database.py              # Async engine, session factory
│   │   ├── auth.py                  # JWT + RBAC middleware
│   │   ├── routes/                  # 5 route modules, 20+ endpoints
│   │   ├── services/                # 7 service modules (domain logic)
│   │   └── tools/                   # 8 Bedrock Converse tools
│   ├── requirements.txt
│   └── Dockerfile
├── mcp_server/                      # MCP protocol server (stdio)
│   ├── server.py                    # JSON-RPC routing
│   └── handlers.py                  # Tool delegation
├── ui/                              # React SPA
│   └── src/
│       ├── components/              # 9 page components
│       └── hooks/                   # 3 React Query hooks
├── tests/                           # 12 test modules, 235+ tests
├── terraform/                       # AWS infrastructure
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites
- Python 3.12+
- Node.js 20+
- PostgreSQL 16+
- AWS account with Bedrock access
- Docker (optional)

### Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Configure environment
export DATABASE_URL="postgresql+asyncpg://patent:patent@localhost:5432/patent_search"
export JWT_SECRET="your-secret-key"
export AWS_REGION="us-east-1"

# Start server
uvicorn app.main:app --reload --port 8000
```

### Frontend Setup

```bash
cd ui
npm install
npm run dev
```

### Docker Compose

```bash
docker-compose up -d
```

### Running Tests

```bash
cd tests
pip install pytest pytest-asyncio
pytest -v --tb=short
```

## API Endpoints

### Authentication
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/register` | Register new user |
| POST | `/api/auth/login` | Authenticate, get JWT |
| GET | `/api/auth/me` | Get current user |

### Prior Art Searches
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/searches` | Create search (async) |
| GET | `/api/searches` | List searches |
| GET | `/api/searches/:id` | Get search with results |
| DELETE | `/api/searches/:id` | Delete search |
| POST | `/api/searches/:id/cancel` | Cancel running search |
| POST | `/api/searches/:id/chat` | Chat with agent |

### Patentability Analysis
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/analyses` | Create analysis (async) |
| GET | `/api/analyses` | List analyses |
| GET | `/api/analyses/:id` | Get analysis |
| DELETE | `/api/analyses/:id` | Delete analysis |

### Landscape Analysis
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/landscapes` | Create landscape (async) |
| GET | `/api/landscapes` | List landscapes |
| GET | `/api/landscapes/:id` | Get landscape |
| DELETE | `/api/landscapes/:id` | Delete landscape |

### Patent Monitoring
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/monitors` | Create monitor |
| GET | `/api/monitors` | List monitors |
| GET | `/api/monitors/:id` | Get monitor with alerts |
| PUT | `/api/monitors/:id/toggle` | Toggle active/paused |
| DELETE | `/api/monitors/:id` | Delete monitor |
| GET | `/api/monitors/:id/alerts` | Get alerts |
| PUT | `/api/monitors/alerts/:id/read` | Mark alert read |

### Audit
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/audit` | List entries (admin) |
| GET | `/api/audit/my` | List own entries |
| GET | `/api/audit/resource/:type/:id` | Resource history |

## MCP Server Tools

The MCP server exposes patent analysis tools for use with Claude Desktop and other MCP clients:

| Tool | Description |
|------|-------------|
| `search_prior_art` | Multi-database prior art search with relevance ranking |
| `parse_patent_claims` | Parse claims into structural elements |
| `analyze_patentability` | Full 101/102/103 analysis |
| `analyze_fto` | Freedom-to-operate claim chart mapping |
| `build_landscape` | Technology landscape generation |
| `find_design_around` | Design-around strategy suggestions |
| `compute_similarity` | Multi-dimensional patent similarity |

## Bedrock Agent Tools

The Bedrock Converse agent loop has access to 8 tools:

1. **search_prior_art** - Search USPTO, EPO, WIPO, Google Patents
2. **parse_claims** - Parse patent claims into preamble, transitional phrase, limitations
3. **analyze_novelty** - 35 USC 102 element-by-element comparison
4. **assess_obviousness** - 35 USC 103 Graham v. John Deere framework
5. **map_fto_claims** - Product feature to claim element mapping
6. **build_landscape** - Technology landscape from patent corpus
7. **find_design_around** - Design-around strategies for blocking patents
8. **monitor_filings** - Track new filings by competitor/technology

## Test Coverage

| Module | Test Count | Coverage Areas |
|--------|-----------|----------------|
| Prior Art Searcher | 28 | Multi-DB search, ranking, dedup, CPC, scoring |
| Claim Analyzer | 27 | Parsing, elements, dependent chains, MPF, scope |
| Patentability Engine | 22 | 101 eligibility, 102 novelty, 103 obviousness |
| FTO Analyzer | 22 | Claim charts, DOE, risk matrix, design-around |
| Landscape Mapper | 22 | Trends, assignees, geography, white spaces, citations |
| Similarity Scorer | 22 | Semantic, structural, classification, citation, hybrid |
| Agent Loop | 20 | Tool calling, multi-turn, error handling, registry |
| Routes/Auth | 25 | JWT, RBAC, schema validation, token handling |
| Audit | 15 | Logging, querying, filtering, counting |
| Design Around | 15 | Strategies, feasibility, MPF handling |
| MCP Server | 15 | Protocol, tools, resources, error handling |
| Integration | 15 | Cross-service flows, tool handlers, CPC hierarchy |

**Total: 248 test functions**

## Key Patent Law Concepts

### Claim Transitional Phrases
- **"comprising"** - Open-ended; additional elements don't avoid infringement
- **"consisting of"** - Closed; only the listed elements allowed
- **"consisting essentially of"** - Semi-open; allows non-material additions

### Infringement Standards
- **Literal**: every claim element met by product feature
- **Doctrine of Equivalents**: function-way-result test (insubstantial differences)
- **Prosecution History Estoppel**: limits DOE based on arguments during prosecution

### KSR Rationales for Obviousness
1. Combining prior art elements according to known methods
2. Simple substitution of one known element for another
3. Use of known technique to improve similar devices
4. Applying a known technique to a known device
5. Obvious to try from finite identified solutions
6. Design incentives or market forces
7. Teaching/suggestion/motivation (TSM)

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://patent:patent@localhost:5432/patent_search` |
| `JWT_SECRET` | JWT signing secret | `change-me-in-production` |
| `AWS_REGION` | AWS region for Bedrock | `us-east-1` |
| `BEDROCK_MODEL_ID` | Bedrock model | `anthropic.claude-sonnet-4-20250514` |
| `USPTO_API_KEY` | USPTO Open Data API key | (empty) |
| `EPO_CONSUMER_KEY` | EPO OPS consumer key | (empty) |
| `EPO_CONSUMER_SECRET` | EPO OPS consumer secret | (empty) |
| `GOOGLE_PATENTS_API_KEY` | SerpAPI key for Google Patents | (empty) |
| `CORS_ORIGINS` | Allowed CORS origins (JSON array) | `["http://localhost:5173"]` |

## Deployment

### Terraform (AWS)

```bash
cd terraform
terraform init
terraform plan -var="db_password=xxx" -var="ecr_repo_url=123456789.dkr.ecr.us-east-1.amazonaws.com/patent-search"
terraform apply
```

Resources provisioned:
- ECS Fargate cluster with auto-scaling
- RDS PostgreSQL 16 with encryption and backups
- IAM roles with Bedrock invoke permissions
- CloudWatch log groups with 30-day retention
- VPC security groups for ECS and RDS

## License

MIT License. See the LICENSE file at the repository root.
