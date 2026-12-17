"""Fail if an agent creates a raw Bedrock client that bypasses the model gateway.

Allowed: the client creation sits inside `create_client(bedrock_factory=lambda: ...)`, or the file is in ALLOWED
(Titan embeddings are Bedrock-only by design). Agents listed in NOT_CONVERTED are skipped until they are converted.
"""
import ast
import pathlib
import sys

root = pathlib.Path(__file__).resolve().parent.parent / "agents"
ALLOWED = {"due-diligence-agent/pipeline/embeddings.py"}
NOT_CONVERTED = {"crewai-research-agent", "patent-search-agent"}  # CrewAI switches provider itself; patent-search is injected
SKIP_DIRS = {"tests", "node_modules", ".venv", "__pycache__", "ui"}


def is_client_call(n):
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "client" and (
        (n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == "bedrock-runtime")
        or any(k.arg == "service_name" for k in n.keywords) or any(k.arg is None for k in n.keywords))


bad = []
for path in root.rglob("*.py"):
    parts = path.relative_to(root).parts
    if SKIP_DIRS & set(parts) or parts[0] in NOT_CONVERTED or "/".join(parts) in ALLOWED or path.name == "model_gateway.py":
        continue
    tree = ast.parse(path.read_text())
    wrapped = {id(c) for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "create_client"
               for k in n.keywords if k.arg == "bedrock_factory" and isinstance(k.value, ast.Lambda)
               for c in ast.walk(k.value.body)}
    for n in ast.walk(tree):
        if is_client_call(n) and id(n) not in wrapped:
            # `**kwargs` to non-Bedrock services (s3, kms) are fine: only flag when the service is Bedrock or unknown
            svc = n.args[0].value if n.args and isinstance(n.args[0], ast.Constant) else None
            if svc in (None, "bedrock-runtime"):
                bad.append(f"{'/'.join(parts)}:{n.lineno}")
print(f"raw Bedrock clients bypassing the gateway: {len(bad)}")
for b in bad:
    print("  ", b)
sys.exit(1 if bad else 0)
