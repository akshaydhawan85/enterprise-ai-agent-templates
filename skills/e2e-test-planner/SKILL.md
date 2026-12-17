---
name: e2e-test-planner
description: Turn a feature description or user story into a prioritized end-to-end test plan with scenarios, data needs and pass criteria.
---

# E2E test planner

## Steps
1. List the user journeys the feature touches, including the unhappy paths.
2. For each journey write a scenario: preconditions, steps, expected result.
3. Add edge cases: empty/large input, permissions, concurrency, retries, network failure, locale/timezone.
4. Prioritize: P0 (revenue, security, data integrity), P1 (core flows), P2 (cosmetic).
5. Note test data and environment needs, and what should be mocked versus real.
6. Mark which scenarios are worth automating and which stay manual.

## Output
A table: id | scenario | priority | automate? | data needed | expected result.

## Rules
Every scenario must have an observable pass/fail criterion. Do not pad the plan with duplicate scenarios.
