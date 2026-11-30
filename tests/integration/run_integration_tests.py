# Databricks notebook source
# MAGIC %md
# MAGIC # Integration tests: medallion pipeline on real Unity Catalog tables
# MAGIC Runs after the pipeline refresh in the orchestration job. Every check prints
# MAGIC PASS or FAIL; the notebook (and therefore the job and the CD workflow) fails
# MAGIC if any check fails.
# MAGIC
# MAGIC | ID | Check |
# MAGIC |---|---|
# MAGIC | IT-01 | Bronze audit columns populated on every row |
# MAGIC | IT-02 | Source-to-Bronze reconciliation (Bronze + pending replay = source rows) |
# MAGIC | IT-03 | Bronze-to-Silver reconciliation (distinct events = Silver + quarantined) |
# MAGIC | IT-04 | Silver has no duplicate event_id |
# MAGIC | IT-05 | Silver required columns are never null |
# MAGIC | IT-06 | Every quarantined row lists at least one failed rule |
# MAGIC | IT-07 | 30-day time travel retention on Bronze, Silver and quarantine |
# MAGIC | IT-08 | Schema evolution: probe column added to Bronze without pipeline failure |
# MAGIC | IT-09 | All probe rows ingested into Bronze |
# MAGIC | IT-10 | Each probe row quarantined with exactly the expected rules |
# MAGIC | IT-11 | No probe row ever reached Silver |
# MAGIC | IT-12 | Unity Catalog isolation: running identity is denied on the dev catalog |

# COMMAND ----------

import os
import re
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.getcwd(), "..", "..", "src")))

from pyspark.sql import functions as F  # noqa: E402

from ecommerce_analytics.transformations.silver import EVENT_KEY_COLUMNS, event_id  # noqa: E402

for name, default in [
    ("catalog", ""),
    ("volume_root", ""),
    ("expected_source_rows", "0"),
    ("probe_enabled", "false"),
    ("expect_dev_access_denied", "false"),
    ("run_id", ""),
]:
    dbutils.widgets.text(name, default)

catalog = dbutils.widgets.get("catalog").strip()
volume_root = dbutils.widgets.get("volume_root").strip().rstrip("/")
expected_source_rows = int(dbutils.widgets.get("expected_source_rows"))
probe_enabled = dbutils.widgets.get("probe_enabled").strip().lower() == "true"
expect_dev_denied = dbutils.widgets.get("expect_dev_access_denied").strip().lower() == "true"
run_id = dbutils.widgets.get("run_id").strip()

if not re.fullmatch(r"ecommerce_analytics_(dev|staging|prod)", catalog):
    raise ValueError(f"Unexpected catalog: {catalog!r}")

BRONZE = f"{catalog}.bronze_layer.events_raw"
SILVER = f"{catalog}.silver_layer.events_cleaned"
QUARANTINE = f"{catalog}.silver_layer.events_quarantine"
IS_PROBE = F.coalesce(F.col("user_session").startswith("it-probe-"), F.lit(False))

identity = spark.sql("SELECT current_user()").first()[0]
print(f"Running as {identity} against {catalog}")

results = []


def check(test_id, description, passed, detail):
    results.append((test_id, description, "PASS" if passed else "FAIL", str(detail)))
    print(f"{'PASS' if passed else 'FAIL'}  {test_id}  {description}: {detail}")


def path_exists(path):
    try:
        dbutils.fs.ls(path)
        return True
    except Exception as error:
        if "FileNotFoundException" in str(error) or "does not exist" in str(error):
            return False
        raise


# COMMAND ----------

bronze = spark.table(BRONZE)
silver = spark.table(SILVER)
quarantine = spark.table(QUARANTINE)

audit = (
    bronze.agg(
        *[
            F.count_if(F.col(c).isNull()).alias(c)
            for c in ("source_file", "created_at", "ingestion_timestamp")
        ]
    )
    .first()
    .asDict()
)
check("IT-01", "Bronze audit columns populated", all(v == 0 for v in audit.values()), audit)

bronze_source_rows = bronze.where(~IS_PROBE).count()
pending_rows = 0
pending_dir = f"{volume_root}/pending"
if path_exists(pending_dir) and any(
    d.name.startswith("replay_hour=") for d in dbutils.fs.ls(pending_dir)
):
    pending_rows = spark.read.format("csv").option("header", "true").load(pending_dir).count()
