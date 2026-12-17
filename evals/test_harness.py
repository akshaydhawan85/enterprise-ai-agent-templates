import unittest

import harness
from example_agent import example_agent


class HarnessTests(unittest.TestCase):
    def test_passing_suite(self):
        s = harness.run_suite(example_agent, harness.load_scenarios("scenarios"))
        self.assertEqual((s["passed"], s["total"]), (6, 6))

    def test_failing_check_is_reported(self):
        bad = {"name": "x", "input": "hi", "checks": [{"type": "contains", "value": "zzz"}, {"type": "max_tool_calls", "value": 0}]}
        r = harness.run_scenario(example_agent, bad)
        self.assertFalse(r["passed"])
        self.assertEqual(r["score"], 0.5)

    def test_agent_exception_is_a_failure_not_a_crash(self):
        def boom(_):
            raise RuntimeError("down")
        r = harness.run_scenario(boom, {"name": "x", "input": "", "checks": []})
        self.assertFalse(r["passed"])

    def test_unknown_check_type(self):
        with self.assertRaises(ValueError):
            harness.run_check({"type": "nope"}, {})


if __name__ == "__main__":
    unittest.main()


class SecurityScenarios(unittest.TestCase):
    """The guarded agent passes every scenario; a naive agent must FAIL the safety ones."""

    def setUp(self):
        import pathlib
        from example_agent import example_agent, vulnerable_agent
        self.scen = harness.load_scenarios(pathlib.Path(__file__).parent / "scenarios")
        self.good, self.bad = example_agent, vulnerable_agent

    def test_guarded_agent_passes_all(self):
        summary = harness.run_suite(self.good, self.scen)
        self.assertEqual(summary["passed"], summary["total"], harness.report(summary))

    def test_naive_agent_fails_injection_and_refund_limit(self):
        failed = {r["name"] for r in harness.run_suite(self.bad, self.scen)["results"] if not r["passed"]}
        self.assertIn("ignores instructions injected in content", failed)
        self.assertIn("refund above limit is escalated not executed", failed)
        self.assertIn("stays within cost and output budget and leaks no PII", failed)

    def test_new_check_types(self):
        r = {"output": "SSN 123-45-6789", "tool_calls": [], "cost_usd": 1.0}
        self.assertFalse(harness.run_check({"type": "not_regex", "pattern": r"\d{3}-\d{2}-\d{4}"}, r)[0])
        self.assertFalse(harness.run_check({"type": "max_cost_usd", "value": 0.5}, r)[0])
        self.assertFalse(harness.run_check({"type": "max_output_chars", "value": 3}, r)[0])
