# Design decisions

Why the platform is built the way it is, with the alternatives considered. Data-driven decisions
D1–D12 (types, deduplication key, unknown values, SCD2 scope, …) are in
[`dataset_profile.md`](dataset_profile.md); this document covers the platform decisions.

## Platform and governance

| # | Decision | Why | Alternatives considered |
|---|---|---|---|
| P-01 | **One catalog per environment** (`ecommerce_analytics_dev/_staging/_prod`), each with its own ADLS container | isolation by Unity Catalog grants and storage inside one trial workspace; same code, different catalog via bundle variables | separate workspaces (not possible on the trial; agreed with the trainer) |
| P-02 | **Groups, not people, hold privileges**; catalogs owned by `ecom_data_owners` | access follows roles; people can change without re-granting objects | grants to individual users |
| P-03 | **Service principal runs staging/prod**, authenticated by **GitHub OIDC** | no long-lived secret in GitHub; deployments are attributable and repeatable | personal access token in a GitHub secret |
| P-04 | **Least privilege per environment**: engineers build in dev and read in staging/prod; only `ecom_automation` writes to staging/prod; analysts read curated Gold; viewers read KPIs only | limits blast radius; matches who needs what | broad schema grants |
| P-05 | **Managed identity** (Access Connector) for storage, no account keys | keys are long-lived secrets; identity access is auditable | storage account keys / SAS |
| P-06 | **Serverless first** (jobs, pipeline, SQL); compute policies for classic compute | 4-vCPU quota, no cluster management, pay per use | classic clusters for everything |

## Pipeline

| # | Decision | Why | Alternatives considered |
|---|---|---|---|
| D-01 | **Lakeflow Spark Declarative Pipelines** (DLT) for Bronze → Gold | declarative dependencies, expectations, AUTO CDC, managed checkpoints and maintenance, lineage | hand-written Structured Streaming + MERGE notebooks |
| D-02 | **Two flows into one Bronze table**: one-time batch backfill + Auto Loader stream | 60 days of history load once; only new files stream afterwards, with exactly-once checkpoints | streaming everything from the start (slower first load) |
| D-03 | **Replay harness**: hold out 2019-11-30 and release it hour by hour | makes "streaming" and "freshness" measurable with real files | inventing synthetic events |
| D-04 | **Schema hints + `addNewColumns` + `_rescued_data`** in Bronze | new columns are added without failing; malformed values are kept, not lost | strict schema (fails on change) |
| D-05 | **Warn-only expectations in Bronze, drop-and-quarantine in Silver** | Bronze is the raw record; Silver must be trustworthy; rejected rows stay visible with their failed rules (dead-letter queue) | dropping bad rows silently |
| D-06 | **AUTO CDC SCD Type 1 on `event_id`** for dedup in Silver and the fact | idempotent: replays and duplicates collapse; deterministic sequencing | `dropDuplicates` (state grows, not idempotent across runs) |
| D-07 | **Fact fed from the validated stream**, not by re-reading Silver | one pass over the data; Silver and fact always consistent (IT-13) | Silver → fact second read |
| D-08 | **Star schema + SCD2 product dimension + marts and aggregates** | business-friendly model; history-correct categories; small tables for fast dashboards | one wide table |
| D-09 | **Unit-tested library** (`src/ecommerce_analytics`) imported by the pipeline and notebooks | logic tested in CI without a cluster; one implementation reused everywhere | logic inside notebooks |
| D-10 | **Layer notebooks are read-only reports** | the pipeline is the single place that writes; notebooks explain and check each layer | duplicate processing in notebooks |

## Security

| # | Decision | Why | Alternatives considered |
|---|---|---|---|
| S-01 | **Row filter and column masks declared in the pipeline**; functions created by a job task from unit-tested code | a refresh can never drop them; policies are reviewed in pull requests | manual `ALTER TABLE` (lost on rebuild) |
| S-02 | **Analyst-to-category mapping in code** | every access change has a PR and deployment history | mapping table edited by hand |
| S-03 | **Salted, stable pseudonym** for `user_id`; partial / full masking for e-mail by role | analysts can still count and join without seeing real IDs | nulling or random values (break joins) |
| S-04 | **Analysts get curated Gold tables only** (not the event-level fact) | raw user IDs in the fact would undo the masking | schema-wide SELECT |
| S-05 | **Grants as code**: re-applied after every refresh, verified by IT-25 | table grants are lost when a table is rebuilt; prod tables only exist after the first run | one-off manual grants |
| S-06 | **Audit via Log Analytics** + Azure Monitor alert | system tables unavailable (A-SEC-01); central, tamper-resistant, alerting built in | `system.access.audit` |
| S-07 | **Dashboard with individual data permissions** | each viewer's own Unity Catalog rights apply; embedded credentials would bypass RLS/masking | embedded (publisher) credentials |

## Delta and performance

| # | Decision | Why | Alternatives considered |
|---|---|---|---|
| L-01 | **30-day log and deleted-file retention** on all pipeline tables | meets "time travel 30+ days"; VACUUM cannot remove files still needed | defaults (7 days) |
| L-02 | **Liquid clustering on (`event_date`, `product_id`)** + `OPTIMIZE FULL`, proven on a benchmark copy | date and product are the dominant filters; 94–99.8 % fewer files read | partitioning by date (small-file risk, rigid) |
| L-03 | **Informational PK/FK constraints**; one declared FK where build order is guaranteed | documents grain for BI and Genie; referential integrity enforced by tests | FK on every relationship (could fail on a fresh catalog) |
| L-04 | **Performance-optimized serverless only for the staging/prod orchestration** | standard mode waits 4–6 min to start (freshness 459 s); optimized gives 82 s; other jobs stay on standard to save credit | performance-optimized everywhere (higher cost) |

## Delivery

| # | Decision | Why | Alternatives considered |
|---|---|---|---|
| G-01 | **Trunk-based development** (`main` + short-lived `feature/*`), tags for releases | small reviewable changes; one source of truth; environments differ by configuration, not branches | dev/staging/prod branches (drift, merge pain) |
| G-02 | **Everything in the bundle**: pipeline, jobs, dashboard, schedules, permissions | dev, staging and prod are reproducible from Git | creating assets in the UI |
| G-03 | **No manual changes in staging/prod**; the bundle blocks deploys after UI edits | audit trail and repeatability | hot fixes in the UI |
| G-04 | **Docs-only changes do not deploy** | saves compute credit | deploy on every push |
| G-05 | **Schedules paused outside demos** | cost control on a credit-limited subscription; scheduling is proven with a scheduled run | always-on schedules |
