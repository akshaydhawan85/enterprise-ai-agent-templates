#!/bin/sh
# Run one agent's own test suite in a throwaway virtual environment.
#
#   scripts/run_agent_tests.sh kyc-aml-agent
#   scripts/run_agent_tests.sh contract-review-agent python3.12
#
# Needs Python 3.12 or 3.13 (newer versions cannot build some pinned dependencies) and network access to PyPI.
set -e
agent="$1"; py="${2:-python3.12}"
[ -n "$agent" ] || { echo "usage: $0 <agent-folder-name> [python-command]"; exit 2; }
cd "$(dirname "$0")/../agents/$agent" 2>/dev/null || { echo "no such agent: $agent"; exit 2; }
[ -d tests ] || { echo "$agent has no tests folder, nothing to run"; exit 0; }

"$py" -c 'import sys; assert sys.version_info[:2] in ((3,12),(3,13)), "need Python 3.12 or 3.13, got %d.%d" % sys.version_info[:2]'
[ -d .venv-test ] || "$py" -m venv .venv-test
. .venv-test/bin/activate
python -m pip install --quiet --upgrade pip

# mcp_server first so the backend's pins win where they overlap.
for f in mcp_server/requirements.txt requirements.txt requirements-test.txt backend/requirements.txt; do
  [ -f "$f" ] && python -m pip install --quiet -r "$f"
done
python -m pip install --quiet pytest pytest-asyncio   # no-op when already pinned by the agent

# Agents with a backend/app package are imported as `app`; the rest import from their own root.
# mcp_server/ is on the path because server.py runs from inside it and imports `handlers` directly.
PYTHONPATH="backend:.:mcp_server:$PYTHONPATH" python -m pytest tests -q
