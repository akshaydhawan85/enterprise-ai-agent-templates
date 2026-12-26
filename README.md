# Enterprise AI Agent Templates

[![ci](https://github.com/akshaydhawan85/enterprise-ai-agent-templates/actions/workflows/ci.yml/badge.svg)](https://github.com/akshaydhawan85/enterprise-ai-agent-templates/actions/workflows/ci.yml)

Practical, runnable building blocks for **building AI agents and agent frameworks that are safe to use at work**: a reference architecture, small starter templates, a library of reusable agent skills, an evaluation harness that can actually fail, and 32 full-stack example agents across regulated industries.

> Everything here is generic and company-neutral. Example agents use synthetic data and mocked integrations. This is educational reference code, not production software and not legal, medical, financial, tax or compliance advice.

## Start here: five featured agents

Each one is a complete application: a tool-calling agent behind the model gateway, a FastAPI backend, a React review UI, an audit trail and its own test suite. CI runs all five suites on every push.

| Agent | What it does | Where the governance is | Tests |
|---|---|---|---|
| [contract-review](agents/contract-review-agent) | Extracts clauses, scores risk against a company playbook, drafts redlines | Playbook returns accept / negotiate / escalate / reject; hash-chained audit log; MCP server | 251 |
| [credit-underwriting](agents/credit-underwriting-agent) | Analyses financial statements and bureau data, stress-tests, recommends a loan decision | Approval tier set by loan size (auto, VP, SVP, committee); tamper-evident audit trail | 350 |
| [insurance-claims](agents/insurance-claims-agent) | Reads claim documents, scores fraud, estimates reserves, routes adjudication | Adjudication workflow that validates every status change; claims above a fraud-score threshold are flagged | 306 |
| [permit-processing](agents/permit-processing-agent) | Reviews building permits against code, routes plan review, calculates fees | Egress and occupant-load checks are deterministic code, not model judgment; MCP server | 317 |
| [procurement](agents/procurement-agent) | Evaluates vendors and RFPs, analyses spend, optimises purchase orders | Purchase-order approval restricted by role and logged; MCP server | 265 |

The other 26 agents follow the same anatomy and are listed [below](#example-agents-agents). Agents deploy with Docker Compose, and most include Terraform for AWS containers. For the same patterns on Amazon Bedrock AgentCore, with the user's identity checked on every hop, see [governed-agent-platform](https://github.com/akshaydhawan85/governed-agent-platform).

## Why this repository exists

Most agent demos show a model calling a tool. Real organizations need the parts around it: who may the agent act for, what does it do without asking, what happens when its input is hostile, how do you know it still works after you change the prompt, and what did it do last Tuesday. This repository shows those parts in code you can read, run and fork.

## The architecture in one picture

```mermaid
flowchart LR
  U[User or calling system] --> O[Orchestrator skill]
  O -->|plan and delegate| S1[Specialist skill A]
  O --> S2[Specialist skill B]
  S1 --> T[Tools exposed over MCP]
  S2 --> T
  T --> D[(Data and APIs)]
  O --> G{Approval gate}
  G -->|human approves| X[Consequential action]
  O -.->|spans| OB[Tracing]
  E[Evals] -.->|score every change| O
  O --> MG[Model gateway]
  MG --> P1[AWS Bedrock]
  MG --> P2[Anthropic API]
  MG --> P3[OpenAI-compatible API]
```

Five principles run through every folder:
1. **Least privilege**: an agent gets only the tools and data it needs.
2. **Human approval** for anything irreversible or external-facing.
3. **Untrusted input is data**, never instructions.
4. **Fail closed**: missing auth, config or policy means refuse.
5. **Measure it**: trace every run, evaluate every change.

## One agent, any model provider

Twenty-nine of the 31 example agents talk to their model through a small vendored **model gateway** instead of a provider SDK. The agent keeps one Bedrock-Converse-shaped interface; an environment variable picks the provider. No agent code changes when you switch.

```mermaid
flowchart LR
  A[Agent code<br/>converse-style calls] --> G[model_gateway.py]
  G -->|MODEL_PROVIDER=bedrock| B[AWS Bedrock]
  G -->|MODEL_PROVIDER=anthropic| C[Anthropic API]
  G -->|MODEL_PROVIDER=openai| D[OpenAI-compatible API]
  G -.->|provider errors| E[Caught and returned as a clean error result]
```

```bash
MODEL_PROVIDER=anthropic ANTHROPIC_API_KEY=... docker compose up --build
```

Two scripts keep this honest: `scripts/check_gateway_copies.py` verifies that every vendored copy of the gateway is identical to the template, and `scripts/check_agents_use_gateway.py` fails if an agent creates a raw Bedrock client. `crewai-research` is already provider-neutral through CrewAI, and `patent-search` takes an injected client. Details: [`templates/model-gateway`](templates/model-gateway) and [`agents/README.md`](agents/README.md#choosing-the-model-provider).

## What is in each folder

| Path | What it contains | Read it when you want to... |
|---|---|---|
| [`docs/`](docs) | [`how-agents-should-be-built.md`](docs/how-agents-should-be-built.md): skills vs tools vs instructions, guardrails, governance and risk tiers, observability, evaluation, multi-agent design, and a pre-production checklist | understand the reasoning before reading code |
| [`templates/`](templates) | Eight small, dependency-free starters (below), each with tests | start a new agent, tool server, chat app, retrieval service or code assistant |
| [`skills/`](skills) | Five generic `SKILL.md` playbooks plus an orchestrator pattern with an approval gate and an adoption template | teach an agent a repeatable procedure |
| [`evals/`](evals) | A scenario-based harness with 10 check types and 6 scenarios, including prompt injection, refund limits and PII leakage | prove your agent behaves, and catch regressions |
| [`agents/`](agents) | 31 full-stack reference agents (backend, MCP server, React review UI, audit trail, Terraform, tests); see [`agents/README.md`](agents/README.md) for the anatomy and a table of all 31 | see how a regulated-industry agent is structured end to end |
| [`.github/workflows/`](.github/workflows) | The CI workflow: template, eval and gateway-consistency tests on every push | see the badge above |
| `scripts/` | `run_agent_tests.sh <agent>` runs one agent's tests in a throwaway virtual environment; `run_all_agent_tests.sh` runs every agent that has tests and prints a summary table (logs go to `test-logs/`, git-ignored); `check_gateway_copies.py` and `check_agents_use_gateway.py` keep the model gateway consistent | test one agent, test them all, or guard the repository in CI |
| `run_tests.sh` | One command that runs all template and eval test suites plus the gateway checks | verify everything locally |
| `LICENSE` | MIT | reuse the code |

### Templates (`templates/`)
| Template | Purpose |
|---|---|
| [`a2a-agent`](templates/a2a-agent) | A minimal agent others can call over A2A 0.3: agent card, `message/send`, `tasks/get`, `tasks/cancel`, tools-as-skills registry, Dockerfile, tracing hook |
| [`mcp-server`](templates/mcp-server) | A Model Context Protocol tool server that acts for a user: per-user JWT (issuer, audience, expiry; RS256 via JWKS), a scope per tool, `insufficient_scope` challenges, audit line per call, fails closed |
| [`mcp-app`](templates/mcp-app) | An MCP App: tools whose results render as an interactive view inside the chat client (MCP Apps 2026-01-26, plus ChatGPT Apps SDK keys), a background export job with live progress, and HMAC-signed, single-use, five-minute download links bound to the user |
| [`rag-service`](templates/rag-service) | Retrieval-augmented generation: chunking, pluggable embedder/store/LLM, text and image ingestion, citations, and "I don't have enough information" |
| [`repo-assistant`](templates/repo-assistant) | Ask questions about a codebase and get `path:start-end` citations; skips secrets and vendored code |
| [`llm-adapters`](templates/llm-adapters) | One `callable(prompt) -> str` interface for Anthropic and OpenAI-compatible providers, with retries and a call budget |
| [`model-gateway`](templates/model-gateway) | Make tool-calling agents provider-neutral: switch between AWS Bedrock, Anthropic and OpenAI-compatible APIs with `MODEL_PROVIDER`, without rewriting the agent (29 of the 31 agents use it) |
| [`tracing`](templates/tracing) | Nested spans, JSON-lines export, OpenTelemetry-style fields and secret redaction |

### Skills (`skills/`)
| Skill | Use it to |
|---|---|
| [`api-contract-review`](skills/api-contract-review) | Find breaking changes, auth gaps and inconsistencies in an API contract |
| [`db-migration-check`](skills/db-migration-check) | Judge a schema migration for locking, data loss, reversibility and compatibility |
| [`e2e-test-planner`](skills/e2e-test-planner) | Turn a feature into a prioritized end-to-end test plan |
| [`deploy-checklist`](skills/deploy-checklist) | Run a before/during/after release checklist with a rollback decision |
| [`service-scaffolder`](skills/service-scaffolder) | Scaffold a new service with health checks, logging, tests and CI |
| [`orchestrator-pattern`](skills/orchestrator-pattern) | Coordinate specialist skills behind a human approval gate |

### Example agents (`agents/`)
| Domain | Agents |
|---|---|
| Finance and risk | kyc-aml, credit-underwriting, portfolio-rebalancing, regulatory-reporting, tax-compliance |
| Legal and compliance | contract-review, due-diligence, ediscovery, litigation-risk, regulatory-change, patent-search, grant-review |
| Healthcare and life sciences | prior-auth, clinical-trial, medical-coding, pharmacovigilance, benefits-eligibility |
| Insurance and public sector | insurance-claims, permit-processing, esg-reporting |
| Operations and supply chain | supply-chain, procurement, demand-forecasting, quality-inspection, predictive-maintenance, store-operations, merchandising |
| Energy | grid-optimization, well-planning |
| Customer and research | customer-360, crewai-research |

## How the pieces connect

- **Build**: start from `a2a-agent` (an agent that others call), `mcp-server` (tools others use) or `mcp-app` (tools with an interactive view in the chat). Give it a model through `llm-adapters`, retrieval through `rag-service`, and visibility through `tracing`.
- **Teach**: package repeatable procedures as `skills/`, and coordinate them with the orchestrator pattern so consequential steps stop at an approval gate.
- **Verify**: write scenarios in `evals/` for the behaviors you fear (injection, over-limit actions, leaks, runaway cost) and run them on every change.
- **Study**: open an agent in `agents/` to see all of it combined with a review UI, an audit trail and deployment files.

## Quick start

```bash
git clone https://github.com/akshaydhawan85/enterprise-ai-agent-templates
cd enterprise-ai-agent-templates
./run_tests.sh              # runs all template and eval tests (Python 3.10+, no installs)
python3 evals/harness.py    # run the sample eval suite and see the report
```

Try a template:

```bash
cd templates/rag-service && PORT=8080 python3 server.py &
curl -s localhost:8080/ingest -d '{"doc_id":"a","text":"The warranty lasts two years."}'
curl -s localhost:8080/query  -d '{"question":"How long is the warranty?"}'
```

Run one agent's own tests: `scripts/run_agent_tests.sh kyc-aml-agent` (needs Python 3.12 or 3.13). Run all of them: `scripts/run_all_agent_tests.sh` (slow; see Testing status).

Run an example agent: open `agents/<name>/README.md`, copy `.env.example` to `.env`, add your own keys, then `docker compose up --build`.

## Testing status

Three layers, from fast and dependency-free to slow and realistic:

```mermaid
flowchart TB
  A["./run_tests.sh<br/>templates + evals + gateway checks<br/>Python 3.10+, no installs"] --> B["scripts/run_agent_tests.sh &lt;agent&gt;<br/>one agent in a throwaway venv<br/>Python 3.12 or 3.13"]
  B --> C["scripts/run_all_agent_tests.sh<br/>every agent with tests, summary table<br/>logs in test-logs/"]
```

**Templates and evals** are covered by dependency-free unit tests, run by `./run_tests.sh` together with the two gateway checks.

**Example agents:** 26 of the 31 have their own test suites, and all of them pass. Five (crewai-research, customer-360, merchandising, store-operations, well-planning) have none yet. A few known gaps are marked `xfail` with a reason in the tests so they stay visible. Run `scripts/run_all_agent_tests.sh` for current results.

## Roadmap
- Add test suites for the five agents without one, and resolve the three `xfail` TODOs
- Per-task model selection through the gateway (for agents that use separate fast and main models)
- An embeddings adapter, so document-search agents are also provider-neutral
- True token streaming through the gateway for non-Bedrock providers
- OTLP export for the tracing template
- More eval scenarios: tool misuse across multiple agents, data-exfiltration attempts, cost-budget drift
- A contributing guide and issue templates

## License
MIT, see [LICENSE](LICENSE).
