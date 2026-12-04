# Setup guide

How the platform was built, in the order it was built, with the scripts to re-run, the checks
that prove each step worked and the problems met on the way. Screenshots are in
`docs/evidence/` (file names start with the step number, e.g. `4.2-04_analyst-rowfilter.png`).

Never commit secrets: the service principal secret lives only in Azure Key Vault; CI/CD uses
OIDC; e-mail addresses come from GitHub variables. `.gitignore` blocks data files and local
Databricks config.

## Prerequisites

| Item | Value used |
|---|---|
| Azure subscription | Azure free account (credit-limited; Trial SKU of Databricks is not allowed for this subscription type, so the workspace is **Premium**) |
| Resource group / region | `RGDatabricks`, Central US |
| Tools | Azure portal, Databricks UI, Git, GitHub, Databricks CLI ≥ 1.27 (used by CI and the workspace) |
| Data | Kaggle `2019-Oct.csv` and `2019-Nov.csv` uploaded to `landing/source/kaggle_ecommerce_behavior/` |

## Phase 1: Azure foundation

| Step | What | How / script | Check |
|---|---|---|---|
| 1.1 | Storage account `sanvidatabricks` (ADLS Gen2, HNS, LRS, anonymous access off) and containers `landing`, `lakehouse-dev`, `lakehouse-staging`, `lakehouse-prod` | `setup/azure_storage_setup.sh` (scripted equivalent of the portal steps) | containers visible; anonymous access disabled |
| 1.2 | Key Vault `keytrial1` (RBAC model) | portal | role *Key Vault Secrets User* for AzureDatabricks, *Secrets Officer* for the operator |
| 1.3 | Databricks workspace `V4cDatabricks` (Premium, Central US) | portal | workspace opens; Unity Catalog metastore attached |
| 1.4 | Access Connector `ac-ecommerce-analytics` (system-assigned managed identity) with *Storage Blob Data Contributor* on the storage account | `setup/azure_storage_setup.sh` | role assignment present |

## Phase 2: Unity Catalog

Run the scripts in the Databricks SQL Editor as an admin. They are idempotent.

| Step | What | Script |
|---|---|---|
| 2.1 | Storage credential `cred_ecommerce_adls` (from the access connector) **before** external locations | `setup/storage_setup.sql` |
| 2.2 | External locations `el_ecommerce_landing`, `el_ecommerce_lakehouse_{dev,staging,prod}`; *Test connection* on each | `setup/storage_setup.sql` |
| 2.3 | Catalogs `ecommerce_analytics_{dev,staging,prod}` with managed location per container; schemas `bronze_layer`, `silver_layer`, `gold_layer` with descriptions | `setup/unity_catalog_setup.sql` |
| 2.4 | Managed volume `bronze_layer.landing_zone` per catalog (replay landing area) | `setup/landing_volume_setup.sql` |
| 2.5 | Governance schema per catalog, access control (groups, ownership, grants) | `setup/security_policies.sql` (Parts A and B) |

Check: `SHOW CATALOGS`, `SHOW SCHEMAS IN ecommerce_analytics_staging`, Catalog Explorer shows
descriptions; `SHOW GRANTS ON CATALOG …`.

## Phase 3: Identity and access

| Step | What |
|---|---|
| 3.1 | Service principal `sp-ecommerce-analytics` (Entra ID app, Application ID `44c20876-5ec2-4c7d-b71a-140723a4cca3`) added to Databricks; client secret stored only in Key Vault (scope `v4cscope`) |
| 3.2 | Groups: `ecom_data_owners`, `ecom_engineers`, `ecom_automation` (contains the SP), `ecom_analysts_electronics`, `ecom_analysts_appliances`, `ecom_business_viewers` |
| 3.3 | Test users in Entra ID (`analyst.electronics@…`, `analyst.appliances@…`, `business.viewer@…`) with Databricks SQL access only (no cluster creation, no admin) |
| 3.4 | Grants per environment (`setup/security_policies.sql`): owners own the catalogs; engineers build in dev and read in staging/prod; only `ecom_automation` writes to staging/prod; analysts read curated Gold; viewers read the two KPI tables. Gold table grants are re-applied by the job after every refresh (`apply_access_grants`) |
| 3.5 | Warehouse *Serverless Starter Warehouse*: *Can use* for the analyst/viewer groups and `ecom_automation`; auto stop 5 min |

Check: as `analyst.electronics` (InPrivate window): KPI tables readable, `fact_events` and Silver
denied; dashboard "Access & Security" page shows *Analyst: electronics only, PII masked*.

## Phase 4: Compute policies

Create the three policies from `setup/compute_policies/*.json` (Compute → Policies → Create).
`ecommerce-dev-interactive`: *Can use* for `ecom_engineers`; engineers do **not** have the
*Unrestricted cluster creation* entitlement. Jobs, pipelines and SQL run on serverless; the jobs
and pipelines policies govern any classic fallback. See `setup/compute_policies/README.md`.

## Phase 5: GitHub and CI/CD

