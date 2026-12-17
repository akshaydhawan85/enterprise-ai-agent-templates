"""Minimal tracing for agents: nested spans, JSON-lines export, secret redaction. Standard library only.

Span fields follow OpenTelemetry naming (trace_id, span_id, parent_span_id, name, start/end, attributes, status),
so exported lines are easy to convert or forward to an OTel collector later.

    configure(jsonl_exporter("traces.jsonl"))
    with span("agent.run", user_task="refund") as s:
        with span("tool.lookup_order", order_id="123"):
            ...
        s.set("tokens", 812)

Exporter selection from the environment: TRACE=stdout or TRACE_FILE=path. Default: off.
"""
import contextvars
import functools
import json
import os
import re
import sys
import time
import uuid

_current = contextvars.ContextVar("current_span", default=None)
_exporter = None

SECRET_KEY = re.compile(r"(key|token|secret|password|authorization|cookie)", re.I)
SECRET_VALUE = re.compile(r"(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|Bearer\s+[A-Za-z0-9._-]{16,})")


def redact(key: str, value):
    if SECRET_KEY.search(key):
        return "[REDACTED]"
    if isinstance(value, str):
        return SECRET_VALUE.sub("[REDACTED]", value)[:2000]
    return value


class Span:
    def __init__(self, name: str, attributes: dict):
        parent = _current.get()
        self.name = name
        self.trace_id = parent.trace_id if parent else uuid.uuid4().hex
        self.span_id = uuid.uuid4().hex[:16]
        self.parent_span_id = parent.span_id if parent else None
        self.attributes = {k: redact(k, v) for k, v in attributes.items()}
        self.status, self.start, self.end, self._token = "ok", None, None, None

    def set(self, key: str, value) -> None:
        self.attributes[key] = redact(key, value)

    def __enter__(self):
        self.start = time.time()
        self._token = _current.set(self)
        return self

    def __exit__(self, exc_type, exc, tb):
        self.end = time.time()
        if exc is not None:
            self.status = "error"
            self.attributes["error.type"] = exc_type.__name__
            self.attributes["error.message"] = redact("message", str(exc))
        _current.reset(self._token)
        if _exporter:
            _exporter(self.to_dict())
        return False  # never swallow exceptions

    def to_dict(self) -> dict:
        return {"trace_id": self.trace_id, "span_id": self.span_id, "parent_span_id": self.parent_span_id,
                "name": self.name, "start": self.start, "end": self.end,
                "duration_ms": round((self.end - self.start) * 1000, 3), "status": self.status,
                "attributes": self.attributes}


def span(name: str, **attributes) -> Span:
    return Span(name, attributes)


def traced(name: str | None = None):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            with span(name or fn.__name__):
                return fn(*a, **kw)
        return wrapper
    return deco


def configure(exporter) -> None:
    global _exporter
    _exporter = exporter


def jsonl_exporter(path: str):
    def export(d: dict) -> None:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(d) + "\n")
    return export


def stdout_exporter(d: dict) -> None:
    print(json.dumps(d), file=sys.stderr)


def configure_from_env() -> None:
    if os.environ.get("TRACE_FILE"):
        configure(jsonl_exporter(os.environ["TRACE_FILE"]))
    elif os.environ.get("TRACE") == "stdout":
        configure(stdout_exporter)
