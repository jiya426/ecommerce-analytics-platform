# Databricks notebook source
# MAGIC %md
# MAGIC # Dataset profiling: Kaggle e-commerce behaviour CSVs
# MAGIC Reads the raw CSV files from the landing zone with an all-string schema
# MAGIC (so nothing is silently coerced) and prints **aggregate statistics only**.
# MAGIC The results decide the Bronze schema, the Silver deduplication key and
# MAGIC quarantine rules, and whether a Slowly Changing Dimension is justified.

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql import types as T

dbutils.widgets.text("landing_path", "")
landing_path = dbutils.widgets.get("landing_path").strip()
if not landing_path.startswith("abfss://"):
    raise ValueError(f"Unexpected landing path: {landing_path!r}")

SOURCE_COLUMNS = [
    "event_time", "event_type", "product_id", "category_id",
    "category_code", "brand", "price", "user_id", "user_session",
]
EVENT_KEY = ["event_time", "event_type", "product_id", "user_id", "user_session"]
KNOWN_EVENT_TYPES = ["view", "cart", "remove_from_cart", "purchase"]

schema = T.StructType(
    [T.StructField(c, T.StringType(), True) for c in SOURCE_COLUMNS]
    + [T.StructField("_corrupt_record", T.StringType(), True)]
)

raw = (
    spark.read.format("csv")
    .option("header", "true")
    .option("mode", "PERMISSIVE")
    .option("columnNameOfCorruptRecord", "_corrupt_record")
    .schema(schema)
    .load(landing_path)
    .withColumn("source_file", F.col("_metadata.file_name"))
)

typed = raw.select(
    "*",
    F.expr("try_to_timestamp(regexp_replace(event_time, ' UTC$', ''), 'yyyy-MM-dd HH:mm:ss')").alias("ts"),
    F.expr("try_cast(price AS DECIMAL(12,2))").alias("price_d"),
    F.expr("try_cast(product_id AS BIGINT)").alias("product_id_l"),
    F.expr("try_cast(category_id AS BIGINT)").alias("category_id_l"),
    F.expr("try_cast(user_id AS BIGINT)").alias("user_id_l"),
)


def show(title, df):
    """Print a small aggregate result as a vertical table."""
    print(f"\n===== {title} =====")
    pdf = df.toPandas()
    print(pdf.T.to_string(header=False) if len(pdf) == 1 else pdf.to_string(index=False))

# COMMAND ----------

# 1. File encoding check: does a file start with a UTF-8 byte-order mark?
print("===== 1. FIRST LINE PER FILE =====")
for f in dbutils.fs.ls(landing_path):
    first_line = spark.read.text(f.path).first()[0]
    print(f"{f.name}: starts_with_BOM={first_line.startswith(chr(0xFEFF))} header={first_line[:95]!r}")

# COMMAND ----------

# 2. Per-file and total statistics (one scan)
def is_null(c):
    return F.sum(F.col(c).isNull().cast("int")).alias(f"null_{c}")

aggregations = (
    [F.count(F.lit(1)).alias("rows"),
     F.sum(F.col("_corrupt_record").isNotNull().cast("int")).alias("malformed_rows")]
    + [is_null(c) for c in SOURCE_COLUMNS]
    + [F.sum((F.col("event_type") == e).cast("int")).alias(f"event_{e}") for e in KNOWN_EVENT_TYPES]
    + [
        F.sum((~F.col("event_type").isin(KNOWN_EVENT_TYPES)).cast("int")).alias("event_other"),
        F.sum((F.col("ts").isNull() & F.col("event_time").isNotNull()).cast("int")).alias("ts_unparseable"),
        F.sum((~F.col("event_time").endswith(" UTC")).cast("int")).alias("ts_without_utc_suffix"),
        F.min("ts").cast("string").alias("ts_min"),
        F.max("ts").cast("string").alias("ts_max"),
        F.sum((F.col("price_d").isNull() & F.col("price").isNotNull()).cast("int")).alias("price_non_numeric"),
        F.sum((F.col("price_d") == 0).cast("int")).alias("price_zero"),
        F.sum((F.col("price_d") < 0).cast("int")).alias("price_negative"),
        F.min("price_d").cast("string").alias("price_min"),
        F.max("price_d").cast("string").alias("price_max"),
        F.sum((F.col("product_id_l").isNull() & F.col("product_id").isNotNull()).cast("int")).alias("product_id_non_integer"),
        F.sum((F.col("category_id_l").isNull() & F.col("category_id").isNotNull()).cast("int")).alias("category_id_non_integer"),
        F.sum((F.col("user_id_l").isNull() & F.col("user_id").isNotNull()).cast("int")).alias("user_id_non_integer"),
        F.approx_count_distinct("user_id").alias("approx_distinct_users"),
        F.approx_count_distinct("user_session").alias("approx_distinct_sessions"),
        F.approx_count_distinct("product_id").alias("approx_distinct_products"),
    ]
)
per_file = (
    typed.rollup("source_file").agg(*aggregations)
    .withColumn("source_file", F.coalesce("source_file", F.lit("TOTAL")))
    .orderBy("source_file")
)
pdf = per_file.toPandas().set_index("source_file").T
print("===== 2. PER-FILE STATISTICS =====")
print(pdf.to_string())

