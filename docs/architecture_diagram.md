# Architecture

E-Commerce Analytics Platform on Azure Databricks: Kaggle e-commerce events (109,950,743 rows,
Oct–Nov 2019) flow through a Bronze → Silver → Gold medallion built with Lakeflow Spark
Declarative Pipelines, governed by Unity Catalog and deployed from GitHub with Databricks Asset
Bundles (DABs).

All three diagrams are generated from the repository and from Unity Catalog metadata
(`docs/diagrams/*.py`); the SVG versions are in `docs/images/`.

## 1. Solution architecture

![Solution architecture](images/architecture_diagram.png)

| Area | Components (as built) |
|---|---|
| Data sources | Kaggle "eCommerce behavior data from multi category store": `2019-Oct.csv` (42,448,764 rows, 5.7 GB), `2019-Nov.csv` (67,501,979 rows, 9.0 GB) |
| Storage & landing | ADLS Gen2 `sanvidatabricks` (HNS, LRS, anonymous access disabled); containers `landing`, `lakehouse-dev`, `lakehouse-staging`, `lakehouse-prod`; Access Connector `ac-ecommerce-analytics` (managed identity) → storage credential `cred_ecommerce_adls` → external locations; UC managed volume `<catalog>.bronze_layer.landing_zone` |
| Replay harness | job `landing_replay`: the last day (2019-11-30) is held out, split into 24 hourly files and released one hour per orchestration run into `landing_zone/incoming/`, so the pipeline sees real streaming arrivals |
| Processing | Lakeflow pipeline `ecommerce-medallion-<env>` (serverless, triggered): Bronze (backfill flow + Auto Loader flow), Silver (7 quality rules, quarantine, AUTO CDC SCD1 dedup), Gold (fact, SCD2 product dimension, date dimension, marts, aggregates, freshness) |
| Orchestration | job `ecommerce-medallion-orchestration-<env>`: `apply_governance` ∥ `prepare_replay_source` → `land_next_hour` → `inject_quality_probe` → `refresh_medallion_pipeline` → `apply_access_grants` → `integration_tests` ∥ `pipeline_monitor`; hourly schedule (paused outside demos), retries, e-mail on failure |
| Consumption | Serverless SQL warehouse; AI/BI dashboard "E-Commerce Analytics Dashboard" (5 pages, individual data permissions); analyst and business-viewer groups |
| Governance | Unity Catalog: one catalog per environment, 6 groups with least privilege, row filter + column masks, Key Vault + secret scope, OIDC for CI/CD, audit logs in Log Analytics + Azure Monitor alert, lineage |
| CI/CD | GitHub (trunk-based, protected `main`), CI on every PR (lint, unit tests, `bundle validate` for 3 targets), CD: merge → staging, tag `v*.*.*` → prod (manual approval), deployed as service principal `sp-ecommerce-analytics` |

### Environments

| | dev | staging | prod |
|---|---|---|---|
| Catalog | `ecommerce_analytics_dev` | `ecommerce_analytics_staging` | `ecommerce_analytics_prod` |
| Storage container | `lakehouse-dev` | `lakehouse-staging` | `lakehouse-prod` |
| Deployed by | developer (Git folder, development mode) | GitHub Actions on merge to `main` | GitHub Actions on tag `v*.*.*` + approval |
| Runs as | developer | service principal | service principal |
| Orchestration performance mode | STANDARD (cost) | PERFORMANCE_OPTIMIZED (5-min freshness SLA) | PERFORMANCE_OPTIMIZED |
| Quality probe (bad rows, new column) | on | on | off |
| Analyst / viewer access | none | yes | yes |

## 2. Data flow

![Data flow](images/data_flow_diagram.png)

1. **Landing:** history is read in place from ADLS; the held-out day is released hour by hour.
2. **Bronze (`events_raw`):** flow 1 loads history once (batch); flow 2 is Auto Loader on
   `incoming/` with checkpoints, schema hints, `addNewColumns` and `_rescued_data`. Audit columns
   `source_file`, `source_file_size`, `created_at`, `ingestion_timestamp`.
3. **Silver:** standardise → validate (7 rules); failing rows go to `events_quarantine` with the
   failed rule names (dead-letter queue); valid rows are deduplicated by AUTO CDC on `event_id`
   into `events_cleaned`.
4. **Gold:** the validated stream feeds `fact_events` and the SCD2 product history; dimensions,
   marts and aggregates are built from the fact. Row filter and masks are attached in the
   pipeline definition.
5. **Validate:** integration checks (25 staging / 21 prod), data-quality / freshness monitor, alerts.
6. **Consume:** dashboard, SQL, lineage and audit.

## 3. Data model (Gold star schema)

![Gold ER diagram](images/data_model_gold_er.png)

Grain, keys, audit and SCD2 columns are described in [`data_model.md`](data_model.md).
