# Databricks notebook source
# MAGIC %md
# MAGIC # Pipeline monitor: data quality and freshness alerting
# MAGIC Runs after every pipeline refresh in the orchestration job.
# MAGIC
# MAGIC | Check | Fails the task when | Why |
# MAGIC |---|---|---|
# MAGIC | `quarantine_rate` | more than 1% of the rows ingested in the latest window were quarantined | upstream data problem (dead-letter queue filling up) |
# MAGIC | `freshness` | latest streaming arrival took more than 5 minutes to reach Gold (WARN unless `fail_on_freshness=true`) | real-time dashboard SLA |
# MAGIC
# MAGIC A failed check fails this task, so the job's `on_failure` e-mail notification is sent.
# MAGIC Every result is appended to `<catalog>.governance.pipeline_monitoring_log`
# MAGIC (history for the monitoring dashboard). Probe rows from the integration tests are excluded.

# COMMAND ----------

import os
import sys
from dataclasses import asdict

sys.path.insert(0, os.path.abspath(os.path.join(os.getcwd(), "..")))

from pyspark.sql import functions as F  # noqa: E402

from ecommerce_analytics.governance.security import validate_catalog  # noqa: E402
from ecommerce_analytics.monitoring import checks  # noqa: E402

for name, default in [("catalog", ""), ("run_id", ""), ("fail_on_freshness", "false")]:
    dbutils.widgets.text(name, default)

catalog = validate_catalog(dbutils.widgets.get("catalog").strip())
run_id = dbutils.widgets.get("run_id").strip()
fail_on_freshness = dbutils.widgets.get("fail_on_freshness").strip().lower() == "true"

NOT_PROBE = ~F.coalesce(
    F.col("user_session").startswith(checks.PROBE_SESSION_PREFIX), F.lit(False)
)
WINDOW = F.expr("INTERVAL 2 HOURS")

# COMMAND ----------

bronze = spark.table(f"{catalog}.bronze_layer.events_raw").where(NOT_PROBE)
quarantine = spark.table(f"{catalog}.silver_layer.events_quarantine").where(NOT_PROBE)

latest_ingestion = bronze.agg(F.max("ingestion_timestamp")).first()[0]
if latest_ingestion is None:
    ingested = quarantined = 0
else:
    window_start = F.lit(latest_ingestion) - WINDOW
    ingested = bronze.where(F.col("ingestion_timestamp") >= window_start).count()
    quarantined = quarantine.where(F.col("bronze_ingestion_timestamp") >= window_start).count()

latest_arrival = (
    spark.table(f"{catalog}.gold_layer.data_freshness")
    .where("is_streaming_arrival")
    .orderBy(F.col("file_created_at").desc())
    .select("latency_to_gold_seconds")
    .first()
)

results = [
    checks.quarantine_rate_check(quarantined, ingested),
    checks.freshness_check(
        latest_arrival[0] if latest_arrival else None, fail_on_breach=fail_on_freshness
    ),
]
for r in results:
    print(f"{r.status:4}  {r.check}: {r.detail}")

# COMMAND ----------

log = spark.createDataFrame(
    [asdict(r) for r in results],
    "check string, status string, value double, threshold double, detail string",
).select(
    F.current_timestamp().alias("checked_at"),
    F.lit(run_id).alias("job_run_id"),
    "*",
)
log.write.mode("append").saveAsTable(f"{catalog}.governance.pipeline_monitoring_log")
display(log)

failed = checks.failed(results)
if failed:
    raise RuntimeError(f"Monitoring checks failed: {failed}")
print("ALL MONITORING CHECKS PASSED")
