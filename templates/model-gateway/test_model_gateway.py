import json
import unittest

import model_gateway as mg
from model_gateway import Gateway, LLMError, create_client

TOOL_CONFIG = {"tools": [{"toolSpec": {"name": "lookup", "description": "Look up a record",
                                       "inputSchema": {"json": {"type": "object", "properties": {"id": {"type": "string"}},
                                                                "required": ["id"]}}}}]}
INFERENCE = {"maxTokens": 500, "temperature": 0.2, "topP": 0.9}
ENV_A = {"ANTHROPIC_API_KEY": "k", "ANTHROPIC_MODEL": "claude-x"}
ENV_O = {"OPENAI_API_KEY": "k", "OPENAI_MODEL": "gpt-x"}


def agent_loop(client, user="find record 7"):
    """A miniature of the agents' loop: call, run requested tools, call again. Returns (final text, tool log)."""
    messages, log = [{"role": "user", "content": [{"text": user}]}], []
    for _ in range(5):
        resp = client.converse(modelId="bedrock-id", messages=messages, system=[{"text": "be brief"}],
                               toolConfig=TOOL_CONFIG, inferenceConfig=INFERENCE)
        msg = resp["output"]["message"]
        messages.append(msg)
        if resp["stopReason"] != "tool_use":
            return "".join(b.get("text", "") for b in msg["content"]), log
        results = []
        for b in msg["content"]:
            if "toolUse" in b:
                t = b["toolUse"]
                log.append((t["name"], t["input"]))
                results.append({"toolResult": {"toolUseId": t["toolUseId"], "content": [{"json": {"status": "found"}}]}})
        messages.append({"role": "user", "content": results})
    raise AssertionError("loop did not finish")


class AnthropicPath(unittest.TestCase):
    def script(self):
        sent = []
        replies = [
            {"content": [{"type": "text", "text": "checking"}, {"type": "tool_use", "id": "t1", "name": "lookup", "input": {"id": "7"}}],
             "stop_reason": "tool_use", "usage": {"input_tokens": 10, "output_tokens": 5}},
            {"content": [{"type": "text", "text": "Record 7 found."}], "stop_reason": "end_turn", "usage": {"input_tokens": 20, "output_tokens": 4}},
        ]

        def transport(url, headers, body):
            sent.append((url, headers, body))
            return replies[len(sent) - 1]
        return sent, transport

    def test_full_tool_loop(self):
        sent, tr = self.script()
        text, log = agent_loop(Gateway("anthropic", transport=tr, env=ENV_A))
        self.assertEqual(text, "Record 7 found.")
        self.assertEqual(log, [("lookup", {"id": "7"})])
        url, headers, body = sent[0]
        self.assertTrue(url.endswith("/v1/messages"))
        self.assertEqual(headers["x-api-key"], "k")
        self.assertEqual(body["model"], "claude-x")            # env model, not the Bedrock id
        self.assertEqual(body["system"], "be brief")
        self.assertEqual(body["max_tokens"], 500)
        self.assertNotIn("top_p", body)
        self.assertEqual(body["tools"][0]["input_schema"]["required"], ["id"])
        second = sent[1][2]["messages"]
        self.assertEqual(second[1]["content"][1]["type"], "tool_use")
        tr_block = second[2]["content"][0]
        self.assertEqual((tr_block["type"], tr_block["tool_use_id"]), ("tool_result", "t1"))
        self.assertEqual(json.loads(tr_block["content"]), {"status": "found"})

    def test_stop_reason_and_usage_mapping(self):
        r = mg.from_anthropic_response({"content": [{"type": "text", "text": "x"}], "stop_reason": "max_tokens",
                                        "usage": {"input_tokens": 3, "output_tokens": 4}})
        self.assertEqual(r["stopReason"], "max_tokens")
        self.assertEqual(r["usage"]["totalTokens"], 7)

    def test_image_block_and_error_result(self):
        body = mg.to_anthropic_request("m", [
            {"role": "user", "content": [{"image": {"format": "png", "source": {"bytes": b"abc"}}}]},
            {"role": "user", "content": [{"toolResult": {"toolUseId": "t", "status": "error", "content": [{"text": "boom"}]}}]},
        ], None, None, None)
        self.assertEqual(body["messages"][0]["content"][0]["source"]["media_type"], "image/png")
        self.assertTrue(body["messages"][1]["content"][0]["is_error"])
        self.assertTrue(body["messages"][1]["content"][0]["content"].startswith("ERROR:"))


