# E-Commerce Analytics Platform (Azure Databricks)

Associate Practical Assessment: an enterprise analytics platform for e-commerce behaviour data
(Kaggle, Oct–Nov 2019, 109,950,743 events), built as a Bronze → Silver → Gold lakehouse on
Azure Databricks with Unity Catalog, Lakeflow Spark Declarative Pipelines, Databricks Asset
Bundles and GitHub Actions.

![Architecture](docs/images/architecture_diagram.png)

## Highlights (measured)

| | |
|---|---|
| Source → Bronze → Silver reconciliation | exact, checked on every run (integration checks: 25 in staging, 21 in prod) |
| Freshness (new file → Gold) | **82 s** in staging (target 300 s) |
| OPTIMIZE + liquid clustering | **−57.5 %** query latency on the SQL warehouse; 94–99.8 % fewer files read |
| Security | row filter per analyst group, masked PII, least-privilege groups per environment, audit in Log Analytics |
| Deployment | every staging / prod change through pull request and CI/CD as a service principal |

## Repository structure

```
ecommerce-analytics-platform/
├── databricks.yml                 # bundle: variables, includes
├── environments/                  # dev.yml · staging.yml · prod.yml (targets)
├── resources/                     # jobs.yml · pipelines.yml · dashboards.yml
├── src/
│   ├── dlt_pipelines/streaming_pipeline.py   # Bronze, Silver, Gold (Lakeflow)
│   ├── ecommerce_analytics/       # unit-tested library: ingestion, transformations,
│   │                              # aggregations, governance, monitoring
│   ├── notebooks/                 # bronze_ingestion · silver_transformation · gold_aggregation
│   │                              # (layer reports) + job notebooks (replay, governance, grants,
│   │                              # monitor, profiling, benchmark, smoke test)
│   └── dashboards/                # AI/BI dashboard definition (.lvdash.json)
├── setup/                         # Azure storage, Unity Catalog, security policies, compute policies
├── tests/                         # unit tests (pytest) + integration tests (Databricks notebook)
├── monitoring/                    # KQL audit queries
├── docs/                          # architecture, setup guide, reports, matrices, demo script
└── .github/                       # CI (ci.yml), CD (deploy.yml), Dependabot
```

## Run it

| Environment | How |
|---|---|
| dev | Databricks Git folder → `databricks.yml` → Deployments → target `dev` → Deploy; run `[dev] ecommerce-medallion-orchestration-dev` |
| staging | open a pull request → CI → merge to `main` → GitHub Actions deploys and runs as the service principal |
| prod | tag `vX.Y.Z` on `main` → approve the `prod` environment in GitHub |

Local checks: `pip install -e ".[dev]"`, then `ruff check .` and `pytest` (Java 17 for local Spark).

## Documentation

| Document | Contents |
|---|---|
| [Architecture](docs/architecture_diagram.md) | solution architecture, data flow, data model diagrams |
| [Setup guide](docs/setup_guide.md) | step-by-step build with checks and troubleshooting |
| [Requirements & assumptions](docs/requirements_and_assumptions.md) | requirement IDs, assumptions and limitations |
| [Design decisions](docs/design_decisions.md) | why each choice was made |
| [Data model](docs/data_model.md) | star schema, keys, grain, data dictionary |
| [Dataset profile](docs/dataset_profile.md) | profiling results behind the design |
| [KPI definitions](docs/kpi_definitions.md) | business metric formulas |
| [Audit logging](docs/audit_logging.md) | audit trail, alerts, monitoring |
| Reports | [tests](docs/test_report.md) · [security](docs/security_report.md) · [performance](docs/performance_benchmark_report.md) · [deployment](docs/deployment_report.md) |
| Matrices | [traceability](docs/traceability_matrix.md) · [acceptance](docs/acceptance_matrix.md) · [readiness](docs/readiness_report.md) |
| [Demo script](docs/demo_script.md) | 20-minute live demonstration |
