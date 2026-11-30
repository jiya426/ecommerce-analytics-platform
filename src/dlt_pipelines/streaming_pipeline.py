"""Lakeflow Spark Declarative Pipeline (formerly Delta Live Tables): medallion layers.

Bronze table ``bronze_layer.events_raw`` is fed by two flows:

1. ``bronze_backfill_historical`` (runs once): batch load of every source event
   before the replay hold-out window.
2. ``bronze_incoming_stream`` (continuous/incremental): Auto Loader on the
   landing volume, where the replay job releases the held-out day hour by hour.

Pipeline configuration keys (set in resources/pipelines.yml):
  ecommerce.src_path, ecommerce.source_path, ecommerce.incoming_path,
  ecommerce.replay_holdout_start
"""

import sys

from pyspark import pipelines as dp

sys.path.insert(0, spark.conf.get("ecommerce.src_path"))

from ecommerce_analytics.ingestion import bronze  # noqa: E402

SOURCE_PATH = spark.conf.get("ecommerce.source_path")
INCOMING_PATH = spark.conf.get("ecommerce.incoming_path")
REPLAY_HOLDOUT_START = spark.conf.get("ecommerce.replay_holdout_start")

BRONZE_TABLE = "bronze_layer.events_raw"

dp.create_streaming_table(
    name=BRONZE_TABLE,
    comment=(
        "Bronze: raw e-commerce events exactly as delivered in the Kaggle CSV files, "
        "plus audit columns (source_file, source_file_size, created_at, "
        "ingestion_timestamp) and _rescued_data for values that did not match the schema."
    ),
    table_properties={
        "quality": "bronze",
        "delta.logRetentionDuration": "interval 30 days",
        "delta.deletedFileRetentionDuration": "interval 30 days",
    },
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
