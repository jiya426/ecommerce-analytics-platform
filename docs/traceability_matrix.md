# Traceability matrix

Requirement IDs from [`requirements_and_assumptions.md`](requirements_and_assumptions.md).
Evidence file names refer to `docs/evidence/`. Status: **V** verified · **I** implemented,
evidence pending · **P** planned.

| ID | Implementation | Test / measurement | Evidence | Status |
|---|---|---|---|---|
| R-UC-01 | metastore (Central US, predictive optimisation on); governance via groups | catalog and grant checks | 1.x, 4.1-05 | V (admin limitation A-SEC-01) |
| R-UC-02 | `setup/unity_catalog_setup.sql`; schema / table comments; lineage | Catalog Explorer, lineage graph | 2.x, 5.3-01, 5.3-02 | V |
| R-UC-03 | `setup/storage_setup.sql`: credential + 4 external locations | Test connection | 2.x | V |
| R-UC-04 | SP `sp-ecommerce-analytics`, OIDC, `run_as` in staging/prod | IT-12; deploys #2–#9 | 4.2-00, Actions | V |
| R-UC-05 | 3 compute policies (`setup/compute_policies/`) | policy permissions, engineer entitlements | 8-02, 8-03 | V |
| R-GIT-01 | GitHub repo + Databricks Git folder | PR history | Actions, PRs | V |
| R-GIT-02 | `databricks.yml`, `resources/*.yml` | `bundle validate` ×3 in CI | CI runs | V |
| R-GIT-03 | `environments/{dev,staging,prod}.yml` | IT-12 (isolation) | 4.1-05 | V |
| R-GIT-04 | `.github/workflows/ci.yml`, `deploy.yml` | 13 CI runs, 9 deploys | Actions | V |
| R-GIT-05 | all assets in Git; tag `v1.0.0` | release | Actions, 9-01 | V |
| R-DP-01 | `src/dlt_pipelines/streaming_pipeline.py` expectations | `test_data_quality.py`, IT-05/06 | 3.x | V |
| R-DP-02 | Auto Loader flow with checkpoints | replayed hours ingested once (IT-02, IT-04) | 6.5-02 | V |
| R-DP-03 | schema hints, `addNewColumns`, `_rescued_data` | IT-08 (probe column) | test output | V |
| R-DP-04 | quarantine table (DLQ); monitor; e-mail notifications; Azure alert | IT-06, IT-10, IT-11; monitor | 4.3-05, 7-02 | V |
| R-DP-05 | orchestration job with dependencies, retries, hourly schedule | scheduled run | 8-01 | V |
| R-DP-06 | performance-optimized orchestration (staging/prod) | `pipeline_monitor` freshness | 7-03 (82 s) | V |
| R-DL-01 | Bronze audit columns (`ingestion/bronze.py`) | IT-01 | test output | V |
| R-DL-02 | Silver rules + AUTO CDC dedup | IT-03, IT-04 | test output | V |
| R-DL-03 | Gold star schema, SCD2, marts, aggregates | IT-13–IT-19 | ER diagram | V |
| R-DL-04 | 30-day retention; OPTIMIZE; VACUUM DRY RUN | IT-07; benchmark | 5.1-01..03, 5.2-02 | V |
| R-DL-05 | table properties; PK/FK constraints | IT-24 | 5.1-05, 5.1-07 | V |
| R-DL-06 | liquid clustering + OPTIMIZE | benchmark | 5.2-01, 5.2-03 (−57.5 %) | V |
| R-DL-07 | Delta ACID; UC lineage | identical results before / after OPTIMIZE | 5.2-01, 5.3-01 | V |
| R-SEC-01 | `category_row_filter` | IT-21; analyst test | 4.2-04, 6.4-02 | V |
| R-SEC-02 | `mask_email`, `mask_user_id` | IT-22, IT-23 | 4.2-05 | V |
| R-SEC-03 | role-dependent masks (3 levels for e-mail) | analyst vs owner | 4.2-05, 6.4-03 | V |
| R-SEC-04 | diagnostic settings → Log Analytics; KQL; alert | denied access logged and alerted | 4.3-01..04b | V (e-mail delivery open) |
| R-BUS-01 | `customer_metrics`; dashboard page *Customer Journey Analysis* | IT-17 | 6.2-02 | V |
| R-BUS-02 | `product_performance`; page *Product Performance Metrics* | IT-18 | 6.2-03 | V (inventory = proxy, A-DATA-07) |
| R-BUS-03 | `agg_hourly_kpis`, `data_freshness`; page *Real-time Business Monitoring* | live refresh | 6.2-04, 6.5-02 | V |
| R-DEL-01 | PDF repository structure; 46 unit + 25 integration checks (21 in prod) | CI, runs | test report | V |
| R-DEL-02 | `docs/` | review | this folder | V |
| R-DEL-03 | `docs/demo_script.md` | rehearsal | | P |
