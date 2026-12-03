# Requirements and assumptions

## 1. Requirements

Source: *Associate Practical Assessment* (Azure Databricks, 7 days). IDs are used in
[`traceability_matrix.md`](traceability_matrix.md), which maps every requirement to code and evidence.

### Functional requirements

| ID | Requirement (PDF) |
|---|---|
| R-UC-01 | Unity Catalog metastore configured and governed |
| R-UC-02 | 3-tier namespace: catalog → schema → tables/views, discoverable, with descriptions and lineage |
| R-UC-03 | External locations and storage credentials for ADLS Gen2 |
| R-UC-04 | Azure service principal with appropriate (minimal) permissions, used for job execution |
| R-UC-05 | Compute policies that enforce resource constraints |
| R-GIT-01 | Git integration (GitHub) with the Databricks workspace |
| R-GIT-02 | Databricks Asset Bundles for deployment automation |
| R-GIT-03 | Environment-specific configuration: dev, staging, prod, isolated |
| R-GIT-04 | CI/CD pipeline that validates and deploys automatically |
| R-GIT-05 | Notebooks, jobs and pipelines version-controlled (commit messages, tags) |
| R-DP-01 | Delta Live Tables (Lakeflow) with data quality constraints |
| R-DP-02 | Structured streaming with checkpointing (fault tolerance) |
| R-DP-03 | Schema evolution and type inference without pipeline failures |
| R-DP-04 | Error handling with dead-letter queues and alerting |
| R-DP-05 | Job scheduling and orchestration |
| R-DP-06 | Data freshness within 5 minutes |
| R-DL-01 | Bronze: raw CSV with audit columns `created_at`, `source_file`, `ingestion_timestamp` |
| R-DL-02 | Silver: cleaned, deduplicated, business rules applied |
| R-DL-03 | Gold: aggregated business metrics and dimensional model |
| R-DL-04 | Delta features: time travel (30+ days), VACUUM, OPTIMIZE |
| R-DL-05 | Table properties and constraints |
| R-DL-06 | Optimisation reduces query latency by 40 %+ |
| R-DL-07 | ACID maintained; lineage traceable in Unity Catalog |
| R-SEC-01 | Row-level security by user attributes |
| R-SEC-02 | Column-level security for PII |
| R-SEC-03 | Dynamic data masking for different roles |
| R-SEC-04 | Audit logging of data access (100 % of events), monitoring and alerting |
| R-BUS-01 | Customer journey analysis (first visit → purchase) |
| R-BUS-02 | Product performance metrics (revenue, conversion, inventory insights) |
| R-BUS-03 | Real-time dashboards (live monitoring of key metrics) |
| R-DEL-01 | Repository structure as specified; tests passing with evidence |
| R-DEL-02 | Documentation with architecture diagrams; performance benchmarks documented |
| R-DEL-03 | 20-minute live demonstration |

### Non-functional requirements (added)

| ID | Requirement | Why |
|---|---|---|
| NFR-01 | Stay within the Azure free credit; no paid upgrade | assessment constraint |
| NFR-02 | No secrets in code, chat or screenshots | security |
| NFR-03 | Staging and prod changed only through Git and CI/CD, never by hand | reproducibility, audit |
| NFR-04 | Every claim backed by a test or a measurement | honest evidence |

## 2. Assumptions and limitations

| ID | Assumption / limitation | Impact and mitigation |
|---|---|---|
| A-ENV-01 | One trial workspace; dev, staging and prod are separate **catalogs**, storage containers and identities, not separate workspaces | agreed with the trainer; isolation enforced by Unity Catalog grants and the service principal (IT-12 proves the SP cannot read dev) |
| A-ENV-02 | Workspace SKU is **Premium**: the free-account subscription rejects the Trial SKU | needed anyway for Unity Catalog security features |
| A-ENV-03 | 4-vCPU regional quota | serverless compute for jobs, pipelines and SQL; classic compute limited to single-node policies |
| A-DATA-01 | Dataset: Kaggle Oct + Nov 2019 = 109,950,743 events (the PDF's "67M+" is the November file alone) | profiled in `dataset_profile.md` |
| A-DATA-02 | "Real-time" is simulated: the last day (2019-11-30) is replayed one hour per run | Auto Loader sees genuine new files; freshness measured per file |
| A-DATA-03 | 32.2 % of events have no category and 13.9 % no brand: kept as `unknown` and flagged, not dropped | revenue stays complete; analysts' row filter shows only their named category |
| A-DATA-04 | Duplicate = same event_time, event_type, product_id, user_id, user_session (130,750 rows) | AUTO CDC on `event_id` (hash of that key) |
| A-DATA-05 | Zero-price events (256,761) are kept and flagged; revenue uses `is_revenue_eligible` | no silent loss of events |
| A-DATA-06 | The source has no PII; a synthetic e-mail (`user_<id>@example.invalid`) demonstrates masking | agreed with the trainer |
| A-DATA-07 | No stock data: "inventory insights" use sales velocity and a cart-abandonment proxy | stated on the dashboard and in Gold table comments |
| A-DATA-08 | All timestamps are UTC | pipeline sets `spark.sql.session.timeZone = UTC` |
| A-SEC-01 | `system.access` / `system.billing` cannot be read: granting needs a metastore admin, which requires the account console; it rejects personal Microsoft accounts and a new Global Administrator is no longer auto-promoted | audit through diagnostic settings → Log Analytics (same audit stream); cost through Azure Cost Management |
| A-SEC-02 | Azure Monitor alert e-mail not yet delivered: the action-group receiver is pending verification | the alert fires and triggers the action group (evidence); verification is an open item |
| A-SEC-03 | Table-level grants on pipeline tables are re-applied after each refresh | `apply_access_grants` task; IT-25 |
| A-OPS-01 | Tables are owned and changed only by the pipeline (no manual DDL on pipeline tables) | constraints, masks and filters are declared in the pipeline code |
| A-OPS-02 | Job and dashboard schedules are paused outside demos (cost); one scheduled run is kept as evidence | schedules are defined in the bundle and enabled for demos |
| A-OPS-03 | Performance-optimized serverless only for the staging/prod orchestration | freshness SLA where someone waits; dev and other jobs use standard mode |
| A-OPS-04 | GitHub does not let authors approve their own PRs: PRs carry self-review comments; the prod environment approval is the real gate | approval shown in the release |
| A-MOD-01 | One foreign key is declared (`agg_daily_kpis.date_key → dim_date`); fact relationships are logical | Unity Catalog constraints are informational; integration tests enforce referential integrity |
| A-MOD-02 | `fact_events` has no declared primary key; uniqueness of `event_id` is enforced by AUTO CDC and IT-13 | redeclaring its schema would force a full refresh of ~108M rows |
| A-PERF-01 | The 40 % benchmark uses a dedicated copy of Silver in dev with a representative unmaintained (small-file) baseline | method and all attempts in `performance_benchmark_report.md` |
