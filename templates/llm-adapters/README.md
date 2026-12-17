# LLM adapters

One tiny interface, `callable(prompt: str) -> str`, with adapters for Anthropic and any OpenAI-compatible server. It is the same `LLM` shape used by [`../rag-service`](../rag-service) and [`../repo-assistant`](../repo-assistant), so changing provider is a one-line change.

```python
# with llm.py and rag-service/ on your path (or copied side by side)
from llm import AnthropicLLM, with_retries, with_budget
from pipeline import RagPipeline

llm = with_budget(with_retries(AnthropicLLM(system="Answer only from the context.")), max_calls=20)
pipe = RagPipeline(llm=llm)
```

## Configuration (environment only, never in code)
| Variable | Meaning |
|---|---|
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Anthropic key and the model id you choose |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | Any OpenAI-compatible endpoint (hosted or local) |

## Design decisions
- **Fails closed**: no key or no model means a clear `LLMError` before any network call.
- **No secret echo**: HTTP errors report the status code only, never the response body or headers.
- **Injectable transport**: tests (and your own tracing or caching layer) replace the HTTP function, so the suite makes no network calls.
- **Composable wrappers**: `with_retries` (exponential backoff) and `with_budget` (hard call cap, a loop and cost guard) wrap any adapter.
- **No model names baked in**: you choose the model, so the template doesn't go stale.

## Not included
Streaming, tool-use message formats, token accounting and provider-specific features. Add them behind the same adapter class when you need them.
