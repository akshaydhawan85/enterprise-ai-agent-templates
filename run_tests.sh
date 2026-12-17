#!/bin/sh
# Runs the dependency-free test suites for the templates, skills-free evals and the eval harness.
set -e
for d in templates/a2a-agent templates/mcp-server templates/rag-service templates/repo-assistant templates/llm-adapters templates/model-gateway templates/tracing evals; do
  echo "== $d"; (cd "$d" && python3 -m unittest -q)
done
echo "ALL TEMPLATE TESTS PASSED"
