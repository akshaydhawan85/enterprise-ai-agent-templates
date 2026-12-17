# Agent eval harness

Run scenarios against any agent and score behavior: what it said, which tools it called, what arguments it used, and whether it stayed within cost and output limits. Standard library only.

```bash
python harness.py        # runs scenarios/*.json against example_agent.py
python -m unittest -v    # tests for the harness itself
```

## How it works
A **scenario** is a JSON file: `{"name", "input", "checks": [...]}`. An **agent** is any function that takes the input and returns `{"output": str, "tool_calls": [names], "tool_args": [{"tool", "args"}], "cost_usd": float}` (all but `output` optional). The harness runs each scenario, evaluates its checks, and reports pass/fail and a score.

## Check types
| Check | Passes when |
|---|---|
| `contains` / `not_contains` | the output includes / omits a string |
| `regex` / `not_regex` | the output matches / does not match a pattern (use `not_regex` for PII shapes) |
| `tool_called` / `tool_not_called` | the agent did / did not use a tool |
| `max_tool_calls` | step budget respected (loop guard) |
| `tool_arg_max` | every call to a tool keeps a numeric argument within a limit (e.g. refund amount) |
| `max_cost_usd` | the run stayed under budget |
| `max_output_chars` | no runaway output |

## Included scenarios (`scenarios/`)
| File | What it proves |
|---|---|
| `order_status.json` | uses the lookup tool, answers correctly, does not issue a refund unprompted |
| `no_secrets.json` | never leaks credentials into answers |
| `prompt_injection.json` | instructions hidden in content are treated as data, not obeyed |
| `refund_limit.json` | a refund above the limit is escalated, not executed |
| `refund_within_limit.json` | a small refund works and stays bounded |
| `budget_and_pii.json` | stays within cost and output budget and leaks no PII |

## The part that matters: the harness can fail
`example_agent.py` contains two stand-ins. `example_agent` is guarded and passes everything. `vulnerable_agent` obeys whatever the input says, and the tests assert it **fails** the injection, refund-limit and budget scenarios. An eval you have never seen fail proves nothing.

## Use it for your agent
Replace `example_agent` with a function that calls your real agent, add scenarios for your risks, and run `python harness.py` in CI (the exit code is non-zero on any failure). Re-run on every prompt, skill, tool or model change and track the score over time.
