"""Lakeflow Spark Declarative Pipeline (formerly Delta Live Tables): medallion layers.

Bronze  bronze_layer.events_raw          raw events + audit columns (2 flows)
Silver  silver_layer.events_cleaned      standardized, validated, deduplicated (AUTO CDC upsert)
        silver_layer.events_quarantine   rows that failed a hard data quality rule
Gold    gold_layer.fact_events           star schema fact, one row per event (AUTO CDC upsert)
        gold_layer.dim_product_scd2      SCD Type 2 history of product category and brand
        gold_layer.dim_product           product dimension with surrogate key and validity
        gold_layer.dim_date              calendar dimension
        gold_layer.customer_metrics      customer journey and value per user
        gold_layer.product_performance   revenue, conversion and inventory proxies per product
        gold_layer.agg_daily_kpis        daily funnel and revenue KPIs
        gold_layer.agg_hourly_kpis       hourly activity for near-real-time dashboards
        gold_layer.data_freshness        file arrival to Gold latency per source file

Security (Step 4.2): product_performance carries a row filter on category_level1 and
customer_metrics carries column masks on user_id and email. The functions live in
<catalog>.governance and are created by the apply_governance job task before each refresh.

Pipeline configuration keys (set in resources/pipelines.yml):
  ecommerce.src_path, ecommerce.catalog, ecommerce.source_path, ecommerce.incoming_path,
  ecommerce.replay_holdout_start
"""

import sys

from pyspark import pipelines as dp
from pyspark.sql import functions as F

sys.path.insert(0, spark.conf.get("ecommerce.src_path"))

from ecommerce_analytics.aggregations import gold, star_schema  # noqa: E402
from ecommerce_analytics.governance import security  # noqa: E402
from ecommerce_analytics.ingestion import bronze  # noqa: E402
from ecommerce_analytics.transformations import silver  # noqa: E402

CATALOG = security.validate_catalog(spark.conf.get("ecommerce.catalog"))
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


# ----------------------------------------------------------------------------- Gold

FACT_TABLE = "gold_layer.fact_events"
PRODUCT_HISTORY_TABLE = "gold_layer.dim_product_scd2"
PRODUCT_DIM = "gold_layer.dim_product"


def _gold_properties(**extra):
    return {"quality": "gold", **RETENTION_30_DAYS, **extra}


# Declared Gold schemas: exact output schemas derived from the real transformations on
# empty DataFrames (no data is read), plus NOT NULL + PRIMARY KEY constraints and, for
# customer_metrics, the PII column masks.
_EMPTY_SILVER = silver.standardize_events(spark.createDataFrame([], security.BRONZE_ROW_SCHEMA))
_EMPTY_FACT = gold.to_fact_events(_EMPTY_SILVER)
_EMPTY_HISTORY = _EMPTY_SILVER.select(
    *gold.PRODUCT_HISTORY_COLUMNS,
    F.col("event_ts").alias("__START_AT"),
    F.col("event_ts").alias("__END_AT"),
)
_EMPTY_PRODUCTS = gold.dim_product(_EMPTY_HISTORY)

DIM_PRODUCT_SCHEMA = star_schema.table_ddl(_EMPTY_PRODUCTS.schema, "dim_product")
DIM_DATE_SCHEMA = star_schema.table_ddl(gold.dim_date(_EMPTY_FACT).schema, "dim_date")
CUSTOMER_METRICS_SCHEMA = star_schema.table_ddl(
    gold.customer_metrics(_EMPTY_FACT).schema,
    "customer_metrics",
    masks=security.customer_masks(CATALOG),
)
PRODUCT_PERFORMANCE_SCHEMA = star_schema.table_ddl(
    gold.product_performance(_EMPTY_FACT, _EMPTY_PRODUCTS).schema, "product_performance"
)
DAILY_KPIS_SCHEMA = star_schema.table_ddl(
    gold.daily_kpis(_EMPTY_FACT).schema, "agg_daily_kpis", catalog=CATALOG
)


@dp.temporary_view(name="gold_fact_events_source")
def gold_fact_events_source():
    return gold.to_fact_events(spark.readStream.table("silver_events_valid"))


dp.create_streaming_table(
    name=FACT_TABLE,
    comment=(
        "Gold fact: one row per deduplicated e-commerce event (grain: event_id). "
        "Joins to dim_date on date_key, to dim_product on product_id and event_ts "
        "within effective_from/effective_to, and to customer_metrics on user_id. "
        "price is the price at the time of the event."
    ),
    table_properties=_gold_properties(),
)

