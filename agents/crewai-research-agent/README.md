# CrewAI Multi-Agent Research & Analysis System

An enterprise-grade platform that orchestrates multiple specialized AI agents using the **CrewAI** framework for market research, competitive intelligence, strategic advisory, and M&A due diligence. This project demonstrates multi-agent collaboration through CrewAI's crew-based orchestration model -- a fundamentally different approach from direct LLM tool-calling patterns used in other projects.

---

## Table of Contents

1. [What is CrewAI](#what-is-crewai)
2. [Why CrewAI (Not Direct Tool-Calling)](#why-crewai-not-direct-tool-calling)
3. [Architecture Overview](#architecture-overview)
4. [Crew Types](#crew-types)
5. [Agent Catalog](#agent-catalog)
6. [Tool Catalog](#tool-catalog)
7. [Project Structure](#project-structure)
8. [Setup & Installation](#setup--installation)
9. [Configuration](#configuration)
10. [API Reference](#api-reference)
11. [MCP Integration](#mcp-integration)
12. [UI Components](#ui-components)
13. [CrewAI vs Bedrock Converse Comparison](#crewai-vs-bedrock-converse-comparison)
14. [Deployment](#deployment)
15. [Extending the System](#extending-the-system)

---

## What is CrewAI

CrewAI is a Python framework for orchestrating **role-playing AI agents** that collaborate to accomplish complex tasks. It introduces several key abstractions that go beyond basic LLM function-calling:

### Core Concepts

| Concept | Description |
|---------|-------------|
| **Agent** | An autonomous unit with a defined **role**, **goal**, **backstory**, and set of **tools**. Each agent has a distinct persona that shapes how it approaches tasks. |
| **Task** | A specific assignment given to an agent, with a description of what to do, the expected output format, and an assigned agent. Tasks can depend on other tasks via `context`. |
| **Crew** | A team of agents working together on a set of tasks. The crew defines the execution process and manages inter-agent communication. |
| **Process** | How tasks are executed within a crew. **Sequential** runs tasks one after another, passing outputs forward. **Hierarchical** designates a manager agent that delegates tasks to team members. |
| **Tools** | Functions agents can call to interact with external systems -- web search, database queries, calculations, API calls, etc. |

### How Agents Collaborate

```
[Data Collector Agent]
        |
        | collects raw data
        v
[Market Analyst Agent]  <-- receives data via task context
        |
        | sizes market, analyses dynamics
        v
[Report Writer Agent]   <-- receives all prior outputs
        |
        | synthesises into executive report
        v
    Final Output
```

Each agent operates autonomously within its task, deciding which tools to use and how to structure its output. The `context` parameter on tasks enables agents to build on each other's work, creating a chain of increasingly refined analysis.

---

## Why CrewAI (Not Direct Tool-Calling)

This project exists alongside other sample projects that use direct LLM tool-calling (Bedrock Converse `tool_use`). Here is why CrewAI provides a different and complementary approach:

### Role-Playing Agents
Direct tool-calling treats the LLM as a single entity that calls functions. CrewAI gives each agent a **distinct persona** with role, goal, and backstory. A "Senior Financial Analyst" agent approaches problems differently than a "Chief Technology Scout" -- their backstory shapes their reasoning, priorities, and output style.

### Multi-Agent Collaboration
With direct tool-calling, there is one LLM maintaining one conversation. With CrewAI, **multiple agents take turns**, each contributing specialized expertise. The Data Collector gathers facts, the Analyst interprets them, and the Report Writer synthesises everything. Each agent focuses on what it does best.

### Task Dependencies
CrewAI's `context` parameter creates explicit dependency graphs between tasks. Task B can declare that it depends on the output of Task A, ensuring information flows correctly through the pipeline. Direct tool-calling requires the developer to manually manage this flow.

### Process Types
CrewAI supports both **sequential** (assembly line) and **hierarchical** (manager delegates to team) execution models. The Strategy crew uses hierarchical mode where the Strategy Advisor manages the Financial Analyst and Risk Analyst, deciding what work to delegate. This is not naturally expressible with single-LLM tool-calling.

### Built-in Memory and Delegation
Agents can remember previous interactions (memory=True) and delegate subtasks to other agents (allow_delegation=True). This enables sophisticated multi-turn collaboration patterns.

---

## Architecture Overview

```
+--------------------------------------------------+
|                    React UI                       |
|  ProjectDashboard | CrewBuilder | AgentMonitor    |
|  ReportViewer | SourceTracker | StrategyCanvas    |
+--------------------------------------------------+
                       |
                  REST API calls
                       |
+--------------------------------------------------+
|              FastAPI Backend (8000)                |
|  Auth (JWT+RBAC) | Projects | Crews | Reports     |
+--------------------------------------------------+
        |                           |
   CrewOrchestrator            ResultProcessor
        |                           |
+--------------------------------------------------+
|              CrewAI Engine                         |
|                                                   |
|  +----------+    +----------+    +-----------+    |
|  |  Agent   |--->|   Task   |--->|  Agent    |    |
|  | (Data    |    | (Collect)|    | (Analyst) |    |
|  | Collect) |    +----------+    +-----------+    |
|  +----------+         |               |           |
|       |            context          context        |
|       v               v               v           |
|  +----------+    +----------+    +-----------+    |
|  |  Tools   |    |   Task   |    |   Task    |    |
|  | (Search, |    | (Analyse)|    | (Report)  |    |
|  |  Data)   |    +----------+    +-----------+    |
|  +----------+                                     |
+--------------------------------------------------+
        |
   LLM Provider
   (Anthropic / OpenAI / Bedrock)
```

### Component Responsibilities

- **React UI**: Project management, crew configuration, real-time agent monitoring, report viewing, and strategic framework visualisations.
- **FastAPI Backend**: REST API with JWT authentication and RBAC, project/crew/report CRUD, audit logging, and crew orchestration.
- **CrewAI Engine**: Agent creation with roles and backstories, task definition with dependencies, crew assembly and execution, tool dispatch.
- **MCP Server**: Exposes crew capabilities as MCP tools for integration with Claude Desktop and other MCP clients.
- **Tools**: Eight simulated tools providing realistic data for market research, financial analysis, patent search, news monitoring, and report formatting.

---

## Crew Types

### 1. Market Research Crew

**Purpose**: Comprehensive market analysis including sizing, growth projections, and competitive dynamics assessment.

| Component | Details |
|-----------|---------|
| **Agents** | Data Collector, Market Analyst, Report Writer |
| **Tasks** | Data Collection -> Market Sizing (TAM/SAM/SOM) -> Porter's Five Forces -> Executive Report |
| **Process** | Sequential |
| **Output** | Executive market research report with data tables and recommendations |

**Task dependency graph**:
```
task_collect ----+----> task_size
                 |
                 +----> task_analyze
                            |
task_collect + task_size + task_analyze ----> task_report
```

### 2. Competitive Intelligence Crew

**Purpose**: Competitor profiling, technology assessment, and battle card generation for sales enablement.

| Component | Details |
|-----------|---------|
| **Agents** | Data Collector, Competitive Analyst, Technology Scout, Report Writer |
| **Tasks** | Data Gathering -> Competitor Profiling -> Technology Assessment -> Battle Card Generation |
| **Process** | Sequential |
| **Output** | Competitor profiles, SWOT analyses, technology assessments, and actionable battle cards |

**Key features**:
- Analyses hiring signals from job postings
- Patent portfolio comparison
- Head-to-head feature comparison tables
- Landmine questions for sales conversations

### 3. Strategy Advisory Crew

**Purpose**: Strategic option development using established frameworks with financial modelling and risk assessment.

| Component | Details |
|-----------|---------|
| **Agents** | Strategy Advisor (manager), Financial Analyst, Risk Analyst |
| **Tasks** | Strategic Option Development -> Financial Modelling -> Risk Assessment |
| **Process** | **Hierarchical** (Strategy Advisor manages the team) |
| **Output** | Strategic options with financial models, scenario analysis, and risk register |

**Frameworks applied**:
- Ansoff Matrix (growth vectors)
- BCG Growth-Share Matrix (portfolio classification)
- Value Chain Analysis (competitive advantage identification)
- DCF Valuation with scenario analysis
- Risk probability/impact scoring

### 4. M&A Due Diligence Crew

**Purpose**: Comprehensive acquisition target evaluation across financial, market, technology, and risk dimensions.

| Component | Details |
|-----------|---------|
| **Agents** | Financial Analyst, Industry Researcher, Technology Scout, Risk Analyst, Report Writer |
| **Tasks** | Financial DD -> Market Assessment -> Tech Assessment -> Risk Assessment -> Synthesis |
| **Process** | Sequential with cross-task context passing |
| **Output** | Due diligence report with buy/pass recommendation, valuation range, and integration plan |

**Coverage areas**:
- Revenue quality and normalised EBITDA
- Competitive moat durability (1-10 rating)
- Technical debt assessment
- Customer concentration analysis
- Key person dependency mapping
- Integration risk matrix

---

## Agent Catalog

| Agent | Role | Key Tools | Crews |
|-------|------|-----------|-------|
| **Data Collector** | Senior Market Data Analyst | Web Search, Financial Data, Market Data, News Monitor | Market Research, Competitive Intel |
| **Market Analyst** | Chief Market Analyst | Calculation, Market Data | Market Research |
| **Industry Researcher** | Senior Industry Researcher | Web Search, Market Data, News Monitor | Due Diligence |
| **Competitive Analyst** | Senior CI Analyst | Web Search, Company Profile, News Monitor | Competitive Intel |
| **Financial Analyst** | Senior Financial Analyst | Financial Data, Calculation | Strategy, Due Diligence |
| **Technology Scout** | Chief Technology Scout | Web Search, Patent Search, Company Profile | Competitive Intel, Due Diligence |
| **Strategy Advisor** | Chief Strategy Advisor | Web Search, Market Data, Calculation | Strategy (manager) |
| **Risk Analyst** | Chief Risk Analyst | Web Search, News Monitor, Financial Data | Strategy, Due Diligence |
| **Report Writer** | Executive Report Writer | Report Formatter | All crews |

Each agent has a detailed backstory (100-200 words) that establishes their expertise, experience level, analytical approach, and output preferences. This persona engineering is central to CrewAI's role-playing agent model.

---

## Tool Catalog

All tools use the `@tool` decorator from `crewai.tools` and return JSON strings. Each tool provides realistic simulated data for demo purposes -- in production, they connect to external APIs.

| Tool | Description | Production Integration |
|------|-------------|----------------------|
| **Web Search** | Search the web for information | SerpAPI, Tavily, Brave Search |
| **Financial Data** | SEC filings, income statements, balance sheets, cash flow | SEC EDGAR API, S&P Capital IQ |
| **News Monitor** | News headlines with sentiment analysis | NewsAPI, Bloomberg, Reuters |
| **Patent Search** | Patent database search and landscape analysis | WIPO, USPTO, Google Patents |
| **Market Data** | Market sizing, segmentation, share, TAM/SAM/SOM | Gartner, IDC, Statista |
| **Company Profile** | Company overview, products, customers, leadership | Crunchbase, PitchBook, LinkedIn |
| **Financial Calculator** | DCF, multiples, ratios, scenario analysis | Built-in calculations (no external API) |
| **Report Formatter** | Structure content into executive reports | Built-in formatting (no external API) |

---

## Project Structure

```
crewai-research-agent/
|-- backend/
|   |-- app/
|   |   |-- __init__.py
|   |   |-- main.py                  # FastAPI application with lifespan, auth, and routers
|   |   |-- config.py                # Settings (LLM provider, API keys, crew configs)
|   |   |-- models.py                # SQLAlchemy async models (6 tables)
|   |   |-- schemas.py               # Pydantic request/response schemas
|   |   |-- database.py              # Async DB engine and session management
|   |   |-- auth.py                  # JWT + RBAC (5 roles)
|   |   |-- routes/
|   |   |   |-- projects.py          # Research project CRUD
|   |   |   |-- crews.py             # Crew kickoff, status, cancel, sources
|   |   |   |-- reports.py           # Report listing, viewing, generation
|   |   |   |-- audit.py             # Audit log queries (admin only)
|   |   |-- crews/
|   |   |   |-- market_research_crew.py   # 3 agents, 4 tasks, sequential
|   |   |   |-- competitive_intel_crew.py # 4 agents, 4 tasks, sequential
|   |   |   |-- strategy_crew.py          # 3 agents, 3 tasks, hierarchical
|   |   |   |-- due_diligence_crew.py     # 5 agents, 5 tasks, sequential
|   |   |-- agents/                  # 9 agent factory functions
|   |   |-- tools/                   # 8 CrewAI-compatible tools
|   |   |-- services/
|   |       |-- crew_orchestrator.py     # Async crew lifecycle management
|   |       |-- result_processor.py      # Report generation and source extraction
|   |       |-- audit_service.py         # Audit log write and query
|   |-- requirements.txt
|   |-- Dockerfile
|-- mcp_server/
|   |-- server.py                    # MCP server (6 tools)
|   |-- handlers.py                  # Tool handlers calling backend API
|   |-- requirements.txt
|   |-- Dockerfile
|-- ui/
|   |-- src/
|   |   |-- App.tsx                  # Router and auth
|   |   |-- api.ts                   # Axios API client
|   |   |-- types.ts                 # TypeScript type definitions
|   |   |-- components/
|   |   |   |-- Layout.tsx           # Navigation and chrome
|   |   |   |-- ProjectDashboard.tsx # Project list and creation
|   |   |   |-- CrewBuilder.tsx      # Crew type selection and launch
|   |   |   |-- AgentMonitor.tsx     # Real-time execution monitoring
|   |   |   |-- ReportViewer.tsx     # Markdown report rendering
|   |   |   |-- SourceTracker.tsx    # Source citation tracking
|   |   |   |-- ComparisonMatrix.tsx # Side-by-side report comparison
|   |   |   |-- StrategyCanvas.tsx   # SWOT, Porter's, BCG visualisations
|   |   |   |-- AuditLog.tsx         # Audit trail viewer
|   |   |-- hooks/
|   |       |-- useProjects.ts
|   |       |-- useCrews.ts
|   |       |-- useReports.ts
|   |-- package.json
|   |-- vite.config.ts
|   |-- tailwind.config.js
|-- terraform/
|   |-- main.tf                      # ECS Fargate + ALB deployment
|   |-- variables.tf
|   |-- outputs.tf
|-- docker-compose.yml
|-- README.md
```

---

## Setup & Installation

### Prerequisites

- Python 3.11+
- Node.js 18+
- An LLM API key (Anthropic, OpenAI, or AWS Bedrock credentials)

### Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Configure environment
cp .env.example .env       # Then edit .env with your API keys

# Start the server
uvicorn app.main:app --reload --port 8000
```

The server auto-creates the SQLite database and seeds demo users on first startup:
- `admin@example.com` / `admin1234` (admin role)
- `analyst@example.com` / `analyst1234` (analyst role)
- `researcher@example.com` / `research1234` (researcher role)

### Frontend Setup

```bash
cd ui
npm install
npm run dev
```

Open `http://localhost:5173` and log in with the demo analyst account.

### MCP Server Setup

```bash
cd mcp_server
pip install -r requirements.txt
python -m server
```

Add to Claude Desktop `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "crewai-research": {
      "command": "python",
      "args": ["-m", "server"],
      "cwd": "/path/to/crewai-research-agent/mcp_server"
    }
  }
}
```

### Docker Compose

```bash
# Set your API key
export ANTHROPIC_API_KEY=sk-ant-...

# Build and start all services
docker compose up --build

# Access:
#   UI:      http://localhost:5173
#   API:     http://localhost:8000
#   Health:  http://localhost:8000/health
```

---

## Configuration

### LLM Provider Configuration

The system supports three LLM providers. Set the provider via the `LLM_PROVIDER` environment variable:

#### Anthropic (Default)
```bash
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=anthropic/claude-sonnet-4-20250514
```

#### OpenAI
```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=openai/gpt-4o
```

#### AWS Bedrock
```bash
LLM_PROVIDER=bedrock
AWS_REGION=us-east-1
AWS_BEDROCK_MODEL_ID=anthropic.claude-sonnet-4-20250514-v1:0
# Ensure AWS credentials are configured (IAM role, env vars, or ~/.aws/credentials)
```

### Crew Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `DEFAULT_PROCESS_TYPE` | `sequential` | Default process type for new crew executions |
| `MAX_CREW_EXECUTION_TIME` | `600` | Maximum execution time in seconds before timeout |
| `MAX_CONCURRENT_CREWS` | `5` | Maximum number of crews running simultaneously |
| `VERBOSE_AGENTS` | `true` | Enable verbose agent output logging |

### RBAC Roles

| Role | Permissions |
|------|-------------|
| **researcher** | Create/read projects, view reports |
| **analyst** | All researcher permissions + launch crews, generate reports |
| **strategist** | All analyst permissions + strategy-specific features |
| **executive** | Read-only access to all projects and reports |
| **admin** | Full access including audit logs and user management |

---

## API Reference

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/auth/register` | Register a new user |
| `POST` | `/auth/login` | Authenticate and receive JWT |

### Projects

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/projects` | Create research project |
| `GET` | `/api/projects` | List user's projects |
| `GET` | `/api/projects/:id` | Get project details |
| `PATCH` | `/api/projects/:id` | Update project |
| `DELETE` | `/api/projects/:id` | Delete project |

### Crews

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/projects/:id/crews` | Launch a crew execution |
| `GET` | `/api/projects/:id/crews` | List all executions |
| `GET` | `/api/projects/:id/crews/:eid` | Get execution status + agent logs |
| `POST` | `/api/projects/:id/crews/:eid/cancel` | Cancel a running execution |
| `GET` | `/api/projects/:id/crews/:eid/sources` | Get collected sources |

### Reports

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/projects/:id/reports` | List all reports |
| `GET` | `/api/projects/:id/reports/:rid` | Get report content |
| `POST` | `/api/projects/:id/reports/generate/:eid` | Generate report from execution |
| `GET` | `/api/projects/:id/reports/:rid/sources` | Get report sources |

### Audit

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/audit` | Query audit logs (admin only) |

### Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Service health check |

---

## MCP Integration

The MCP server exposes six tools that can be called from any MCP-compatible client:

| Tool | Description |
|------|-------------|
| `list_crew_types` | List available crew types with agent compositions |
| `run_market_research` | Launch a market research crew for a given industry/market |
| `run_competitive_intel` | Launch a competitive intelligence crew with optional competitor list |
| `run_strategy_advisory` | Launch a strategy crew with hierarchical process |
| `run_due_diligence` | Launch a due diligence crew for an acquisition target |
| `get_execution_status` | Check status of a previously launched execution |

**Example usage from Claude Desktop**:

> "Run a market research analysis on the cloud computing market in the technology industry"

Claude calls `run_market_research(industry="Technology", market="Cloud Computing")` which:
1. Creates a research project (if needed)
2. Launches the Market Research Crew
3. Returns the execution ID for status polling

---

## UI Components

### ProjectDashboard
Main landing page showing all research projects. Create new projects with industry, market, and optional target company. Each project card links to crew launch, reports, and source tracking.

### CrewBuilder
Configure and launch crew executions. Select from four crew types, view the agent roster for each, and provide crew-specific parameters (competitor names for CI, strategic context for strategy). Shows process type (sequential vs hierarchical).

### AgentMonitor
Real-time monitoring of crew execution. Polls every 3 seconds while the crew is running. Shows per-agent activity logs with task descriptions, outputs, token usage, and execution time. Supports cancellation of running crews.

### ReportViewer
Browse and read generated research reports. Sidebar lists all reports with version numbers. Main pane renders markdown with executive summary highlighted. Supports viewing reports from any crew type.

### SourceTracker
Track all sources and citations collected by research agents. Filter by crew execution. Shows source title, URL, type, credibility score (colour-coded), and retrieval timestamp.

### ComparisonMatrix
Select up to 3 reports for side-by-side comparison. Useful for comparing market research across industries or competitive intel across time periods. Shows executive summaries and full content in columns.

### StrategyCanvas
Interactive strategic framework visualisations:
- **SWOT Analysis**: Four-quadrant view with Strengths, Weaknesses, Opportunities, Threats
- **Porter's Five Forces**: Central rivalry with four surrounding forces, each scored 1-5
- **BCG Growth-Share Matrix**: Four-quadrant portfolio view (Stars, Cash Cows, Question Marks, Dogs)

### AuditLog
Admin-only view of all system actions. Filter by resource type and action. Paginated table with timestamps, action badges (colour-coded by type), resource references, and details.

---

## CrewAI vs Bedrock Converse Comparison

| Dimension | CrewAI (This Project) | Bedrock Converse (Other Projects) |
|-----------|-----------------------|-----------------------------------|
| **Orchestration** | Framework manages agent-to-agent communication | Developer manages single-LLM conversation loop |
| **Agents** | Multiple agents with distinct roles, goals, backstories | Single LLM instance with system prompt |
| **Task Flow** | Explicit task dependencies via `context` parameter | Developer manages state passing in conversation |
| **Process Types** | Sequential and Hierarchical built-in | Developer implements custom orchestration |
| **Tool Selection** | Each agent has its own tools; agent decides which to use | LLM chooses from all available tools |
| **Memory** | Per-agent memory across tasks | Conversation history in single context |
| **Delegation** | Agents can delegate to other agents | Not natively supported |
| **Personas** | Rich role-playing with backstories shaping reasoning | System prompt sets behavior |
| **Complexity** | Higher abstraction, more framework overhead | Lower abstraction, more developer control |
| **Best For** | Complex multi-perspective analysis, research pipelines | Focused single-task automation, tool-heavy workflows |
| **LLM Calls** | Multiple calls (one per agent per task) | Fewer calls but longer conversations |
| **Transparency** | Per-agent outputs visible and logged separately | Single output stream |

### When to Use CrewAI
- Research and analysis requiring multiple expert perspectives
- Complex workflows where different skills are needed at different stages
- Scenarios where role specialisation improves output quality
- Projects where stakeholders want to see which "expert" produced which finding

### When to Use Direct Tool-Calling
- Simple, focused automation tasks
- High-throughput, low-latency requirements
- Workflows where a single expert perspective is sufficient
- Cost-sensitive scenarios (fewer LLM calls)

---

## Deployment

### AWS ECS Fargate (Terraform)

```bash
cd terraform

# Initialise
terraform init

# Plan
terraform plan \
  -var="vpc_id=vpc-xxx" \
  -var="private_subnet_ids=[\"subnet-a\",\"subnet-b\"]" \
  -var="public_subnet_ids=[\"subnet-c\",\"subnet-d\"]" \
  -var="ecr_backend_image=123456789.dkr.ecr.us-east-1.amazonaws.com/crewai-backend:latest" \
  -var="ecr_ui_image=123456789.dkr.ecr.us-east-1.amazonaws.com/crewai-ui:latest" \
  -var="anthropic_api_key_arn=arn:aws:secretsmanager:us-east-1:123456789:secret:crewai/anthropic-key"

# Apply
terraform apply
```

The Terraform configuration creates:
- ECS Cluster with Container Insights
- Fargate task definitions for backend and UI
- Application Load Balancer with path-based routing
- Security groups (ALB and ECS)
- IAM roles with Bedrock access and Secrets Manager permissions
- CloudWatch log groups

---

## Extending the System

### Adding a New Crew

1. Create agent factory functions in `backend/app/agents/`
2. Create a new crew class in `backend/app/crews/`
3. Add the crew type to the `CrewType` enum in `models.py`
4. Register the factory in `crew_orchestrator.py`
5. Add an MCP tool handler in `mcp_server/handlers.py`
6. Add the crew type card to the UI's `CrewBuilder.tsx`

### Adding a New Tool

1. Create the tool in `backend/app/tools/` using the `@tool` decorator
2. Export it from `backend/app/tools/__init__.py`
3. Assign it to the appropriate agents in their factory functions

### Adding a New Agent

1. Create the agent factory in `backend/app/agents/`
2. Give it a clear role, specific goal, detailed backstory, and relevant tools
3. Include it in one or more crew definitions
4. Agent backstory guidelines:
   - Establish years of experience and domain expertise
   - Describe analytical approach and methodology preferences
   - Specify output format expectations
   - Include personality traits that shape reasoning

### Switching to Production Tools

Replace simulated tool data with real API integrations:

```python
@tool("Web Search")
def web_search_tool(query: str) -> str:
    """Search the web for information."""
    # Replace simulation with real API call
    from tavily import TavilyClient
    client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    results = client.search(query, max_results=5)
    return json.dumps(results)
```

---

## Database Schema

| Table | Purpose |
|-------|---------|
| `users` | User accounts with role-based access |
| `research_projects` | Research project metadata (industry, market, target) |
| `crew_executions` | Crew run history with status, timing, and results |
| `agent_logs` | Per-agent task outputs and performance metrics |
| `reports` | Generated research reports with versioning |
| `sources` | Tracked citations with credibility scores |
| `audit_log` | Complete audit trail of all system actions |

---

## Security

- **Authentication**: JWT tokens with configurable expiration (default 8 hours)
- **Authorisation**: Five-tier RBAC (researcher, analyst, strategist, executive, admin)
- **Audit**: Every significant action logged with user ID, timestamp, and IP address
- **Secrets**: API keys stored in environment variables / AWS Secrets Manager (not in code)
- **CORS**: Configurable allowed origins for cross-origin requests
- **Input Validation**: Pydantic schemas validate all request payloads

---

## License

MIT License. See the LICENSE file at the repository root.
