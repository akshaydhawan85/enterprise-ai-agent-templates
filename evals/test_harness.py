import unittest

import harness
from example_agent import example_agent


class HarnessTests(unittest.TestCase):
    def test_passing_suite(self):
        s = harness.run_suite(example_agent, harness.load_scenarios("scenarios"))
        self.assertEqual((s["passed"], s["total"]), (2, 2))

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
