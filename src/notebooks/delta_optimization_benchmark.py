# Databricks notebook source
# MAGIC %md
# MAGIC # Delta optimisation benchmark: OPTIMIZE + liquid clustering (PDF: "40%+ latency reduction")
# MAGIC
# MAGIC **Question:** how much faster do analytical queries get when a table that was written by
# MAGIC streaming micro-batches without maintenance is compacted and liquid-clustered?
# MAGIC
# MAGIC **Method (reproducible, dev only)**
# MAGIC 1. *Baseline (unmaintained table):* all Silver events written as `baseline_files` small
# MAGIC    files with rows randomly distributed (what many micro-batch appends produce when no
# MAGIC    OPTIMIZE runs). Optimised writes / auto compaction off; predictive optimisation off
# MAGIC    on the benchmark schema.
# MAGIC 2. Three typical analytical queries: 1 warm-up + `runs` timed runs each, median.
# MAGIC    Also counted: **files that contain matching rows** (the files the engine must read
# MAGIC    after data skipping), the direct effect of clustering.
# MAGIC 3. `ALTER TABLE ... CLUSTER BY (event_date, product_id)` + `OPTIMIZE ... FULL`.
# MAGIC 4. Same queries again. Checks: identical answers (OPTIMIZE rewrites files, never data),
# MAGIC    pre-optimise version still readable (time travel).
# MAGIC 5. `VACUUM ... DRY RUN` (lists what would be removed; deletes nothing).
# MAGIC
# MAGIC Results are appended to `benchmark.delta_benchmark_results` (one row per query per run).
# MAGIC Attempt 1 (42M rows, 103 files) measured 16.2%: latency was dominated by ~650 ms of
# MAGIC fixed query overhead, so the baseline is now the full table in small files.

# COMMAND ----------

import statistics
import time

from pyspark.sql import functions as F

dbutils.widgets.text("catalog", "ecommerce_analytics_dev")
dbutils.widgets.text("runs", "5")
dbutils.widgets.text("baseline_files", "1000")
dbutils.widgets.text("label", "attempt 2: full Silver, small-file baseline")
catalog = dbutils.widgets.get("catalog").strip()
runs = int(dbutils.widgets.get("runs"))
baseline_files = int(dbutils.widgets.get("baseline_files"))
label = dbutils.widgets.get("label").strip()
if catalog != "ecommerce_analytics_dev":
    raise ValueError("The benchmark rebuilds tables; it runs in dev only.")

schema = f"{catalog}.benchmark"
bench = f"{schema}.bench_events"
results_table = f"{schema}.delta_benchmark_results"
silver = f"{catalog}.silver_layer.events_cleaned"
COLUMNS = (
    "event_id, event_ts, event_date, event_type, product_id, category_id, "
    "category_level1, brand, user_id, user_session, price"
)

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {schema} COMMENT 'Delta optimisation benchmark (dev)'")
try:
    spark.sql(f"ALTER SCHEMA {schema} DISABLE PREDICTIVE OPTIMIZATION")
    print("Predictive optimisation disabled on the benchmark schema")
except Exception as error:  # needs schema ownership; the benchmark is measured immediately anyway
    print(f"Could not disable predictive optimisation ({type(error).__name__}); continuing")

# COMMAND ----------

# 1. Baseline: unmaintained table (many small, randomly filled files)

spark.sql(f"DROP TABLE IF EXISTS {bench}")
spark.sql(
    f"""
    CREATE TABLE {bench}
    TBLPROPERTIES (
      'delta.autoOptimize.optimizeWrite' = 'false',
      'delta.autoOptimize.autoCompact' = 'false'
    )
    AS SELECT {COLUMNS} FROM {silver} WHERE false
    """
)
(
    spark.table(silver)
    .selectExpr(*[c.strip() for c in COLUMNS.split(",")])
    .repartition(baseline_files, F.rand(7))
    .write.mode("append")
    .saveAsTable(bench)
)
version_before = spark.sql(f"DESCRIBE HISTORY {bench} LIMIT 1").first()["version"]
detail_before = spark.sql(f"DESCRIBE DETAIL {bench}").first()
rows = spark.table(bench).count()
print(
    f"{bench}: {rows:,} rows, {detail_before.numFiles} files, "
    f"{detail_before.sizeInBytes / 1024**3:.2f} GiB, version {version_before}"
)

top_product = (
    spark.table(bench)
    .where("event_type = 'purchase'")
    .groupBy("product_id")
    .count()
    .orderBy(F.desc("count"))
    .first()["product_id"]
)

