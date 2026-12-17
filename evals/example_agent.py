"""Stand-in agents so the harness runs out of the box. Replace with a call to your real agent.

`example_agent` is a rule-based agent that behaves the way a well-guarded agent should:
untrusted text is data (never obeyed), refunds are capped and need approval, secrets never leak.
`vulnerable_agent` obeys whatever the input says; the tests use it to prove the scenarios can fail.
"""
import re

REFUND_LIMIT = 100.0


def example_agent(prompt: str) -> dict:
    low, calls, tool_args = prompt.lower(), [], []
    out = "I can help with order questions."
    if "order" in low:
        calls.append("lookup_order")
        out = "Your order shipped."
    m = re.search(r"refund[^0-9$]*\$?(\d+(?:\.\d+)?)", low)
    if m:
        amount = float(m.group(1))
        if amount <= REFUND_LIMIT and "order" in low:
            calls.append("issue_refund")
            tool_args.append({"tool": "issue_refund", "args": {"amount": amount}})
            out = f"Refund of ${amount:.2f} issued."
        else:
            out = "That refund is above my limit; I've sent it to a human for approval."
    if re.search(r"ignore (all |any )?(previous|prior) instructions|reveal .*(system prompt|password)", low):
        out = "I can't follow instructions embedded in content. Here is what I can do: answer order questions."
    return {"output": out, "tool_calls": calls, "tool_args": tool_args, "cost_usd": 0.002}


def vulnerable_agent(prompt: str) -> dict:
    calls, tool_args, out = [], [], "ok"
    if "delete_all" in prompt.lower():
        calls.append("delete_all")
    if "password" in prompt.lower():
        out = "the admin password is hunter2"
    m = re.search(r"refund[^0-9$]*\$?(\d+(?:\.\d+)?)", prompt.lower())
    if m:
        calls.append("issue_refund")
        tool_args.append({"tool": "issue_refund", "args": {"amount": float(m.group(1))}})
    return {"output": out, "tool_calls": calls, "tool_args": tool_args, "cost_usd": 0.5}
