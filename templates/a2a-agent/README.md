# A2A agent template

A minimal agent that publishes an agent card, accepts a task, runs a registered tool, and returns a result. Standard library only, no dependencies.

```bash
python agent.py                       # serves on :8080
curl localhost:8080/.well-known/agent.json
curl -X POST localhost:8080/tasks -d '{"skill":"word_count","input":{"text":"hello there"}}'
python -m unittest -v                 # run the tests
docker build -t example-agent . && docker run -p 8080:8080 example-agent
```

Add your tools in `tools.py`. Before production add authentication, request limits, structured logging and an audit trail.
- Tracing: copy of ../tracing/tracing.py; set TRACE=stdout or TRACE_FILE=traces.jsonl to emit one span per task (secrets redacted).
