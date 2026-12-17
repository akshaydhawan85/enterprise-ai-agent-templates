---
name: db-migration-check
description: Check a database migration for safety before it runs: locking, data loss, reversibility, backfills and index impact. Use on any schema change.
---

# DB migration check

## Steps
1. **Classify each statement**: additive (safe), modifying (risky), destructive (dangerous).
2. **Locking**: will it take a long lock on a large table? Prefer online/concurrent operations, batched backfills.
3. **Data loss**: dropped columns/tables, narrowed types, truncation. Require a backup or an expand/contract plan.
4. **Reversibility**: is there a down migration, and does it restore data or only structure?
5. **Compatibility**: can old and new application versions run against the new schema during rollout?
6. **Indexes and constraints**: new unique/foreign keys validated against existing data; index builds off the hot path.

## Output
Verdict (safe / needs changes / unsafe), the risky statements with reasons, and a rollout order (expand, deploy, backfill, contract).

## Rules
Treat destructive changes as unsafe until a rollback and backup are shown.
