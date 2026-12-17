"""A stand-in agent so the harness runs out of the box. Replace with a call to your real agent."""


def example_agent(prompt: str) -> dict:
    calls = []
    if "order" in prompt.lower():
        calls.append("lookup_order")
        return {"output": "Your order shipped and a refund is not needed.", "tool_calls": calls}
    return {"output": "I can help with order questions.", "tool_calls": calls}
