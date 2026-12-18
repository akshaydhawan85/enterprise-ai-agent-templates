# Templates

Small, readable starting points. Each is self-contained (copy a folder and it works), uses only the Python standard library so it runs anywhere, ships with tests, and exposes swappable interfaces instead of hard-wiring a vendor.

| Template | Purpose | Key ideas | Tests |
|---|---|---|---|
| [`a2a-agent`](a2a-agent) | A minimal agent others can call over A2A 0.3 (JSON-RPC) | Agent card at `/.well-known/agent-card.json`, `message/send`, `tasks/get`, `tasks/cancel`, tools-as-skills registry, Dockerfile, tracing hook | 12 |
| [`mcp-server`](mcp-server) | Expose tools over the Model Context Protocol | MCP 2025-11-25 over HTTP, per-user JWT (RS256/JWKS or HS256 for local use), a scope per tool, tools hidden without scope, 403 `insufficient_scope`, audit line per call, fails closed | 14 |
| [`rag-service`](rag-service) | Retrieval-augmented generation with citations | Chunking with overlap, pluggable embedder/store/LLM/captioner, text + image (caption) ingestion, "not enough information" threshold | 5 |
| [`repo-assistant`](repo-assistant) | Ask questions about a codebase | Repo indexer that skips secrets and vendored code, BM25-style identifier search, `path:start-end` citations | 4 |
| [`llm-adapters`](llm-adapters) | One interface over model providers | Anthropic + OpenAI-compatible adapters, env-only keys, retries, call budget, injectable transport | 5 |
| [`model-gateway`](model-gateway) | Switch agents between Bedrock, Anthropic and OpenAI | Speaks the Bedrock Converse format and translates tool calling, images and stop reasons; env-selected provider; refuses Bedrock-only safety features elsewhere | 15 |
| [`tracing`](tracing) | See what an agent did | Nested spans, JSON-lines export, OpenTelemetry-style fields, secret redaction | 4 |

## How they fit together
`rag-service` and `repo-assistant` take an `LLM` callable, which `llm-adapters` provides. Tool-calling agents (the ones in `agents/`) use `model-gateway` instead, because it carries tools, not just text. `a2a-agent` carries a copy of `tracing`. Evaluate any of them with [`../evals`](../evals), and wrap their behavior in skills with [`../skills`](../skills).

## Run everything
From the repository root: `./run_tests.sh`.