# COMMAND ----------

# 3. Duplicates
def duplicate_summary(columns):
    return (
        raw.groupBy(*columns).count().filter("count > 1")
        .agg(F.count(F.lit(1)).alias("duplicate_groups"),
             F.coalesce(F.sum(F.col("count") - 1), F.lit(0)).alias("extra_rows"),
             F.coalesce(F.max("count"), F.lit(0)).alias("max_copies"))
    )

show("3a. EXACT DUPLICATES (all 9 columns)", duplicate_summary(SOURCE_COLUMNS))
show("3b. DUPLICATES ON EVENT KEY " + str(EVENT_KEY), duplicate_summary(EVENT_KEY))

# COMMAND ----------

# 4. Product attribute stability (decides SCD Type 1 vs Type 2 for the product dimension)
products = typed.groupBy("product_id").agg(
    F.countDistinct("category_id").alias("n_category"),
    F.countDistinct("brand").alias("n_brand"),
    F.countDistinct("price_d").alias("n_price"),
)
show("4. PRODUCT ATTRIBUTE CHANGES", products.agg(
    F.count(F.lit(1)).alias("products"),
    F.sum((F.col("n_category") > 1).cast("int")).alias("products_with_multiple_categories"),
    F.sum((F.col("n_brand") > 1).cast("int")).alias("products_with_multiple_brands"),
    F.sum((F.col("n_price") > 1).cast("int")).alias("products_with_multiple_prices"),
    F.max("n_price").alias("max_distinct_prices_per_product"),
))

# COMMAND ----------

# 5. Sessions and users
sessions = typed.filter(F.col("user_session").isNotNull()).groupBy("user_session").agg(
    F.countDistinct("user_id").alias("n_users"),
    F.count(F.lit(1)).alias("n_events"),
)
show("5. SESSIONS", sessions.agg(
    F.count(F.lit(1)).alias("sessions"),
    F.sum((F.col("n_users") > 1).cast("int")).alias("sessions_with_multiple_users"),
    F.max("n_users").alias("max_users_per_session"),
    F.round(F.avg("n_events"), 2).alias("avg_events_per_session"),
    F.max("n_events").alias("max_events_per_session"),
))

# COMMAND ----------

# 6. Category id -> category code consistency
categories = typed.groupBy("category_id").agg(
    F.countDistinct("category_code").alias("n_codes"),
    F.sum(F.col("category_code").isNull().cast("int")).alias("rows_without_code"),
    F.sum(F.col("category_code").isNotNull().cast("int")).alias("rows_with_code"),
)
show("6. CATEGORIES", categories.agg(
    F.count(F.lit(1)).alias("category_ids"),
    F.sum((F.col("n_codes") > 1).cast("int")).alias("category_ids_with_multiple_codes"),
    F.sum(((F.col("rows_without_code") > 0) & (F.col("rows_with_code") > 0)).cast("int")).alias("category_ids_sometimes_missing_code"),
    F.sum((F.col("rows_with_code") == 0).cast("int")).alias("category_ids_never_coded"),
))

print("\nPROFILING COMPLETE")