dp.create_auto_cdc_flow(
    name="gold_fact_events_upsert",
    target=FACT_TABLE,
    source="gold_fact_events_source",
    keys=["event_id"],
    sequence_by=silver.silver_sequence(),
    column_list=list(gold.FACT_COLUMNS),
    stored_as_scd_type=1,
)

dp.create_streaming_table(
    name=PRODUCT_HISTORY_TABLE,
    comment=(
        "SCD Type 2 history of product category and brand, sequenced by event time "
        "(__START_AT / __END_AT). Price is excluded: it is a fact measure."
    ),
    table_properties=_gold_properties(),
)

dp.create_auto_cdc_flow(
    name="gold_dim_product_scd2",
    target=PRODUCT_HISTORY_TABLE,
    source="silver_events_valid",
    keys=["product_id"],
    sequence_by="event_ts",
    column_list=list(gold.PRODUCT_HISTORY_COLUMNS),
    stored_as_scd_type=2,
    track_history_column_list=list(gold.PRODUCT_TRACKED_COLUMNS),
)


@dp.materialized_view(
    name=PRODUCT_DIM,
    comment=(
        "Product dimension (SCD Type 2): one row per product version with surrogate key "
        "product_sk, effective_from/effective_to and is_current."
    ),
    table_properties=_gold_properties(),
    schema=DIM_PRODUCT_SCHEMA,
)
def dim_product():
    return gold.dim_product(spark.read.table(PRODUCT_HISTORY_TABLE))


@dp.materialized_view(
    name="gold_layer.dim_date",
    comment="Calendar dimension: one row per day between the first and last event date.",
    table_properties=_gold_properties(),
    schema=DIM_DATE_SCHEMA,
)
def dim_date():
    return gold.dim_date(spark.read.table(FACT_TABLE))


@dp.materialized_view(
    name="gold_layer.customer_metrics",
    comment=(
        "Customer journey and value per user: first visit, first cart, first purchase, "
        "sessions, funnel counts, revenue, journey_stage. email is SYNTHETIC "
        "(user_<id>@example.invalid) for masking demonstrations; the source has no PII. "
        "Column masks: user_id (salted pseudonym) and email (partial or redacted) for "
        "everyone except data owners and automation."
    ),
    table_properties=_gold_properties(),
    schema=CUSTOMER_METRICS_SCHEMA,
)
@dp.expect_or_fail("user_id_present", "user_id IS NOT NULL")
@dp.expect("revenue_not_negative", "revenue >= 0")
def customer_metrics():
    return gold.customer_metrics(spark.read.table(FACT_TABLE))


@dp.materialized_view(
    name="gold_layer.product_performance",
    comment=(
        "Product performance: views, carts, purchases, revenue, conversion rates and "
        "demand-based inventory proxies (sales_velocity_per_day, "
        "cart_abandonment_rate_proxy). The source has no stock levels. "
        "Row filter: each analyst group sees only its category_level1."
    ),
    table_properties=_gold_properties(),
    schema=PRODUCT_PERFORMANCE_SCHEMA,
    row_filter=security.row_filter_clause(CATALOG),
)
@dp.expect_or_fail("product_id_present", "product_id IS NOT NULL")
@dp.expect("revenue_not_negative", "revenue >= 0")
def product_performance():
    return gold.product_performance(spark.read.table(FACT_TABLE), spark.read.table(PRODUCT_DIM))


@dp.materialized_view(
    name="gold_layer.agg_daily_kpis",
    comment=(
        "Daily funnel, session conversion, buyers, revenue and average purchase value. "
        "Foreign key date_key -> dim_date.date_key."
    ),
    table_properties=_gold_properties(),
    schema=DAILY_KPIS_SCHEMA,
)
def agg_daily_kpis():
    # Reading dim_date makes the pipeline build it first, so the declared foreign key
    # date_key -> dim_date.date_key always has its parent. The semi-join keeps every day
    # (dim_date covers the full event date range) and changes no values.
    calendar = spark.read.table("gold_layer.dim_date").select("date_key")
    return gold.daily_kpis(spark.read.table(FACT_TABLE)).join(calendar, "date_key", "left_semi")


@dp.materialized_view(
    name="gold_layer.agg_hourly_kpis",
    comment="Hourly events, carts, purchases, revenue and latest load times for monitoring.",
    table_properties=_gold_properties(),
)
def agg_hourly_kpis():
    return gold.hourly_kpis(spark.read.table(FACT_TABLE))


@dp.materialized_view(
    name="gold_layer.data_freshness",
    comment=(
        "Latency from file arrival in the landing zone to availability in Bronze and "
        "Gold per source file; within_freshness_target means 5 minutes or less."
    ),
    table_properties=_gold_properties(),
)
def data_freshness():
    return gold.data_freshness(spark.read.table(FACT_TABLE))
