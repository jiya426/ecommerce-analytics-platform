# Databricks notebook source
# MAGIC %md
# MAGIC # Silver layer: transformation report (`silver_layer.events_cleaned`)
# MAGIC
# MAGIC **How Silver is built** (Lakeflow pipeline, logic in `ecommerce_analytics.transformations.silver`):
# MAGIC 1. **Standardise:** parse `event_time` to a UTC timestamp, derive `event_id` (sha2 of the event
# MAGIC    key), `category_level1`, `is_*` flags, `unknown` for missing category / brand.
# MAGIC 2. **Validate:** 7 quality rules (`expect_all_or_drop`); failing rows go to
# MAGIC    `events_quarantine` with `dq_failed_rules` (dead-letter queue).
# MAGIC 3. **Deduplicate:** AUTO CDC SCD Type 1 on `event_id`, so replays and duplicates collapse.
# MAGIC
# MAGIC **This notebook is read-only.** It re-runs the same unit-tested functions on a small Bronze
# MAGIC sample to show what each step does, then reports quarantine and deduplication results.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.getcwd(), "..")))

from pyspark.sql import functions as F  # noqa: E402

from ecommerce_analytics.governance.security import validate_catalog  # noqa: E402
from ecommerce_analytics.transformations import silver  # noqa: E402

dbutils.widgets.text("catalog", "ecommerce_analytics_dev")
catalog = validate_catalog(dbutils.widgets.get("catalog").strip())
bronze_table = f"{catalog}.bronze_layer.events_raw"
silver_table = f"{catalog}.silver_layer.events_cleaned"
quarantine_table = f"{catalog}.silver_layer.events_quarantine"

# COMMAND ----------

# MAGIC %md ### 1. The transformation on a sample (same code as the pipeline, nothing is written)

# COMMAND ----------

sample = spark.table(bronze_table).limit(1000)
standardized = silver.standardize_events(sample).withColumn(
    "failed_rules", silver.failed_rules(silver.QUARANTINE_RULES)
)
display(
    standardized.select(
        "event_time", "event_ts", "event_id", "event_type", "category_code",
        "category_level1", "brand", "price", "is_zero_price", "is_revenue_eligible",
        "failed_rules",
    ).limit(20)
)
print("Quality rules:", list(silver.QUARANTINE_RULES))

# COMMAND ----------

# MAGIC %md ### 2. Quarantine (dead-letter queue): rows per failed rule

# COMMAND ----------

display(
    spark.table(quarantine_table)
    .select(F.explode("dq_failed_rules").alias("failed_rule"), "user_session")
    .withColumn(
        "source",
        F.when(F.col("user_session").startswith("it-probe-"), "integration-test probe")
        .otherwise("real data"),
    )
    .groupBy("failed_rule", "source")
    .count()
    .orderBy("failed_rule")
)

# COMMAND ----------

# MAGIC %md ### 3. Deduplication and data quality flags

# COMMAND ----------

bronze_rows = spark.table(bronze_table).count()
silver_events = spark.table(silver_table)
display(
    silver_events.agg(
        F.lit(bronze_rows).alias("bronze_rows"),
        F.count(F.lit(1)).alias("silver_rows"),
        F.countDistinct("event_id").alias("distinct_event_ids"),
        F.count_if(~F.col("is_category_known")).alias("unknown_category_rows"),
        F.count_if(~F.col("is_brand_known")).alias("unknown_brand_rows"),
        F.count_if("is_zero_price").alias("zero_price_rows"),
    ).withColumn("removed_duplicates_and_invalid", F.col("bronze_rows") - F.col("silver_rows"))
)
