import unittest

from llm import AnthropicLLM, LLMError, OpenAICompatibleLLM, with_budget, with_retries


class T(unittest.TestCase):
    def test_anthropic_request_and_parse(self):
        seen = {}

        def transport(url, headers, body):
            seen.update(url=url, headers=headers, body=body)
            return {"content": [{"type": "text", "text": "hel"}, {"type": "text", "text": "lo"}]}
        llm = AnthropicLLM(api_key="k", model="m", system="be brief", transport=transport)
        self.assertEqual(llm("hi"), "hello")
        self.assertEqual(seen["headers"]["x-api-key"], "k")
        self.assertEqual(seen["body"]["system"], "be brief")
        self.assertTrue(seen["url"].endswith("/v1/messages"))

    def test_fails_closed_without_key_or_model(self):
        no_net = lambda *a: self.fail("network must not be called")
        with self.assertRaises(LLMError):
            AnthropicLLM(api_key="", model="m", transport=no_net)("x")
        with self.assertRaises(LLMError):
            AnthropicLLM(api_key="k", model="", transport=no_net)("x")

    def test_openai_shape_and_bad_response(self):
        ok = OpenAICompatibleLLM(api_key="k", model="m", base_url="http://x/v1/",
                                 transport=lambda u, h, b: {"choices": [{"message": {"content": "yo"}}]})
        self.assertEqual(ok("hi"), "yo")
        bad = OpenAICompatibleLLM(api_key="k", model="m", transport=lambda u, h, b: {})
        with self.assertRaises(LLMError):
            bad("hi")

    def test_retries_then_succeeds_and_gives_up(self):
        n = {"c": 0}

        def flaky(p):
            n["c"] += 1
            if n["c"] < 3:
                raise LLMError("boom")
            return "ok"
        self.assertEqual(with_retries(flaky, attempts=3, sleep=lambda s: None)("x"), "ok")
        with self.assertRaises(LLMError):
            with_retries(lambda p: (_ for _ in ()).throw(LLMError("x")), attempts=2, sleep=lambda s: None)("x")

    def test_budget(self):
        f = with_budget(lambda p: "ok", 2)
        f("a"); f("b")
        with self.assertRaises(LLMError):
            f("c")


if __name__ == "__main__":
    unittest.main()
