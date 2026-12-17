"""Fail if any agent's vendored model_gateway.py differs from templates/model-gateway/model_gateway.py."""
import hashlib
import pathlib
import sys

root = pathlib.Path(__file__).resolve().parent.parent
master = hashlib.sha256((root / "templates/model-gateway/model_gateway.py").read_bytes()).hexdigest()
copies = sorted(p for p in (root / "agents").rglob("model_gateway.py") if ".venv" not in p.parts)
stale = [str(p.relative_to(root)) for p in copies if hashlib.sha256(p.read_bytes()).hexdigest() != master]
print(f"{len(copies)} vendored copies checked, {len(stale)} out of date")
for s in stale:
    print("  STALE:", s)
sys.exit(1 if stale else 0)
