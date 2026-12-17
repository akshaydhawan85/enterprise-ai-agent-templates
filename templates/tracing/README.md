# Tracing

Nested spans for agent runs, exported as JSON lines, with secret redaction. Standard library only. Field names follow OpenTelemetry (`trace_id`, `span_id`, `parent_span_id`, `attributes`, `status`) so lines are easy to forward to a collector later.

```python
import tracing
tracing.configure(tracing.jsonl_exporter("traces.jsonl"))

with tracing.span("agent.run", task="refund") as s:
    with tracing.span("tool.lookup_order", order_id="123"):
        ...
    s.set("tokens", 812)
```

Or switch it on without code changes: `TRACE=stdout` or `TRACE_FILE=traces.jsonl`. Off by default.

## What you get
- One trace per run, one span per step (model call, tool call), linked parent to child.
- Errors recorded on the span (type and message) and re-raised, never swallowed.
- Redaction: attribute names containing key, token, secret, password, authorization or cookie are replaced, and token-shaped values (API keys, bearer tokens) are scrubbed from strings.

## Used by
[`../a2a-agent`](../a2a-agent) ships a copy (`tracing.py`) and wraps each task in a span. Copy the file into any template; it has no dependencies.

## Next steps
Export to an OTLP collector, add token/cost attributes from your model adapter, sample high-volume traces, and alert on error-rate and cost spikes (see the observability section of the [guide](../../docs/how-agents-should-be-built.md)).
