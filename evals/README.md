# Agent eval harness

Run scenarios against any agent and score behavior: what it said, which tools it called, and whether it stayed within limits. Standard library only.

```bash
python harness.py        # runs scenarios/*.json against example_agent.py
python -m unittest -v    # tests for the harness itself
```

Point `harness.py` at your agent (a function taking the prompt and returning `{"output", "tool_calls"}`) and add scenario JSON files. Run it in CI so agent behavior regressions fail the build.
