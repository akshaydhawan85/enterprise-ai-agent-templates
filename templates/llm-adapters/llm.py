"""Provider adapters that all expose the same shape: callable(prompt: str) -> str.

That is the `LLM` interface used by templates/rag-service and templates/repo-assistant, so you can swap
providers without touching the rest of your code. Standard library only (urllib).

API keys are read from the environment, never from code:
  ANTHROPIC_API_KEY, ANTHROPIC_MODEL
  OPENAI_API_KEY, OPENAI_MODEL, OPENAI_BASE_URL (any OpenAI-compatible server)

`transport` is injectable so tests (and your own retry/tracing wrappers) never hit the network.
"""
import json
import os
import time
import urllib.error
import urllib.request
from typing import Callable

Transport = Callable[[str, dict, dict], dict]  # (url, headers, json_body) -> parsed json


class LLMError(RuntimeError):
    pass


def http_transport(url: str, headers: dict, body: dict, timeout: float = 60.0) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        raise LLMError(f"HTTP {exc.code} from provider") from exc  # body deliberately not echoed
    except urllib.error.URLError as exc:
        raise LLMError(f"network error: {exc.reason}") from exc


def _require(value: str | None, name: str) -> str:
    if not value:
        raise LLMError(f"{name} is not set")  # fail closed: no key, no call
    return value


class AnthropicLLM:
    def __init__(self, api_key=None, model=None, system: str = "", max_tokens: int = 1024,
                 transport: Transport = http_transport):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "")
        self.system, self.max_tokens, self.transport = system, max_tokens, transport

    def __call__(self, prompt: str) -> str:
        key, model = _require(self.api_key, "ANTHROPIC_API_KEY"), _require(self.model, "ANTHROPIC_MODEL")
        body = {"model": model, "max_tokens": self.max_tokens, "messages": [{"role": "user", "content": prompt}]}
        if self.system:
            body["system"] = self.system
        data = self.transport("https://api.anthropic.com/v1/messages",
                              {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}, body)
        parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
        if not parts:
            raise LLMError("provider returned no text")
        return "".join(parts)


class OpenAICompatibleLLM:
    def __init__(self, api_key=None, model=None, base_url=None, system: str = "", transport: Transport = http_transport):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self.model = model or os.environ.get("OPENAI_MODEL", "")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.system, self.transport = system, transport

    def __call__(self, prompt: str) -> str:
        key, model = _require(self.api_key, "OPENAI_API_KEY"), _require(self.model, "OPENAI_MODEL")
        msgs = ([{"role": "system", "content": self.system}] if self.system else []) + [{"role": "user", "content": prompt}]
        data = self.transport(f"{self.base_url}/chat/completions",
                              {"Authorization": f"Bearer {key}", "content-type": "application/json"},
                              {"model": model, "messages": msgs})
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("unexpected provider response shape") from exc


def with_retries(llm: Callable[[str], str], attempts: int = 3, backoff: float = 0.5, sleep=time.sleep):
    """Wrap any adapter: retry LLMError with exponential backoff."""
    def call(prompt: str) -> str:
        for i in range(attempts):
            try:
                return llm(prompt)
            except LLMError:
                if i == attempts - 1:
                    raise
                sleep(backoff * 2 ** i)
    return call


def with_budget(llm: Callable[[str], str], max_calls: int):
    """Wrap any adapter: hard cap on calls per wrapper instance (a loop and cost guard)."""
    state = {"n": 0}

    def call(prompt: str) -> str:
        if state["n"] >= max_calls:
            raise LLMError(f"call budget of {max_calls} exhausted")
        state["n"] += 1
        return llm(prompt)
    return call
