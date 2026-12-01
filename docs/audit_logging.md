# Audit logging, monitoring and alerting

PDF Domain 5 asks for *"audit logging for data access patterns"* with the success
criterion *"Audit logs capture 100% of data access events"*; the Excellent level asks
for a *"comprehensive audit trail with monitoring and alerting"*.

## Design

| Layer | What | Where |
|---|---|---|
| Audit trail | Every Unity Catalog request (allowed and denied), workspace, jobs, SQL, secrets and pipeline events | Azure Databricks **diagnostic setting** `audit-to-law` → Log Analytics workspace `law-ecommerce-audit` (resource-specific tables, e.g. `DatabricksUnityCatalog`) |
| Audit queries | Access patterns, denied attempts, PII access, permission changes, people vs service principal | [`monitoring/audit_queries.kql`](../monitoring/audit_queries.kql) |
| Security alert | E-mail when any access is denied (403) | Azure Monitor log search alert `uc-denied-access` → action group `ag-ecommerce-alerts` |
| Pipeline alerts | E-mail on any job or pipeline failure | `email_notifications` (jobs) and `notifications` (pipeline) in the bundle, address from `var.alert_email` |
| Data quality / freshness monitor | Fails (and e-mails) when > 1% of new rows are quarantined; warns when new data takes > 5 min to reach Gold | `pipeline_monitor` task in the orchestration job; history in `<catalog>.governance.pipeline_monitoring_log` |

### Why Azure Monitor and not `system.access.audit`

Both are the same Databricks audit stream. Reading the `system` catalog requires a
**metastore admin** grant, which can only be made from the Databricks **account
console**. The account console does not accept personal Microsoft accounts (the
subscription owner for this assessment), and a new Entra Global Administrator is no
longer auto-promoted once an account admin exists (recorded as assumption A-SEC-01).

Routing the audit logs to Log Analytics is the standard enterprise pattern anyway:

* **Central**: one place for Databricks, storage and Key Vault logs (ready for Sentinel).
* **Tamper-resistant**: logs leave the workspace, so Databricks users cannot alter them.
* **Alerting built in**: Azure Monitor alert rules and action groups.
* **Cost-capped**: daily ingestion cap 0.1 GB, 30-day retention (included).

## Setup (one-time, Azure portal, subscription owner)

1. Register resource provider `Microsoft.Insights` (Subscription → Resource providers).
2. Create Log Analytics workspace `law-ecommerce-audit` (Central US, same resource group);
   Usage and estimated costs → daily cap **0.1 GB/day**, retention **30 days**.
3. Databricks workspace resource → Diagnostic settings → `audit-to-law`: categories
   Unity Catalog, Accounts, Jobs, Workspace, Databricks SQL, Secrets, Delta Pipelines →
   Send to Log Analytics workspace (resource specific).
4. Alert: law-ecommerce-audit → Alerts → Create alert rule → Custom log search with
   query 2 from `monitoring/audit_queries.kql` (last 15 minutes), condition
   *number of results > 0*, evaluated every 15 minutes → action group
   `ag-ecommerce-alerts` (e-mail) → name `uc-denied-access`, severity 2.

## Verification (evidence)

| Test | Expected | Evidence |
|---|---|---|
| Analyst reads `customer_metrics` | allowed (200, `generateTemporaryTableCredential`), values masked | `4.3-02_law-audit-analyst-events.png`, `4.2-05_analyst-masked-pii.png` |
| Analyst reads `fact_events` | denied (403 `PERMISSION_DENIED`, `getTable`) and logged with identity, time, object | `4.3-02_law-audit-analyst-events.png` |
| Denied access raises an alert | alert `uc-denied-access` fired and triggered action group `ag-ecommerce-alerts` | `4.3-04_denied-access-alert-fired.png`, `4.3-04b_alert-action-group-triggered.png` |
| Pipeline monitor | `ALL MONITORING CHECKS PASSED`, rows in `pipeline_monitoring_log` | `4.3-05_pipeline-monitor.png` |

Latency: diagnostic logs arrive about 15-30 minutes after the event, so the denied-access
alert fires within roughly 30-45 minutes. This is acceptable for security review; a
real-time block is already enforced by Unity Catalog itself (the access is denied).

Known limitation (open): the action group's e-mail receiver stays *Pending* until the
recipient clicks the Azure verification e-mail; that e-mail had not arrived at the time of
testing, so alert e-mails were not delivered although the alert fired and the action group
was triggered. Fix: resend verification from the action group and confirm, then use
*Test action group*. The rule is disabled outside demos to save credit.
