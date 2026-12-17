# Model gateway

Switch an agent between **AWS Bedrock**, the **Anthropic API** and **OpenAI-compatible** servers (OpenAI, Azure-style gateways, vLLM, Ollama and similar) with an environment variable, without rewriting the agent.

It works by speaking the **Bedrock Converse** format that the example agents already use (`messages` with `text` / `toolUse` / `toolResult` blocks, `toolConfig`, `inferenceConfig`, `stopReason`) and translating it for other providers. Tool calling, multi-turn tool loops, images, token usage and stop reasons all translate in both directions.

## Use it
```python
import boto3
from model_gateway import create_client

client = create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", region_name="us-east-1"))
response = client.converse(modelId="anthropic.claude-sonnet-4-20250514", messages=[...], system=[{"text": "..."}],
                           toolConfig={"tools": [...]}, inferenceConfig={"maxTokens": 1024})
```
Everything after `create_client` is your existing Bedrock code. For `bedrock` (the default) `create_client` returns the real boto3 client untouched, so behavior and existing tests do not change.

## Configure (environment)
| Variable | Meaning |
|---|---|
| `MODEL_PROVIDER` | `bedrock` (default), `anthropic` or `openai` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | required for `anthropic` (you choose the model id) |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | required for `openai` |
| `OPENAI_BASE_URL` | any OpenAI-compatible server (default `https://api.openai.com/v1`) |
| `OPENAI_MAX_TOKENS_PARAM` | token-limit field name; defaults to `max_completion_tokens` on api.openai.com and `max_tokens` elsewhere |
| `OPENAI_OMIT_SAMPLING=1` | do not send temperature/top_p (some reasoning models reject them) |

The `modelId` your code passes is a Bedrock id, so other providers use the model named in the environment instead. No model names are baked in.

## Behavior you should know
- **Fails closed**: a missing key or model raises `LLMError` at construction, before any network call. HTTP errors report the status code only, never the response body.
- **Bedrock-only features are refused, not ignored**: `guardrailConfig` and similar arguments raise on other providers, so a safety control is never silently dropped. Document blocks are also refused; image blocks work.
- **Streaming is replayed**: on non-Bedrock providers `converse_stream` waits for the full reply and then replays it as Converse stream events, so code that consumes the stream works, but text does not arrive token by token.
- **Anthropic sampling**: `temperature` is sent and `topP` is not (newer models reject both together).
- **Behavior differs by model**: the same prompt can behave differently across providers. Run your [evals](../../evals) against each provider you plan to use.

## Tests
`python3 -m unittest -q` runs 15 tests, including a complete tool-calling loop against each provider, stream replay consumed the way the agents consume it, fail-closed cases and empty-environment handling. They make no network calls.

## Adopting it in an agent
1. Copy `model_gateway.py` next to the agent's code.
2. Replace `boto3.client("bedrock-runtime", ...)` with `create_client(bedrock_factory=lambda: boto3.client("bedrock-runtime", ...))`.
3. Pass `MODEL_PROVIDER` and the provider variables into the container's environment.
4. Add a test like `agents/kyc-aml-agent/tests/test_model_gateway_pilot.py`.

30 of the 32 example agents use it (see the status table in [`agents/README.md`](../../agents/README.md)). `scripts/check_gateway_copies.py` fails if a vendored copy drifts from this file, and `scripts/check_agents_use_gateway.py` fails if an agent creates a raw Bedrock client.

## Limits to know when you switch away from Bedrock
- **Embeddings**: `invoke_model` (Titan embeddings) is Bedrock-only and raises `UnsupportedOperation` with a clear message.
- **One model**: the gateway uses the single model you name, so agents that pick different Bedrock models per task (for example a fast and a main model) get the same model for both.
- **Settings that no longer apply**: AWS region, credentials and boto retry configuration are ignored by other providers.
