#!/bin/sh
# Runs the dependency-free test suites for the templates, skills-free evals and the eval harness.
set -e
for d in templates/a2a-agent templates/mcp-server templates/mcp-app templates/rag-service templates/repo-assistant templates/llm-adapters templates/model-gateway templates/tracing evals; do
  echo "== $d"; (cd "$d" && python3 -m unittest -q)
done
echo "== gateway copies"; python3 scripts/check_gateway_copies.py
echo "== agents use the gateway"; python3 scripts/check_agents_use_gateway.py
echo "ALL TEMPLATE TESTS PASSED"
