# Databricks notebook source
# MAGIC %md
# MAGIC # Delta optimisation benchmark: OPTIMIZE + liquid clustering (PDF: "40%+ latency reduction")
# MAGIC
# MAGIC **Method (reproducible, dev only)**
# MAGIC 1. Build `benchmark.bench_events` from Silver (October 2019, ~42M rows) with a
# MAGIC    deliberately *unoptimised* layout: rows randomly distributed across files, optimised
# MAGIC    writes / auto compaction off, predictive optimisation disabled on the schema. Every file
# MAGIC    then holds every date and product, so the engine cannot skip any file.
# MAGIC 2. Run three typical analytical queries (1 warm-up + 5 timed runs each, median).
# MAGIC 3. `ALTER TABLE ... CLUSTER BY (event_date, product_id)` + `OPTIMIZE ... FULL`
# MAGIC    (liquid clustering: co-locates rows so file statistics allow data skipping).
# MAGIC 4. Re-run the same queries; compare medians; check the results are identical (ACID:
# MAGIC    OPTIMIZE rewrites files, never data) and the pre-optimise version is still readable
# MAGIC    (time travel).
# MAGIC 5. `VACUUM ... DRY RUN` (safe: lists files that would be removed, deletes nothing).
# MAGIC
# MAGIC Results are appended to `benchmark.delta_benchmark_results` for the performance report.

# COMMAND ----------

import statistics
import time

from pyspark.sql import functions as F

dbutils.widgets.text("catalog", "ecommerce_analytics_dev")
dbutils.widgets.text("runs", "5")
catalog = dbutils.widgets.get("catalog").strip()
runs = int(dbutils.widgets.get("runs"))
if catalog != "ecommerce_analytics_dev":
    raise ValueError("The benchmark rebuilds tables; it runs in dev only.")

schema = f"{catalog}.benchmark"
bench = f"{schema}.bench_events"
results_table = f"{schema}.delta_benchmark_results"
silver = f"{catalog}.silver_layer.events_cleaned"

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {schema} COMMENT 'Delta optimisation benchmark (dev)'")
try:
    spark.sql(f"ALTER SCHEMA {schema} DISABLE PREDICTIVE OPTIMIZATION")
    print("Predictive optimisation disabled on the benchmark schema")
except Exception as error:  # needs schema ownership; the benchmark is measured immediately anyway
    print(f"Could not disable predictive optimisation ({type(error).__name__}); continuing")

# COMMAND ----------

# 1. Unoptimised baseline table

spark.sql(f"DROP TABLE IF EXISTS {bench}")
spark.sql(
    f"""
    CREATE TABLE {bench}
    TBLPROPERTIES (
      'delta.autoOptimize.optimizeWrite' = 'false',
      'delta.autoOptimize.autoCompact' = 'false'
    )
    AS SELECT event_id, event_ts, event_date, event_type, product_id, category_id,
              category_level1, brand, user_id, user_session, price
    FROM {silver}
    WHERE event_date < DATE'2019-11-01'
    DISTRIBUTE BY rand(7)
    """
)
version_before = spark.sql(f"DESCRIBE HISTORY {bench} LIMIT 1").first()["version"]
detail_before = spark.sql(f"DESCRIBE DETAIL {bench}").first()
rows = spark.table(bench).count()
print(f"{bench}: {rows:,} rows, {detail_before.numFiles} files, version {version_before}")

top_product = (
    spark.table(bench)
    .where("event_type = 'purchase'")
    .groupBy("product_id")
    .count()
    .orderBy(F.desc("count"))
    .first()["product_id"]
)

QUERIES = {
    "Q1 daily funnel (one day)": f"""
        SELECT event_type, COUNT(*) AS events, SUM(price) AS value
        FROM {bench} WHERE event_date = DATE'2019-10-15' GROUP BY event_type""",
    "Q2 product trend (one product)": f"""
        SELECT event_date, COUNT_IF(event_type = 'purchase') AS purchases, COUNT(*) AS events
        FROM {bench} WHERE product_id = {top_product} GROUP BY event_date""",
    "Q3 weekly revenue by category": f"""
        SELECT category_level1, SUM(price) AS revenue, COUNT(*) AS purchases
        FROM {bench}
        WHERE event_date BETWEEN DATE'2019-10-07' AND DATE'2019-10-13'
          AND event_type = 'purchase'
        GROUP BY category_level1""",
}


def run_queries(label):
    timings, answers = {}, {}
    for name, sql in QUERIES.items():
        answers[name] = sorted(spark.sql(sql).collect(), key=str)  # warm-up and answer
        durations = []
        for _ in range(runs):
            start = time.perf_counter()
            spark.sql(sql).collect()
            durations.append(time.perf_counter() - start)
        timings[name] = statistics.median(durations)
        print(f"{label:9} {name}: median {timings[name] * 1000:,.0f} ms over {runs} runs")
    return timings, answers


baseline, baseline_answers = run_queries("baseline")

# COMMAND ----------

# 3. Liquid clustering + full OPTIMIZE

spark.sql(f"ALTER TABLE {bench} CLUSTER BY (event_date, product_id)")
optimize_start = time.perf_counter()
display(spark.sql(f"OPTIMIZE {bench} FULL"))
optimize_seconds = time.perf_counter() - optimize_start
detail_after = spark.sql(f"DESCRIBE DETAIL {bench}").first()
print(f"OPTIMIZE FULL took {optimize_seconds:,.0f}s; files {detail_before.numFiles} -> {detail_after.numFiles}")

optimized, optimized_answers = run_queries("optimized")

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
        )
        for name in QUERIES
    ],
    "query string, baseline_ms double, optimized_ms double, improvement_pct double",
).select(
    F.current_timestamp().alias("measured_at"),
    F.lit(rows).alias("table_rows"),
    F.lit(detail_before.numFiles).alias("files_before"),
    F.lit(detail_after.numFiles).alias("files_after"),
    F.lit(runs).alias("timed_runs_per_query"),
    "*",
)
report.write.mode("append").saveAsTable(results_table)
display(report)

total_before = sum(baseline.values())
total_after = sum(optimized.values())
overall = (1 - total_after / total_before) * 100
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
