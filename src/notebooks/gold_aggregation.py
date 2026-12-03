# Databricks notebook source
# MAGIC %md
# MAGIC # Gold layer: star schema and KPI report (`gold_layer`)
# MAGIC
# MAGIC **How Gold is built** (Lakeflow pipeline, logic in `ecommerce_analytics.aggregations.gold`):
# MAGIC * `fact_events`: one row per deduplicated event (AUTO CDC SCD1 on `event_id`).
# MAGIC * `dim_product_scd2` (AUTO CDC SCD Type 2 on category / brand) → `dim_product` with surrogate
# MAGIC   key `product_sk`, `effective_from`, `effective_to`, `is_current`; `dim_date`.
# MAGIC * Marts and aggregates: `customer_metrics` (column masks), `product_performance` (row filter),
# MAGIC   `agg_daily_kpis` (FK → `dim_date`), `agg_hourly_kpis`, `data_freshness`.
# MAGIC * Declared PK / FK constraints (`ecommerce_analytics.aggregations.star_schema`).
# MAGIC
# MAGIC **This notebook is read-only.** Run as an analyst, it shows only what that analyst may see:
# MAGIC row filters and column masks apply here too.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.getcwd(), "..")))

from pyspark.sql import functions as F  # noqa: E402

from ecommerce_analytics.governance.security import validate_catalog  # noqa: E402

dbutils.widgets.text("catalog", "ecommerce_analytics_dev")
catalog = validate_catalog(dbutils.widgets.get("catalog").strip())
gold = f"{catalog}.gold_layer"
TABLES = (
    "fact_events", "dim_date", "dim_product", "dim_product_scd2", "customer_metrics",
    "product_performance", "agg_daily_kpis", "agg_hourly_kpis", "data_freshness",
)

# COMMAND ----------

# MAGIC %md ### 1. Star schema: rows per table and declared keys

# COMMAND ----------

display(spark.createDataFrame(
    [(t, spark.table(f"{gold}.{t}").count()) for t in TABLES], "table string, rows long"
))
display(spark.sql(
    f"SELECT table_name, constraint_name, constraint_type "
    f"FROM {catalog}.information_schema.table_constraints "
    f"WHERE table_schema = 'gold_layer' ORDER BY table_name"
))

# COMMAND ----------

# MAGIC %md ### 2. SCD Type 2: a product whose category or brand changed

# COMMAND ----------

changed = (
    spark.table(f"{gold}.dim_product").groupBy("product_id").count()
    .where("count > 1").orderBy(F.desc("count")).limit(1)
)
display(
    spark.table(f"{gold}.dim_product").join(changed.select("product_id"), "product_id")
    .select("product_sk", "product_id", "category_code", "brand",
            "effective_from", "effective_to", "is_current")
    .orderBy("effective_from")
)

# COMMAND ----------

# MAGIC %md ### 3. Business KPIs: customer journey and products

# COMMAND ----------

display(
    spark.table(f"{gold}.customer_metrics").groupBy("journey_stage")
    .agg(F.count(F.lit(1)).alias("customers"), F.sum("revenue").alias("revenue"))
    .orderBy(F.desc("customers"))
)
display(
    spark.table(f"{gold}.product_performance").groupBy("category_level1")
    .agg(F.sum("revenue").alias("revenue"), F.sum("purchases").alias("purchases"))
    .orderBy(F.desc("revenue")).limit(10)
)
display(spark.table(f"{gold}.agg_daily_kpis").orderBy(F.desc("event_date")).limit(7))