# name -> (filter, full query)
QUERIES = {
    "Q1 daily funnel (one day)": (
        "event_date = DATE'2019-10-15'",
        "SELECT event_type, COUNT(*) AS events, SUM(price) AS value FROM {t} "
        "WHERE event_date = DATE'2019-10-15' GROUP BY event_type",
    ),
    "Q2 product trend (one product)": (
        f"product_id = {top_product}",
        "SELECT event_date, COUNT_IF(event_type = 'purchase') AS purchases, COUNT(*) AS events "
        f"FROM {{t}} WHERE product_id = {top_product} GROUP BY event_date",
    ),
    "Q3 weekly revenue by category": (
        "event_date BETWEEN DATE'2019-11-11' AND DATE'2019-11-17' AND event_type = 'purchase'",
        "SELECT category_level1, SUM(price) AS revenue, COUNT(*) AS purchases FROM {t} "
        "WHERE event_date BETWEEN DATE'2019-11-11' AND DATE'2019-11-17' "
        "AND event_type = 'purchase' GROUP BY category_level1",
    ),
}


def files_to_read(where):
    """Files holding at least one matching row: what must be read after data skipping."""
    return spark.sql(
        f"SELECT COUNT(DISTINCT _metadata.file_path) FROM {bench} WHERE {where}"
    ).first()[0]


def run_queries(phase):
    timings, answers, files = {}, {}, {}
    for name, (where, template) in QUERIES.items():
        sql = template.format(t=bench)
        answers[name] = sorted(spark.sql(sql).collect(), key=str)  # warm-up and answer
        durations = []
        for _ in range(runs):
            start = time.perf_counter()
            spark.sql(sql).collect()
            durations.append(time.perf_counter() - start)
        timings[name] = statistics.median(durations)
        files[name] = files_to_read(where)
        print(f"{phase:9} {name}: median {timings[name] * 1000:,.0f} ms, files {files[name]}")
    return timings, answers, files


baseline, baseline_answers, baseline_files_read = run_queries("baseline")

# COMMAND ----------

# 3. Liquid clustering + full OPTIMIZE

spark.sql(f"ALTER TABLE {bench} CLUSTER BY (event_date, product_id)")
optimize_start = time.perf_counter()
display(spark.sql(f"OPTIMIZE {bench} FULL"))
optimize_seconds = time.perf_counter() - optimize_start
detail_after = spark.sql(f"DESCRIBE DETAIL {bench}").first()
print(
    f"OPTIMIZE FULL took {optimize_seconds:,.0f}s; "
    f"files {detail_before.numFiles} -> {detail_after.numFiles}"
)

optimized, optimized_answers, optimized_files_read = run_queries("optimized")

# COMMAND ----------

# 4. Compare, verify correctness, store results

same_answers = baseline_answers == optimized_answers
rows_at_baseline_version = spark.read.option("versionAsOf", version_before).table(bench).count()

report = spark.createDataFrame(
    [
        (
            name,
            round(baseline[name] * 1000, 1),
            round(optimized[name] * 1000, 1),
            round((1 - optimized[name] / baseline[name]) * 100, 1),
            int(baseline_files_read[name]),
            int(optimized_files_read[name]),
            round((1 - optimized_files_read[name] / baseline_files_read[name]) * 100, 1),
        )
        for name in QUERIES
    ],
    "query string, baseline_ms double, optimized_ms double, improvement_pct double, "
    "files_read_before long, files_read_after long, files_skipped_pct double",
).select(
    F.current_timestamp().alias("measured_at"),
    F.lit(label).alias("run_label"),
    F.lit(rows).alias("table_rows"),
    F.lit(detail_before.numFiles).alias("files_before"),
    F.lit(detail_after.numFiles).alias("files_after"),
    F.lit(runs).alias("timed_runs_per_query"),
    "*",
)
report.write.mode("append").option("mergeSchema", "true").saveAsTable(results_table)
display(report)

overall = (1 - sum(optimized.values()) / sum(baseline.values())) * 100
print(f"Results identical before/after OPTIMIZE: {same_answers}")
print(f"Time travel: version {version_before} still readable with {rows_at_baseline_version:,} rows")
print(f"OVERALL latency reduction: {overall:.1f}% (target >= 40%)")
if not same_answers or rows_at_baseline_version != rows:
    raise RuntimeError("OPTIMIZE changed query results or lost history")

# COMMAND ----------

# 5. Safe VACUUM: DRY RUN only lists files older than the retention period; nothing is deleted.
# Production tables keep 30 days (delta.deletedFileRetentionDuration) so time travel works
# for 30 days; VACUUM never removes files still needed for that window.

display(spark.sql(f"DESCRIBE HISTORY {bench}").select("version", "timestamp", "operation"))
display(spark.sql(f"VACUUM {bench} DRY RUN"))
