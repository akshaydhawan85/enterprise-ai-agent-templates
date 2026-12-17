# Example agents

Thirty-two full-stack reference agents, one per business domain. They are **demos**: synthetic data, mocked integrations, and no real client or employer information. Use them to see how a regulated-industry agent is structured, then fork one and replace the mocks with your own systems.

## Shared anatomy
Most agents follow the same layout, so once you read one you can navigate all of them:

| Folder | Role |
|---|---|
| `agent/` or `backend/` | The agent itself: the orchestrator loop (model call, tool call, repeat), the system prompt, and the tool functions |
| `integrations/` | Adapters to outside systems (mocked here) such as screening databases, EHRs, ERPs, market data |
| `auth/`, `compliance/`, `approval/` | Human-in-the-loop gates, case workflow, and the **audit trail** that records every action |
| `models/`, `analysis/`, `risk/`, `rules/` | Domain logic that must be exactly right, written as deterministic code rather than left to the model |
| `mcp-server/` or `mcp_server/` | Exposes the agent's tools over the Model Context Protocol so any compliant client can call them |
| `ui/` | React review interface for the human who approves or overrides |
| `terraform/` | Example cloud infrastructure (placeholder bucket and network names) |
| `tests/` | Tests with mocked external services |
| `Dockerfile`, `docker-compose.yml`, `.env.example` | Local run and deployment; copy `.env.example` to `.env` and add your own keys |

