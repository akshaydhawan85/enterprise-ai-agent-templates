---
name: orchestrator-pattern
description: Pattern for one orchestrator skill that plans a task, delegates to specialist skills in order, and stops at an approval gate before any consequential action.
---

# Orchestrator pattern

An orchestrator does not do the specialist work. It plans, delegates, collects results and decides whether to continue.

## Flow
1. **Triage**: decide which specialist skills apply and in what order. Skip those that do not apply and say why.
2. **Delegate**: run each specialist with only the context it needs; collect structured results.
3. **Reconcile**: check specialist outputs for conflicts (for example, API change versus DB schema).
4. **Approval gate**: present the plan and findings; **stop** until a human approves any consequential step (deploy, delete, send, spend).
5. **Execute and verify**: after approval, run the step and confirm the result.

## Adopting this pattern
Copy `orchestrator-template.md`, list your specialist skills in the table, and define which actions need approval.

## Rules
- Never skip the approval gate for irreversible or external-facing actions.
- Record every delegation and decision so the run can be audited.
- If a specialist fails or is unsure, report it; do not guess.
