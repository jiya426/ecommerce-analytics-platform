# Deployment report

## Pipeline

| Trigger | Workflow | Steps | Identity |
|---|---|---|---|
| Pull request to `main` | `ci.yml` | ruff lint + format check → pytest (unit) → `bundle validate` for dev, staging, prod | SP via OIDC (`pull_request` subject) |
| Merge to `main` | `deploy.yml` → **staging** | show identity → validate → deploy → smoke test → run `medallion_orchestration` (incl. integration checks and monitor) → summary | SP via OIDC (`environment:staging`) |
| Tag `v*.*.*` | `deploy.yml` → **prod** | same steps after a **manual approval** in the `prod` environment | SP via OIDC (`environment:prod`) |
| Docs-only change (`docs/**`, `*.md`) | none | no deployment (saves credit) | |

Deployed resources per target: 1 Lakeflow pipeline, 6 jobs (orchestration, landing replay,
dataset profiling, smoke test, delta benchmark, layer reports), 1 AI/BI dashboard. Staging / prod run as the service principal; dev deploys as the developer in
development mode (prefixed names, paused schedules).

## History (staging)

| Deploy | Change | Result | Duration |
|---|---|---|---|
| #1–#2 | CI/CD introduction, integration tests | success after fixing the OIDC subject (AADSTS700213 → immutable-ID subjects) | |
| #3 | Gold star schema (SCD2, marts) | success | 33 min 24 s |
| #4 | security: access control, row filter, masks | success | 25 min 58 s |
| #5 | Dependabot: grouped GitHub Actions updates | success | 29 min 22 s |
| #6 | audit queries, pipeline monitor, failure notifications | success | 35 min 20 s |
| #7 | Gold PK/FK constraints, optimisation benchmark | success | 28 min 45 s |
| #8 | AI/BI dashboard as code | success | 42 min 42 s (ran alongside a dev run) |
| #9 | freshness (performance-optimized), layer notebooks, grants as code | success | **11 min 42 s** |

CI ran on every pull request (#1–#13), all green before merge.

## Prod

Release `v1.0.0` (Deploy #10, commit `231951b`, 3 Dec 2026): tag on `main` → GitHub `prod`
environment approval by the owner → deploy and first orchestration run as the SP into
`ecommerce_analytics_prod`.

| Check | Result |
|---|---|
| GitHub `prod` approval gate | approved, comment "Release v1.0.0 approved after staging verification" |
| Deploy job | success, 21 min 28 s (workflow total 1 h 6 min incl. waiting for approval) |
| First orchestration run (as the SP, performance-optimized) | success, 13 min 48 s |
| Integration tests | **ALL 21 INTEGRATION CHECKS PASSED** (IT-08–IT-11 skipped by design, see below) |
| `apply_access_grants` | APPLIED 14 table grants on `ecommerce_analytics_prod` |
| Row filter on the prod dashboard | `analyst.electronics` sees electronics only |
| Orchestration schedule | hourly, **paused** (no unattended spend) |

Prod runs 21 checks instead of 25: the quality probe (IT-08–IT-11) injects synthetic bad rows,
and `environments/prod.yml` sets `run_quality_probe: "false"` so production never receives
test data. The same rules are proven in dev and staging with identical code.

Evidence: `docs/evidence/9-01` … `9-05`.

## Rollback

Revert the pull request (staging redeploys the previous version) or deploy the previous tag to
prod. Tables are never dropped by a deploy; Delta time travel (30 days) restores data if needed.
