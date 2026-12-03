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
# MAGIC | IT-13 | Gold fact has exactly one row per Silver event |
# MAGIC | IT-14 | Every fact date_key exists in dim_date |
# MAGIC | IT-15 | dim_product (SCD2) has exactly one current version per product |
# MAGIC | IT-16 | Every fact product_id exists in dim_product |
# MAGIC | IT-17 | customer_metrics: one row per user, revenue reconciles to the fact |
# MAGIC | IT-18 | product_performance: purchases and revenue reconcile to the fact |
# MAGIC | IT-19 | agg_daily_kpis: events reconcile to the fact |
# MAGIC | IT-20 | customer email is synthetic only (example.invalid) |
# MAGIC | IT-21 | Row filter attached to product_performance (category_level1) |
# MAGIC | IT-22 | Column masks attached to customer_metrics user_id and email |
# MAGIC | IT-23 | Running identity (owner/automation) sees real, unmasked user_ids |
# MAGIC | IT-24 | Gold PK/FK declared; keys unique, not null; FK values exist |
# MAGIC | IT-25 | Analyst / viewer SELECT grants present on curated Gold tables (staging/prod) |

# COMMAND ----------

import os
import re
import sys
from functools import reduce

sys.path.insert(0, os.path.abspath(os.path.join(os.getcwd(), "..", "..", "src")))

from pyspark.sql import functions as F  # noqa: E402

from ecommerce_analytics.aggregations.star_schema import FOREIGN_KEYS, PRIMARY_KEYS  # noqa: E402
from ecommerce_analytics.governance import security  # noqa: E402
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
GOLD = f"{catalog}.gold_layer"
FACT = f"{GOLD}.fact_events"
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
for table in (BRONZE, SILVER, QUARANTINE, FACT):
    props = {r.key: r.value for r in spark.sql(f"SHOW TBLPROPERTIES {table}").collect()}
    retention_ok[table.split(".", 1)[1]] = (
        props.get("delta.logRetentionDuration") == "interval 30 days"
        and props.get("delta.deletedFileRetentionDuration") == "interval 30 days"
    )
check("IT-07", "30-day retention incl. Gold fact", all(retention_ok.values()), retention_ok)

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

fact = spark.table(FACT)
dim_date = spark.table(f"{GOLD}.dim_date")
dim_product = spark.table(f"{GOLD}.dim_product")
customers = spark.table(f"{GOLD}.customer_metrics")
products = spark.table(f"{GOLD}.product_performance")
daily = spark.table(f"{GOLD}.agg_daily_kpis")

fact_rows = fact.count()
fact_duplicates = fact_rows - fact.select("event_id").distinct().count()
check(
    "IT-13",
    "Gold fact = Silver events, no duplicates",
    fact_rows == silver_rows and fact_duplicates == 0,
    f"fact={fact_rows:,}, silver={silver_rows:,}, duplicate event_id={fact_duplicates}",
)

missing_dates = fact.select("date_key").distinct().join(dim_date, "date_key", "left_anti").count()
check("IT-14", "Fact date_key in dim_date", missing_dates == 0, f"missing dates={missing_dates}")

product_versions = dim_product.groupBy("product_id").agg(
    F.count_if("is_current").alias("current_versions")
)
bad_products = product_versions.where("current_versions <> 1").count()
check(
    "IT-15",
    "One current version per product (SCD2)",
    bad_products == 0,
    f"products={product_versions.count():,}, versions={dim_product.count():,}, "
    f"products without exactly one current version={bad_products}",
)

orphan_products = (
    fact.select("product_id").distinct().join(dim_product, "product_id", "left_anti").count()
)
check("IT-16", "Fact product_id in dim_product", orphan_products == 0, f"orphans={orphan_products}")

fact_totals = fact.agg(
    F.countDistinct("user_id").alias("users"),
    F.count_if(F.col("event_type") == "purchase").alias("purchases"),
    F.sum(F.when(F.col("is_revenue_eligible"), F.col("price"))).alias("revenue"),
).first()
customer_totals = customers.agg(
    F.count(F.lit(1)).alias("rows"), F.sum("revenue").alias("revenue")
).first()
check(
    "IT-17",
    "customer_metrics reconciles to fact",
    customer_totals.rows == fact_totals.users and customer_totals.revenue == fact_totals.revenue,
    f"rows={customer_totals.rows:,} vs users={fact_totals.users:,}; "
    f"revenue={customer_totals.revenue} vs {fact_totals.revenue}",
)

