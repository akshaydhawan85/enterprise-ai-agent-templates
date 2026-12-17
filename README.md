# Enterprise AI Agent Templates

Reference implementations of production-style AI agents, each with the same full-stack shape so you can fork one and adapt it to your own domain:

- **Agent backend** (Python / FastAPI) with tool-calling orchestration
- **MCP server** exposing the agent's tools over the Model Context Protocol
- **React UI** for human review
- **Human-in-the-loop** approval and an **audit trail** for regulated workflows
- **Docker / docker-compose** and **Terraform** for deployment
- **Tests** with mocked external services

> These are demos and starting points. They use synthetic data and mocked integrations. They are **not** production systems and not professional advice (legal, medical, financial or compliance). Review security, privacy and regulatory requirements before real use.

## Agents

| Agent | What it does |
|---|---|
| [`kyc-aml-agent`](agents/kyc-aml-agent) | KYC/AML screening, transaction-pattern analysis, case workflow and SAR drafting |
| [`contract-review-agent`](agents/contract-review-agent) | Clause extraction, risk flagging and redline suggestions for contracts |
| [`insurance-claims-agent`](agents/insurance-claims-agent) | Claims intake, coverage checks and triage |
| [`prior-auth-agent`](agents/prior-auth-agent) | Prior-authorization review against payer criteria |
| [`supply-chain-agent`](agents/supply-chain-agent) | Supply-chain control tower: disruption detection and mitigation options |
| [`due-diligence-agent`](agents/due-diligence-agent) | M&A due-diligence document analysis with deal isolation |
| [`clinical-trial-agent`](agents/clinical-trial-agent) | Patient-to-trial matching with PHI handling controls |

## How to use

1. Pick an agent folder and read its `README.md`.
2. Copy `.env.example` to `.env` and add your own keys (never commit `.env`).
3. `docker compose up --build`, or follow the agent's local-run steps.

## Design principles

- Keep a human in control of consequential decisions.
- Every action is auditable.
- Tools are exposed through MCP so any compliant client can use them.
- Secrets live in environment variables or a secret manager, never in code.

## License

MIT, see [LICENSE](LICENSE).


## More in this repository

| Folder | What it holds |
|---|---|
| [`templates/a2a-agent`](templates/a2a-agent) | Minimal agent with an agent card, task endpoint, tools, Dockerfile and tests |
| [`templates/mcp-server`](templates/mcp-server) | Starter tool server with auth, health check and tests |
| [`skills/`](skills) | Generic agent skills and an orchestrator pattern with an approval gate |
| [`evals/`](evals) | Small scenario-based evaluation harness for agent behavior |
| [`docs/how-agents-should-be-built.md`](docs/how-agents-should-be-built.md) | Guide: guardrails, governance, observability, skills vs tools vs instructions |
