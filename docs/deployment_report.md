# Deployment report

## Pipeline

| Trigger | Workflow | Steps | Identity |
|---|---|---|---|
| Pull request to `main` | `ci.yml` | ruff lint + format check → pytest (unit) → `bundle validate` for dev, staging, prod | SP via OIDC (`pull_request` subject) |
| Merge to `main` | `deploy.yml` → **staging** | show identity → validate → deploy → smoke test → run `medallion_orchestration` (incl. 25 integration checks and monitor) → summary | SP via OIDC (`environment:staging`) |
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

Release `v1.0.0`: tag on `main` → GitHub `prod` environment approval → deploy and first
orchestration run as the SP (initial backfill of 109.95M rows into `ecommerce_analytics_prod`,
replay prepared, grants applied, integration tests). Status: *to be completed at release*.

## Rollback

Revert the pull request (staging redeploys the previous version) or deploy the previous tag to
prod. Tables are never dropped by a deploy; Delta time travel (30 days) restores data if needed.
