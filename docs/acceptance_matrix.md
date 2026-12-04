# Acceptance matrix (rubric, aiming for the Excellent column)

Status: **V** verified with evidence · **I** implemented, evidence pending · **P** planned.

## Domain 1: Databricks Administration & Unity Catalog (30)

| Component | Excellent criterion | How it is met | Status |
|---|---|---|---|
| Metastore setup | configured, proper naming, governance enabled, documented | Central US metastore; predictive optimisation; catalogs owned by a group; documented here and in the setup guide. Metastore admin not assignable (A-SEC-01) | V |
| External locations | ADLS, proper permissions, multiple containers, access validation | 1 landing + 3 environment containers; managed identity; *Test connection*; least-privilege READ FILES | V |
| Service principal | minimal permissions, automated authentication, job execution | OIDC from GitHub; runs all staging/prod jobs; denied on dev (IT-12); privileges only via `ecom_automation` | V |
| Compute policies | multiple policies, cost optimisation, governance | 3 workload policies (single node, auto-stop, tags, LTS); engineers limited to the policy; serverless for jobs | V |
| Catalog structure | 3-tier namespace, naming, descriptions, lineage | `ecommerce_analytics_<env>` → `bronze/silver/gold/governance` → tables; comments; lineage graphs | V |
| Documentation | setup guide with screenshots and troubleshooting | `setup_guide.md` (+ 20 troubleshooting entries), evidence folder | V |

## Domain 2: Git Integration & DABs (25)

| Component | Excellent criterion | How it is met | Status |
|---|---|---|---|
| Git integration | branching, commit history, collaboration | trunk-based PRs, templates, self-reviews, Dependabot, protected `main` | V |
| DABs configuration | all resources, variables, environments | pipeline, 6 jobs, dashboard, permissions, schedules; 13 variables incl. lookups | V |
| Environment management | dev / staging / prod, isolation, configuration | separate catalogs, containers, identities, performance modes | V |
| CI/CD pipeline | testing, validation, deployment | CI (lint, unit, validate ×3); CD with smoke + integration tests; prod approval | V |
| Version control | all assets, commit messages, tags | everything as code; conventional messages; `v1.0.0` (Deploy #10, 9-01) | V |

## Domain 3: Data Processing & Pipeline Development (20)

| Component | Excellent criterion | How it is met | Status |
|---|---|---|---|
| Delta Live Tables | advanced features, quality rules, monitoring | Lakeflow SDP: append flows, AUTO CDC SCD1/SCD2, expectations, MVs, event log, monitor | V |
| Streaming pipelines | checkpointing, fault tolerance, monitoring | Auto Loader with checkpoints; idempotent replays; retries; freshness monitor | V |
| Schema evolution | automatic inference and evolution with validation | hints + `addNewColumns` + `_rescued_data`; IT-08 | V |
| Error handling | dead-letter queues and alerting | `events_quarantine` with failed rules; monitor fails on > 1 %; e-mail on failure; Azure alert | V |
| Job orchestration | scheduled, dependencies, monitoring, recovery | 8-task DAG, hourly schedule, retries, `max_concurrent_runs`, scheduled run evidence | V |

## Domain 4: Delta Lake & Medallion (15)

| Component | Excellent criterion | How it is met | Status |
|---|---|---|---|
| Bronze | audit columns, metadata, quality validation | audit columns, file metadata, warn expectations, IT-01/02 | V |
| Silver | business rules, deduplication, validation | 7 rules + flags, AUTO CDC dedup, IT-03–06 | V |
| Gold | business metrics, aggregations, dimensional model | star schema, SCD2 + SK, marts, KPIs, PK/FK, IT-13–19/24 | V |
| Delta features | time travel, VACUUM, OPTIMIZE with improvements | 30-day retention; VACUUM dry run; OPTIMIZE + clustering −57.5 % | V |

## Domain 5: Security & Access Control (10)

| Component | Excellent criterion | How it is met | Status |
|---|---|---|---|
| Row-level security | multiple user scenarios, validation | 2 analyst groups + full-access roles; tested as users; IT-21 | V |
| Column-level security | PII protection, proper masking | e-mail and user_id masks; fact hidden from analysts; IT-22/23 | V |
| Dynamic masking | multiple functions and roles | 2 functions; 3 e-mail levels by role | V |
| Audit logging | audit trail, monitoring, alerting | Log Analytics, KQL, alert fired | V (e-mail delivery open) |

## Bonus

| Item | Evidence |
|---|---|
| Innovation | replay harness for real streaming arrivals; grants and policies as code; dashboard showing each viewer's access; quality probe |
| Documentation excellence | diagrams generated from metadata; reports, matrices, troubleshooting |
| Performance optimisation | −57.5 % latency, 94–99.8 % data skipping; freshness 459 s → 82 s |