product_totals = products.agg(
    F.sum("purchases").alias("purchases"), F.sum("revenue").alias("revenue")
).first()
check(
    "IT-18",
    "product_performance reconciles to fact",
    product_totals.purchases == fact_totals.purchases
    and product_totals.revenue == fact_totals.revenue,
    f"purchases={product_totals.purchases:,} vs {fact_totals.purchases:,}; "
    f"revenue={product_totals.revenue} vs {fact_totals.revenue}",
)

daily_events = daily.agg(F.sum("events")).first()[0]
check(
    "IT-19",
    "agg_daily_kpis reconciles to fact",
    daily_events == fact_rows,
    f"sum(events)={daily_events:,} vs fact={fact_rows:,}",
)

non_synthetic = customers.where(~F.col("email").rlike(r"^user_[0-9]+@example\.invalid$")).count()
check("IT-20", "Synthetic email only", non_synthetic == 0, f"non-synthetic emails={non_synthetic}")

# COMMAND ----------

# Security: attached policies are read from Unity Catalog's information_schema.
# Columns are matched by value so the check does not depend on view column names.


def policy_rows(view, table):
    rows = spark.sql(
        f"SELECT * FROM {catalog}.information_schema.{view} "
        f"WHERE table_schema = 'gold_layer' AND table_name = '{table}'"
    ).collect()
    return [" ".join(str(v) for v in row) for row in rows]


row_filters = policy_rows("row_filters", "product_performance")
check(
    "IT-21",
    "Row filter on product_performance",
    any("category_row_filter" in r and "category_level1" in r for r in row_filters),
    row_filters,
)

masks = policy_rows("column_masks", "customer_metrics")
masked = {
    column
    for column, function in (("user_id", "mask_user_id"), ("email", "mask_email"))
    if any(function in r and column in r for r in masks)
}
check("IT-22", "Masks on customer_metrics", masked == {"user_id", "email"}, masks)

unmatched_ids = customers.select("user_id").join(fact.select("user_id"), "user_id", "left_anti")
unmatched = unmatched_ids.count()
check(
    "IT-23",
    "Exempt identity sees real user_ids",
    unmatched == 0,
    f"customer user_ids not found in fact={unmatched}",
)

# COMMAND ----------

declared = {
    (row.table_name, row.constraint_type)
    for row in spark.sql(
        f"SELECT table_name, constraint_type FROM {catalog}.information_schema.table_constraints "
        "WHERE table_schema = 'gold_layer'"
    ).collect()
}
declared_pks = {table for table, kind in declared if kind == "PRIMARY KEY"}
key_problems = []
for table, references in FOREIGN_KEYS.items():
    if (table, "FOREIGN KEY") not in declared:
        key_problems.append(f"{table}: no FOREIGN KEY declared")
    for column, parent, parent_column in references:
        orphans = (
            spark.table(f"{GOLD}.{table}")
            .join(
                spark.table(f"{GOLD}.{parent}").withColumnRenamed(parent_column, column),
                column,
                "left_anti",
            )
            .count()
        )
        if orphans:
            key_problems.append(f"{table}.{column}: {orphans} values missing in {parent}")
for table, keys in PRIMARY_KEYS.items():
    df = spark.table(f"{GOLD}.{table}")
    stats = df.agg(
        F.count(F.lit(1)).alias("rows"),
        F.count_distinct(*[F.col(k) for k in keys]).alias("distinct_keys"),
        F.count_if(reduce(lambda a, b: a | b, [F.col(k).isNull() for k in keys])).alias(
            "null_keys"
        ),
    ).first()
    if table not in declared_pks:
        key_problems.append(f"{table}: no PRIMARY KEY declared")
    if stats.rows != stats.distinct_keys or stats.null_keys:
        key_problems.append(f"{table}: rows={stats.rows} distinct={stats.distinct_keys}")
check(
    "IT-24",
    "Gold PK/FK declared, keys unique, FK values exist",
    not key_problems,
    key_problems or sorted(PRIMARY_KEYS),
)

# COMMAND ----------

# IT-25: access as code. The apply_access_grants task must have (re)applied every grant.
if security.grants_apply_to(catalog):
    missing = []
    for table, group in security.table_grants():
        rows = spark.sql(f"SHOW GRANTS ON TABLE {GOLD}.{table}").collect()
        if not any(r[0] == group and r[1] == "SELECT" and r[2] == "TABLE" for r in rows):
            missing.append(f"{group} on {table}")
    check(
        "IT-25",
        "Analyst / viewer table grants present",
        not missing,
        missing or f"{len(security.table_grants())} grants present",
    )

# COMMAND ----------

summary = spark.createDataFrame(
    results, "test_id string, description string, result string, detail string"
)
display(summary)

failed = [r[0] for r in results if r[2] == "FAIL"]
if failed:
    raise AssertionError(f"Integration tests failed: {failed}")
print(f"ALL {len(results)} INTEGRATION CHECKS PASSED")
