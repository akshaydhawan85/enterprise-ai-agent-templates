# A2A agent template

A minimal agent that other agents can call over the [A2A protocol](https://a2a-protocol.org) (version 0.3, JSON-RPC transport). It publishes an agent card, accepts tasks with `message/send`, and supports `tasks/get` and `tasks/cancel`. Standard library only, no dependencies.

```bash
python agent.py                                   # serves on :8080
curl localhost:8080/.well-known/agent-card.json

curl -s localhost:8080/ -H 'Content-Type: application/json' -d '{
  "jsonrpc": "2.0", "id": 1, "method": "message/send",
  "params": {"message": {"kind": "message", "role": "user", "messageId": "m-1",
    "parts": [{"kind": "data", "data": {"skill": "word_count", "input": {"text": "hello there"}}}]}}}'

python -m unittest -v                             # run the tests
docker build -t example-agent . && docker run -p 8080:8080 example-agent
```

| Method | What it does |
|---|---|
| `message/send` | Runs the skill named in a data part and returns the task. Waits by default; with `"configuration": {"blocking": false}` it returns while the task is still `working`. |
| `tasks/get` | Returns a task by id. `historyLength` trims the message history. |
| `tasks/cancel` | Cancels a task that is still running. A finished task returns error `-32002`. |

Tool errors fail the **task** (state `failed`, with the error in `status.message`), not the request. Unknown skills and bad input are JSON-RPC errors (`-32602`), so callers can tell "you asked wrongly" from "the work failed".

The card's `url` comes from `A2A_PUBLIC_URL`; set it to the address callers use. The template was checked against the official `a2a-sdk` client (card discovery, `message/send`, `tasks/get`, `tasks/cancel`).

Add your tools in `tools.py`. Before production, add authentication: ideally a per-user token with an audience for this agent, as in [governed-agent-platform](https://github.com/akshaydhawan85/governed-agent-platform). Also add request limits, persistent task storage and an audit trail. Tasks live in memory here and are lost on restart.

- Tracing: copy of ../tracing/tracing.py; set TRACE=stdout or TRACE_FILE=traces.jsonl to emit one span per task (secrets redacted).