| Step | What |
|---|---|
| 5.1 | Repository `jiya426/ecommerce-analytics-platform`, trunk-based: `main` + short-lived `feature/*`; ruleset *protect-main* (PR required, no force push) |
| 5.2 | Federated credentials on the SP for GitHub OIDC, subjects in the immutable-ID format: `repo:jiya426@174036694/ecommerce-analytics-platform@1474163761:pull_request`, `…:environment:staging`, `…:environment:prod` |
| 5.3 | Repository variables `DATABRICKS_HOST`, `ARM_CLIENT_ID`, `ARM_TENANT_ID`, `ALERT_EMAIL` (no secrets) |
| 5.4 | Environments: `staging` (branch `main` only), `prod` (tags `v*.*.*`, required reviewer, admin bypass off) |
| 5.5 | Workflows: `.github/workflows/ci.yml` (PR: ruff, pytest, `bundle validate` ×3) and `deploy.yml` (main → staging, tag → prod; validate, deploy, smoke test, run orchestration). Docs-only changes do not deploy |
| 5.6 | Dependabot for GitHub Actions (grouped weekly updates) |

## Phase 6: Bundle and pipeline

1. Databricks workspace → Git folder for the repository (pull only; commits are made locally).
2. Dev: open `databricks.yml` → Deployments → target `dev` → **Deploy** (source-linked).
3. Run `[dev] ecommerce-dataset-profiling-dev` (profile, see `docs/dataset_profile.md`), then
   `[dev] ecommerce-medallion-orchestration-dev`. Expected: *ALL 23 INTEGRATION CHECKS PASSED*
   (IT-12 and IT-25 run only in staging/prod).
4. Staging: open a PR → CI green → merge → GitHub Actions deploys and runs the orchestration as the
   SP. Expected: *ALL 25 INTEGRATION CHECKS PASSED*, freshness PASS.
5. Prod: tag `v1.0.0` on `main` → approve the `prod` environment in GitHub → expected *ALL 21
   INTEGRATION CHECKS PASSED* (quality probe IT-08–IT-11 disabled in prod) and 14 grants applied.

## Phase 7: Monitoring and audit

See [`audit_logging.md`](audit_logging.md): register `Microsoft.Insights`; Log Analytics workspace
`law-ecommerce-audit` (daily cap 0.1 GB, 30 days); diagnostic setting `audit-to-law` on the
Databricks workspace; KQL queries in `monitoring/audit_queries.kql`; alert rule
`uc-denied-access` with action group `ag-ecommerce-alerts`.

## Phase 8: Dashboard

Deployed by the bundle (`resources/dashboards.yml`, `src/dashboards/ecommerce_analytics.lvdash.json`);
`dataset_catalog` points each environment at its own catalog. Edit the JSON in Git, never the
deployed dashboard (the bundle blocks deploys after UI edits).

## Troubleshooting (problems met while building)

| Symptom | Cause | Fix |
|---|---|---|
| `TrialSkuNotSupportedForSubscriptionType` when creating the workspace | free-account subscription cannot use the Trial SKU | create a **Premium** workspace |
| Key Vault `ForbiddenByRbac` when creating the secret scope | Key Vault uses RBAC; Databricks had no role | assign *Key Vault Secrets User* to AzureDatabricks and *Secrets Officer* to yourself |
| `NO_SUCH_STORAGE_CREDENTIAL` | external location created before the credential | create the storage credential first |
| External location *Test connection*: "File Events Read" fails | file events need extra rights | expected: not needed (Auto Loader uses directory listing); not granted (least privilege) |
| Entra user creation: invalid UPN | the domain was typed into the name field | type only the local part (e.g. `analyst.electronics`) |
| `git push` 403 to another account | cached credentials of a different GitHub user | `git config --local credential.https://github.com.username jiya426` |
| GitHub OIDC `AADSTS700213` (no matching federated identity) | subject used names instead of immutable IDs | use subjects `repo:<owner>@<id>/<repo>@<id>:…` |
| Git folder: "couldn't find remote ref" | the folder was on a deleted feature branch | switch to `main` → Pull |
| `errorifexists is not supported` (Spark Connect) | save mode name not accepted on serverless | use `mode("error")` |
| `bundle validate` warning about permissions | production targets need explicit managers | add `CAN_MANAGE` for the SP and `admins` |
| `CROSS_CATALOG_SCHEMA_REFERENCE_NOT_SUPPORTED` in `apply_governance` | `SHOW USER FUNCTIONS IN catalog.schema` not supported | list functions from `information_schema.routines` |
| `INSUFFICIENT_PERMISSIONS … system.access` / cannot grant on `system` | needs a metastore admin; the account console rejects personal Microsoft accounts | audit via diagnostic settings → Log Analytics (assumption A-SEC-01) |
| "Please register the subscription with Microsoft.Insights" | resource provider not registered | Subscription → Resource providers → register `Microsoft.Insights` |
| Alert fired but no e-mail | action-group e-mail receiver still *Pending* verification | resend verification and confirm (open item) |
| Freshness 459 s (target 300 s) | standard serverless mode waits 4–6 min for compute | orchestration `performance_target` PERFORMANCE_OPTIMIZED in staging/prod → 82 s |
| Benchmark only −16.2 % | baseline already compacted (103 files), small data, fixed per-query overhead | representative small-file baseline on full Silver; report files read and warehouse latency |
| Dashboard deploy: "modified remotely" | the deployed dashboard was edited in the UI | change the JSON in Git; recreate the dev copy (delete it, or new resource key) |
| Deploy: "failed to read serialized dashboard" | the `.lvdash.json` in the Git folder was trashed (it looks like a dashboard) | discard the deletion in the Git folder |
| Analyst sees "Insufficient privileges" on every widget | the **dev** dashboard was opened (analysts have no dev access) | open the `(staging)` / `(prod)` dashboard |
| Analysts lose access after a pipeline schema change | table-level grants are dropped when a table is rebuilt | `apply_access_grants` task re-applies them after every refresh; IT-25 checks them |