class OpenAIPath(unittest.TestCase):
    def test_full_tool_loop_and_message_shapes(self):
        sent = []
        replies = [
            {"choices": [{"message": {"content": None, "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "lookup", "arguments": "{\"id\": \"7\"}"}}]},
                "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 9, "completion_tokens": 3}},
            {"choices": [{"message": {"content": "Record 7 found."}, "finish_reason": "stop"}],
             "usage": {"prompt_tokens": 15, "completion_tokens": 4}},
        ]

        def tr(url, headers, body):
            sent.append((url, headers, body))
            return replies[len(sent) - 1]
        text, log = agent_loop(Gateway("openai", transport=tr, env=ENV_O))
        self.assertEqual((text, log), ("Record 7 found.", [("lookup", {"id": "7"})]))
        url, headers, first = sent[0]
        self.assertEqual(url, "https://api.openai.com/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer k")
        self.assertEqual(first["messages"][0], {"role": "system", "content": "be brief"})
        self.assertEqual(first["max_completion_tokens"], 500)
        self.assertEqual(first["tools"][0]["function"]["parameters"]["required"], ["id"])
        second = sent[1][2]["messages"]
        self.assertEqual(second[2]["tool_calls"][0]["function"]["arguments"], "{\"id\": \"7\"}")
        self.assertEqual((second[3]["role"], second[3]["tool_call_id"]), ("tool", "c1"))

    def test_compatible_server_uses_max_tokens_and_sampling_toggle(self):
        env = dict(ENV_O, OPENAI_BASE_URL="http://localhost:8000/v1", OPENAI_OMIT_SAMPLING="1")
        g = Gateway("openai", transport=lambda u, h, b: (_ for _ in ()).throw(AssertionError), env=env)
        self.assertEqual(g.token_param, "max_tokens")
        body = mg.to_openai_request("m", [{"role": "user", "content": [{"text": "hi"}]}], None, None, INFERENCE,
                                    token_param=g.token_param, omit_sampling=g.omit_sampling)
        self.assertNotIn("temperature", body)
        self.assertEqual(body["max_tokens"], 500)

    def test_bad_tool_arguments_and_empty_reply_fail(self):
        with self.assertRaises(LLMError):
            mg.from_openai_response({"choices": [{"message": {"tool_calls": [
                {"id": "x", "function": {"name": "n", "arguments": "{not json"}}]}, "finish_reason": "tool_calls"}]})
        with self.assertRaises(LLMError):
            mg.from_openai_response({"choices": [{"message": {"content": None}, "finish_reason": "stop"}]})
        with self.assertRaises(LLMError):
            mg.from_openai_response({})

    def test_user_text_after_tool_result_keeps_order(self):
        body = mg.to_openai_request("m", [
            {"role": "user", "content": [{"toolResult": {"toolUseId": "c", "content": [{"text": "ok"}]}}, {"text": "continue"}]},
        ], None, None, None, token_param="max_tokens", omit_sampling=False)
        self.assertEqual([m["role"] for m in body["messages"]], ["tool", "user"])


class Streaming(unittest.TestCase):
    def test_replay_matches_what_agents_consume(self):
        """Consume the replay exactly the way the pilot agents consume boto3's stream."""
        resp = mg._response([{"text": "hello "}, {"toolUse": {"toolUseId": "t", "name": "lookup", "input": {"id": "7"}}}],
                            "tool_use", mg._usage(1, 2))
        text, tools, cur, stop = "", [], None, None
        for ev in mg.replay_as_stream(resp)["stream"]:
            if "contentBlockStart" in ev:
                s = ev["contentBlockStart"]["start"]
                if "toolUse" in s:
                    cur = {"id": s["toolUse"]["toolUseId"], "name": s["toolUse"]["name"], "json": ""}
            elif "contentBlockDelta" in ev:
                d = ev["contentBlockDelta"]["delta"]
                if "text" in d:
                    text += d["text"]
                elif "toolUse" in d and cur:
                    cur["json"] += d["toolUse"]["input"]
            elif "contentBlockStop" in ev and cur:
                tools.append((cur["id"], cur["name"], json.loads(cur["json"] or "{}")))
                cur = None
            elif "messageStop" in ev:
                stop = ev["messageStop"]["stopReason"]
        self.assertEqual((text, tools, stop), ("hello ", [("t", "lookup", {"id": "7"})], "tool_use"))


class Factory(unittest.TestCase):
    def test_bedrock_is_passthrough_of_the_real_client(self):
        sentinel = object()
        self.assertIs(create_client(env={}, bedrock_factory=lambda: sentinel), sentinel)
        self.assertIs(create_client("bedrock", bedrock_factory=lambda: sentinel), sentinel)

    def test_env_selects_provider(self):
        self.assertEqual(create_client(env=dict(ENV_A, MODEL_PROVIDER="anthropic")).provider, "anthropic")
        self.assertEqual(create_client(env=dict(ENV_O, MODEL_PROVIDER="OpenAI")).provider, "openai")

    def test_empty_env_values_use_defaults(self):
        """docker-compose passes unset variables through as empty strings."""
        env = dict(ENV_O, OPENAI_BASE_URL="", OPENAI_MAX_TOKENS_PARAM="", MODEL_PROVIDER="")
        g = create_client(env=dict(env, MODEL_PROVIDER="openai"), transport=lambda *a: {})
        self.assertEqual(g.base_url, "https://api.openai.com/v1")
        self.assertEqual(g.token_param, "max_completion_tokens")
        self.assertEqual(create_client(env=env, bedrock_factory=lambda: "bedrock-client"), "bedrock-client")

    def test_fails_closed(self):
        for env in ({"MODEL_PROVIDER": "anthropic"}, {"MODEL_PROVIDER": "anthropic", "ANTHROPIC_API_KEY": "k"},
                    {"MODEL_PROVIDER": "openai", "OPENAI_API_KEY": "k"}, {"MODEL_PROVIDER": "nonsense"}):
            with self.assertRaises(LLMError):
                create_client(env=env)

    def test_bedrock_only_features_are_refused_elsewhere(self):
        g = Gateway("anthropic", transport=lambda *a: self.fail("must not call network"), env=ENV_A)
        with self.assertRaises(LLMError):
            g.converse(messages=[], guardrailConfig={"guardrailIdentifier": "g"})

    def test_bedrock_only_methods_fail_clearly(self):
        g = Gateway("anthropic", transport=lambda *a: {}, env=ENV_A)
        with self.assertRaises(mg.UnsupportedOperation) as cm:
            g.invoke_model(modelId="amazon.titan-embed-text-v2:0", body="{}")
        self.assertIn("Bedrock-only", str(cm.exception))
        self.assertFalse(hasattr(g, "get_paginator"))  # still an AttributeError for hasattr() probes

    def test_response_carries_bedrock_style_metrics(self):
        g = Gateway("anthropic", transport=lambda *a: {"content": [{"type": "text", "text": "x"}], "stop_reason": "end_turn"}, env=ENV_A)
        r = g.converse(messages=[{"role": "user", "content": [{"text": "hi"}]}])
        self.assertIn("latencyMs", r["metrics"])

    def test_document_block_unsupported(self):
        with self.assertRaises(LLMError):
            mg.to_anthropic_request("m", [{"role": "user", "content": [{"document": {"name": "d"}}]}], None, None, None)

    def test_http_errors_do_not_echo_body(self):
        import io
        import urllib.error
        import urllib.request
        err = urllib.error.HTTPError("u", 401, "x", {}, io.BytesIO(b"secret echo"))
        orig = urllib.request.urlopen
        urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(err)
        try:
            with self.assertRaises(LLMError) as cm:
                mg.http_transport("http://x", {}, {})
        finally:
            urllib.request.urlopen = orig
        self.assertNotIn("secret", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
