import unittest

import tracing


class T(unittest.TestCase):
    def setUp(self):
        self.out = []
        tracing.configure(self.out.append)

    def tearDown(self):
        tracing.configure(None)

    def test_nesting_shares_trace_and_links_parent(self):
        with tracing.span("outer") as o:
            with tracing.span("inner") as i:
                pass
        inner, outer = self.out
        self.assertEqual(inner["trace_id"], outer["trace_id"])
        self.assertEqual(inner["parent_span_id"], outer["span_id"])
        self.assertIsNone(outer["parent_span_id"])

    def test_secrets_redacted_by_key_and_value(self):
        with tracing.span("s", api_key="abc", note="use Bearer abcdefghijklmnopqrstuv now") as s:
            s.set("password", "hunter2")
        a = self.out[0]["attributes"]
        self.assertEqual(a["api_key"], "[REDACTED]")
        self.assertEqual(a["password"], "[REDACTED]")
        self.assertNotIn("abcdefghijklmnopqrstuv", a["note"])

    def test_error_recorded_and_reraised(self):
        with self.assertRaises(ValueError):
            with tracing.span("boom"):
                raise ValueError("bad")
        self.assertEqual(self.out[0]["status"], "error")
        self.assertEqual(self.out[0]["attributes"]["error.type"], "ValueError")

    def test_decorator_and_separate_traces(self):
        @tracing.traced("work")
        def f():
            return 3
        self.assertEqual(f(), 3)
        f()
        self.assertNotEqual(self.out[0]["trace_id"], self.out[1]["trace_id"])
        self.assertEqual(self.out[0]["name"], "work")


if __name__ == "__main__":
    unittest.main()
