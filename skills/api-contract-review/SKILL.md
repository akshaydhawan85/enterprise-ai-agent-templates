---
name: api-contract-review
description: Review an API contract (OpenAPI/GraphQL/proto) or its diff for breaking changes, missing error handling, auth gaps and naming inconsistency. Use before merging API changes.
---

# API contract review

## Inputs
The contract file(s), and if available the previous version.

## Steps
1. **Diff for breaking changes**: removed or renamed fields/endpoints, tightened types, new required fields, changed status codes, changed auth.
2. **Auth**: every non-public endpoint declares authentication and scopes; no endpoint silently open.
3. **Errors**: consistent error shape; 4xx vs 5xx used correctly; validation errors name the field.
4. **Consistency**: naming, casing, pagination, idempotency keys on unsafe retries, timestamps in one format.
5. **Versioning**: breaking changes require a new version or a documented deprecation window.

## Output
A table: finding | severity (blocker/major/minor) | location | suggested fix. End with a go/no-go.

## Rules
Never approve a breaking change without a stated migration path. Do not invent endpoints that are not in the contract.