check(
    "IT-02",
    "Source-to-Bronze reconciliation",
    bronze_source_rows + pending_rows == expected_source_rows,
    f"bronze={bronze_source_rows:,} + pending={pending_rows:,} "
    f"= {bronze_source_rows + pending_rows:,} (expected {expected_source_rows:,})",
)

# COMMAND ----------

bronze_distinct = (
    bronze.where(~IS_PROBE)
    .select(event_id(*EVENT_KEY_COLUMNS).alias("event_id"))
    .distinct()
    .count()
)
silver_rows = silver.count()
quarantined_distinct = quarantine.where(~IS_PROBE).select("event_id").distinct().count()
check(
    "IT-03",
    "Bronze-to-Silver reconciliation",
    bronze_distinct == silver_rows + quarantined_distinct,
    f"distinct bronze events={bronze_distinct:,}, silver={silver_rows:,}, "
    f"quarantined={quarantined_distinct:,}",
)

duplicate_ids = silver_rows - silver.select("event_id").distinct().count()
check(
    "IT-04", "Silver has no duplicate event_id", duplicate_ids == 0, f"duplicates={duplicate_ids}"
)

required = ("event_id", "event_ts", "event_type", "product_id", "category_id", "price", "user_id")
null_required = silver.where(" OR ".join(f"{c} IS NULL" for c in required)).count()
check("IT-05", "Silver required columns never null", null_required == 0, f"rows={null_required}")

no_reason = quarantine.where(F.size("dq_failed_rules") == 0).count()
check(
    "IT-06",
    "Quarantined rows list a failed rule",
    no_reason == 0,
    f"rows without reason={no_reason}",
)

retention_ok = {}
for table in (BRONZE, SILVER, QUARANTINE):
    props = {r.key: r.value for r in spark.sql(f"SHOW TBLPROPERTIES {table}").collect()}
    retention_ok[table.split(".", 1)[1]] = (
        props.get("delta.logRetentionDuration") == "interval 30 days"
        and props.get("delta.deletedFileRetentionDuration") == "interval 30 days"
    )
check("IT-07", "30-day time travel retention", all(retention_ok.values()), retention_ok)

# COMMAND ----------

if probe_enabled:
    check(
        "IT-08",
        "Schema evolution: new column added to Bronze",
        "promo_code" in bronze.columns,
        f"promo_code in Bronze columns: {'promo_code' in bronze.columns}",
    )

    this_run = F.col("user_session").startswith(f"it-probe-{run_id}-")
    probe_bronze = bronze.where(this_run).count()
    check("IT-09", "Probe rows ingested into Bronze", probe_bronze == 4, f"rows={probe_bronze}")

    expected_rules = {
        "rescued_price": ["no_rescued_data", "valid_price"],
        "bad_time": ["valid_event_time"],
        "bad_type": ["valid_event_type"],
        "negative_price": ["valid_price"],
    }
    actual_rules = {
        r.user_session.rsplit("-", 1)[1]: sorted(r.dq_failed_rules)
        for r in quarantine.where(this_run).select("user_session", "dq_failed_rules").collect()
    }
    check(
        "IT-10",
        "Probe rows quarantined with expected rules",
        actual_rules == expected_rules,
        actual_rules,
    )

    probe_in_silver = silver.where(IS_PROBE).count()
    check("IT-11", "No probe row in Silver", probe_in_silver == 0, f"rows={probe_in_silver}")
else:
    print("SKIP  IT-08..IT-11 (quality probe disabled in this environment)")

# COMMAND ----------

if expect_dev_denied:
    try:
        spark.sql("SHOW SCHEMAS IN ecommerce_analytics_dev").collect()
        check("IT-12", "Denied on dev catalog", False, "dev catalog was readable")
    except Exception as error:
        message = str(error)
        denied = any(
            marker in message
            for marker in ("PERMISSION_DENIED", "INSUFFICIENT_PERMISSIONS", "NO_SUCH_CATALOG")
        )
        check("IT-12", "Denied on dev catalog", denied, message.splitlines()[0][:200])
else:
    print("SKIP  IT-12 (identity is expected to have dev access in this environment)")

# COMMAND ----------

summary = spark.createDataFrame(
    results, "test_id string, description string, result string, detail string"
)
display(summary)

failed = [r[0] for r in results if r[2] == "FAIL"]
if failed:
    raise AssertionError(f"Integration tests failed: {failed}")
print(f"ALL {len(results)} INTEGRATION CHECKS PASSED")
