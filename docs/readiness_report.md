# Readiness report

Snapshot before release `v1.0.0` (3 Dec 2026).

## Summary

| Area | Status |
|---|---|
| Platform foundation (Azure, Unity Catalog, storage, SP, policies) | ready |
| CI/CD and bundles (dev, staging) | ready: 9 staging deploys, 13 CI runs |
| Pipeline (Bronze → Silver → Gold) | ready: 25/25 checks in staging, freshness 82 s |
| Security (RLS, CLS, masking, audit) | ready: alert e-mail delivery open |
| Delta & performance | ready: −57.5 % latency |
| Dashboard | ready: deployed by the bundle, per-viewer security |
| Documentation | ready |
| Prod | pending: release `v1.0.0` |
| Demo | pending: rehearsal |

## Open items

| Item | Impact | Plan |
|---|---|---|
| Release `v1.0.0` to prod | required by the submission checklist ("deploy to dev/prod") | tag → approve → verify 25/25 checks and grants in prod |
| Alert e-mail verification (A-SEC-02) | alert fires; e-mail not delivered | resend verification, confirm, test the action group |
| Demo rehearsal | 20-minute limit | follow `demo_script.md`; capture before / after screenshots as fallback |

## Risks for the demo

| Risk | Mitigation |
|---|---|
| A live run takes longer than planned | start it at the beginning of the demo; show screenshots if needed |
| Credit runs low | schedules paused; docs-only changes do not deploy; check Cost Management daily |
| Login mix-ups between test users | use separate InPrivate windows; check the "Viewing as" panel |
