# Demo script (20 minutes)

Preparation (before the session): open tabs for GitHub (repo, Actions, PRs), Azure portal
(resource group, Log Analytics), Databricks (Catalog, Jobs & Pipelines, dashboard), and an
InPrivate window signed in as `analyst.electronics`. Start the **dev orchestration run at minute 0**
so new data is ready for the live refresh at minute 15.

| Time | Domain | Show | Say (key points) |
|---|---|---|---|
| 0–2 | Intro | architecture diagram | goal, dataset (110M events), medallion, 3 environments, everything deployed from Git |
| 2–5 | 1 · Admin & UC | Azure RG, storage containers, access connector; Catalog Explorer (3 catalogs, schemas, comments), external locations, compute policies | managed identity, no keys; one catalog per environment; policies limit clusters; SP with least privilege |
| 5–9 | 2 · Git & DABs | repo structure, `databricks.yml` + targets; a merged PR with CI checks; Actions history; Deploy #9; prod environment approval | trunk-based; CI validates 3 targets; CD runs as the SP via OIDC; prod only by tag + approval; UI drift is blocked |
| 9–12 | 3 · Pipeline | pipeline graph; orchestration DAG; quarantine table; integration-test output (25/25); monitor (82 s) | 2 flows into Bronze, Auto Loader checkpoints, schema evolution probe, DLQ, AUTO CDC dedup, freshness fix |
| 12–15 | 4 · Delta & model | ER diagram; Catalog constraints (PK/FK); time travel query; benchmark results; lineage graph | star schema + SCD2 + SK; 30-day time travel; OPTIMIZE −57.5 %, honest about attempt 1 |
| 15–18 | 5 · Security + business | dashboard: owner window vs analyst window (Access & Security, Product Performance); KQL audit query with 403; alert | RLS per group, masks by role, dashboard uses viewer's rights; audit + alert |
| 18–19 | Live data | dev dashboard → Refresh: new replay hour on Real-time page, totals increased | new file → Gold in minutes; dashboard reads Gold |
| 19–20 | Close | readiness report, open items | what is verified, what is a documented limitation |

## Likely questions

| Question | Answer |
|---|---|
| Why not separate workspaces? | trial limitation; isolation by catalog, container and identity, proven by IT-12 (agreed with the trainer) |
| Why DLT instead of notebooks? | declarative dependencies, expectations, AUTO CDC, managed checkpoints and maintenance, lineage |
| How do you avoid duplicates on replay? | AUTO CDC on `event_id` (hash of the event key), checked by IT-04 / IT-13 |
| Why SCD2 for products? | 299 products changed category/brand; facts must keep the category valid at event time |
| Why only one declared FK? | UC constraints are informational; declared where build order is guaranteed; tests enforce the rest |
| Why are system tables not used for audit? | need a metastore admin via the account console, which rejects personal accounts; same audit stream in Log Analytics |
| Could an analyst bypass masking? | no table with raw user IDs is granted; masks are in the pipeline schema; dashboard uses the viewer's rights |
| How is the 40 % proven? | same table, same queries, before / after, results identical; files read −94–99.8 %, latency −57.5 % on the warehouse |
| What does performance-optimized cost? | more DBUs; used only where a freshness SLA exists (staging / prod orchestration) |
