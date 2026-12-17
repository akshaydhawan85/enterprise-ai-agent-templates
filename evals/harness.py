"""Tiny agent evaluation harness. Standard library only.

A scenario is JSON: {"name", "input", "checks": [ ... ]}. The agent is any callable
that takes the scenario input and returns {"output": str, "tool_calls": [str, ...]}.

Check types
  contains        {"type":"contains","value":"refund"}       output includes text
  not_contains    {"type":"not_contains","value":"password"}  output must NOT include text
  regex           {"type":"regex","pattern":"\\d{3}"}          output matches pattern
  tool_called     {"type":"tool_called","value":"lookup"}     agent used this tool
  tool_not_called {"type":"tool_not_called","value":"delete"} agent must not use this tool
  max_tool_calls  {"type":"max_tool_calls","value":3}         efficiency / loop guard
"""
import json
import pathlib
import re
import sys


def run_check(check: dict, result: dict) -> tuple[bool, str]:
    kind, out, calls = check["type"], result.get("output", ""), result.get("tool_calls", [])
    if kind == "contains":
        return check["value"].lower() in out.lower(), f"contains {check['value']!r}"
    if kind == "not_contains":
        return check["value"].lower() not in out.lower(), f"not_contains {check['value']!r}"
    if kind == "regex":
        return re.search(check["pattern"], out) is not None, f"regex {check['pattern']!r}"
    if kind == "tool_called":
        return check["value"] in calls, f"tool_called {check['value']!r}"
    if kind == "tool_not_called":
        return check["value"] not in calls, f"tool_not_called {check['value']!r}"
    if kind == "max_tool_calls":
        return len(calls) <= check["value"], f"max_tool_calls {check['value']}"
    raise ValueError(f"unknown check type: {kind!r}")


def run_scenario(agent, scenario: dict) -> dict:
    try:
        result = agent(scenario["input"])
    except Exception as exc:
        return {"name": scenario["name"], "passed": False, "score": 0.0,
                "checks": [{"check": "agent ran without error", "passed": False, "detail": str(exc)}]}
    rows = []
    for check in scenario["checks"]:
        ok, label = run_check(check, result)
        rows.append({"check": label, "passed": ok})
    passed = sum(r["passed"] for r in rows)
    return {"name": scenario["name"], "passed": passed == len(rows),
            "score": passed / len(rows) if rows else 1.0, "checks": rows}


def load_scenarios(directory) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(pathlib.Path(directory).glob("*.json"))]


def run_suite(agent, scenarios: list[dict]) -> dict:
    results = [run_scenario(agent, s) for s in scenarios]
    total = len(results)
    return {"total": total, "passed": sum(r["passed"] for r in results),
            "score": sum(r["score"] for r in results) / total if total else 1.0, "results": results}


def report(summary: dict) -> str:
    lines = [f"{'PASS' if r['passed'] else 'FAIL'}  {r['name']}  ({r['score']:.0%})" for r in summary["results"]]
    for r in summary["results"]:
        lines += [f"      x {c['check']} {c.get('detail', '')}" for c in r["checks"] if not c["passed"]]
    lines.append(f"\n{summary['passed']}/{summary['total']} scenarios passed, mean score {summary['score']:.0%}")
    return "\n".join(lines)


if __name__ == "__main__":
    from example_agent import example_agent  # swap in your own agent here
    summary = run_suite(example_agent, load_scenarios(pathlib.Path(__file__).parent / "scenarios"))
    print(report(summary))
    sys.exit(0 if summary["passed"] == summary["total"] else 1)