## Choosing the model provider
Agents call the model in the Bedrock Converse format and default to **AWS Bedrock**. Through the [`model-gateway`](../templates/model-gateway) template an agent can also run on the **Anthropic API** or any **OpenAI-compatible** server by setting `MODEL_PROVIDER` (plus that provider's key and model variables). No agent code changes are needed after the one-time conversion.

| Status | Agents |
|---|---|
| Switch with `MODEL_PROVIDER` | 30 agents: every agent that creates its own Bedrock client. Each carries a copy of [`model_gateway.py`](../templates/model-gateway/model_gateway.py), passes the provider variables through Docker Compose or `.env.example`, and has a "Model provider" section in its README. |
| Already provider-neutral | [`crewai-research-agent`](crewai-research-agent): CrewAI picks the provider from its own `LLM_PROVIDER` setting (Anthropic, OpenAI or Bedrock). |
| Client supplied by the caller | [`patent-search-agent`](patent-search-agent) never builds a client; pass it `create_client(...)` from the gateway. |

Known limits on non-Bedrock providers: Titan embeddings stay Bedrock-only (due-diligence document search, patent-search similarity), an agent that uses separate "fast" and "main" Bedrock models gets one model, Bedrock guardrails are refused, and streaming is replayed after the full reply. `scripts/check_agents_use_gateway.py` fails the build if a new raw Bedrock client sneaks in.

Compare providers with the [evals](../evals) before relying on one: behavior differs by model.

## Design rules every agent follows
1. A human decides anything consequential (filing, denying, paying, escalating); the agent drafts and recommends.
2. Every tool call and decision is written to an audit trail.
3. Sensitive data is handled before the model sees it (for example PHI de-identification in the clinical-trial agent).
4. Deterministic code, not the model, does calculations, rule checks and permission checks.
5. Secrets come from the environment, never from code.

## The agents

### Finance and risk
| Agent | What it does |
|---|---|
| [`kyc-aml-agent`](kyc-aml-agent) | KYC/AML screening against sanctions, PEP and adverse-media sources, transaction-pattern analysis, case workflow and SAR drafting, with analyst oversight |
| [`credit-underwriting-agent`](credit-underwriting-agent) | Commercial loan underwriting: financial-statement analysis, risk ratings, stress tests, covenant packages, tiered approval recommendations |
| [`portfolio-rebalancing-agent`](portfolio-rebalancing-agent) | Portfolio analysis, rebalancing recommendations, tax-loss harvesting, risk and compliance monitoring, attribution |
| [`regulatory-reporting-agent`](regulatory-reporting-agent) | Regulatory report preparation, data validation, filing management and compliance monitoring across frameworks |
| [`tax-compliance-agent`](tax-compliance-agent) | Multi-jurisdiction tax research, evidence gathering, rules engine, transfer-pricing support, filing coordination and XBRL |

### Legal and compliance
| Agent | What it does |
|---|---|
| [`contract-review-agent`](contract-review-agent) | Clause extraction, risk scoring, obligation tracking and redline suggestions for NDAs, MSAs and SaaS agreements |
| [`due-diligence-agent`](due-diligence-agent) | M&A data-room analysis: clause extraction and red-flag detection with hybrid-search RAG and deal isolation |
| [`ediscovery-agent`](ediscovery-agent) | Document review, privilege detection, relevance classification and production management |
| [`litigation-risk-agent`](litigation-risk-agent) | Outcome prediction, damages exposure, settlement strategy and case-portfolio monitoring |
| [`regulatory-change-agent`](regulatory-change-agent) | Monitors regulator publications, assesses impact, routes compliance actions with auditable citation chains |
| [`patent-search-agent`](patent-search-agent) | Prior-art search, patentability analysis, freedom-to-operate and landscape mapping |
| [`grant-review-agent`](grant-review-agent) | Eligibility checks, proposal scoring, budget analysis and conflict-of-interest detection |

### Healthcare and life sciences
| Agent | What it does |
|---|---|
| [`prior-auth-agent`](prior-auth-agent) | Reads payer rules, matches FHIR patient data, prepares and tracks prior-authorization requests |
| [`clinical-trial-agent`](clinical-trial-agent) | Matches patients to open trials with PHI de-identification, consent checks and approval gates |
| [`medical-coding-agent`](medical-coding-agent) | Suggests ICD-10, CPT and HCPCS codes from clinical documentation |
| [`pharmacovigilance-agent`](pharmacovigilance-agent) | Adverse-event detection, causality assessment, signal detection and safety-report drafting |
| [`benefits-eligibility-agent`](benefits-eligibility-agent) | Screens applicants for public-assistance program eligibility |

### Insurance and public sector
| Agent | What it does |
|---|---|
| [`insurance-claims-agent`](insurance-claims-agent) | Claims intake, document reading, fraud-pattern detection, reserve estimates and adjudication routing |
| [`permit-processing-agent`](permit-processing-agent) | Permit review, code-compliance checks, plan-review routing, inspection scheduling and fees |
| [`esg-reporting-agent`](esg-reporting-agent) | ESG data collection, metric calculation, framework alignment and report generation |

### Operations and supply chain
| Agent | What it does |
|---|---|
| [`supply-chain-agent`](supply-chain-agent) | Supervisor plus specialists for disruption response, Monte Carlo simulation and event streaming |
| [`procurement-agent`](procurement-agent) | Vendor selection, RFP analysis, negotiation support, spend analytics |
| [`demand-forecasting-agent`](demand-forecasting-agent) | Statistical forecasting combined with LLM reasoning for demand and inventory planning |
| [`quality-inspection-agent`](quality-inspection-agent) | Defect detection, SPC analysis, CAPA management and process-capability studies |
| [`predictive-maintenance-agent`](predictive-maintenance-agent) | Failure prediction from sensor data and maintenance scheduling |
| [`store-operations-agent`](store-operations-agent) | Retail labor scheduling, inventory, shrinkage analysis and store benchmarking |
| [`merchandising-agent`](merchandising-agent) | Assortment planning, pricing, markdown management and planogram optimization |

### Energy
| Agent | What it does |
|---|---|
| [`grid-optimization-agent`](grid-optimization-agent) | Load forecasting, economic dispatch, demand response and stability monitoring |
| [`well-planning-agent`](well-planning-agent) | Drilling program optimization, trajectory design, casing and fluid selection, cost estimates |

### Customer and research
| Agent | What it does |
|---|---|
| [`customer-360-agent`](customer-360-agent) | Segmentation, lifetime value, churn risk, next-best-action and sentiment |
| [`recruitment-screening-agent`](recruitment-screening-agent) | Resume parsing, candidate-job matching and bias-detection analytics |
| [`crewai-research-agent`](crewai-research-agent) | A multi-agent research crew built with CrewAI for market and competitive research |

## Using one
1. Read the agent's `README.md` for its architecture and tool list.
2. `cp .env.example .env` and add your own credentials.
3. `docker compose up --build`, or follow the local-run steps in its README.
4. Replace the mocked `integrations/` with real systems, and keep the approval gates.

## Important
These are not production systems and not professional (legal, medical, financial, tax or compliance) advice. Each agent's own test suite needs its Python dependencies (Python 3.12 or 3.13): run `scripts/run_agent_tests.sh <agent-folder>` from the repository root. The dependency-free template suites run with `./run_tests.sh`.
