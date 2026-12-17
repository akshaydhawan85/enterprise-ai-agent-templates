# Enterprise AI Agent Templates

Practical, runnable building blocks for **building AI agents and agent frameworks that are safe to use at work**: a reference architecture, starter templates, a skills library, an evaluation harness, and 32 example agents across regulated industries.

> Everything here is generic and company-neutral. Example agents use synthetic data and mocked integrations. This is educational reference code, not production software and not legal, medical, financial or compliance advice. Built with AI assistance (Claude) and reviewed by the author.

## The idea in one picture

```mermaid
flowchart LR
  U[User / system] --> O[Orchestrator skill]
  O -->|plan| S1[Specialist skill A]
  O --> S2[Specialist skill B]
  S1 --> T[Tools via MCP server]
  S2 --> T
  T --> D[(Data / APIs)]
  O --> G{Approval gate}
  G -->|approved| X[Consequential action]
  O -.->|traces| OB[Observability]
  E[Evals] -.->|score every change| O
```

Principles: least-privilege tools, human approval for irreversible actions, everything traced, everything evaluated, nothing fails open.

## Start here

| If you want to... | Go to |
|---|---|
| Understand how to build agents responsibly | [`docs/how-agents-should-be-built.md`](docs/how-agents-should-be-built.md) |
| Stand up a minimal agent others can call | [`templates/a2a-agent`](templates/a2a-agent) |
| Expose tools over MCP with auth | [`templates/mcp-server`](templates/mcp-server) |
| Build retrieval (text + images) with citations | [`templates/rag-service`](templates/rag-service) |
| Ask questions about a codebase with `file:line` citations | [`templates/repo-assistant`](templates/repo-assistant) |
| Reuse generic agent skills and an orchestrator pattern | [`skills/`](skills) |
| Score agent behavior before you ship | [`evals/`](evals) |
| See complete full-stack agents to fork | [`agents/`](agents) |

## What's inside

**Templates** (`templates/`) are small and dependency-free (Python standard library), so you can read each in ten minutes and run its tests anywhere. Each is written around swappable interfaces: bring your own model, embedder, vector store and auth.

**Skills** (`skills/`) are `SKILL.md` playbooks (API contract review, DB migration check, E2E test planning, deploy checklist, service scaffolding) plus an orchestrator pattern with an approval gate and an adoption template.

**Evals** (`evals/`) run scenarios against an agent and score deterministic checks: tool called or not called, forbidden strings, regex, step budgets. Includes negative cases such as leaking secrets.

**Example agents** (`agents/`) share one shape: FastAPI backend with tool-calling orchestration, an MCP server, a React review UI, human-in-the-loop approval with an audit trail, Docker/Terraform and mocked-service tests.

| Domain | Agents |
|---|---|
| Finance & risk | kyc-aml, credit-underwriting, portfolio-rebalancing, regulatory-reporting, tax-compliance |
| Legal & compliance | contract-review, due-diligence, ediscovery, litigation-risk, regulatory-change, patent-search, grant-review |
| Healthcare & life sciences | prior-auth, clinical-trial, medical-coding, pharmacovigilance, benefits-eligibility |
| Insurance & public sector | insurance-claims, permit-processing, esg-reporting |
| Operations & supply chain | supply-chain, procurement, demand-forecasting, quality-inspection, predictive-maintenance, store-operations, merchandising |
| Energy | grid-optimization, well-planning |
| Customer & research | customer-360, recruitment-screening, crewai-research |

## Quick start

```
git clone https://github.com/akshaydhawan85/enterprise-ai-agent-templates
cd enterprise-ai-agent-templates
./run_tests.sh                       # all template + eval tests
python3 evals/harness.py             # run the sample eval suite
```

Each agent has its own README with `.env.example`, `docker compose up --build` and local-run steps.

## Roadmap
- Real-provider adapters for the embedder, LLM and captioner interfaces
- Tracing/OpenTelemetry example for the A2A template
- More eval scenarios: prompt injection, tool-misuse, cost budgets
- CI (see [`ci/ci.yml`](ci/ci.yml)) and a contributing guide

## License
MIT, see [LICENSE](LICENSE).
