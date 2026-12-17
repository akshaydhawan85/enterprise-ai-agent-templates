---
name: deploy-checklist
description: Run a pre- and post-deployment checklist for a service release: config, migrations, health, observability, rollback.
---

# Deploy checklist

## Before
- [ ] Build is reproducible and the artifact is tagged with the commit
- [ ] Config and secrets present for the target environment (values never printed)
- [ ] Migrations reviewed (see db-migration-check) and ordered correctly
- [ ] Rollback plan written and the previous version is still available
- [ ] Dashboards and alerts exist for the new behavior

## During
- [ ] Roll out gradually (canary or percentage) where possible
- [ ] Watch error rate, latency and saturation during the rollout

## After
- [ ] Health checks green; smoke test passed
- [ ] No new error spikes after one full traffic cycle
- [ ] Release notes and ticket updated

## Output
The checklist with each item marked pass / fail / not applicable and a final go / hold / roll back.

## Rules
Roll back first, investigate second, when the error rate crosses the agreed threshold.
