---
name: service-scaffolder
description: Scaffold a new service with a consistent layout: API, config, health check, logging, tests, Dockerfile and CI. Use when starting a new microservice.
---

# Service scaffolder

## Steps
1. Ask for: service name, language/runtime, datastore, and whether it is public or internal.
2. Create the layout: `src/`, `tests/`, `Dockerfile`, `README.md`, `.env.example`, CI workflow.
3. Include from day one: `/health` and `/ready`, structured logging, config from environment, graceful shutdown.
4. Add one example endpoint with a test so the pipeline runs end to end.
5. Add a README with run, test and deploy commands.

## Output
The file tree and the contents of each generated file.

## Rules
No secrets in the repo. Pin dependency versions. Every generated file must have a purpose; leave out unused boilerplate.
