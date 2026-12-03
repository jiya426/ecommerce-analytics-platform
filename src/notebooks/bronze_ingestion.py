# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze layer: ingestion report (`bronze_layer.events_raw`)
# MAGIC
# MAGIC **How Bronze is built.** The Lakeflow pipeline (`src/dlt_pipelines/streaming_pipeline.py`)
# MAGIC writes `events_raw` with two append flows that share one streaming table:
# MAGIC
# MAGIC | Flow | Source | Mode |
# MAGIC |---|---|---|
# MAGIC | `bronze_backfill_historical` | Kaggle CSVs in ADLS (events before 2019-11-30) | batch, runs once |
# MAGIC | `bronze_incoming_stream` | `landing_zone/incoming/` (hourly replay files) | Auto Loader, checkpointed |
# MAGIC
# MAGIC Raw values are kept as delivered (warn-only expectations), with audit columns
# MAGIC `source_file`, `source_file_size`, `created_at`, `ingestion_timestamp` and `_rescued_data`
# MAGIC for anything that did not fit the schema. Reader options come from
# MAGIC `ecommerce_analytics.ingestion.bronze` (unit tested).
# MAGIC
# MAGIC **This notebook is read-only**: it reports what the pipeline ingested and whether Bronze is
# MAGIC healthy. Run it from the `layer_reports` job or interactively.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.getcwd(), "..")))

from pyspark.sql import functions as F  # noqa: E402

from ecommerce_analytics.governance.security import validate_catalog  # noqa: E402
from ecommerce_analytics.ingestion import bronze  # noqa: E402

dbutils.widgets.text("catalog", "ecommerce_analytics_dev")
catalog = validate_catalog(dbutils.widgets.get("catalog").strip())
table = f"{catalog}.bronze_layer.events_raw"
events = spark.table(table)

# COMMAND ----------

# MAGIC %md ### 1. Volume by ingestion path

# COMMAND ----------

by_path = (
    events.withColumn(
        "ingestion_path",
        F.when(F.col("source_file").contains("/incoming/"), "Auto Loader (incoming replay)")
        .otherwise("historical backfill"),
    )
    .groupBy("ingestion_path")
    .agg(
        F.count(F.lit(1)).alias("rows"),
        F.countDistinct("source_file").alias("files"),
        F.min("ingestion_timestamp").alias("first_ingested"),
        F.max("ingestion_timestamp").alias("last_ingested"),
    )
)
display(by_path)

# COMMAND ----------

# MAGIC %md ### 2. Audit columns and rescued data

# COMMAND ----------

display(
    events.agg(
        F.count(F.lit(1)).alias("rows"),
        F.count_if(F.col("source_file").isNull()).alias("missing_source_file"),
        F.count_if(F.col("created_at").isNull()).alias("missing_created_at"),
        F.count_if(F.col("ingestion_timestamp").isNull()).alias("missing_ingestion_timestamp"),
        F.count_if(F.col(bronze.RESCUED_DATA_COLUMN).isNotNull()).alias("rows_with_rescued_data"),
    )
)

# COMMAND ----------

# MAGIC %md ### 3. Latest files ingested by Auto Loader

# COMMAND ----------

display(
    events.where(F.col("source_file").contains("/incoming/"))
    .groupBy("source_file")
    .agg(
        F.count(F.lit(1)).alias("rows"),
        F.max("created_at").alias("file_created_at"),
        F.max("ingestion_timestamp").alias("ingested_at"),
    )
    .orderBy(F.desc("file_created_at"))
    .limit(10)
)

# COMMAND ----------

# MAGIC %md ### 4. Schema (including evolved columns) and Delta history

# COMMAND ----------

display(spark.sql(f"DESCRIBE TABLE {table}"))
display(
    spark.sql(f"DESCRIBE HISTORY {table} LIMIT 10").select(
        "version", "timestamp", "operation", "operationMetrics"
    )
)
