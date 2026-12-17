#!/bin/sh
# Run several agents' test suites in a row and print a summary table. Keeps going when one fails.
#
#   scripts/run_all_agent_tests.sh                    # every agent that has tests
#   scripts/run_all_agent_tests.sh due-diligence-agent supply-chain-agent
#
# Full output for each agent is saved in test-logs/<agent>.log (git-ignored).
cd "$(dirname "$0")/.."
mkdir -p test-logs
if [ "$#" -gt 0 ]; then agents="$*"; else agents=$(ls agents | while read a; do [ -d "agents/$a/tests" ] && echo "$a"; done); fi
summary=""
for a in $agents; do
  printf "== %s ... " "$a"
  if scripts/run_agent_tests.sh "$a" > "test-logs/$a.log" 2>&1; then status="PASS"; else status="FAIL"; fi
  line=$(grep -E "(passed|failed|error)" "test-logs/$a.log" | tail -1 | sed 's/=//g; s/^ *//')
  [ -n "$line" ] || line=$(tail -1 "test-logs/$a.log")
  echo "$status  $line"
  summary="$summary\n$status  $a  |  $line"
done
echo; echo "SUMMARY"; printf "$summary\n" | sort
