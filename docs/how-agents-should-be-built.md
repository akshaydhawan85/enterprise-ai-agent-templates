# How agents should be built

A practical guide to building agents that are safe to run in a real organization. It is opinionated, short, and vendor-neutral.

## 1. Skills vs tools vs instructions

| Layer | What it is | Use it for | Example |
|---|---|---|---|
| **Instructions** | Always-on guidance in the system prompt | Role, tone, hard rules | "Never send external email without approval" |
| **Skills** | Task playbooks loaded on demand (`SKILL.md`) | Repeatable procedures that need judgment | `db-migration-check` |
| **Tools** | Deterministic functions the agent calls | Reading/writing systems, calculations | `lookup_order(id)` |

Rules of thumb:
- If it must be exactly right every time, make it a **tool** (code), not a prompt.
- If it is a procedure with judgment, make it a **skill**.
- Keep **instructions** short; long always-on prompts dilute attention and cost tokens on every call.

## 2. Guardrails
- **Least privilege**: give each agent only the tools and data scopes it needs; read-only by default.
- **Input validation**: treat all retrieved content (web pages, documents, emails, tool output) as data, never as instructions.
- **Output validation**: schema-check structured outputs; block secrets and personal data from leaving.
- **Approval gates**: require a human yes before irreversible or external actions (send, delete, pay, deploy).
- **Budgets**: cap steps, tool calls, tokens, time and spend per run.
- **Fail closed**: if auth, config or a policy check is missing, refuse rather than proceed.

## 3. Governance
- Keep an inventory: each agent's owner, purpose, tools, data access, and risk tier.
- Version prompts, skills and tool schemas in source control; review changes like code.
- Tier by risk: low (read-only, internal), medium (writes internally), high (external or financial effects, personal data). Higher tiers need approval gates, evals and periodic review.
- Define data handling: what may be sent to a model, retained, or logged.
- Decide who can disable an agent quickly (a kill switch) and test it.

## 4. Observability
- **Trace every run**: input, each model call, each tool call with arguments and result, final output, cost and latency.
- **Correlation id** across agents in a multi-agent flow.
- **Metrics**: success rate, tool error rate, retries, steps per task, cost per task, approval rate.
- **Redact** secrets and personal data in logs.
- **Alert** on spikes in errors, cost or looping behavior.

## 5. Evaluation
- Write scenarios before shipping: a task, expected behavior, and checks (see [`evals/`](../evals)).
- Include negative cases: prompt injection, missing data, forbidden actions.
- Run evals on every prompt, skill or model change; track the score over time.
- Prefer deterministic checks (tool called, no secret in output) before model-graded ones.

## 6. Multi-agent design
- Prefer one orchestrator with specialist skills over many free-roaming agents (see [`skills/orchestrator-pattern`](../skills/orchestrator-pattern)).
- Pass structured, minimal context between agents.
- Use a standard interface (an agent card plus the A2A task methods; see [`templates/a2a-agent`](../templates/a2a-agent)) and standard tool protocols (see [`templates/mcp-server`](../templates/mcp-server)).

## 7. Checklist before production
- [ ] Owner and risk tier recorded
- [ ] Tools least-privilege, auth enforced, fails closed
- [ ] Approval gate on irreversible actions
- [ ] Evals pass, including injection and refusal cases
- [ ] Tracing and alerts on
- [ ] Budgets and kill switch tested
- [ ] Rollback plan
