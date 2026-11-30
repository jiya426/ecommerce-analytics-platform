"""Lakeflow Spark Declarative Pipeline (formerly Delta Live Tables): medallion layers.

Bronze  bronze_layer.events_raw         raw events + audit columns (2 flows)
Silver  silver_layer.events_cleaned     standardized, validated, deduplicated (AUTO CDC upsert)
        silver_layer.events_quarantine  rows that failed a hard data quality rule

Pipeline configuration keys (set in resources/pipelines.yml):
  ecommerce.src_path, ecommerce.source_path, ecommerce.incoming_path,
  ecommerce.replay_holdout_start
"""

import sys

from pyspark import pipelines as dp
from pyspark.sql import functions as F

sys.path.insert(0, spark.conf.get("ecommerce.src_path"))

from ecommerce_analytics.ingestion import bronze  # noqa: E402
from ecommerce_analytics.transformations import silver  # noqa: E402

SOURCE_PATH = spark.conf.get("ecommerce.source_path")
INCOMING_PATH = spark.conf.get("ecommerce.incoming_path")
REPLAY_HOLDOUT_START = spark.conf.get("ecommerce.replay_holdout_start")

BRONZE_TABLE = "bronze_layer.events_raw"
SILVER_TABLE = "silver_layer.events_cleaned"
QUARANTINE_TABLE = "silver_layer.events_quarantine"

RETENTION_30_DAYS = {
    "delta.logRetentionDuration": "interval 30 days",
    "delta.deletedFileRetentionDuration": "interval 30 days",
}

# ----------------------------------------------------------------------------- Bronze

dp.create_streaming_table(
    name=BRONZE_TABLE,
    comment=(
        "Bronze: raw e-commerce events exactly as delivered in the Kaggle CSV files, "
        "plus audit columns (source_file, source_file_size, created_at, "
        "ingestion_timestamp) and _rescued_data for values that did not match the schema."
    ),
    table_properties={"quality": "bronze", **RETENTION_30_DAYS},
    expect_all=bronze.BRONZE_EXPECTATIONS,
)


@dp.append_flow(target=BRONZE_TABLE, name="bronze_backfill_historical", once=True)
def bronze_backfill_historical():
    raw = (
        spark.read.format("csv")
        .options(**bronze.batch_reader_options())
        .schema(bronze.SOURCE_SCHEMA)
        .load(SOURCE_PATH)
    )
    return bronze.before_holdout(bronze.add_audit_columns(raw), REPLAY_HOLDOUT_START)


@dp.append_flow(target=BRONZE_TABLE, name="bronze_incoming_stream")
def bronze_incoming_stream():
    raw = (
        spark.readStream.format("cloudFiles")
        .options(**bronze.autoloader_options())
        .load(INCOMING_PATH)
    )
    return bronze.add_audit_columns(raw)


# ----------------------------------------------------------------------------- Silver


@dp.temporary_view(name="bronze_events_standardized")
def bronze_events_standardized():
    return silver.standardize_events(spark.readStream.table(BRONZE_TABLE))


@dp.temporary_view(name="silver_events_valid")
@dp.expect_all_or_drop(silver.QUARANTINE_RULES)
@dp.expect_all(silver.WARNING_RULES)
def silver_events_valid():
    return spark.readStream.table("bronze_events_standardized")


@dp.table(
    name=QUARANTINE_TABLE,
    comment=(
        "Silver quarantine (dead-letter queue): events that failed at least one hard "
        "data quality rule, with the failed rule names in dq_failed_rules."
    ),
    table_properties={"quality": "silver_quarantine", **RETENTION_30_DAYS},
)
def events_quarantine():
    return (
        spark.readStream.table("bronze_events_standardized")
        .withColumn("dq_failed_rules", silver.failed_rules(silver.QUARANTINE_RULES))
        .where(F.size("dq_failed_rules") > 0)
        .withColumn("quarantined_at", F.current_timestamp())
    )


dp.create_streaming_table(
    name=SILVER_TABLE,
    comment=(
        "Silver: cleaned, typed, deduplicated events (one row per event_id). "
        "Missing category/brand labelled 'unknown' with flags; zero-price events "
        "flagged and excluded from revenue. Lineage: source_file, "
        "source_file_created_at, bronze_ingestion_timestamp."
    ),
    table_properties={"quality": "silver", **RETENTION_30_DAYS},
)

dp.create_auto_cdc_flow(
    name="silver_events_upsert",
    target=SILVER_TABLE,
    source="silver_events_valid",
    keys=["event_id"],
    sequence_by=silver.silver_sequence(),
    column_list=list(silver.SILVER_COLUMNS),
    stored_as_scd_type=1,
)
